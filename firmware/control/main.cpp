// aiplant 控制板固件（REQUIREMENTS.md 第 7 节 M1–M8）
//
// 主循环（控制每 100 毫秒一轮，画脸每一圈都跑；不用 delay 卡住，课程第 2 课）：
//
//     传感器 → 植物时钟 → 控制器（想要什么）→ 安全层（说了算）→ 输出 → 状态机
//                                                       ↘ 屏幕、MQTT（慢一点，各管各的节奏）
//
// 两种编法（platformio.ini）：
//   env:control      真板子
//   env:control_sim  模拟（Wokwi 或没接东西的开发板）：传感器读数由串口命令“假装”，见 helpText

#include <Arduino.h>
#include <esp_task_wdt.h>
#include <esp_system.h>
#include "pins.h"
#include "hw_out.h"
#include "sensors.h"
#include "safety.h"
#include "plant_clock.h"
#include "controller.h"
#include "aiplant_config.h"
#include "net.h"
#include "store.h"
#include "messages.h"
#include "ui.h"
#include "display.h"
#include "mood.h"
#include "beeper.h"
#include "button_logic.h"
#include "bird_logic.h"
#include "ota.h"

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
static Controller ctrl;
static SafetyInputs in;
static Outputs out;
static uint32_t faults = 0;
static MuteState muted;
static uint32_t fanTestAt = 0; static int fanTestPct = -1;     // 串口命令 V 50：两台风扇试转 15 秒
static uint32_t vibTestAt = 0; static bool vibTest = false;   // 串口命令 v：振动马达试振 1 秒
static Beeper beeper;                 // 蜂鸣器怎么响（危险长响，不急的滴滴）
// 蜂鸣器自己一个小任务，每 5 毫秒看一次：主循环偶尔卡几百毫秒，节奏也不乱
static portMUX_TYPE beepLock = portMUX_INITIALIZER_UNLOCKED;
static volatile bool quietTest = false;   // 串口命令 q 1：台架测试时完全不响。重启自动恢复，正式用时不会一直关着
static bool beepAlarm = false, beepHeat = false; static uint32_t beepFaults = 0, beepMaxGap = 0;
static void beepTask(void*) {
  uint32_t last = millis();
  for (;;) {
    uint32_t now = millis();
    portENTER_CRITICAL(&beepLock);
    if (now - last > beepMaxGap) beepMaxGap = now - last;
    int v = beeper.step(now, beepAlarm, beepFaults, beepHeat);
    portEXIT_CRITICAL(&beepLock);
    hw::buzzer(quietTest ? Beeper::OFF : v); last = now;
    vTaskDelay(pdMS_TO_TICKS(5));
  }
}
template <int N> static void playTune(const Note (&t)[N]) {
  portENTER_CRITICAL(&beepLock); beeper.play(t, millis()); portEXIT_CRITICAL(&beepLock);
}
static msg::Outdoor outdoor;          // 电脑发来的室外 PM2.5、温度（C5，给关怀提醒用）
static bool birdOnline = false;       // 小鸟在不在线（C6）
static uint32_t touchesToday = 0;
static MoodEngine moodEngine;
static OtaGuard otaGuard;   // M8：升级后的试用期
static uint32_t lastTouchMs = 0;            // 最后一次被摸（关怀：好几天没摸）
static const char* greeting = "";           // 开灯 / 关灯时说的话（F8），显示 1 分钟
static uint32_t greetingUntil = 0;
static msg::Schedule schedule;              // 电脑发来的日程（F23）
static msg::Note note;                      // 电脑发来的一句话（TVOC、里程碑、花）
static uint32_t noteUntil = 0;

RTC_NOINIT_ATTR static uint32_t rtcMagic;
RTC_NOINIT_ATTR static uint16_t rtcMinute;
RTC_NOINIT_ATTR static uint8_t  rtcMode;
constexpr uint32_t RTC_MAGIC = 0xA1B2C3D4;

// ======================= 模拟输入（env:control_sim）=======================
#if AIPLANT_SIM

struct Sim { bool fan_stuck = false; } sim;
#endif

// ======================= 看门狗（S9，课程第 4 课）=======================
static void watchdogBegin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t c = {};
  c.timeout_ms = cfg::WDT_TIMEOUT_S * 1000;
  c.idle_core_mask = 0;
  c.trigger_panic = true;
  esp_task_wdt_reconfigure(&c);
#else
  esp_task_wdt_init(cfg::WDT_TIMEOUT_S, true);
#endif
  esp_task_wdt_add(NULL);
}

// ======================= 读数 → 安全层输入 =======================
static void fillSafetyInputs(const Readings& r, uint32_t now) {
  in = SafetyInputs();
  in.now_ms = now;
  in.air_ok = r.air_in_ok;    in.air_c = r.air_in_c;
  in.water_ok = r.water_ok;   in.water_c = r.water_c;
  in.fan_circ_rpm = r.fan_circ_rpm;
  in.expander_ok = r.expander_ok;
  in.water_low = r.water_low; in.leak = r.leak; in.leak_known = r.leak_known;
  in.co2_ok = r.co2_ok;       in.co2_ppm = r.co2_ppm;
  in.dir_refill = r.dir_refill;
  in.mute = muted.on();
  ctrl.fillSafety(in);
}

// ======================= 按键（F27，S13，S14）=======================
// 两个键怎么用写在 button_logic.h：左键翻页（正在长响时 = 静音），右键说话，两键一起按 3 秒 = 复位（S15）。
// 静音键（P6）没装；以后装上也能用：按一下静音，按住 3 秒复位。
static ButtonLogic buttons;
static bool talkPressed = false;      // 真的在按住说话（按两个键复位时不算）
static void doReset(const char* how) {
  safety.reset(); playTune(tunes::CHIRP);
  Serial.printf("已复位（%s）。条件还在的话会马上再报\n", how);
}
static void handleButtons(const Readings& r, uint32_t now) {
  static bool lastMute = false, resetDone = false;
  static uint32_t muteDownAt = 0;
  portENTER_CRITICAL(&beepLock); bool danger = beeper.danger(); portEXIT_CRITICAL(&beepLock);
  ButtonLogic::Out b = buttons.update(r.btn_page, r.btn_talk, danger, now);
  talkPressed = b.talk;
  if (b.mute) { muted.press(faults); Serial.println("已静音（只是不响，保护照样在）"); }
  if (b.reset) doReset("两个键按住 3 秒");
  if (b.page) {
    if (!r.dir_refill && !ctrl.isDraining()) { if (ctrl.startDrain(r)) Serial.println("开始排水（已确认）"); }
    else ui::nextPage();   // 平时：翻页
  }
  if (r.btn_mute && !lastMute) { muteDownAt = now; resetDone = false; muted.press(faults); }
  if (r.btn_mute && !resetDone && now - muteDownAt >= ButtonLogic::RESET_MS) { resetDone = true; doReset("按住静音 3 秒"); }
  lastMute = r.btn_mute;
}

// ======================= 状态机 =======================
static void updateState() {
  State next = state;
  switch (state) {
    case State::BOOT:  next = State::RUN; break;
    case State::RUN:   if (safety.latched()) next = State::FAULT; break;
    case State::FAULT: if (!safety.latched()) next = State::RUN; break;
  }
  if (next != state) { Serial.printf(">>> 状态：%s → %s\n", stateName(state), stateName(next)); state = next; }
}

// ======================= 串口命令 =======================
static void helpText() {
  Serial.println(
    "命令（打完回车）：\n"
    "  r          复位锁定的故障        T 14:30  假装联网对时\n"
    "  s          打印状态              R        打印原始读数\n"
    "  t          马上补一次水          D        确认排水（方向开关要在排水档）\n"
    "  k          轮流看九种表情        S 20     屏幕速度 MHz，并打印每秒几帧\n"
    "  b 1        蜂鸣器：1 威廉·退尔  2 欢乐颂（开机曲）  3 滴滴  4 变调范围  5 更近我主\n"
    "  v          振动马达试振 1 秒     V 50      两台风扇试转 15 秒（0–100%）\n"
    "  q 1        蜂鸣器全关（测试用，重启自动恢复）   q 0  打开\n"
    "  H 5000     风扇调速信号频率 Hz（测试用，重启恢复）\n"
#if AIPLANT_SIM
    "  -- 模拟输入 --\n"
    "  a 21.5     箱内温度   h 60  箱内湿度   o 10  箱外温度   A  箱内传感器坏/好\n"
    "  w 20.5     水温       W  水温传感器坏/好\n"
    "  f          风扇卡住/恢复   l  漏水/不漏   d  缺水/有水   F  水满/不满\n"
    "  e          IO 扩展坏/好    c 1600  CO2   m  静音         p  方向开关 补水/排水\n"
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
#if AIPLANT_SIM
    Readings& s = sensors::simWritable();
#endif
    switch (cmd) {
      case 'r': safety.reset(); Serial.println("已复位。条件还在的话会马上再报。"); break;
      case 'T': {
        int h = arg.substring(0, arg.indexOf(':')).toInt(), m = arg.substring(arg.indexOf(':') + 1).toInt();
        plantClock.sync(now, (uint16_t)(h * 60 + m));
        Serial.printf("对时：%02d:%02d（慢慢挪，每小时最多 %ld 分钟）\n", h, m, (long)PlantClock::SLEW_MIN_PER_HOUR);
        break;
      }
      case 's': printStatus(plantClock.minuteOfDay(now)); break;
      case 'R': sensors::printRaw(); break;
      case 'k': ui::demoFaces(now); Serial.println("轮流看九种表情，每种 4 秒"); break;
      case 'S': if (arg.length()) disp::setMHz(arg.toInt()); ui::printFps(); break;
      case 'V': fanTestPct = constrain(arg.toInt(), 0, 100); fanTestAt = now; Serial.printf("风扇：%d%%，15 秒后自动恢复\n", fanTestPct); break;
      case 'H': { int hz = constrain(arg.toInt(), 500, 40000); hw::fanPwmHz(hz); Serial.printf("风扇调速信号：%d Hz（重启恢复）\n", hz); break; }
      case 'q': quietTest = arg != "0"; Serial.println(quietTest ? "蜂鸣器关了（测试用，重启或 q 0 恢复）" : "蜂鸣器开了"); break;
      case 'v': vibTest = true; vibTestAt = now; Serial.println("振动马达：振 1 秒"); break;
      case 'b':
        if (beeper.danger()) { Serial.println("正在报警，不放曲子"); break; }
        if (arg == "2") playTune(tunes::ODE_TO_JOY);
        else if (arg == "3") playTune(tunes::CHIRP);
        else if (arg == "5") playTune(tunes::NEARER);
        else if (arg == "4") {   // 放的同时数 13 脚每个音真的翻了几次（各数 200 毫秒）
          playTune(tunes::SWEEP);
          uint32_t s0 = millis();
          const uint16_t at[] = {200, 1300, 2500, 3700, 4900};   // 每个音的中间
          for (int k = 0; k < 5; k++) {
            while (millis() - s0 < at[k]) { delay(1); esp_task_wdt_reset(); }
            PIN_INPUT_ENABLE(GPIO_PIN_MUX_REG[pin::BUZZER]);   // 接上 PWM 后默认读不回来，要打开
            int n = 0, hi = 0, all = 0, was = digitalRead(pin::BUZZER);
            for (uint32_t t0 = millis(); millis() - t0 < 200;) { int v = digitalRead(pin::BUZZER); if (v && !was) n++; was = v; hi += v; all++; }
            Serial.printf("13 脚 应为 %d Hz：量到 %d Hz，通电 %d%%\n", tunes::SWEEP[k].hz, n * 5, hi * 100 / all);
          }
        }
        else playTune(tunes::WILLIAM_TELL);
        Serial.printf("蜂鸣器：放一段（任务最久隔了 %u 毫秒）\n", (unsigned)beepMaxGap); break;
      case 't': ctrl.requestTopup(); Serial.println("请求补水"); break;
      case 'D': Serial.println(ctrl.startDrain(sensors::get()) ? "开始排水" : "不能排水：方向开关不在排水档，或正在补水"); break;
#if AIPLANT_SIM
      case 'a': s.air_in_c = arg.toFloat(); break;
      case 'h': s.rh_in = arg.toFloat(); break;
      case 'o': s.air_out_c = arg.toFloat(); break;
      case 'A': s.air_in_ok = !s.air_in_ok; break;
      case 'w': s.water_c = arg.toFloat(); break;
      case 'W': s.water_ok = !s.water_ok; break;
      case 'f': sim.fan_stuck = !sim.fan_stuck; break;
      case 'l': s.leak = !s.leak; break;
      case 'd': s.water_low = !s.water_low; break;
      case 'F': s.water_full = !s.water_full; break;
      case 'e': s.expander_ok = !s.expander_ok; break;
      case 'c': s.co2_ppm = arg.toFloat(); break;
      case 'm': if (muted.on()) muted.off(); else muted.press(faults); break;
      case 'p': s.dir_refill = !s.dir_refill; break;
#endif
      default: helpText();
    }
    line = "";
  }
}

static void printStatus(uint16_t minute) {
  static const char* modeName[] = {"时间未知", "估计", "已对时"};
  static const char* waterName[] = {"", "补水中", "排水-灌管", "排水中", "排水-收尾"};
  const Readings& r = sensors::get();
  Serial.printf("%02d:%02d(%s) %s | 目标%.0f 箱内%s 湿%.0f/上限%.0f 水%s | 灯%3.0f PTC%3.0f(实%3.0f) 垫%3.0f 循环%3.0f%%/%4drpm 排气%3.0f 泵%d 气泵%d 振%d 响%d %s",
    minute / 60, minute % 60, modeName[plantClock.mode()], stateName(state),
    ctrl.airTarget(), r.air_in_ok ? String(r.air_in_c, 1).c_str() : "--", r.rh_in, ctrl.rhLimit(),
    r.water_ok ? String(r.water_c, 1).c_str() : "--",
    out.lamp_pct, out.ptc_pct, hw::ptcAppliedPct(), out.heater_pct, out.fan_circ_pct, r.fan_circ_rpm,
    out.fan_exh_pct, out.pump_on, out.air_pump_on, out.vibrate_on, out.buzzer_on, waterName[(int)ctrl.water()]);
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

static void logEvents(uint32_t ev) {
  if (ev & Controller::EV_LIGHT_ON) Serial.println("[事件] 开灯：早上好");
  if (ev & Controller::EV_LIGHT_OFF) Serial.println("[事件] 关灯：我要睡了，你也别熬夜");
  if (ev & Controller::EV_TOPUP_DONE) Serial.printf("[事件] 补水完成，今天共 %.0f mL\n", ctrl.topupMlToday());
  if (ev & Controller::EV_TOPUP_FULL_SKIP) Serial.println("[事件] 水是满的，不用补");
  if (ev & Controller::EV_DRAIN_DONE) Serial.println("[事件] 排水完成");
  if (ev & Controller::EV_VIBRATED) Serial.println("[事件] 振动授粉");
  if (ev & Controller::EV_RH_LOW) Serial.println("[事件] 太干了（湿度低于下限）");
}

// ======================= 通信（M5）=======================
static void sendEvent(const char* name) {
  char b[96]; size_t n = msg::buildEvent(b, sizeof b, name, millis() / 1000);
  if (n) net::send("event", b, n);
}

static void handleCommand(const msg::Command& c, uint32_t now) {
  const Readings& r = sensors::get();
  switch (c.cmd) {
    case msg::Cmd::TOPUP: ctrl.requestTopup(); break;
    case msg::Cmd::DRAIN_CONFIRM:   // 方向开关必须已经拨到排水档：人得在箱子旁边
      if (!ctrl.startDrain(r)) sendEvent("drain_refused");
      break;
    case msg::Cmd::TIME: plantClock.sync(now, (uint16_t)c.minute); break;
    case msg::Cmd::FLOWERING: ctrl.recipe.flowering = c.flag; store::requestSave(ctrl.recipe); break;
    case msg::Cmd::MUTE: muted.press(faults); break;
    default: sendEvent("cmd_unknown"); break;
  }
  Serial.printf("[网络] 命令：%s\n", msg::cmdName(c.cmd));
}

static void comm(uint32_t now, uint32_t ev, uint16_t minute) {
  static uint32_t lastTelemetry = 0, lastSync = 0, lastFaults = 0;
  static bool synced = false, lastTalk = false, lastTouched = false;
  static int lastMinute = -1;
  const Readings& r = sensors::get();

  // 每天的触摸次数（F20）
  if (r.touched && !lastTouched) touchesToday++;
  lastTouched = r.touched;
  if (lastMinute >= 0 && minute < lastMinute && lastMinute - minute > 720) touchesToday = 0;
  lastMinute = minute;

  // 收
  static net::InMsg m;
  while (net::receive(m)) {
    switch (m.kind) {
      case net::Kind::RECIPE: {
        const char* err = "";
        if (msg::applyRecipe(m.payload, m.len, ctrl.recipe, err)) {
          store::requestSave(ctrl.recipe); sendEvent("recipe_ok");
          Serial.printf("[网络] 新配方 版本 %u\n", (unsigned)ctrl.recipe.version);
        } else { sendEvent("recipe_rejected"); Serial.printf("[网络] 配方被拒：%s\n", err); }
        break;
      }
      case net::Kind::CMD: handleCommand(msg::parseCommand(m.payload, m.len), now); break;
      case net::Kind::OUTDOOR: msg::parseOutdoor(m.payload, m.len, outdoor); break;
      case net::Kind::SCHEDULE: msg::parseSchedule(m.payload, m.len, schedule); break;
      case net::Kind::NOTE:
        if (msg::parseNote(m.payload, m.len, note)) noteUntil = now + note.ttl_s * 1000UL;
        break;
      case net::Kind::BIRD_STATE: birdOnline = strcmp(m.payload, "online") == 0; break;
    }
  }

  // 联网对时（Q12 ③）：第一次对上马上挪，以后每小时对一次
  if (net::enabled() && (!synced || now - lastSync >= 3600000UL)) {
    uint16_t real;
    if (net::localMinute(real)) { plantClock.sync(now, real); synced = true; lastSync = now; }
  }

  // 按住说话（F41）：按下发 talk_start，松开发 talk_stop。录音闸门在小鸟那边（S20–S22）
  if (talkPressed != lastTalk) {
    char b[64];
    int n = snprintf(b, sizeof b, "{\"v\":%d,\"cmd\":\"%s\"}", msg::VERSION, talkPressed ? "talk_start" : "talk_stop");
    net::sendToBird("cmd", b, n);
    lastTalk = talkPressed;
  }

  // 拍照（Q9）：开灯时每个整点叫小鸟拍一张
  static PhotoSchedule photos;
  if (photos.due(minute, ctrl.lightOn()) && plantClock.mode() != 0) {
    char b[48];
    int n = snprintf(b, sizeof b, "{\"v\":%d,\"cmd\":\"photo\"}", msg::VERSION);
    net::sendToBird("cmd", b, n);
  }

  // 发事件
  if (ev & Controller::EV_LIGHT_ON) sendEvent("light_on");
  if (ev & Controller::EV_LIGHT_OFF) sendEvent("light_off");
  if (ev & Controller::EV_TOPUP_DONE) sendEvent("topup_done");
  if (ev & Controller::EV_DRAIN_DONE) sendEvent("drain_done");
  if (ev & Controller::EV_VIBRATED) sendEvent("vibrated");
  if (ev & Controller::EV_RH_LOW) sendEvent("rh_low");
  if (faults != lastFaults) { sendEvent("faults_changed"); lastFaults = faults; }

  // 每 10 秒发一次遥测（临时：电脑画曲线够用）
  if (now - lastTelemetry >= 10000) {
    lastTelemetry = now;
    msg::Status st;
    st.faults = faults; st.latched = safety.latched(); st.state = stateName(state);
    st.minute = minute; st.clock_mode = plantClock.mode(); st.recipe_version = ctrl.recipe.version;
    st.rh_limit = ctrl.rhLimit(); st.topup_ml_today = ctrl.topupMlToday();
    st.touches_today = touchesToday; st.uptime_s = now / 1000;
    static char b[768];
    size_t n = msg::buildTelemetry(b, sizeof b, r, out, st);
    if (n) net::send("telemetry", b, n);
  }
  store::tick(now);
}

// ======================= 屏幕（M6）=======================
static void screen(uint32_t now, uint32_t ev, uint16_t minute) {
  const Readings& r = sensors::get();
  if (r.touched) lastTouchMs = now;
  if (ev & Controller::EV_LIGHT_ON) { greeting = "早上好"; greetingUntil = now + 60000; }
  if (ev & Controller::EV_LIGHT_OFF) { greeting = "晚安，你也别熬夜"; greetingUntil = now + 60000; }
  MoodInputs mi;
  mi.now_ms = now; mi.faults = faults; mi.light_on = ctrl.lightOn(); mi.touched = r.touched;
  mi.co2_ok = r.co2_ok; mi.co2_ppm = r.co2_ppm; mi.water_low = r.water_low;
  mi.air_ok = r.air_in_ok; mi.air_c = r.air_in_c; mi.air_target = ctrl.airTarget();
  bool noteOn = note.text[0] && (int32_t)(noteUntil - now) > 0;
  mi.milestone = noteOn && note.celebrate;            // 里程碑：表情庆祝
  Mood m = moodEngine.update(mi);
  if (moodEngine.blowDetected()) sendEvent("blow");   // F13：吹气了，电脑画 CO₂ 曲线时标出来
  CareInputs ci;
  ci.room_ok = r.air_out_ok; ci.room_c = r.air_out_c; ci.room_rh = r.rh_out;
  ci.pm_ok = outdoor.pm_ok; ci.pm25 = outdoor.pm25; ci.out_t_ok = outdoor.t_ok; ci.out_c = outdoor.t_c;
  ci.minute = plantClock.mode() == 2 ? minute : -1;
  ci.days_untouched = (now - lastTouchMs) / 86400000UL;
  HeadlineInputs hi;
  hi.drain_prompt = !r.dir_refill && !ctrl.isDraining(); hi.draining = ctrl.isDraining();
  hi.co2_high = (faults & W_CO2_HIGH) != 0;
  hi.greeting = (int32_t)(greetingUntil - now) > 0 ? greeting : "";
  hi.note = noteOn ? note.text : "";
  hi.care = careMessage(ci); hi.mood = m;
  static char date[32];
  int mo, d, wd;
  if (!(net::localDate(mo, d, wd) && formatDate(date, sizeof date, mo, d, wd))) date[0] = 0;
  ui::State s;
  s.minute = minute; s.clock_mode = plantClock.mode(); s.mood = m;
  s.headline = chooseHeadline(hi); s.headline_warn = hi.drain_prompt || hi.co2_high;
  s.date = date; s.schedule = &schedule;
  s.r = &r; s.faults = faults; s.latched = safety.latched();
  s.drain_prompt = !r.dir_refill && !ctrl.isDraining(); s.draining = ctrl.isDraining(); s.muted = muted.on();
  s.net_enabled = net::enabled(); s.wifi = net::wifiOk(); s.mqtt = net::mqttOk(); s.bird = birdOnline;
  s.air_target = ctrl.airTarget(); s.rh_limit = ctrl.rhLimit();
  ui::update(s, now);
}

// ======================= setup / loop =======================
void setup() {
  hw::allOff();                  // S10：第一件事，所有负载关
  Serial.begin(115200);
  delay(200);                    // 只在开机时等一下串口，loop 里绝不 delay
  Serial.println("\n=== aiplant 控制板 ===");
#if AIPLANT_SIM
  Serial.println("（模拟模式：传感器读数由串口命令假装）");
  Readings& s = sensors::simWritable();
  s.air_in_ok = s.air_out_ok = s.water_ok = s.co2_ok = s.expander_ok = true;
  s.air_in_c = 21; s.rh_in = 60; s.air_out_c = 18; s.rh_out = 50; s.water_c = 20.5f; s.co2_ppm = 600;
  s.leak = false; s.leak_known = true; s.water_low = false; s.dir_refill = true;
#endif

  hw::beginOutputs();
  sensors::begin();
  if (store::loadRecipe(ctrl.recipe)) Serial.printf("用闪存里的配方（版本 %u）\n", (unsigned)ctrl.recipe.version);
  else Serial.println("用出厂默认配方");
  net::begin();
  ui::begin();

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
  playTune(tunes::ODE_TO_JOY);   // 开机曲（2026-12-23 人选的），也证明蜂鸣器是好的
  xTaskCreatePinnedToCore(beepTask, "beep", 3072, nullptr, 2, nullptr, 0);
}

void loop() {
  static uint32_t lastTick = 0, lastPrint = 0;
  uint32_t now = millis();

  handleSerial(now);

  if (now - lastTick >= 100) {
    lastTick = now;
    sensors::poll(now, out.pump_on);
    const Readings& r = sensors::get();
#if AIPLANT_SIM
    // 假风扇：转速 = 满速 × 上一轮的百分比；卡住时为 0
    sensors::simWritable().fan_circ_rpm = sim.fan_stuck ? 0 : (int)(cfg::FAN_MAX_RPM * out.fan_circ_pct / 100.0f);
#endif
    handleButtons(r, now);
    uint16_t minute = plantClock.minuteOfDay(now);
    uint32_t ev = ctrl.step(r, minute, now, out);   // 想要什么
    if (fanTestPct >= 0) {   // 放在安全层前面：风扇停着时 PTC 照样被关
      if (now - fanTestAt < 15000) out.fan_circ_pct = out.fan_exh_pct = fanTestPct; else fanTestPct = -1;
    }
    fillSafetyInputs(r, now);
    faults = safety.apply(in, out);                  // 安全层说了算（放在最后）
    if (muted.on() && !muted.update(faults)) out.buzzer_on = (faults & ALARMING) != 0;   // 静音时来了新故障：马上重新响
    if (vibTest) { if (now - vibTestAt < 1000) out.vibrate_on = true; else vibTest = false; }   // 只管振动马达，到点自己停
    if (ota::active()) {                             // 正在无线升级：只留风扇和灯，加热和水都停（收完就重启）
      out.ptc_pct = 0; out.heater_pct = 0; out.pump_on = false; out.vibrate_on = false;
    }
    hw::apply(out, now);
    portENTER_CRITICAL(&beepLock);
    beepAlarm = out.buzzer_on; beepFaults = faults; beepHeat = hw::ptcAppliedPct() > 0;
    portEXIT_CRITICAL(&beepLock);
    updateState();
    logEvents(ev);
    comm(now, ev, minute);
    screen(now, ev, minute);
    if (r.air_in_ok && r.water_ok) otaGuard.sawSensors();
    if (net::mqttOk()) otaGuard.sawNet();
    ota::tick(now, otaGuard, net::enabled());
    rtcMagic = RTC_MAGIC; rtcMinute = minute; rtcMode = plantClock.mode();
  }

  ui::animate(now);   // 每一圈都画一小段（最多约 8 毫秒），动画才顺

  if (now - lastPrint >= 1000) { lastPrint = now; printStatus(plantClock.minuteOfDay(now)); }

  esp_task_wdt_reset();
}
