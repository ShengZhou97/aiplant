#include "expander.h"
#include <Wire.h>
#include "cam_pins.h"

namespace expander {

static uint8_t out_ = 0;   // 例程：Last_io_value = 0（开机全低）
static bool ok_ = false;

static bool write2(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(i2caddr::EXPANDER);
  Wire.write(reg); Wire.write(val);
  return Wire.endTransmission(true) == 0;
}

bool begin() {
  ok_ = write2(0x02, 0xFF);    // 例程 IO_EXTENSION_IO_Mode(0xff)：全部当输出
  return ok_;
}

bool set(uint8_t pin, bool high) {
  if (pin > 7) return false;
  if (high) out_ |= (1 << pin); else out_ &= ~(1 << pin);
  return write2(0x03, out_);   // 例程 IO_EXTENSION_Output：写整个字节
}

bool ok() { return ok_; }

}  // namespace expander
