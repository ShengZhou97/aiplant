"""实时数据：读控制板串口 → 网页 http://127.0.0.1:8770/live/

双击 measure/live/start_live.bat 启动；关掉那个黑窗口就停。
只往板子发一条命令 R（打印原始读数），不会改任何输出。烧固件前先在网页上点“断开串口”。
测好一个新传感器：在 sensors.json 里把它的 "tested" 填上日期，网页上就会出现它的卡片。
每秒的读数存进 measure/live/log/日期.csv。
网页上录的实验存进 measure/records/日期_时间/（data.csv + meta.json），存完自动重做实验记录网页。
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import subprocess
import sys
import threading
import time
from collections import deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LIVE = Path(__file__).resolve().parent
MEASURE = LIVE.parent
try:
    import serial
except ModuleNotFoundError:   # 主环境没装 pyserial，借用固件那边已经装好的
    for p in (MEASURE.parent / ".claude/worktrees").glob("*/firmware/.venv/Lib/site-packages"):
        sys.path.append(str(p))
    import serial

PORT, HTTP = "COM3", 8770
N = r"(-?[\d.]+)"
RAW = re.compile(rf"原始：箱内(×?) ?{N}°C {N}% \| 箱外(×?) ?{N}°C {N}% \| 水(×?) ?{N} \| CO2(×?) ?{N} \| VOC(×?) ?{N} NOx {N} \| "
                 rf"扩展(×?) ?缺水(\d) 漏水(\d) 键(\d)(\d)(\d) \| 循环{N}rpm(?:.*触摸(\d+)\((\d)\))?")
KEYS = ["air_in_c", "rh_in", "air_out_c", "rh_out", "water_c", "co2", "voc", "nox", "low_water", "leak", "fan_rpm", "touch", "touched", "btn_page", "btn_mute", "btn_talk"]


def parse(line: str) -> dict | None:
    """一行“原始：…” → 各读数；带 × 的（读不到）是 None。"""
    m = RAW.search(line)
    if not m:
        return None
    g = m.groups()
    f = lambda bad, v: None if bad else float(v)
    return {"air_in_c": f(g[0], g[1]), "rh_in": f(g[0], g[2]), "air_out_c": f(g[3], g[4]), "rh_out": f(g[3], g[5]),
            "water_c": f(g[6], g[7]), "co2": f(g[8], g[9]), "voc": f(g[10], g[11]), "nox": f(g[10], g[12]),
            "low_water": f(g[13], g[14]), "leak": f(g[13], g[15]), "fan_rpm": float(g[19]),
            "touch": f(g[20] is None, g[20]), "touched": f(g[21] is None, g[21]),
            "btn_page": f(g[13], g[16]), "btn_mute": f(g[13], g[17]), "btn_talk": f(g[13], g[18])}


BTNS = ["btn_page", "btn_mute", "btn_talk"]


class Board(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.want, self.state, self.samples, self.lines, self.seq = True, "正在连接", deque(maxlen=1800), deque(maxlen=30), 0
        self.held, self.kept = dict.fromkeys(BTNS, 0.0), 0.0
        self.presses = {k: {"down": False, "count": 0, "t": None} for k in BTNS}   # 从小程序启动算起

    def run(self):
        while True:
            if not self.want:
                self.state = "已断开"; time.sleep(0.3); continue
            try:
                self.session()
            except (serial.SerialException, OSError) as ex:
                busy = "PermissionError" in str(ex) or "denied" in str(ex)
                self.state = f"{PORT} 被别的程序占用" if busy else f"找不到 {PORT}，USB 插好了吗"
                time.sleep(2)

    def session(self):
        s = serial.Serial(None, 115200, timeout=0.2)
        s.dtr = s.rts = False
        s.port = PORT
        s.open()
        try:
            self.state, buf, nxt = "已连接", b"", 0.0
            while self.want:
                if time.time() >= nxt:
                    s.write(b"R\n"); nxt = time.time() + 0.25   # 按键要读得快，其他读数每秒只存一次
                buf += s.read(4096)
                *done, buf = buf.split(b"\n")
                for b in done:
                    self.line(b.decode("utf-8", "replace").strip())
        finally:
            s.close()

    def line(self, text: str):
        v, now = parse(text), time.time()
        if v is None:
            if text:
                self.lines.append(text)
            return
        for k in BTNS:
            on = bool(v[k])
            if on and not self.presses[k]["down"]:
                self.presses[k]["count"] += 1
                self.presses[k]["t"] = round(now, 1)
            self.presses[k]["down"] = on
            self.held[k] = max(self.held[k], v[k] or 0.0)
        if now - self.kept < 0.95:
            return
        self.kept = now
        self.lines.append(text)
        for k in BTNS:   # 这一秒里按过就算按下，快按也不漏
            if v[k] is not None:
                v[k] = self.held[k]
            self.held[k] = 0.0
        self.seq += 1
        s = {"n": self.seq, "t": round(now, 1), **v}
        self.samples.append(s)
        rec.add(s)
        append(LIVE / "log" / f"{dt.date.today()}.csv", ["时间", *KEYS], [dt.datetime.now().strftime("%H:%M:%S"), *("" if v[k] is None else v[k] for k in KEYS)])


class Recorder:
    """录一次实验。录的过程在这边，网页关掉也不会断。"""
    MAX_S = 6 * 3600

    def __init__(self):
        self.lock, self.cur = threading.Lock(), None

    def start(self, name: str, how: str, kind: str) -> str:
        with self.lock:
            if self.cur:
                return "已经在录了"
            now = time.time()
            before = [s for s in list(board.samples) if s["t"] > now - 10]   # 连同开始前 10 秒，好对比
            self.cur = {"name": name[:60] or "没起名字", "how": how[:500], "kind": kind[:20], "start": now, "rows": before}
            return ""

    def add(self, s: dict):
        with self.lock:
            if self.cur and s["t"] - self.cur["start"] < self.MAX_S:
                self.cur["rows"].append(s)

    def stop(self, save: bool, result: str) -> dict:
        with self.lock:
            c = self.cur
            if not c:
                return {"error": "没有在录"}
            if save and not c["rows"]:
                return {"error": "一条读数都没有，没法保存。先看串口连上没有"}
            if not save:
                self.cur = None
                return {"ok": True}
            t = dt.datetime.fromtimestamp(c["start"])
            d = MEASURE / "records" / t.strftime("%Y-%m-%d_%H%M%S")
            d.mkdir(parents=True, exist_ok=True)
            with open(d / "data.csv", "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["时间", "秒", *KEYS])
                for s in c["rows"]:
                    w.writerow([dt.datetime.fromtimestamp(s["t"]).strftime("%H:%M:%S"), round(s["t"] - c["start"], 1), *("" if s[k] is None else s[k] for k in KEYS)])
            meta = {"name": c["name"], "how": c["how"], "kind": c["kind"], "result": result[:500], "start": t.strftime("%Y-%m-%d %H:%M:%S"), "seconds": round(time.time() - c["start"])}
            (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            self.cur = None   # 存好了才清掉
        p = subprocess.run([sys.executable, "-X", "utf8", str(MEASURE / "build_notebook.py")], capture_output=True, text=True, encoding="utf-8", timeout=60)
        if p.returncode:
            print(p.stderr, flush=True)
        return {"ok": True, "id": d.name, "page": p.returncode == 0}

    def info(self):
        c = self.cur
        return c and {"name": c["name"], "kind": c["kind"], "start": c["start"], "count": len(c["rows"])}


rec = Recorder()


def ai_listening() -> bool:
    try:
        return time.time() - float((LIVE / "log/ai_listening.txt").read_text()) < 10
    except (OSError, ValueError):
        return False


def notify_ai() -> dict:
    """留言给 AI：上次通知之后新存的记录。AI 那边由 wait_notify.py 收。"""
    box = LIVE / "log/notify.jsonl"
    box.parent.mkdir(exist_ok=True)
    old = [json.loads(l) for l in box.read_text(encoding="utf-8").splitlines()] if box.exists() else []
    told = {i for m in old for i in m["ids"]}
    ids = sorted(d.parent.name for d in (MEASURE / "records").glob("*/meta.json") if d.parent.name not in told)
    live = ai_listening()
    with open(box, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "ids": ids}, ensure_ascii=False) + "\n")
    return {"ok": True, "listening": live, "count": len(ids)}


def append(path: Path, head: list, row: list):
    path.parent.mkdir(exist_ok=True)
    new = not path.exists()
    if not new:   # 加了新传感器：旧文件的表头不一样，先改名留着，再开一个新的
        with open(path, encoding="utf-8-sig") as f:
            same = f.readline().strip() == ",".join(head)
        if not same:
            path.rename(path.with_stem(f"{path.stem}_到{dt.datetime.now():%H%M%S}"))
            new = True
    with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(head)
        w.writerow(row)


board = Board()


class Web(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(MEASURE), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def local(self) -> bool:   # 只接受本机网页的请求
        return self.headers.get("Host", "") in (f"127.0.0.1:{HTTP}", f"localhost:{HTTP}")

    def reply(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if not self.local():
            return self.reply({"error": "host"}, 403)
        if self.path == "/":
            self.send_response(302); self.send_header("Location", "/live/"); self.end_headers(); return
        if self.path.startswith("/api/data"):
            m = re.search(r"since=(\d+)", self.path)
            since = int(m[1]) if m else 0
            if since > board.seq:   # 小程序重启过，网页从头拿
                since = 0
            return self.reply({"now": time.time(), "state": board.state, "want": board.want, "seq": board.seq, "restart": since == 0, "rec": rec.info(), "ai": ai_listening(),
                               "samples": [s for s in list(board.samples) if s["n"] > since], "lines": list(board.lines)[-12:],
                               "presses": board.presses, "sensors": json.loads((LIVE / "sensors.json").read_text(encoding="utf-8"))})
        super().do_GET()

    def do_POST(self):
        if not self.local() or self.headers.get("X-Live") != "1":
            return self.reply({"error": "forbidden"}, 403)
        d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 4096)) or b"{}")
        if self.path == "/api/port":
            board.want = bool(d.get("on"))
            return self.reply({"ok": True})
        if self.path == "/api/rec":
            if d.get("do") == "start":
                err = rec.start(str(d.get("name", "")).strip(), str(d.get("how", "")).strip(), str(d.get("kind", "")))
                return self.reply({"error": err} if err else {"ok": True})
            return self.reply(rec.stop(d.get("do") == "save", str(d.get("result", "")).strip()))
        if self.path == "/api/notify":
            return self.reply(notify_ai())
        self.reply({"error": "path"}, 404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False   # Windows 上不关掉它，会有两个程序同时占一个端口


if __name__ == "__main__":
    try:
        srv = Server(("127.0.0.1", HTTP), Web)
    except OSError:
        print("实时数据已经在运行了，直接打开网页就行。"); sys.exit(0)
    board.start()
    print(f"实时数据：http://127.0.0.1:{HTTP}/live/  （关掉这个窗口就停）", flush=True)
    srv.serve_forever()
