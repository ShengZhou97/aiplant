# 消息格式（REQUIREMENTS.md C3）

两块板和电脑之间所有的话，都在这里写清楚。改格式时：先改这份文件，再改代码，并把版本号 `v` 加 1。

- 传输：MQTT 3.1.1，电脑上跑 Mosquitto 当中转站（C1）。所有消息 QoS 0。
- 话题：`aiplant/<设备 ID>/<后缀>`。设备 ID 写在各板的 `secrets.h`（例子：控制板 `box1`，小鸟 `bird1`）。
- 内容：一层 JSON，必有 `"v": 1`（格式版本）。读不到的读数**不发**（没有这一项 = 读不到），不发假的 0。
- 照片、录音这类大文件不走 MQTT，走 HTTP（C7，M7 再定接口）。
- 代码：打包和解析在 [lib/aiplant_core/src/messages.cpp](lib/aiplant_core/src/messages.cpp)，测试在 [tests/safety_selftest/test_m5.h](tests/safety_selftest/test_m5.h)。

## 控制板发出的

| 话题后缀 | 什么时候 | 保留 | 内容 |
|---|---|---|---|
| `state` | 连上发 `online`；掉线由 MQTT 遗嘱自动发 `offline` | 是 | 纯文字 `online` / `offline`（C6） |
| `telemetry` | 每 10 秒 | 否 | 见下表 |
| `event` | 发生时 | 否 | `{"v":1,"up":秒,"event":"名字"}` |

**telemetry 各项**

| 名字 | 意思 | 单位 |
|---|---|---|
| `up` | 开机多少秒 | s |
| `state` | 开机 / 运行 / 故障 | 文字 |
| `min`、`clock` | 植物时间（一天第几分钟）；时钟状态 0 未知 1 估计 2 已对时 | |
| `faults`、`latched` | 故障位（见 `safety.h` 的 `Fault`）；其中锁定的 | 整数 |
| `air_c`、`rh` | 箱内温度、湿度 | °C、% |
| `room_c`、`room_rh` | 箱外（你那边）温度、湿度 | °C、% |
| `water_c` | 水温 | °C |
| `co2` | CO₂（预热 2.5 分钟后才有） | ppm |
| `sraw_voc`、`sraw_nox` | SGP41 原始值。**VOC 指数由电脑算**（Sensirion 的算法），显示时标“仅供参考”（F26） | 无单位 |
| `water_low`、`leak`、`refill_pos` | 缺水、漏水、方向开关在补水档 | 真假 |
| `fan_rpm`、`exh_spin` | 循环风扇转速；排气扇转没转 | rpm、真假 |
| `lamp`、`ptc`、`heater`、`fan`、`exh` | 各执行器输出 | % |
| `pump`、`air_pump`、`buzzer` | 开没开 | 真假 |
| `rh_limit` | 当前湿度上限（防雾算出来的） | % |
| `topup_ml`、`touches` | 今天补了多少水；今天被摸了几次 | mL、次 |
| `recipe` | 正在用的配方版本 | 整数 |

**event 名字**：`light_on`、`light_off`、`topup_done`、`drain_done`、`drain_refused`、`vibrated`、`rh_low`、`faults_changed`、`recipe_ok`、`recipe_rejected`、`cmd_unknown`。

## 电脑发给控制板的

| 话题后缀 | 保留 | 内容 |
|---|---|---|
| `recipe` | **是**（控制板重连后马上拿到最新配方） | 只写要改的项，例：`{"v":1,"version":3,"air_day_c":23}`。可用的名字和合理范围见 [recipe.h](lib/aiplant_core/src/recipe.h)；有一项不合格，整份不改，回 `recipe_rejected` |
| `cmd` | 否 | `{"v":1,"cmd":"名字", ...}`，见下表 |
| `outdoor` | 是 | `{"v":1,"pm25":12,"t_c":8.5}`（C5，给关怀提醒用）。两项可以只发一项 |
| `schedule` | **是**（重连后马上有） | 今天的日程，最多 4 条，每条最多 47 字节（约 15 个汉字）：`{"v":1,"s1":"14:00 授粉","s2":"换营养液"}`。今天没有就发 `{"v":1}`。显示在第 2 页（F23） |
| `note` | 否 | 电脑说的一句话，显示在主页：`{"v":1,"text":"TVOC 升高了，开窗通通风","ttl_s":3600,"celebrate":false}`。`text` 最多 63 字节（约 21 个汉字）；`ttl_s` 显示多久（秒，0–86400，默认 3600）；`celebrate` 真 = 表情庆祝（里程碑：第一朵花、第一个果）。TVOC 升高、里程碑、“今天有 N 朵花等你”都用它（F25、C3） |

**cmd 名字**

| cmd | 参数 | 做什么 |
|---|---|---|
| `time` | `minute`：0–1439 | 对时（没有互联网、NTP 用不了时由电脑发） |
| `topup` | | 马上补一次水（方向开关要在补水档） |
| `drain_confirm` | | 确认排水（方向开关要已经拨到排水档，所以人一定在箱子旁边） |
| `flowering` | `on`：真假 | 标记已开花 → 开始振动授粉（Q7） |
| `mute` | | 静音蜂鸣器（不取消安全动作，S13） |

**故意没有的**：`reset`。锁定的故障（漏水、超温、风扇停转……）只能在箱子旁边两个键一起按住 3 秒复位（S14：人要亲眼看过）。

## 控制板 ↔ 小鸟

| 话题 | 谁发 | 内容 |
|---|---|---|
| `aiplant/<小鸟>/state` | 小鸟（遗嘱） | `online` / `offline`，保留 |
| `aiplant/<小鸟>/cmd` | 控制板 / 电脑 | `{"v":1,"cmd":"talk_start"}`、`talk_stop`、`photo` |
| `aiplant/<控制板>/state`、`telemetry` | 控制板 | 小鸟也订阅这两个，判断“和控制板还连着吗”（S22）：收到 `offline`，或 25 秒没收到遥测，就马上停止录音 |
| `aiplant/<小鸟>/event` | 小鸟 | `photo_saved`、`photo_no_camera`、`photo_shoot_failed`、`photo_upload_failed`、`cmd_unknown`；说话结束时是下面其中一个：`talk_replied`（电脑回了话，放完了）、`talk_no_reply`（电脑收到，不说话）、`talk_too_short`（不到 0.25 秒，没传）、`talk_upload_failed`、`talk_bad_reply`（回的不是要的 WAV）、`talk_no_audio`（声音芯片没起来）、`talk_dropped`（和控制板断了，录音清掉，S22） |

**拍照**：控制板开灯时每个整点给小鸟发 `photo`（Q9），电脑也可以随时发。小鸟拍最大分辨率 JPEG，
用 HTTP POST（`Content-Type: image/jpeg`）发到 `secrets.h` 里的 `AIPLANT_PHOTO_URL`（C7）。电脑那边的接收程序待写。

**说话**（F41、F42）：按住时小鸟录音（最长 30 秒），松开后用 HTTP POST 把录音发到 `secrets.h` 里的 `AIPLANT_VOICE_URL`：

- 请求：`Content-Type: audio/wav`，WAV 文件，**16000 Hz、16 位、单声道**。
- 回复：想让小鸟说话，就回 200 和一段**同样格式**的 WAV（最长 30 秒，约 960 KB）；不想说话就回 204。
  格式不对小鸟不放，报 `talk_bad_reply`。电脑等回复最多 20 秒。
- 小鸟传完就把录音从内存里清掉（S23）；和控制板断了的录音不上传（S22）。
