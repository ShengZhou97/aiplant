// 无线升级后的“试用期”（M8，N6：升级失败要能回到旧版本）。纯逻辑，可以测试。
//
// 怎么回滚：Flash 里有两个程序区（ota_0、ota_1）。新程序写进另一个区，重启后处在“待确认”状态。
//   - 新程序自己检查一遍：跑满 1 分钟、传感器至少读到过一次、（要联网的话）至少连上过一次电脑。
//     都满足 → 告诉引导程序“我是好的”，以后一直用它。
//   - 5 分钟还没满足 → 自己要求回滚，重启回到旧程序。
//   - 新程序一开机就死机、一直重启 → 还没确认就重启了，引导程序自动回到旧程序。
// 为什么“连上过电脑”也算条件：新程序如果连不上网，就再也没法远程修它了，必须回到旧的（课程第 37 课）。

#pragma once
#include <stdint.h>

class OtaGuard {
 public:
  enum class Verdict : uint8_t { WAIT, VALID, ROLLBACK };
  static constexpr uint32_t MIN_RUN_MS = 60000;     // 临时：至少平稳跑 1 分钟
  static constexpr uint32_t DEADLINE_MS = 300000;   // 临时：5 分钟还不行就回滚

  void sawSensors() { sensors_ = true; }
  void sawNet() { net_ = true; }

  Verdict check(uint32_t uptime_ms, bool net_required) const {
    bool good = uptime_ms >= MIN_RUN_MS && sensors_ && (net_ || !net_required);
    if (good) return Verdict::VALID;
    if (uptime_ms >= DEADLINE_MS) return Verdict::ROLLBACK;
    return Verdict::WAIT;
  }

 private:
  bool sensors_ = false, net_ = false;
};
