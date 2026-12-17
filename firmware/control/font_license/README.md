# 屏幕字体的许可证

屏幕上的中文用的是 **缝合像素字体（Fusion Pixel Font）12px 比例宽度 简体中文版 v2026.11.10**，作者 TakWolf。
- 来源：https://github.com/TakWolf/fusion-pixel-font/releases/tag/2026.11.10
  （文件 `fusion-pixel-font-12px-proportional-bdf-v2026.11.10.zip`，37,745,821 字节，2026-12-17 下载）
- 许可证：SIL Open Font License 1.1（`fusion-pixel-OFL.txt`）。它是从几个开源字体拼起来的，
  上游字体的许可证也一起放在这里：方舟像素（ark-pixel）、Cubic 11、Galmuri。

固件里只带了用到的 345 个字（`../font_data.h`，由 `tools/make_font.py` 生成）。
OFL 允许把字体嵌进产品（也可以商用），条件是：**随产品附上版权声明和这些许可证**，并且**不单独卖字体**。
以后如果做成产品卖，要把这个文件夹的内容放进说明书或者“关于”页面。

字体原文件（几 MB）不放进 git。要重新生成时，下载上面的压缩包，解压出
`fusion-pixel-12px-proportional-zh_hans.bdf`，然后：

    .venv\Scripts\python tools\make_font.py 路径\fusion-pixel-12px-proportional-zh_hans.bdf
