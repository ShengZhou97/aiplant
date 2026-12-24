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
constexpr float AIR_T_VALID_MIN   = -40.0f;  // 出处：AHT30 说明书表 3 工作范围 −40～120°C
constexpr float AIR_T_VALID_MAX   = 120.0f;
constexpr float WATER_T_VALID_MIN = -55.0f;  // 出处：DS18B20 数据手册测温范围
constexpr float WATER_T_VALID_MAX = 125.0f;

// ---------- 超温（安全层）----------
// 出处：Q13 人定 2026-12-17（按 AI 建议）。设计文档只写了“超温要保护”，没给数字。
// 番茄高温受害的温度待查文献，查到后再复核：
constexpr float AIR_OVERTEMP_C   = 35.0f;  // Q13 人定
constexpr float WATER_OVERTEMP_C = 30.0f;  // Q13 人定

// ---------- 风扇（两台都是 TL-B4010W，hardware/bom.yaml fan-circ / fan-exh）----------
constexpr uint32_t FAN_PWM_HZ        = 5000;   // 人定 2026-12-23：25kHz 时 TL-B4010W 在 0–90% 都是最低速，分不出档；5kHz 能分档（50%≈2600、70%≈3700、100%≈5400 rpm），有一点点噪音，人接受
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

// ---------- 传感器读取节奏（M3）----------
constexpr uint32_t I2C_HZ            = 100000;  // 出处：PCF8574 只支持 100kHz（pcf8574.yaml），两条总线都用这个
constexpr uint32_t SENSOR_PERIOD_MS  = 1000;    // 温湿度、水温、TVOC 每秒读一次（SGP41 手册要求 1 秒一次）
constexpr uint32_t READING_MAX_AGE_MS = 3000;   // 临时：读数超过 3 秒没更新 → 当作读不到
constexpr uint32_t AHT_PERIOD_MS = 2000;        // 温湿度每 2 秒测一次：AHT30 说明书 2.3 要求周期大于 1 秒（防自热）
constexpr uint32_t AHT_MAX_AGE_MS = 5000;       // 临时：温湿度 5 秒没更新才算读不到（2 个周期 + 余量，偶尔丢一次不报错）
constexpr uint32_t CO2_PERIOD_MS     = 5000;    // 临时：CO₂ 响应 T90 < 120 秒（mh-z19c.yaml），5 秒读一次足够
constexpr uint32_t CO2_WARMUP_MS     = 150000;  // 出处：说明书预热 2.5 分钟（mh-z19c.yaml warmup_manual），之前的读数不用
constexpr uint32_t LEAK_PERIOD_MS    = 2000;    // 临时：每 2 秒给漏水模块通一次电读一下
constexpr uint32_t LEAK_SETTLE_MS    = 500;     // 通电后等多久才读。2026-12-22 bench_leak 实测：小板刚通电会先假报“有水”，一般 6ms 稳定，阈值没调好时见过约 200ms → 留余量取 500ms
constexpr bool     LEAK_ACTIVE_LOW   = true;    // 待查：漏水时输出低还是高？LM393 一类模块常见是“湿 = 低”，到货用湿纸巾实测
constexpr uint32_t FAN_EXH_STILL_MS  = 2000;    // 临时：排气扇转速线 2 秒没变化 = 没在转

// ---------- 控制（M4）----------
// PI 参数全是临时值：要等到货做“阶跃实验”（课程第 9 课）量出箱子的时间常数再整定
constexpr float AIR_KP = 25.0f;        // 临时：差 1°C → PTC 多开 25%
constexpr float AIR_TI_S = 600.0f;     // 临时：积分时间 10 分钟（箱内空气 + 植物热惯性的量级估计）
constexpr float WATER_KP = 30.0f;      // 临时
constexpr float WATER_TI_S = 1800.0f;  // 临时：3.6 L 水升温慢，积分要更慢
constexpr int   FAN_CIRC_BASE_PCT = 30;      // 临时：循环风扇平时低速（F4 吹前门防雾）
constexpr float COOL_START_C = 1.0f;         // 临时：比目标高 1°C 开始用排气扇降温
constexpr float COOL_FULL_C = 3.0f;          // 临时：高 3°C 排气扇全开
constexpr float RH_EXH_BAND = 5.0f;          // 临时：湿度超上限后，再高 5% 排气扇全开
constexpr int   FAN_EXH_MIN_ON_PCT = 30;     // 临时：排气扇只要开，至少这么多
constexpr uint32_t DRAIN_PRIME_MS = 5000;    // 临时：F16“抽前先正转几秒把管子灌满”，秒数待试
constexpr uint32_t DRAIN_EXTRA_MS = 10000;   // 临时：F16“抽到低水位后再抽一会儿”，秒数待试
constexpr uint32_t DRAIN_MAX_MS = 20UL * 60 * 1000;  // 临时：排水最长 20 分钟（3.6 L ÷ 225 mL/min ≈ 16 分钟）

// ---------- 故障恢复 ----------
// Q8 人定：传感器偶尔读失败可以自动恢复；连续读不到超过这么久就锁定，要人复位。
// 按“时间”算，不按“次数”算：主循环每 100ms 跑一轮，数次数的话 10 次只有 1 秒（2026-12-17 改的 bug）。
constexpr uint32_t SENSOR_FAIL_LATCH_MS = 10000;   // 出处：Q15 人定 2026-12-17（连续 10 秒读不到）

// ---------- 看门狗 ----------
constexpr uint32_t BIRD_WDT_TIMEOUT_S = 30;   // 临时：小鸟拍照 + 上传几百 KB 可能卡十几秒；小鸟不管安全
constexpr uint32_t WDT_TIMEOUT_S = 5;   // 临时：主循环最长一轮远小于 1 秒；5 秒没喂狗就重启

// ---------- 小鸟 ----------
constexpr uint32_t TALK_MAX_MS      = 30000;  // 出处：Q10 人定（最长录音 30 秒）
constexpr uint32_t LINK_TIMEOUT_MS  = 25000;  // 临时：控制板每 10 秒发遥测，小鸟 25 秒（2.5 个周期）收不到就算掉线（S22）

}  // namespace cfg
