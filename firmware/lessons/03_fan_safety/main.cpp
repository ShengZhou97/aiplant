// aiplant 固件 —— 第 3 课：控制循环风扇（PWM + 读转速），加上 PTC 安全联锁
//
// 两条安全规则（system.yaml firmware_safety、docs/safety-checklist.md）：
//   ① PTC 开着的时候，风扇一定要开。
//   ② 风扇不转（量不到转速），就关 PTC。
// 规则写在 safetyCheck() 里，每次循环最后执行，比任何“想开 PTC”的命令都大。
//
// 引脚来自 firmware/PINS.md：
//   GPIO1  = PTC_EN         暖风 PTC（经 UCC27517A + AOD4184A），高 = 加热
//   GPIO7  = FAN_CIRC       循环风扇 PWM 线（经 AO3400A 开漏），**反相**：GPIO 高 = 风扇停
//   GPIO39 = FAN_CIRC_TACH  循环风扇转速线（板上 10kΩ 上拉 + 1N5819W）
//
// 串口命令（在串口窗口里打一个字符再回车）：
//   0–9  风扇速度 0%–90%     f  风扇 100%
//   p    想开 / 想关 PTC（安全层可能不让开）
//   x    （只在模拟器里）让假风扇卡住 / 恢复

#include <Arduino.h>

// ---------- 引脚 ----------
const int PTC_EN        = 1;
const int FAN_CIRC      = 7;
const int FAN_CIRC_TACH = 39;

// ---------- 风扇参数 ----------
const int FAN_PWM_HZ     = 25000;  // 4 线风扇惯例 25kHz（system.yaml 第 44 行；TL-B4010W 规格书没找到）
const int PULSES_PER_REV = 2;      // 每转几个脉冲：标准是 2，TL-B4010W 待查（到货实测）
const int FAN_MIN_RPM    = 1000;   // 低于它就算“没在转”。临时值：到货量出风扇最低稳定转速后再定
const int FAN_PCT_WITH_PTC = 50;   // PTC 开着时风扇至少开多少 %。临时值，待实测出风温度再定

// ---------- 模拟器专用：假风扇 ----------
// Wokwi 里没有真风扇，就用 GPIO38 发出“转速脉冲”，经拨动开关接到 GPIO39。
// 拨开开关 = 风扇卡住。真板子上把它改成 false（GPIO38 在控制板上没接东西）。
const bool SIMULATE_FAN = true;
const int  FAKE_TACH_OUT = 38;
const int  FAN_MAX_RPM   = 5500;   // TL-B4010W 商品页标称（hardware/bom.yaml）
bool fakeFanStuck = false;         // 串口打 x 切换：假风扇卡住

// ---------- 状态 ----------
int  fanPercent = 30;        // 想让风扇转多快（0–100）
bool ptcWanted  = false;     // 有没有人想开 PTC（以后是 PID 说了算）
bool ptcOn      = false;     // PTC 实际开没开（安全层决定）
int  fanRpm     = 0;         // 量到的转速
volatile unsigned long tachPulses = 0;   // 中断里加，主程序里读，所以要 volatile

// 转速线每来一个下降沿，就执行一次这个小函数（“中断”）
void IRAM_ATTR onTachPulse() {
  tachPulses++;
}

// ---------- 风扇 PWM ----------
// Arduino-ESP32 第 2 版和第 3 版的写法不一样，这里两种都兼容。
const int FAN_CH = 2;   // 用 2 号通道：0 号可能被 tone() 占用
void fanPwmBegin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(FAN_CIRC, FAN_PWM_HZ, 8);      // 8 位：占空比 0–255
#else
  ledcSetup(FAN_CH, FAN_PWM_HZ, 8);
  ledcAttachPin(FAN_CIRC, FAN_CH);
#endif
}
void fanPwmWrite(int duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(FAN_CIRC, duty);
#else
  ledcWrite(FAN_CH, duty);
#endif
}

void setFan(int percent) {
  percent = constrain(percent, 0, 100);
  // 反相：GPIO 高 → MOS 导通 → 把风扇的 PWM 线拉低 → 风扇慢 / 停。
  // 所以想要 30% 转速，GPIO 要输出 70% 的高电平。
  int duty = (100 - percent) * 255 / 100;
  fanPwmWrite(duty);
}

// 模拟用：风扇此刻实际收到的速度（安全层可能把它调高了）
int fanPercentNow() {
  if (ptcWanted && fanPercent < FAN_PCT_WITH_PTC) return FAN_PCT_WITH_PTC;
  return fanPercent;
}

// ---------- 安全层 ----------
void safetyCheck() {
  bool fanSpinning = fanRpm >= FAN_MIN_RPM;

  // 规则 ①：想开 PTC，就先保证风扇够快
  int fanCmd = fanPercent;
  if (ptcWanted && fanCmd < FAN_PCT_WITH_PTC) fanCmd = FAN_PCT_WITH_PTC;
  setFan(fanCmd);

  // 规则 ②：只有“有人想开”并且“风扇确实在转”，PTC 才开
  bool newPtc = ptcWanted && fanSpinning;
  if (ptcWanted && !fanSpinning && ptcOn) {
    Serial.println("!!! 风扇不转了，立刻关 PTC");
  }
  ptcOn = newPtc;
  digitalWrite(PTC_EN, ptcOn ? HIGH : LOW);
}

void setup() {
  // 第一件事：PTC 关掉。上电时什么都先关，再慢慢开。
  pinMode(PTC_EN, OUTPUT);
  digitalWrite(PTC_EN, LOW);

  Serial.begin(115200);
  Serial.println("第 3 课：风扇 + PTC 安全联锁");
  Serial.println("命令：0–9 / f 调风扇，p 开关 PTC");

  fanPwmBegin();
  setFan(fanPercent);

  pinMode(FAN_CIRC_TACH, INPUT);   // 控制板上有 10kΩ 上拉（GPIO39 没有内部上拉也没关系）
  attachInterrupt(digitalPinToInterrupt(FAN_CIRC_TACH), onTachPulse, FALLING);
}

unsigned long lastMeasure = 0;

void loop() {
  // 1. 看串口有没有命令
  if (Serial.available()) {
    char c = Serial.read();
    if (c >= '0' && c <= '9') fanPercent = (c - '0') * 10;
    if (c == 'f') fanPercent = 100;
    if (c == 'p') ptcWanted = !ptcWanted;
    if (c == 'x') fakeFanStuck = !fakeFanStuck;
  }

  // 2. 模拟器里的假风扇：转速跟着风扇设定走
  if (SIMULATE_FAN) {
    int fakeRpm = fakeFanStuck ? 0 : FAN_MAX_RPM * fanPercentNow() / 100;
    int hz = fakeRpm * PULSES_PER_REV / 60;
    static int lastHz = -1;          // static：记住上一次的值，只在速度变了时才重新设
    if (hz != lastHz) {
      if (hz > 0) tone(FAKE_TACH_OUT, hz); else noTone(FAKE_TACH_OUT);
      lastHz = hz;
    }
  }

  // 3. 每秒算一次转速：1 秒里数到几个脉冲
  if (millis() - lastMeasure >= 1000) {
    lastMeasure = millis();
    noInterrupts();                 // 读的时候先别让中断改它
    unsigned long n = tachPulses;
    tachPulses = 0;
    interrupts();
    fanRpm = n * 60 / PULSES_PER_REV;

    Serial.print("风扇设定 ");
    Serial.print(fanPercent);
    Serial.print("%  转速 ");
    Serial.print(fanRpm);
    Serial.print(" rpm  PTC ");
    Serial.print(ptcWanted ? "想开" : "想关");
    Serial.print(" → ");
    Serial.println(ptcOn ? "开" : "关");
  }

  // 4. 安全层永远最后执行
  safetyCheck();
  delay(10);
}
