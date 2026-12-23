// 控制板输出层：把 Outputs（百分比、开关）变成真正的引脚动作。
// 这一层只管“怎么开”（PWM、反相、软启动），不管“该不该开”——那是安全层的事。

#pragma once
#include "safety.h"

namespace hw {
void allOff();                                  // 上电第一件事：所有负载关（S10）
void beginOutputs();                            // 配好 PWM
void apply(const Outputs& o, uint32_t now_ms);  // 每轮调用
void buzzer(int v);                             // -1 关，0 一直响，>0 按这个频率开关（Beeper::step 的返回值）
void fanPwmHz(uint32_t hz);                      // 台架测试：临时改风扇调速信号的频率
float ptcAppliedPct();                          // PTC 软启动后实际给到多少
}
