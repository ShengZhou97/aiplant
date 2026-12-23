#include <Arduino.h>
const int DQ = 21;
bool od, pu;   // od：开漏一次设好；否则每次用 pinMode 切换（正式固件的读法）
void low()  { if (od) digitalWrite(DQ, LOW);  else { pinMode(DQ, OUTPUT); digitalWrite(DQ, LOW); } }
void rel()  { if (od) digitalWrite(DQ, HIGH); else pinMode(DQ, pu ? INPUT_PULLUP : INPUT); }
bool rst()  { low(); delayMicroseconds(480); noInterrupts(); rel(); delayMicroseconds(70); bool p = digitalRead(DQ) == LOW; interrupts(); delayMicroseconds(410); return p; }
void wb(bool b) { noInterrupts(); low(); delayMicroseconds(b ? 6 : 60); rel(); delayMicroseconds(b ? 64 : 10); interrupts(); }
bool rb()   { noInterrupts(); low(); delayMicroseconds(6); rel(); delayMicroseconds(9); bool b = digitalRead(DQ); interrupts(); delayMicroseconds(55); return b; }
void w(uint8_t v) { for (int i = 0; i < 8; i++) wb((v >> i) & 1); }
uint8_t rd() { uint8_t v = 0; for (int i = 0; i < 8; i++) if (rb()) v |= 1 << i; return v; }
uint8_t crc(const uint8_t* d, int n) { uint8_t c = 0; while (n--) { uint8_t b = *d++; for (int j = 0; j < 8; j++) { uint8_t m = (c ^ b) & 1; c >>= 1; if (m) c ^= 0x8C; b >>= 1; } } return c; }
void run(bool o, bool p) {
  od = o; pu = p;
  if (od) pinMode(DQ, (pu ? OUTPUT_OPEN_DRAIN | PULLUP : OUTPUT_OPEN_DRAIN)); 
  rel(); delay(5);
  int pres = 0, good = 0; uint8_t b[9];
  for (int k = 0; k < 50; k++) { if (rst()) { pres++; w(0xCC); w(0xBE); for (auto& x : b) x = rd(); bool z = true; for (auto x : b) if (x) z = false; if (!z && crc(b, 8) == b[8]) good++; } delay(5); }
  Serial.printf("%s 内部上拉%s：有回答 %d/50，校验对 %d/50，最后一次", od ? "开漏一次设好  " : "每次切 pinMode", pu ? "开" : "关", pres, good);
  for (auto x : b) Serial.printf(" %02X", x); Serial.println();
}
void setup() {
  Serial.begin(115200); delay(1500); Serial.println("\n== 单总线对比 ==");
  pinMode(DQ, INPUT_PULLDOWN); delay(5); int h = 0; for (int i = 0; i < 100; i++) { h += digitalRead(DQ); delay(1); }
  Serial.printf("开内部下拉时读到高 %d/100（板上 4.7k 好的话应为 100）\n", h);
  uint32_t t = micros(); for (int i = 0; i < 100; i++) pinMode(DQ, INPUT); t = micros() - t; Serial.printf("pinMode(INPUT) 每次 %.2f us\n", t / 100.0);
  t = micros(); for (int i = 0; i < 100; i++) { pinMode(DQ, INPUT); pinMode(DQ, OUTPUT); } t = micros() - t; Serial.printf("INPUT+OUTPUT 一对 %.2f us\n", t / 100.0);
}
void loop() { run(true, true); run(true, false); run(false, true); run(false, false); Serial.println("--"); delay(1500); }
