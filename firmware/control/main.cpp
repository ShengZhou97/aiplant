// aiplant 控制板固件 —— M1 骨架 + M2 安全层（REQUIREMENTS.md 第 7 节）
//
// 主循环的样子（每 100 毫秒一轮，不用 delay 卡住，课程第 2 课）：
//
//     读输入 → 定时间（植物时钟）→ 状态机 → 控制（想要什么）→ 安全层（说了算）→ 输出
//
// 现在还没有的（后面的里程碑）：
//   M3 真传感器驱动：没写之前，读数一律算“读不到” → 安全层会把加热全关。这是故意的。
//   M4 正式控制（PI、湿度、补水……）：现在用最简单的开关控制占位。
//   M5 联网、对时、MQTT；M6 屏幕和按键。
//
// 两种编法（platformio.ini）：
//   env:control      真板子用：传感器还没驱动，所以加热不会开
//   env:control_sim  模拟用（Wokwi 或没接东西的开发板）：传感器读数由串口命令“假装”，见 helpText

#include <Arduino.h>
#include <esp_task_wdt.h>
#include <esp_system.h>
#include "pins.h"
#include "hw_out.h"
#include "safety.h"
#include "plant_clock.h"
#include "aiplant_config.h"

#ifndef AIPLANT_SIM
#define AIPLANT_SIM 0
#endif

// ======================= 状态机（课程第 3 课）=======================
enum class State { BOOT, RUN, FAULT };
static State state = State::BOOT;
static const char* stateName(State s) {
  switch (s) { case State::BOOT: return "开机"; case State::RUN: return "运行"; default: return "故障"; }
}

// ======================= 全局对象 =======================
static SafetyLayer safety;
static PlantClock plantClock;
static SafetyInputs in;      // 这一轮读到的输入
static Outputs out;          // 这一轮最终输出
static uint32_t faults = 0;

// 软重启后还记得几点（Q12 情况 ①）：RTC_NOINIT 的变量在看门狗重启时不会被清空，断电才清空
RTC_NOINIT_ATTR static uint32_t rtcMagic;
RTC_NOINIT_ATTR static uint16_t rtcMinute;
RTC_NOINIT_ATTR static uint8_t  rtcMode;
constexpr uint32_t RTC_MAGIC = 0xA1B2C3D4;

// ======================= 循环风扇转速（真板子）=======================
static int fanRpm = 0;
#if !AIPLANT_SIM
static volatile uint32_t tachPulses = 0;            // 中断里加、主程序里读，所以要 volatile
static void IRAM_ATTR onTach() { tachPulses++; }
static uint32_t tachWindowStart = 0;
#endif

// ======================= 模拟输入（env:control_sim）=======================
struct Sim {
  float air_c = 21.0f;  bool air_fail = false;
  float water_c = 20.5f; bool water_fail = false;
  bool fan_stuck = false, leak = false, water_low = false, exp_fail = false;
  float co2 = 600;      bool mute = false;
  bool dir_refill = true;
} sim;

// ======================= 看门狗（S9，课程第 4 课）=======================
static void watchdogBegin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t c = {};
  c.timeout_ms = cfg::WDT_TIMEOUT_S * 1000;
  c.idle_core_mask = 0;
  c.trigger_panic = true;          // 超时就重启
  esp_task_wdt_reconfigure(&c);
#else
  esp_task_wdt_init(cfg::WDT_TIMEOUT_S, true);
#endif
  esp_task_wdt_add(NULL);          // 把主循环这个任务交给看门狗看着
}

// ======================= 读输入 =======================
static void readInputs(uint32_t now) {
  in.now_ms = now;
#if AIPLANT_SIM
  in.air_ok = !sim.air_fail;     in.air_c = sim.air_c;
  in.water_ok = !sim.water_fail; in.water_c = sim.water_c;
  // 假风扇：转速 = 满速 × 百分比；卡住时为 0
  fanRpm = sim.fan_stuck ? 0 : (int)(cfg::FAN_MAX_RPM * out.fan_circ_pct / 100.0f);
  in.expander_ok = !sim.exp_fail;
  in.leak = sim.leak;            in.water_low = sim.water_low;
  in.co2_ok = true;              in.co2_ppm = sim.co2;
  in.mute = sim.mute;
  in.dir_refill = sim.dir_refill;
#else
  // M3 之前：传感器都还没驱动 → 一律“读不到”，安全层会把加热关掉（故意的）
  in.air_ok = false; in.water_ok = false; in.expander_ok = false; in.co2_ok = false;
  in.leak = true; in.water_low = true;   // 不知道 = 按最坏情况
  in.dir_refill = digitalRead(pin::PUMP_DIR) == LOW;
  // 真转速：每 0.5 秒数一次脉冲
  if (now - tachWindowStart >= cfg::TACH_WINDOW_MS) {
    noInterrupts(); uint32_t n = tachPulses; tachPulses = 0; interrupts();
    fanRpm = (int)(n * 60000UL / cfg::FAN_PULSES_PER_REV / (now - tachWindowStart));
    tachWindowStart = now;
  }
#endif
  in.fan_circ_rpm = fanRpm;
}

// ======================= 控制（M4 之前的占位：最简单的开关控制 + 回差）=======================
static bool ptcWant = false, heaterWant = false;
static void control(uint16_t minute) {
  bool day = isLightOn(minute, cfg::LIGHT_ON_MIN, cfg::LIGHT_DURATION_MIN);
  float airTarget = day ? cfg::AIR_DAY_C : cfg::AIR_NIGHT_C;

  out = Outputs();                          // 每轮从“全关”开始填，忘了填的就是关的
  out.lamp_pct = day ? 100 : 0;             // M4 再按 DLI 调亮度
  out.fan_circ_pct = 30;                    // 循环风扇常开低速（F4）；30% 是临时值
  out.air_pump_on = true;                   // Q6：气泵一直开

  // 回差 ±0.5°C（课程第 8 课）。0.5 是临时值，M4 换成 PI
  if (in.air_c < airTarget - 0.5f) ptcWant = true;
  if (in.air_c > airTarget + 0.5f) ptcWant = false;
  out.ptc_pct = ptcWant ? 100 : 0;
  if (in.water_c < cfg::WATER_C - 0.5f) heaterWant = true;
  if (in.water_c > cfg::WATER_C + 0.5f) heaterWant = false;
  out.heater_pct = heaterWant ? 100 : 0;
}

// ======================= 状态机 =======================
static void updateState() {
  State next = state;
  switch (state) {
    case State::BOOT:  next = State::RUN; break;                          // M1：开机自检以后补
    case State::RUN:   if (safety.latched()) next = State::FAULT; break;  // 有锁定故障 → 故障态
    case State::FAULT: if (!safety.latched()) next = State::RUN; break;   // 只有人复位后才回去
  }
  if (next != state) {
    Serial.printf(">>> 状态：%s → %s\n", stateName(state), stateName(next));
    state = next;
  }
}

// ======================= 串口命令 =======================
static void helpText() {
  Serial.println(
    "命令（打完回车）：\n"
    "  r          复位锁定的故障（S14：危险故障要人复位）\n"
    "  T 14:30    假装联网对时（Q12 情况 ③）\n"
    "  s          打印一次状态\n"
#if AIPLANT_SIM
    "  -- 模拟输入 --\n"
    "  a 21.5     箱内温度        A  箱内传感器坏 / 好\n"
    "  w 20.5     水温            W  水温传感器坏 / 好\n"
    "  f          风扇卡住 / 恢复  l  漏水 / 不漏\n"
    "  d          缺水 / 有水      e  IO 扩展坏 / 好\n"
    "  c 1600     CO2 ppm         m  静音键 按下 / 松开\n"
    "  p          方向开关 补水 / 排水\n"
#endif
  );
}

static void printStatus(uint16_t minute);

static void handleSerial(uint32_t now) {
  static String line;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch != '\n' && ch != '\r') { line += ch; continue; }
    line.trim();
    if (line.length() == 0) continue;
    char cmd = line[0];
    String arg = line.substring(1); arg.trim();
    switch (cmd) {
      case 'r': safety.reset(); Serial.println("已复位。条件还在的话会马上再报。"); break;
      case 'T': {
        int h = arg.substring(0, arg.indexOf(':')).toInt();
        int m = arg.substring(arg.indexOf(':') + 1).toInt();
        plantClock.sync(now, (uint16_t)(h * 60 + m));
        Serial.printf("对时：%02d:%02d（会慢慢挪过去，每小时最多 %ld 分钟）\n", h, m, (long)PlantClock::SLEW_MIN_PER_HOUR);
        break;
      }
      case 's': printStatus(plantClock.minuteOfDay(now)); break;
#if AIPLANT_SIM
      case 'a': sim.air_c = arg.toFloat(); break;
      case 'A': sim.air_fail = !sim.air_fail; break;
      case 'w': sim.water_c = arg.toFloat(); break;
      case 'W': sim.water_fail = !sim.water_fail; break;
      case 'f': sim.fan_stuck = !sim.fan_stuck; break;
      case 'l': sim.leak = !sim.leak; break;
      case 'd': sim.water_low = !sim.water_low; break;
      case 'e': sim.exp_fail = !sim.exp_fail; break;
      case 'c': sim.co2 = arg.toFloat(); break;
      case 'm': sim.mute = !sim.mute; break;
      case 'p': sim.dir_refill = !sim.dir_refill; break;
#endif
      default: helpText();
    }
    line = "";
  }
}

static void printStatus(uint16_t minute) {
  static const char* modeName[] = {"时间未知", "估计", "已对时"};
  Serial.printf("%02d:%02d(%s) %s | 灯%3.0f PTC%3.0f(实%3.0f) 垫%3.0f 循环%3.0f%%/%4drpm 排气%3.0f 泵%d 气泵%d 响%d | 箱内%s 水%s CO2 %.0f",
    minute / 60, minute % 60, modeName[plantClock.mode()], stateName(state),
    out.lamp_pct, out.ptc_pct, hw::ptcAppliedPct(), out.heater_pct, out.fan_circ_pct, fanRpm,
    out.fan_exh_pct, out.pump_on, out.air_pump_on, out.buzzer_on,
    in.air_ok ? String(in.air_c, 1).c_str() : "--", in.water_ok ? String(in.water_c, 1).c_str() : "--",
    in.co2_ok ? in.co2_ppm : -1.0f);
  if (faults) {
    Serial.print(" | ");
    for (int b = 0; b < 32; b++) if (faults & (1u << b)) {
      Serial.print(SafetyLayer::name(1u << b));
      if (safety.latched() & (1u << b)) Serial.print("(锁)");
      Serial.print(" ");
    }
  }
  Serial.println();
}

// ======================= setup / loop =======================
void setup() {
  hw::allOff();                  // S10：第一件事，所有负载关
  Serial.begin(115200);
  delay(200);                    // 只在开机时等一下串口，loop 里绝不 delay
  Serial.println("\n=== aiplant 控制板 ===");
#if AIPLANT_SIM
  Serial.println("（模拟模式：传感器读数由串口命令假装）");
#endif

  hw::beginOutputs();
  pinMode(pin::PUMP_DIR, INPUT_PULLUP);
  pinMode(pin::WATER_HIGH, INPUT);
  pinMode(pin::FAN_CIRC_TACH, INPUT);   // 板上有 10kΩ 上拉
#if !AIPLANT_SIM
  attachInterrupt(digitalPinToInterrupt(pin::FAN_CIRC_TACH), onTach, FALLING);
#endif

  // 时间（Q12）：软重启且 RTC 内存有效 → 接着用；否则（断过电）→ 时间未知
  uint32_t now = millis();
  esp_reset_reason_t why = esp_reset_reason();
  bool soft = why != ESP_RST_POWERON && why != ESP_RST_BROWNOUT && rtcMagic == RTC_MAGIC && rtcMinute < 1440;
  if (soft) {
    plantClock.restore(now, rtcMinute, (PlantClock::Mode)rtcMode);
    Serial.printf("软重启（原因 %d），接着用重启前的时间 %02d:%02d\n", (int)why, rtcMinute / 60, rtcMinute % 60);
  } else {
    plantClock.startUnknown(now, cfg::LIGHT_ON_MIN);
    Serial.println("断过电，时间未知：从现在起按 16 小时亮、8 小时暗自己计时，联网后再对时");
  }

  watchdogBegin();
  helpText();
}

void loop() {
  static uint32_t lastTick = 0, lastPrint = 0;
  uint32_t now = millis();

  handleSerial(now);

  if (now - lastTick >= 100) {          // 每 100 毫秒一轮
    lastTick = now;
    readInputs(now);
    uint16_t minute = plantClock.minuteOfDay(now);
    control(minute);                    // 想要什么
    faults = safety.apply(in, out);     // 安全层说了算（放在最后）
    hw::apply(out, now);
    updateState();

    // 记下时间，软重启后还能接着用
    rtcMagic = RTC_MAGIC; rtcMinute = minute; rtcMode = plantClock.mode();
  }

  if (now - lastPrint >= 1000) {         // 每秒打印一次状态
    lastPrint = now;
    printStatus(plantClock.minuteOfDay(now));
  }

  esp_task_wdt_reset();                  // 喂狗：只在 loop 末尾喂（课程第 4 课）
}
