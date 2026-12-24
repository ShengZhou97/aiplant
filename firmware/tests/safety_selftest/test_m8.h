// M8（无线升级的试用期）的测试
#pragma once
#include "ota_guard.h"

static void check(const char* name, bool ok);

static void testOtaGuard() {
  typedef OtaGuard::Verdict V;
  OtaGuard g;
  check("升级试用：刚开机 → 等", g.check(1000, true) == V::WAIT);
  g.sawSensors(); g.sawNet();
  check("升级试用：都好但没满 1 分钟 → 等", g.check(OtaGuard::MIN_RUN_MS - 1, true) == V::WAIT);
  check("升级试用：满 1 分钟、传感器和网络都见过 → 合格", g.check(OtaGuard::MIN_RUN_MS, true) == V::VALID);
  OtaGuard n; n.sawSensors();
  check("升级试用：连不上电脑 → 先等", n.check(OtaGuard::MIN_RUN_MS, true) == V::WAIT);
  check("升级试用：5 分钟还连不上电脑 → 回滚（不然再也没法远程修）", n.check(OtaGuard::DEADLINE_MS, true) == V::ROLLBACK);
  check("升级试用：本来就不联网 → 不要求网络", n.check(OtaGuard::MIN_RUN_MS, false) == V::VALID);
  OtaGuard s; s.sawNet();
  check("升级试用：传感器一次都没读到 → 5 分钟回滚", s.check(OtaGuard::DEADLINE_MS, true) == V::ROLLBACK);
}
