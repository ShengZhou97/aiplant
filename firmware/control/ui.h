// 屏幕界面（M6，F8、F23–F26）：画什么、什么时候重画。
// 只在内容变了的时候重画那一块（整屏重画要 30ms，会让画面闪）。

#pragma once
#include <stdint.h>
#include "mood.h"
#include "readings.h"
#include "messages.h"

namespace ui {

struct State {
  uint16_t minute = 0; uint8_t clock_mode = 0;   // 0 未知 1 估计 2 已对时
  Mood mood = Mood::HAPPY;
  const char* headline = "";      // 主页那句话（main 里用 chooseHeadline 选好）
  bool headline_warn = false;     // 用黄色（要人动手的提示）
  const char* date = "";          // “12月17日 周四”；没对上时是空的
  const msg::Schedule* schedule = nullptr;
  const Readings* r = nullptr;
  uint32_t faults = 0, latched = 0;
  bool drain_prompt = false, draining = false, muted = false;
  bool wifi = false, mqtt = false, bird = false, net_enabled = false;
  float air_target = 0, rh_limit = 0;
};

void begin();
void nextPage();
void demoFaces(uint32_t now_ms);   // 轮流看九种表情，每种 4 秒（串口命令 k）
void animate(uint32_t now_ms);     // 画脸的动画。主循环每一圈都要调（不能放在 0.1 秒一次的那段里，不然像 PPT）
void printFps();                   // 打印从上次到现在每秒几帧
// 每 0.1 秒调一次，自己控制节奏：脸最多每秒 25 帧、一次最多占用约 8 毫秒；文字最多每 0.5 秒画一次
void update(const State& s, uint32_t now_ms);

}  // namespace ui
