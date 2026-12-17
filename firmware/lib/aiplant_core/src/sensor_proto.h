// 传感器“说的话”怎么解读（M3）：只管字节 → 数字，不碰引脚，所以能测试。
//
// 每个传感器都有自己的“语言”（协议），写在它的数据手册里：
//   发什么字节让它测量、它回什么字节、回来的字节怎么算成温度 / 湿度 / ppm、
//   怎么检查字节在线上有没有传错（校验和 / CRC）。
// 这里每个函数旁边都写了出处。标“待通读核对”的，是 AI 按手册摘要写的，到货前要人对一遍手册原文。

#pragma once
#include <stdint.h>
#include <stddef.h>

namespace proto {

// ---------- CRC：检查字节有没有传错（课程第 30 课）----------
// Sensirion / Aosong 用的 CRC-8：多项式 0x31，初值 0xFF（AHT20 手册第 5.4 节；SGP41 手册“Checksum Calculation”）
uint8_t crc8_31(const uint8_t* data, size_t len);
// Maxim 1-Wire 用的 CRC-8：多项式 x^8+x^5+x^4+1（反射 0x8C），初值 0（DS18B20 手册“CRC Generation”）
uint8_t crc8_maxim(const uint8_t* data, size_t len);

// ---------- AHT20（I²C 0x38）----------
// 出处：AHT20 数据手册 V1.0.03 第 5.4 节（ASAIR）。待通读核对
constexpr uint8_t AHT20_ADDR = 0x38;
constexpr uint8_t AHT20_CMD_TRIGGER[3] = {0xAC, 0x33, 0x00};  // 触发一次测量
constexpr uint8_t AHT20_CMD_INIT[3]    = {0xBE, 0x08, 0x00};  // 状态字没校准时发
constexpr uint32_t AHT20_MEASURE_MS = 80;                      // 发完触发等 80ms 再读
// 读回 7 个字节：状态、湿度 20 位、温度 20 位、CRC。成功返回 true
bool aht20Parse(const uint8_t b[7], float& temp_c, float& rh_pct);

// ---------- DS18B20（1-Wire）----------
// 出处：DS18B20 数据手册（Maxim）。12 位精度，转换最长 750ms
constexpr uint8_t DS_SKIP_ROM = 0xCC, DS_CONVERT = 0x44, DS_READ_SCRATCH = 0xBE;
constexpr uint32_t DS_CONVERT_MS = 750;
// 读回 9 个字节的暂存器，第 9 个是 CRC。成功返回 true
// 注意：上电默认值 85.0°C 是“还没转换过”的假数，要当作读失败（手册：上电复位值 +85°C）
bool ds18b20Parse(const uint8_t b[9], float& temp_c);

// ---------- MH-Z19C（UART 9600 8N1）----------
// 出处：Winsen MH-Z19C 说明书（library/modules/sensor/mh-z19c.yaml）。命令格式待通读核对
// 每条命令 9 个字节：FF 01 命令 参数… 校验和
void mhz19Command(uint8_t cmd, uint8_t arg, uint8_t out[9]);
constexpr uint8_t MHZ_READ = 0x86;   // 读浓度
constexpr uint8_t MHZ_ABC  = 0x79;   // 自动校准开关：参数 0x00 = 关（F11 要求开机关掉）
uint8_t mhz19Checksum(const uint8_t b[9]);   // = (~(第 1–7 字节之和)) + 1
// 回复：FF 86 高字节 低字节 … 校验和。成功返回 true
bool mhz19Parse(const uint8_t b[9], int& ppm);

// ---------- SGP41（I²C 0x59）----------
// 出处：Sensirion SGP41 数据手册（命令 0x2612 预处理、0x2619 测原始值）。AI 摘要，待通读核对
// 注意：library/modules 里只有 SGP40 的资料，SGP41 是 2026-12-09 人定的型号
constexpr uint8_t SGP41_ADDR = 0x59;
constexpr uint16_t SGP41_CONDITIONING = 0x2612;  // 开机后前 10 秒用这个（手册：不能超过 10 秒）
constexpr uint16_t SGP41_MEASURE_RAW  = 0x2619;
constexpr uint32_t SGP41_MEASURE_MS = 50;
constexpr uint32_t SGP41_CONDITION_S = 10;
// 组一条带温湿度补偿的命令：2 字节命令 + 湿度字 + CRC + 温度字 + CRC = 8 字节
void sgp41Command(uint16_t cmd, float rh_pct, float temp_c, uint8_t out[8]);
// 回复：VOC 原始值（2 字节 + CRC），NOx 原始值（2 字节 + CRC）。预处理命令只回 VOC 那 3 个字节
bool sgp41Parse(const uint8_t* b, size_t len, uint16_t& sraw_voc, uint16_t& sraw_nox);

// ---------- 风扇转速 ----------
// 脉冲数 → rpm：pulses / 每转脉冲数 / 秒数 × 60
int fanRpm(uint32_t pulses, uint32_t window_ms, int pulses_per_rev);

}  // namespace proto
