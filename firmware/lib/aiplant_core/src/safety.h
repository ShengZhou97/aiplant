// aiplant 安全层（REQUIREMENTS.md 的 S1–S14）
//
// 这是一段“纯判断”代码：只看输入的数字，算出允许输出什么。
// 它不碰任何引脚、不联网、不依赖 AI，所以：
//   ① 在控制板、模拟器、电脑上都能跑同一份代码；
//   ② 能写测试，一条一条验证安全规则（firmware/tests/safety_selftest）。
//
// 用法：每一轮主循环最后调用一次 SafetyLayer::apply()。
//   前面的控制代码（PID、定时……）先填好“想要的输出”，
//   apply() 在它上面改：该关的关、该开的开。它说了算。

#pragma once
#include <stdint.h>

// ---------- 执行器输出（百分比 0–100，或开 / 关）----------
struct Outputs {
  float ptc_pct      = 0;   // 暖风 PTC
  float heater_pct   = 0;   // 加热垫（根温）
  float lamp_pct     = 0;   // 灯
  float fan_circ_pct = 0;   // 循环风扇
  float fan_exh_pct  = 0;   // 排气风扇
  bool  pump_on      = false;  // 蠕动泵
  bool  air_pump_on  = false;  // 气泵
  bool  vibrate_on   = false;  // 振动马达
  bool  buzzer_on    = false;  // 蜂鸣器
};

// ---------- 安全层要看的输入 ----------
struct SafetyInputs {
  uint32_t now_ms = 0;

  bool  air_ok = false;   float air_c = 0;     // 箱内温度：读成功没有 + 读数
  bool  water_ok = false; float water_c = 0;   // 水温（DS18B20）

  int   fan_circ_rpm = 0;                      // 循环风扇实测转速

  bool  expander_ok = false;   // IO 扩展 PCF8574 读成功没有
  bool  water_low = true;      // 低水位（浮球断开或线断）
  bool  leak = true;           // 漏水
  bool  leak_known = false;    // 漏水读到了没有。没读到：照样关泵、气泵、加热垫，但不报警、不锁定
  // 注意：默认值都按“最坏情况”给——忘了填，也是关着的那一边

  bool  co2_ok = false; float co2_ppm = 0;

  bool  dir_refill = false;       // 方向开关在“补水”档（GPIO20 读到 0）
  bool  dir_changed = false;      // 方向开关这一轮刚变过
  bool  drain_confirmed = false;  // 排水档：人在屏幕上确认过
  uint32_t pump_run_ms = 0;       // 泵这一次已经连续转了多久
  float topup_ml_today = 0;       // 今天已经补了多少水

  bool  mute = false;             // 静音键：只让蜂鸣器安静，不取消安全动作（S13）
};

// ---------- 故障 / 提示 ----------
enum Fault : uint32_t {
  F_NONE          = 0,
  F_FAN_STOP      = 1u << 0,   // 循环风扇该转不转（锁定）
  F_AIR_OVERTEMP  = 1u << 1,   // 箱内超温（锁定）
  F_WATER_OVERTEMP= 1u << 2,   // 水温超温（锁定）
  F_LEAK          = 1u << 3,   // 漏水（锁定）
  F_PUMP_TIMEOUT  = 1u << 4,   // 补水超时：水瓶空或管子漏（锁定）
  F_AIR_SENSOR    = 1u << 5,   // 箱内温度读不到（短时自动恢复，久了锁定）
  F_WATER_SENSOR  = 1u << 6,   // 水温读不到（同上）
  F_EXPANDER      = 1u << 7,   // IO 扩展读不到（同上；期间按漏水 + 缺水处理）
  F_WATER_LOW     = 1u << 8,   // 缺水（加水后自动恢复）
  W_CO2_HIGH      = 1u << 16,  // 提示：CO₂ 过高，停止吹气（不是故障）
  W_POWER_LIMITED = 1u << 17,  // 提示：总功率超限，加热被降了
};

// 哪些故障一旦出现就“锁住”，要人按复位（Q8 人定）
constexpr uint32_t LATCHING = F_FAN_STOP | F_AIR_OVERTEMP | F_WATER_OVERTEMP | F_LEAK | F_PUMP_TIMEOUT;
// 哪些需要蜂鸣器报警（system.yaml 第 48 行：漏水、缺水、超温；再加上其他会关断设备的故障）
constexpr uint32_t ALARMING = 0xFFFFu;   // 低 16 位都是故障，都报警；高 16 位是提示，不响

class SafetyLayer {
 public:
  // 每轮调用一次：在 out（控制代码想要的输出）上修改。返回当前所有故障和提示。
  uint32_t apply(const SafetyInputs& in, Outputs& out);

  // 人按了复位：清掉锁定的故障。条件还在的话，下一轮会马上再锁上。
  void reset();

  uint32_t latched() const { return latched_; }

  // 给显示用：把故障位翻译成中文
  static const char* name(uint32_t bit);

 private:
  uint32_t latched_ = 0;
  bool air_failing_ = false, water_failing_ = false, exp_failing_ = false;   // 正在连续读失败吗
  uint32_t air_since_ = 0, water_since_ = 0, exp_since_ = 0;                // 从什么时候开始失败
  uint32_t fan_on_since_ = 0;   // 循环风扇从什么时候开始“该转”
  bool fan_was_on_ = false;
};
