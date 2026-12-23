// 只插 USB 时跑，不要接 12V：对照脚 GPIO2 是水泵开关，内部上拉会把它轻轻拉高。
#include <Arduino.h>
struct P { int g; const char* n; }; const P p[] = {{40, "SCL"}, {41, "SDA"}, {47, "DC"}, {42, "CS"}, {14, "BL"}, {2, "对照"}};
int hi(int g, int mode) { pinMode(g, mode); delay(3); int n = 0; for (int i = 0; i < 100; i++) { n += digitalRead(g); delayMicroseconds(50); } return n; }
void setup() { Serial.begin(115200); delay(1500); }
void loop() {
  Serial.println("== 每根线单独量（内部下拉读高% / 内部上拉读高%）");
  for (auto& x : p) { for (auto& y : p) pinMode(y.g, INPUT); int d = hi(x.g, INPUT_PULLDOWN), u = hi(x.g, INPUT_PULLUP); Serial.printf("GPIO%-2d %s  下拉 %3d  上拉 %3d\n", x.g, x.n, d, u); }
  Serial.println("== 拉低一根，看别的跟不跟着低");
  for (int i = 0; i < 4; i++) {
    for (auto& y : p) pinMode(y.g, INPUT_PULLUP);
    pinMode(p[i].g, OUTPUT); digitalWrite(p[i].g, LOW); delay(5); Serial.printf("拉低 %s：", p[i].n);
    for (int j = 0; j < 4; j++) if (j != i) Serial.printf(" %s=%d", p[j].n, digitalRead(p[j].g)); Serial.println();
  }
  // 松手后回到高电平要多久：通过屏幕的 4.7k 充电，能看出线上有没有挂着东西
  for (int i = 0; i < 4; i++) { int g = p[i].g; pinMode(g, OUTPUT_OPEN_DRAIN); digitalWrite(g, LOW); delay(2); noInterrupts(); uint32_t t = ESP.getCycleCount(); digitalWrite(g, HIGH); while (!digitalRead(g) && ESP.getCycleCount() - t < 2400000) {} t = ESP.getCycleCount() - t; interrupts(); Serial.printf("%s 回高 %.2f us\n", p[i].n, t / (float)getCpuFrequencyMhz()); }
  delay(3000);
}
