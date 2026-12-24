// 无线升级（M8，N6）。两块板共用。
// 用 Arduino 框架自带的 ArduinoOTA（不用下载）；电脑上用 PlatformIO 上传：
//   pio run -e control -t upload --upload-port <板子 IP>   （platformio.ini 里 control_ota 环境）
// 必须设密码（secrets.h 的 AIPLANT_OTA_PASS），没有密码就不开 OTA：不然同一个 Wi-Fi 里谁都能刷你的板子。
// 收文件的工作跑在核 0 的单独任务里，控制板的主循环（控温、安全）在核 1 照常跑。

#pragma once
#include <stdint.h>
#include "ota_guard.h"

namespace ota {

bool begin(const char* hostname, const char* password);
bool active();        // 正在接收新程序（控制板：这期间关掉加热，只留风扇）

// 每轮调用：按 OtaGuard 的判断确认新程序或者回滚。只在“刚升级完、待确认”时才有作用
void tick(uint32_t uptime_ms, OtaGuard& guard, bool net_required);
bool pendingVerify(); // 这次开机是不是刚升级完、在试用期

}  // namespace ota
