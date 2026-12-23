// 传感器驱动（M3）。协议细节（字节怎么解读）在 lib/aiplant_core/src/sensor_proto.cpp，那边有测试；
// 这里只管“什么时候发、从哪条线收”。
//
// 时间表（每 100ms 进来一次 poll）：
//   每秒第 0 轮：读上一秒的水温 → 发新的水温转换；SGP41 发命令；每 2 秒两个 AHT30 发“测量”
//   每秒第 1 轮（已过 100ms ≥ AHT30 要的 80ms、SGP41 要的 50ms）：读回 AHT30 和 SGP41
//   AHT30 每 2 秒才测一次：说明书 2.3 要求周期“大于 1 秒”，自热才低于 0.1°C
//   每轮：读 PCF8574（按键、水位、排气扇转速线）、触摸、方向开关
//   每 2 秒：漏水模块先通电，下一轮读完就断电（防电解腐蚀，F31）
//   每 5 秒：问 CO₂；回来的字节在每轮里收

#include "sensors.h"
#include <Arduino.h>
#include <Wire.h>
#include "pins.h"
#include "aiplant_config.h"
#include "sensor_proto.h"
#include "input_logic.h"

#ifndef AIPLANT_SIM
#define AIPLANT_SIM 0
#endif

namespace sensors {

static Readings r;
const Readings& get() { return r; }

#if !AIPLANT_SIM
// ======================= 1-Wire（DS18B20）：自己“手搓”时序 =======================
// 单总线只有一根线：主机把线拉低多久，就代表发 0 还是 1；读的时候拉低一下马上松开，看传感器有没有拉住。
// 时序出处：DS18B20 数据手册“1-Wire Signaling”（复位 480µs；写 0 拉低 60µs；写 1 拉低 6µs；读在 15µs 内采样）
// 每个“时隙”只有几十微秒，期间要关中断，否则被打断就乱了。
// 引脚只在 begin() 里设一次“开漏”：写 LOW = 拉到地；写 HIGH = 松手，板上 4.7kΩ 把线拉高。
// 不能在时隙里用 pinMode 切换：2026-12-23 实测一次 14.2µs，来不及在 15µs 内采样，读回来全是 FF。
static void owLow()     { digitalWrite(pin::WATER_TEMP, LOW); }
static void owRelease() { digitalWrite(pin::WATER_TEMP, HIGH); }

static bool owReset() {
  owLow(); delayMicroseconds(480);
  noInterrupts();
  owRelease(); delayMicroseconds(70);
  bool present = digitalRead(pin::WATER_TEMP) == LOW;   // 传感器拉低 = “我在”
  interrupts();
  delayMicroseconds(410);
  return present;
}
static void owWriteBit(bool bit) {
  noInterrupts();
  owLow(); delayMicroseconds(bit ? 6 : 60);
  owRelease(); delayMicroseconds(bit ? 64 : 10);
  interrupts();
}
static bool owReadBit() {
  noInterrupts();
  owLow(); delayMicroseconds(6);
  owRelease(); delayMicroseconds(9);
  bool bit = digitalRead(pin::WATER_TEMP);
  interrupts();
  delayMicroseconds(55);
  return bit;
}
static void owWrite(uint8_t v) { for (int i = 0; i < 8; i++) owWriteBit((v >> i) & 1); }   // 低位先发
static uint8_t owRead() { uint8_t v = 0; for (int i = 0; i < 8; i++) if (owReadBit()) v |= 1 << i; return v; }

static uint32_t water_t = 0;   // 最后一次读成功的时间
static void waterCycle(uint32_t now) {
  if (owReset()) {
    owWrite(proto::DS_SKIP_ROM); owWrite(proto::DS_READ_SCRATCH);   // 读上一秒转换的结果
    uint8_t b[9]; for (int i = 0; i < 9; i++) b[i] = owRead();
    float t;
    if (proto::ds18b20Parse(b, t)) { r.water_c = t; water_t = now; }
    if (owReset()) { owWrite(proto::DS_SKIP_ROM); owWrite(proto::DS_CONVERT); }   // 开始下一次（750ms，下一秒来取）
  }
  r.water_ok = water_t && (uint32_t)(now - water_t) < cfg::READING_MAX_AGE_MS;
}

// ======================= I²C =======================
static TwoWire& bus0 = Wire;    // 箱内 AHT30
static TwoWire& bus1 = Wire1;   // 箱外 AHT30、SGP41、PCF8574

static bool i2cWrite(TwoWire& bus, uint8_t addr, const uint8_t* d, size_t n) {
  bus.beginTransmission(addr);
  bus.write(d, n);
  return bus.endTransmission() == 0;   // 0 = 对方应答了
}
static bool i2cRead(TwoWire& bus, uint8_t addr, uint8_t* d, size_t n) {
  if (bus.requestFrom((int)addr, (int)n) != (int)n) return false;
  for (size_t i = 0; i < n; i++) d[i] = bus.read();
  return true;
}

// ---- AHT30（协议在 sensor_proto.h，出处 AHT30 说明书 2024-06）----
struct Aht { TwoWire* bus; uint32_t ok_t; bool triggered; explicit Aht(TwoWire* b) : bus(b), ok_t(0), triggered(false) {} };
static Aht ahtIn(&Wire), ahtOut(&Wire1);

static void ahtTrigger(Aht& a) {
  // AHT30 没有初始化命令（说明书 5.2）：直接发测量。状态字对不对在 aht30Parse 里查
  a.triggered = i2cWrite(*a.bus, proto::AHT30_ADDR, proto::AHT30_CMD_TRIGGER, 3);
}
static void ahtCollect(Aht& a, uint32_t now, float& t, float& rh) {
  if (!a.triggered) return;
  a.triggered = false;
  uint8_t b[7];
  float tt, hh;
  if (i2cRead(*a.bus, proto::AHT30_ADDR, b, 7) && proto::aht30Parse(b, tt, hh)) { t = tt; rh = hh; a.ok_t = now; }
}

// ---- SGP41 ----
static uint32_t sgpStart = 0, sgp_t = 0;
static bool sgpSent = false, sgpConditioning = true;
static void sgpSend(uint32_t now) {
  if (!sgpStart) sgpStart = now;
  sgpConditioning = (now - sgpStart) < proto::SGP41_CONDITION_S * 1000;
  // 温湿度补偿用箱外 AHT30（和 SGP41 在同一处）；读不到就用手册的默认值 50%RH、25°C
  float rh = r.air_out_ok ? r.rh_out : 50.0f, t = r.air_out_ok ? r.air_out_c : 25.0f;
  uint8_t cmd[8];
  proto::sgp41Command(sgpConditioning ? proto::SGP41_CONDITIONING : proto::SGP41_MEASURE_RAW, rh, t, cmd);
  sgpSent = i2cWrite(bus1, proto::SGP41_ADDR, cmd, 8);
}
static void sgpCollect(uint32_t now) {
  if (!sgpSent) return;
  sgpSent = false;
  size_t n = sgpConditioning ? 3 : 6;
  uint8_t b[6];
  uint16_t voc, nox;
  if (i2cRead(bus1, proto::SGP41_ADDR, b, n) && proto::sgp41Parse(b, n, voc, nox) && !sgpConditioning) {
    r.sraw_voc = voc; r.sraw_nox = nox; sgp_t = now;
  }
}

// ---- PCF8574 ----
static Debouncer btnPage, btnMute, btnTalk;
static ActivityDetector exhAct(cfg::FAN_EXH_STILL_MS);
static uint32_t exp_t = 0, leakPowerAt = 0, lastLeakCycle = 0;
static bool leakPowered = false;

static void expanderInit() {
  uint8_t all = 0xFF;   // 写 1 = 弱上拉 = 当输入用（pcf8574.yaml：准双向口）
  i2cWrite(bus1, pin::EXP_ADDR, &all, 1);
}
static void expanderPoll(uint32_t now) {
  uint8_t v;
  bool ok = i2cRead(bus1, pin::EXP_ADDR, &v, 1);
  if (ok) {
    exp_t = now;
    r.water_low = (v >> pin::EXP_WATER_LOW) & 1;     // 高 = 缺水或线断
    r.btn_page = btnPage.update(!((v >> pin::EXP_BTN_PAGE) & 1), now);
    r.btn_mute = btnMute.update(!((v >> pin::EXP_BTN_MUTE) & 1), now);
    r.btn_talk = btnTalk.update(!((v >> pin::EXP_BTN_TALK) & 1), now);
    r.fan_exh_spinning = exhAct.update((v >> pin::EXP_FAN_EXH_TACH) & 1, now);
    if (leakPowered && now - leakPowerAt >= cfg::LEAK_SETTLE_MS) {   // 模块通电稳定后才信（2026-12-22 实测 100ms 不够）
      bool level = (v >> pin::EXP_LEAK) & 1;
      r.leak = cfg::LEAK_ACTIVE_LOW ? !level : level;
      r.leak_known = true;
    }
  }
  r.expander_ok = (uint32_t)(now - exp_t) < cfg::READING_MAX_AGE_MS && exp_t;
  if (!r.expander_ok) { r.water_low = true; r.leak = true; r.leak_known = false; }   // 读不到 = 按最坏情况（S6）

  // 漏水模块：平时断电，每 2 秒通电一次读完就断（F31）
  if (leakPowered && now - leakPowerAt >= cfg::LEAK_SETTLE_MS) { digitalWrite(pin::LEAK_PWR_N, HIGH); leakPowered = false; }
  else if (!leakPowered && (!r.leak_known || now - lastLeakCycle >= cfg::LEAK_PERIOD_MS)) {   // 还没读到过就马上开始，不等 2 秒
    digitalWrite(pin::LEAK_PWR_N, LOW); leakPowered = true; leakPowerAt = now; lastLeakCycle = now;
  }
}

// ---- MH-Z19C ----
static HardwareSerial& co2Port = Serial1;
static uint8_t co2Buf[9]; static int co2Len = 0;
static uint32_t co2_t = 0, lastCo2Ask = 0, bootMs = 0;
static bool abcSent = false;

static void co2Poll(uint32_t now) {
  if (!abcSent) {   // F11：开机关掉自动校准（ABC）
    uint8_t c[9]; proto::mhz19Command(proto::MHZ_ABC, 0x00, c); co2Port.write(c, 9); abcSent = true;
  }
  if (now - lastCo2Ask >= cfg::CO2_PERIOD_MS) {
    lastCo2Ask = now;
    uint8_t c[9]; proto::mhz19Command(proto::MHZ_READ, 0, c); co2Port.write(c, 9);
  }
  while (co2Port.available()) {
    uint8_t b = co2Port.read();
    if (co2Len == 0 && b != 0xFF) continue;     // 等开头的 0xFF 对齐
    co2Buf[co2Len++] = b;
    if (co2Len == 9) {
      int ppm;
      if (proto::mhz19Parse(co2Buf, ppm)) { r.co2_ppm = ppm; co2_t = now; }
      co2Len = 0;
    }
  }
  bool warm = now - bootMs >= cfg::CO2_WARMUP_MS;
  r.co2_ok = warm && co2_t && (uint32_t)(now - co2_t) < cfg::CO2_PERIOD_MS * 3;
}

// ---- 循环风扇转速（中断数脉冲）----
static volatile uint32_t tachPulses = 0;
static void IRAM_ATTR onTach() { tachPulses++; }
static uint32_t tachWindowStart = 0;

static Debouncer dirSwitch;
static TouchDetector touch;
#endif  // !AIPLANT_SIM

void begin() {
#if !AIPLANT_SIM
  pinMode(pin::PUMP_DIR, INPUT_PULLUP);
  pinMode(pin::WATER_HIGH, INPUT);
  bootMs = millis();
  pinMode(pin::LEAK_PWR_N, OUTPUT); digitalWrite(pin::LEAK_PWR_N, HIGH);   // 先断电
  owRelease(); pinMode(pin::WATER_TEMP, OUTPUT_OPEN_DRAIN);   // 先松手再设开漏，不会误拉低
  bus0.begin(pin::I2C0_SDA, pin::I2C0_SCL, cfg::I2C_HZ);
  bus1.begin(pin::I2C1_SDA, pin::I2C1_SCL, cfg::I2C_HZ);
  bus0.setTimeOut(20); bus1.setTimeOut(20);   // 传感器掉线时不要卡住主循环（毫秒）
  expanderInit();
  co2Port.begin(9600, SERIAL_8N1, pin::CO2_TX, pin::CO2_RX);   // 收 = 18，发 = 17（PINS.md）
  pinMode(pin::FAN_CIRC_TACH, INPUT);
  attachInterrupt(digitalPinToInterrupt(pin::FAN_CIRC_TACH), onTach, FALLING);
#endif
}

void poll(uint32_t now, bool pump_on) {
#if !AIPLANT_SIM
  static uint32_t secStart = 0;
  static int phase = 0;
  if (now - secStart >= cfg::SENSOR_PERIOD_MS) {
    secStart = now; phase = 0;
    waterCycle(now);
    static uint32_t ahtLast = 0;
    if (!ahtLast || now - ahtLast >= cfg::AHT_PERIOD_MS - 50) {   // 每 2 秒一次（大于说明书要的 1 秒）；-50 容忍主循环的抖动
      ahtLast = now; ahtTrigger(ahtIn); ahtTrigger(ahtOut);
    }
    sgpSend(now);
  } else if (phase == 0) {
    phase = 1;
    ahtCollect(ahtIn, now, r.air_in_c, r.rh_in);
    ahtCollect(ahtOut, now, r.air_out_c, r.rh_out);
    sgpCollect(now);
  }
  r.air_in_ok = ahtIn.ok_t && (uint32_t)(now - ahtIn.ok_t) < cfg::AHT_MAX_AGE_MS;
  r.air_out_ok = ahtOut.ok_t && (uint32_t)(now - ahtOut.ok_t) < cfg::AHT_MAX_AGE_MS;
  r.voc_ok = sgp_t && (uint32_t)(now - sgp_t) < cfg::READING_MAX_AGE_MS;

  expanderPoll(now);
  co2Poll(now);

  if (now - tachWindowStart >= cfg::TACH_WINDOW_MS) {
    noInterrupts(); uint32_t n = tachPulses; tachPulses = 0; interrupts();
    r.fan_circ_rpm = proto::fanRpm(n, now - tachWindowStart, cfg::FAN_PULSES_PER_REV);
    tachWindowStart = now;
  }

  r.touch_raw = touchRead(pin::TOUCH);
  r.touched = touch.update(r.touch_raw);
  r.dir_refill = dirSwitch.update(digitalRead(pin::PUMP_DIR) == LOW, now);
  // F18：泵开着（PUMP_EN 高），但栅极节点读到低 = 浮球断开 = 水满
  r.water_full = pump_on && digitalRead(pin::WATER_HIGH) == LOW;
#else
  (void)now; (void)pump_on;   // 模拟版：读数由串口命令写
#endif
}

#if AIPLANT_SIM
// 模拟版：读数由 main.cpp 的串口命令直接写进来
Readings& simWritable() { return r; }
#endif

void printRaw() {
  Serial.printf("原始：箱内%s %.1f°C %.0f%% | 箱外%s %.1f°C %.0f%% | 水%s %.2f | CO2%s %.0f | VOC%s %u NOx %u | "
                "扩展%s 缺水%d 漏水%d 键%d%d%d | 循环%drpm 排气转%d | 补水档%d 水满%d | 触摸%u(%d)\n",
    r.air_in_ok ? "" : "×", r.air_in_c, r.rh_in, r.air_out_ok ? "" : "×", r.air_out_c, r.rh_out,
    r.water_ok ? "" : "×", r.water_c, r.co2_ok ? "" : "×", r.co2_ppm, r.voc_ok ? "" : "×", r.sraw_voc, r.sraw_nox,
    r.expander_ok ? "" : "×", r.water_low, r.leak, r.btn_page, r.btn_mute, r.btn_talk,
    r.fan_circ_rpm, r.fan_exh_spinning, r.dir_refill, r.water_full, (unsigned)r.touch_raw, r.touched);
}

}  // namespace sensors
