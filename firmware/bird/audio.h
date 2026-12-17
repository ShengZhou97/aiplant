// 小鸟的录音和放音（M7，F41、F42）。
// 录：ES7210 → I2S → 内存（PSRAM，最长 30 秒）→ 松开后 HTTP POST 给电脑（C7）。
// 放：电脑在同一个 HTTP 回复里带回一段 WAV → I2S → ES8311 → 功放 → 喇叭。
// 格式：16000 点/秒、16 位、单声道（课程第 38 课）。
#pragma once
#include <stdint.h>
#include <stddef.h>

namespace audio {
bool begin();                 // 要先 Wire.begin()、expander::begin()
bool ok();
void recordStart();
void recordPoll();            // 录音时每轮调，把 I2S 里攒的声音取出来
uint32_t recordedMs();
void recordDiscard();         // 不上传，直接清掉（比如和控制板断了：S22）

enum class Result { OK, NO_AUDIO, EMPTY, UPLOAD_FAILED, NO_REPLY, BAD_REPLY };
// 上传录音；电脑回了 WAV 就马上播放。会卡住几秒到几十秒（里面会喂看门狗）
Result uploadAndPlay(const char* url);
}
