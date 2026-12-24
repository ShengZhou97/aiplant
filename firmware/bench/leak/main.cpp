// aiplant 台架测试：漏水比较器小板的通电稳定时间（控制板上，2026-12-22）
//
// 为什么：正式固件每 2 秒给小板通一次电（GPIO48 拉低 → AO3401A → LEAK_VCC），等一会儿读 PCF8574 的 P1。
// 实测：常通 3.3V 时有水 DO 灯亮；脉冲供电时等 100ms、500ms 读都还是“没水”。这个程序把通电后的 P1 电平
// 每 5ms 记一次，看它多久翻转、会不会翻；再测常通电，对比。
//
// 接线：就是控制板 J13 正常接法（1 LEAK_VCC → 小板 VCC，2 GND，3 DO → PCF8574 P1，板上 10k 上拉到 LEAK_VCC）。
// 串口 115200：默认常通电，每 500ms 打印 P1（调电位器用）；输入 p 回车：
//   A. 断电 1.5 s → 通电，每 5ms 读一次 P1，共 3 s，打印每次电平变化的时刻（重复 3 次），然后回到常通电
// 输出里 P1=0 表示 DO 被拉低（LM393 小板有水时一般是低）。
#include <Arduino.h>
#include <Wire.h>

static constexpr int LEAK_PWR_N = 48, SDA1 = 10, SCL1 = 11, EXP_ADDR = 0x20, P_LEAK = 1;

static int readP1() {
  if (Wire1.requestFrom(EXP_ADDR, 1) != 1) return -1;
  return (Wire1.read() >> P_LEAK) & 1;
}

void setup() {
  Serial.begin(115200);
  pinMode(LEAK_PWR_N, OUTPUT); digitalWrite(LEAK_PWR_N, HIGH);           // 先断电
  Wire1.begin(SDA1, SCL1, 100000);
  Wire1.beginTransmission(EXP_ADDR); Wire1.write(0xFF); Wire1.endTransmission();   // PCF8574 全部当输入
  delay(500);
  Serial.println("\n漏水台架测试开始");
}

static void pulseTest() {
  for (int k = 0; k < 3; k++) {
    digitalWrite(LEAK_PWR_N, HIGH); delay(1500);
    Serial.printf("A%d 断电时 P1=%d；通电：", k + 1, readP1());
    digitalWrite(LEAK_PWR_N, LOW);
    uint32_t t0 = millis(); int last = -2;
    while (millis() - t0 < 3000) {
      int v = readP1();
      if (v != last) { Serial.printf(" %lums→P1=%d", (unsigned long)(millis() - t0), v); last = v; }
      delay(5);
    }
    Serial.printf("（3 s 末 P1=%d）\n", last);
  }
}

// 默认：常通电，每 500ms 打印一行 P1（调电位器用）。串口输入 p 回车：做一次 A 脉冲测试（3 次），然后回到常通电。
void loop() {
  static uint32_t t = 0;
  if (Serial.available()) { char c = Serial.read(); if (c == 'p') { pulseTest(); } }
  digitalWrite(LEAK_PWR_N, LOW);
  if (millis() - t >= 500) { t = millis(); int v = readP1(); Serial.printf("常通电 P1=%d %s\n", v, v == 0 ? "（DO 低 = 有水）" : "（DO 高 = 没水）"); }
}
