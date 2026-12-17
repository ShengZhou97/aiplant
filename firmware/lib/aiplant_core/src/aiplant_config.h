// aiplant 参数表：所有“数字”集中放在这里，每个都写出处。
//
// 标记说明：
//   出处 = 来自设计文档 / 数据手册 / 人的决定
//   临时 = 先用着能跑，到货实测后改
//   待查 = 不知道，写了怎么查
//   待人定 = 要人拍板（对应 REQUIREMENTS.md 的 Q 编号）
//
// 规矩：代码里其他地方不许出现“魔法数字”，要用这里的名字。

#pragma once
#include <stdint.h>

namespace cfg {

// ---------- 温度目标（配方默认值，以后由电脑下发配方覆盖）----------
constexpr float AIR_DAY_C   = 22.0f;  // 出处：Q1 人定 2026-12-17
constexpr float AIR_NIGHT_C = 16.0f;  // 出处：Q1 人定 2026-12-17
constexpr float WATER_C     = 21.0f;  // 出处：Q4 人定 2026-12-17

// ---------- 光照（配方默认值）----------
constexpr uint16_t LIGHT_ON_MIN       = 6 * 60;   // 6:00 开灯。出处：Q2 人定 2026-12-17
constexpr uint16_t LIGHT_DURATION_MIN = 16 * 60;  // 开 16 小时。出处：Q2
constexpr uint16_t LIGHT_MAX_MIN      = 20 * 60;  // 配方允许的最长开灯时间（必须留暗期）。
                                                  // 待查：Micro-Tom 最短暗期要查文献；20 小时是临时上限

// ---------- 传感器合理范围（超出 = 读数不可信，按故障处理）----------
constexpr float AIR_T_VALID_MIN   = -40.0f;  // 出处：AHT20 数据手册工作温度范围
constexpr float AIR_T_VALID_MAX   =  85.0f;
constexpr float WATER_T_VALID_MIN = -55.0f;  // 出处：DS18B20 数据手册测温范围
constexpr float WATER_T_VALID_MAX = 125.0f;

// ---------- 超温（安全层）----------
// 出处：Q13 人定 2026-12-17（按 AI 建议）。设计文档只写了“超温要保护”，没给数字。
// 番茄高温受害的温度待查文献，查到后再复核：
constexpr float AIR_OVERTEMP_C   = 35.0f;  // Q13 人定
constexpr float WATER_OVERTEMP_C = 30.0f;  // Q13 人定

// ---------- 风扇（两台都是 TL-B4010W，hardware/bom.yaml fan-circ / fan-exh）----------
constexpr uint32_t FAN_PWM_HZ        = 25000;  // 临时：4 线风扇惯例 25kHz（system.yaml 第 44 行），TL-B4010W 规格待查
constexpr int      FAN_PULSES_PER_REV = 2;     // 待查：标准是 2，到货数 1 分钟脉冲核对
constexpr int      FAN_MAX_RPM       = 5500;   // 出处：bom.yaml 商品页标称
constexpr int      FAN_MIN_RPM       = 1000;   // 临时：低于它就算“没在转”。到货量最低稳定转速后再定
constexpr int      FAN_MIN_ON_PCT    = 30;     // 临时：风扇只要开，至少给这么多（太低可能转不动，误报“停转”）。待实测
constexpr int      FAN_PCT_WITH_PTC  = 50;     // 临时：PTC 开时循环风扇至少开这么多。待实测出风温度
constexpr uint32_t FAN_SPINUP_MS     = 3000;   // 临时：风扇刚开时给它这么久转起来，期间不判“停转”。待实测
constexpr uint32_t TACH_WINDOW_MS    = 500;    // 每 0.5 秒算一次转速 → 满足“1 秒内关 PTC”（S2）

// ---------- PTC ----------
constexpr uint32_t PTC_SOFTSTART_MS = 2000;   // 出处：system.yaml firmware_safety（2 秒内 0→100%，防约 8A 冲击）
constexpr uint32_t PTC_PWM_HZ       = 1000;   // 临时：设计没写频率；PTC 是电阻负载，1kHz 足够平滑软启动

// ---------- 加热垫 ----------
constexpr uint32_t HEATER_PERIOD_MS = 10000;  // 临时：“低频 PWM 比例加热”（system.yaml），周期设计没写

// ---------- 灯 ----------
constexpr uint32_t LAMP_PWM_HZ = 1000;        // 待查：灯板 PWM 频率设计没写；要避开摄像头拍出条纹，到货试

// ---------- 水 ----------
constexpr float    TOPUP_MAX_ML_PER_DAY = 300.0f;   // 出处：system.yaml firmware_safety
constexpr float    PUMP_ML_PER_MIN      = 225.0f;   // 出处：docs/water-path.md（泵标称，到货实测）
constexpr uint32_t TOPUP_TIMEOUT_MS     = 120000;   // 出处：Q5 人定（2 分钟）
constexpr uint16_t TOPUP_AT_MIN         = 12 * 60;  // 出处：Q5 人定（每天 12:00）

// ---------- CO₂ ----------
constexpr float CO2_HIGH_PPM     = 1500.0f;  // 出处：system.yaml firmware_safety
constexpr int   FAN_EXH_CO2_PCT  = 100;      // 临时：CO₂ 超限时排气扇开多少，设计没写，先全开

// ---------- 功率（12V，system.yaml power_budget_w）----------
constexpr float POWER_LIMIT_W = 85.0f;  // 出处：固件限制总功率 ≤ 85W
constexpr float P_LAMP_W      = 24.0f;  // 出处：power_budget_w.led
constexpr float P_HEATER_W    = 30.0f;  // 出处：power_budget_w.heater
constexpr float P_PTC_W       = 40.0f;  // 出处：power_budget_w.ptc_heater
constexpr float P_PUMP_W      = 24.0f;  // 出处：power_budget_w.peristaltic_pump
constexpr float P_FAN_W       = 1.0f;   // 出处：fan_circ / fan_exh 各 1W
constexpr float P_AIR_PUMP_W  = 1.0f;   // 出处：air_pump
constexpr float P_BASE_W      = 5.0f;   // 出处：logic_and_sensors 4W + display 1W（一直都在）

// ---------- 故障恢复 ----------
// Q8 人定：传感器偶尔读失败可以自动恢复；连续读不到超过这么久就锁定，要人复位。
// 按“时间”算，不按“次数”算：主循环每 100ms 跑一轮，数次数的话 10 次只有 1 秒（2026-12-17 改的 bug）。
constexpr uint32_t SENSOR_FAIL_LATCH_MS = 10000;   // 出处：Q15 人定 2026-12-17（连续 10 秒读不到）

// ---------- 看门狗 ----------
constexpr uint32_t WDT_TIMEOUT_S = 5;   // 临时：主循环最长一轮远小于 1 秒；5 秒没喂狗就重启

// ---------- 小鸟 ----------
constexpr uint32_t TALK_MAX_MS      = 30000;  // 出处：Q10 人定（最长录音 30 秒）
constexpr uint32_t LINK_TIMEOUT_MS  = 10000;  // 临时：多久收不到控制板心跳就算掉线（M5 定心跳间隔时再定）

}  // namespace cfg
