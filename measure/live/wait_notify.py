"""AI 用的：等人在网页上点“做完了，通知 AI”。收到就打印并退出（AI 的后台任务结束 → AI 被叫醒）。

人没点就一直等。AI 不在等的时候点，留言会存着，下次启动马上就能收到。
"""
import json
import time
from pathlib import Path

LOG = Path(__file__).resolve().parent / "log"
LOG.mkdir(exist_ok=True)
BOX, READ, ALIVE = LOG / "notify.jsonl", LOG / "notify_read.txt", LOG / "ai_listening.txt"

try:
    while True:
        ALIVE.write_text(str(time.time()))   # 网页靠它知道 AI 在不在等
        lines = BOX.read_text(encoding="utf-8").splitlines() if BOX.exists() else []
        n = int(READ.read_text()) if READ.exists() else 0
        if len(lines) > n:
            READ.write_text(str(len(lines)))
            for l in lines[n:]:
                m = json.loads(l)
                print("人点了“做完了，通知 AI”：", m["time"], "记录：", "、".join(m["ids"]) or "没有新记录")
            break
        time.sleep(1.5)
finally:
    ALIVE.unlink(missing_ok=True)
