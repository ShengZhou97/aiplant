# 软件待办清单（一项一项做）

做完一项就把 `[ ]` 改成 `[x]`，后面写上日期和看到的情况。卡住了就停下来问，不要跳过。

谁来做：**你** = 你动手；**我** = AI 写代码或查资料；**一起** = 你动手、我在旁边看串口输出、帮你判断。

所有命令都在 `firmware` 文件夹里、PowerShell 中运行。每次打开新窗口，先运行：

```powershell
$env:PLATFORMIO_CORE_DIR = "$PWD\.pio-core"
```

---

## 第一步：控制板单独上电（只用 USB，不插到 PCB 上）

- [ ] **1. 插上看电脑认不认**（你）
  用 USB 线插开发板上标 **UART** 的那个口，然后运行：
  ```powershell
  .venv\Scripts\pio device list
  ```
  看到一个新的 `COMx` 就算过。没看到的话，可能要装 USB 转串口驱动，先来问我（下载前我会告诉你文件名、大小和来源）。

- [ ] **2. 看 Flash 有多大**（一起）
  ```powershell
  .venv\Scripts\pio pkg exec -p tool-esptoolpy -- esptool.py --port COMx flash_id
  ```
  把 `COMx` 换成第 1 步看到的口。应该看到 `16MB`；不是的话告诉我，我改 `platformio.ini`。

- [ ] **3. 在真板子上跑自测**（你）
  ```powershell
  .venv\Scripts\pio run -e selftest -t upload
  .venv\Scripts\pio device monitor
  ```
  最后一行应该是 `结果：173 项通过，0 项失败`。按 `Ctrl+C` 退出。有 FAIL 就把那几行发给我。

- [ ] **4. 点灯**（你，可以跳过）
  ```powershell
  .venv\Scripts\pio run -e blink -t upload
  ```
  看板载灯闪。课程第 1 课的“动手”就是这个。

## 第二步：控制板装到 PCB 上，接上传感器（装配和硬件检查按 `docs/assembly.md`、`docs/safety-checklist.md` A、B 表，先做完）

- [ ] **5. 刷正式固件，先不联网**（你）
  ```powershell
  .venv\Scripts\pio run -e control -t upload
  .venv\Scripts\pio device monitor
  ```
  每秒打印一行状态。在串口里输入 `R` 回车，会打印每个传感器的原始读数。

- [ ] **6. 一个一个看传感器**（一起）
  把输出发给我。我们一起看：箱内外温湿度、水温、CO₂（开机 2.5 分钟后才有）、TVOC、按键、风扇转速、方向开关、浮球。哪个读不到，就先查那一个。

- [ ] **7. 测漏水的极性**（你）
  用湿纸巾碰漏水探头，看串口里 `leak` 变没变。反了就告诉我，我改 `LEAK_ACTIVE_LOW`。

- [ ] **8. 看屏幕**（你）
  - 亮不亮：不亮可能是背光反了，我改 `BL_ACTIVE_HIGH`。
  - 颜色对不对：叶子应该是绿的；反了我改 `INVERT_COLORS`。
  - 方向反没反。
  - 字大小合不合适（Q17）。
  拍张照片给我。

- [ ] **9. 触摸**（一起）
  摸 20 次、不摸 20 次，看“好痒”出没出来。不准的话我按读数调 `TouchDetector::RATIO`。

- [ ] **10. 安全联锁**（你，最重要）
  按 `ACCEPTANCE.md` 第 1 节，对着 `docs/safety-checklist.md` C 表一条一条做，每条写结果。**这一步没全过，不往下做。**

## 第三步：联网

- [ ] **11. 定时区**（你）
  告诉我你在哪个城市（Q16），我告诉你填什么。

- [ ] **12. 建密码文件**（你）
  把 `control\secrets.example.h` 复制成 `control\secrets.h`，填上 Wi-Fi 名字和密码、电脑的局域网 IP、时区，再设一个无线升级密码。这个文件不会进 git。

- [ ] **13. 装 Mosquitto**（你点安装，我写配置文件）
  装之前我会再说一遍文件名、大小和来源。安装时**不**勾“系统服务”。第一次启动时，Windows 防火墙会问，只勾“专用网络”。

- [ ] **14. 装一个看 MQTT 消息的软件**（你）
  比如 MQTT Explorer，装之前我会先确认文件名、大小和来源。装好后连到 `localhost:1883`。

- [ ] **15. 刷带网络的固件，看消息**（一起）
  重新刷 `control`。在 MQTT Explorer 里应该看到：
  - `aiplant/box1/state` = `online`
  - 每 10 秒一条 `telemetry`

  屏幕上的时间变成白色，说明对上时了。

- [ ] **16. 联网验收**（一起）
  按 `ACCEPTANCE.md` 第 2 节的 2.1–2.6：发配方、发坏配方、发 reset（应该被拒）、拔电源看 offline。

## 第四步：小鸟

- [ ] **17. 小鸟单独上电，看摄像头**（你）
  ```powershell
  .venv\Scripts\pio run -e bird -t upload
  .venv\Scripts\pio device monitor
  ```
  串口应该显示“摄像头初始化：好了”，而且**没有**“没有 PSRAM”。不对的话我去照微雪例程查设置。

- [ ] **18. 写收照片的小程序**（我）
  十几行 Python，存到你指定的文件夹。

- [ ] **19. 小鸟联网、拍一张**（一起）
  把 `secrets.h` 复制一份到 `bird\`，重新刷小鸟。在 MQTT Explorer 里给 `aiplant/bird1/cmd` 发 `{"v":1,"cmd":"photo"}`，电脑上应该收到一张照片。

- [ ] **20. 按住说话的闸门**（一起）
  按 `ACCEPTANCE.md` 2.10：按住时小鸟串口显示“开始录音”，松开停，按住 30 秒自动停，拔控制板电源后 25 秒内停。
  这一步还不会真的录音，录音驱动在第 25 项。

## 第五步：调参数（箱子跑起来以后）

- [ ] **21. 灯的光强**（你测，我算）
  用手机测光 App 或光量子计测植物顶部的光强（PPFD），我按 DLI 15–20 算灯该开多亮（F7）。

- [ ] **22. 控温参数**（一起）
  做一次阶跃测试（课程第 10 课），我按曲线调 PI 参数。现在的参数是临时的。

- [ ] **23. 无线升级**（一起）
  按 `ACCEPTANCE.md` 第 3 节测，包括故意刷一个坏版本，看它会不会自己退回旧版本。

## 第六步：补代码（我写，你验收）

- [ ] **24. 补需求里还没做全的地方**（我）
  见 `REQUIREMENTS.md` 第 8 节：主页显示“吹够啦”、日期和星期、几条关怀提醒。做完你在屏幕上看。

- [ ] **25. 小鸟的麦克风和喇叭驱动**（我）
  照微雪官方例程写。要先下载例程，下载前会问你。

- [ ] **26. 审我定的数字**（你）
  `REQUIREMENTS.md` 里标“AI 定，待人审”的地方（Q18），用一周后按实际情况拍板。

## 以后再说

- [ ] **27. 想好电脑端要做什么**（你）
  箱子跑一两周后，看着数据想想想在电脑上看什么、做什么，再回答 `pc/REQUIREMENTS.md` 里的 P-Q1–P-Q12。
