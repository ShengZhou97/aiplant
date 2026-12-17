#include <Arduino.h>
#include "hw_out.h"
#include "pins.h"
#include "aiplant_config.h"

// LEDC（ESP32 的硬件 PWM）通道。ESP32-S3 有 8 个通道，每两个共用一个定时器（同一频率）：
//   通道 0、1 → 1kHz：PTC、灯        通道 2、3 → 25kHz：两台风扇
enum { CH_PTC = 0, CH_LAMP = 1, CH_FAN_CIRC = 2, CH_FAN_EXH = 3 };
constexpr int PWM_BITS = 8;     // 占空比 0–255
constexpr int PWM_MAX = 255;

// Arduino-ESP32 第 2 版和第 3 版写法不同（本机编译用 2.0.17，Wokwi 用 3.x），两种都兼容
static void pwmBegin(int p, int ch, uint32_t hz) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(p, hz, PWM_BITS, ch);
#else
  ledcSetup(ch, hz, PWM_BITS);
  ledcAttachPin(p, ch);
#endif
}
static void pwmWrite(int p, int ch, uint32_t duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  (void)ch; ledcWrite(p, duty);
#else
  (void)p; ledcWrite(ch, duty);
#endif
}
static uint32_t pctToDuty(float pct) { return (uint32_t)(pct / 100.0f * PWM_MAX + 0.5f); }

namespace hw {

static float ptc_applied = 0;      // 软启动：实际给 PTC 的百分比
static uint32_t last_ms = 0;

void allOff() {
  // 先把引脚设成输出、并且是“关”的电平。板上本来就有下拉电阻（栅极 10kΩ），这里再确认一遍。
  const int lowOff[] = {pin::PTC_EN, pin::PUMP_EN, pin::LED_PWM, pin::HEATER_EN,
                        pin::VIBRATE, pin::BUZZER, pin::DISP_BL, pin::AIR_PUMP};
  for (int p : lowOff) { digitalWrite(p, LOW); pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  // 漏水模块电源：高 = 断电
  digitalWrite(pin::LEAK_PWR_N, HIGH); pinMode(pin::LEAK_PWR_N, OUTPUT); digitalWrite(pin::LEAK_PWR_N, HIGH);
  // 风扇：反相，高 = 停。上电时先停，等程序决定。
  digitalWrite(pin::FAN_CIRC, HIGH); pinMode(pin::FAN_CIRC, OUTPUT); digitalWrite(pin::FAN_CIRC, HIGH);
  digitalWrite(pin::FAN_EXH, HIGH);  pinMode(pin::FAN_EXH, OUTPUT);  digitalWrite(pin::FAN_EXH, HIGH);
  ptc_applied = 0;
}

void beginOutputs() {
  pwmBegin(pin::PTC_EN, CH_PTC, cfg::PTC_PWM_HZ);
  pwmBegin(pin::LED_PWM, CH_LAMP, cfg::LAMP_PWM_HZ);
  pwmBegin(pin::FAN_CIRC, CH_FAN_CIRC, cfg::FAN_PWM_HZ);
  pwmBegin(pin::FAN_EXH, CH_FAN_EXH, cfg::FAN_PWM_HZ);
  pwmWrite(pin::PTC_EN, CH_PTC, 0);
  pwmWrite(pin::LED_PWM, CH_LAMP, 0);
  pwmWrite(pin::FAN_CIRC, CH_FAN_CIRC, PWM_MAX);  // 反相：满占空比 = 风扇停
  pwmWrite(pin::FAN_EXH, CH_FAN_EXH, PWM_MAX);
}

void apply(const Outputs& o, uint32_t now_ms) {
  uint32_t dt = now_ms - last_ms;
  last_ms = now_ms;

  // PTC 软启动（S3）：往上每毫秒最多加 100/2000 %；往下立刻降（关断不能等）
  float target = o.ptc_pct;
  if (target < ptc_applied) ptc_applied = target;
  else {
    float step = 100.0f * dt / cfg::PTC_SOFTSTART_MS;
    ptc_applied = (ptc_applied + step < target) ? ptc_applied + step : target;
  }
  pwmWrite(pin::PTC_EN, CH_PTC, pctToDuty(ptc_applied));

  pwmWrite(pin::LED_PWM, CH_LAMP, pctToDuty(o.lamp_pct));
  // 风扇反相：想要 30% 转速，GPIO 要给 70% 高电平
  pwmWrite(pin::FAN_CIRC, CH_FAN_CIRC, pctToDuty(100 - o.fan_circ_pct));
  pwmWrite(pin::FAN_EXH, CH_FAN_EXH, pctToDuty(100 - o.fan_exh_pct));

  // 加热垫：低频“时间比例”——每 10 秒里开 heater_pct% 的时间
  uint32_t phase = now_ms % cfg::HEATER_PERIOD_MS;
  bool heater_on = phase < (uint32_t)(o.heater_pct / 100.0f * cfg::HEATER_PERIOD_MS);
  digitalWrite(pin::HEATER_EN, heater_on ? HIGH : LOW);

  digitalWrite(pin::PUMP_EN, o.pump_on ? HIGH : LOW);
  digitalWrite(pin::AIR_PUMP, o.air_pump_on ? HIGH : LOW);
  digitalWrite(pin::VIBRATE, o.vibrate_on ? HIGH : LOW);
  digitalWrite(pin::BUZZER, o.buzzer_on ? HIGH : LOW);
}

float ptcAppliedPct() { return ptc_applied; }

}  // namespace hw
