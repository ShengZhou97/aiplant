// 复制这个文件为 secrets.h，填上自己的 Wi-Fi 和电脑地址。
// secrets.h 在 .gitignore 里，永远不会提交（N5：密码不进 git）。
// 没有 secrets.h 时，固件照样编译、照样控温，只是不联网（N2：断网照常工作）。
//
// 小鸟板（bird/）用同一个文件：把 secrets.h 也复制一份到 bird/ 文件夹。

#pragma once

#define AIPLANT_WIFI_SSID   "你的Wi-Fi名字"
#define AIPLANT_WIFI_PASS   "你的Wi-Fi密码"
#define AIPLANT_MQTT_HOST   "192.168.1.100"   // 跑 Mosquitto 的电脑的局域网地址
#define AIPLANT_MQTT_PORT   1883
#define AIPLANT_DEVICE_ID   "box1"            // 控制板的名字（C2）：话题是 aiplant/box1/...
#define AIPLANT_BIRD_ID     "bird1"           // 小鸟的名字
// 时区（POSIX 写法），决定“几点开灯”。待人定：填你所在地的时区
#define AIPLANT_TZ          "UTC0"
// 小鸟把照片 POST 到这里（C7）。电脑上的接收程序待写（PC 端）
#define AIPLANT_PHOTO_URL   "http://192.168.1.100:8080/photo"
// 小鸟把录音 POST 到这里；电脑在回复里带回一段 WAV（16000Hz、16 位、单声道）就播放；回 204 = 不说话
#define AIPLANT_VOICE_URL   "http://192.168.1.100:8080/voice"
// 无线升级密码（N6）。留空或删掉这一行 = 不开无线升级。PlatformIO 上传时用 --auth 填同一个
#define AIPLANT_OTA_PASS    "换成你自己的长密码"
#define AIPLANT_NTP_SERVER  "pool.ntp.org"    // 联网对时用；电脑也可以用 {"cmd":"time"} 发时间
