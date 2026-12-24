// aiplant 控制板固件 —— 第 1 步：让板载灯闪，并在串口打字
//
// 板载灯是 WS2812 彩灯，接 GPIO48（见 firmware/PINS.md “板载灯”）。
// 注意：插到控制板上以后 GPIO48 是漏水模块电源开关，那时就不能再闪灯了。

#include <Arduino.h>

const int BLINK_MS = 2000;  // 亮多久、灭多久（毫秒）。改这个数，闪烁就变快或变慢

int count = 0;              // 已经闪了几次

void setup() {
  Serial.begin(115200);     // 打开串口，速度 115200（电脑那边要设成一样的）
  Serial.println("aiplant 固件启动了！");
  Serial.print("板载彩灯的编号 RGB_BUILTIN = ");
  Serial.println(RGB_BUILTIN);
}

void loop() {
  digitalWrite(RGB_BUILTIN, HIGH);   // 开灯（彩灯会亮白色）
  delay(BLINK_MS);                   // 等一会儿
  digitalWrite(RGB_BUILTIN, LOW);    // 关灯
  delay(BLINK_MS);                   // 再等一会儿

  count = count + 1;
  Serial.print("闪了 ");
  Serial.print(count);
  Serial.println(" 次");
}
