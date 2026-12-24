"""实时数据：读控制板串口 → 网页 http://127.0.0.1:8770/live/

双击 measure/live/start_live.bat 启动；关掉那个黑窗口就停。
平时只往板子发一条命令 R（打印原始读数），不改任何输出。
只有人在网页“水泵测试”里点按钮，才会让泵转（t 补水 / D 排水）或重启板子（停）。烧固件前先在网页上点“断开串口”。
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
SW = re.compile(r"补水档(\d) 水满(\d)")
PUMP = re.compile(r"\| 灯.* 泵(\d) 气泵")
PUMP_MAX_S = 90   # 固件补水约 80 秒自己停；超过这么久（比如排水）就由这边重启板子来停


class Board(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.want, self.state, self.samples, self.lines, self.seq = True, "正在连接", deque(maxlen=1800), deque(maxlen=30), 0
        self.held, self.kept = dict.fromkeys(BTNS, 0.0), 0.0
        self.todo = deque()   # 网页按钮要做的事："t" "D" 或 "reset"
        self.pump = {"on": False, "refill": None, "since": None, "note": "", "bad": False}
        self.asked, self.used, self.again = 0.0, False, 0.0   # used：今天的 300 mL 用完了；again：重启完接着转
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

    def say(self, note: str, bad=False):
        self.pump.update(note=note, bad=bad)

    def fresh(self) -> bool:
        return self.state == "已连接" and bool(self.samples) and time.time() - self.samples[-1]["t"] < 3

    def press(self, do: str) -> str:
        """网页上的水泵按钮。返回空 = 已经排上队。"""
        if not self.fresh():
            return "板子没连上，按钮不起作用。要停泵就直接关 12V"
        if do == "stop":
            self.again = 0.0; self.todo.clear(); self.todo.append("reset"); return ""
        if do != "run":
            return "不认识的按钮"
        if self.pump["on"] or self.asked or self.todo or self.again:
            return "已经在转了"
        if self.pump["refill"] is None:
            return "还没读到方向开关，等两秒再点"
        if self.samples[-1]["leak"] != 0:
            return "漏水检测在报警或读不到，不能开泵"
        if self.used:   # 测试用：固件每天只许补 300 mL，重启才清零。高位浮球和 80 秒上限照样在
            self.todo.append("reset"); self.again = time.time(); return ""
        self.todo.append("t" if self.pump["refill"] else "D"); return ""

    def pump_step(self, s):
        now = time.time()
        while self.todo:
            c = self.todo.popleft()
            if c == "reset":   # 固件没有“停泵”命令：重启板子，所有输出都会先关掉
                s.rts = True; time.sleep(0.15); s.rts = False
                self.asked, self.used = 0.0, False
                self.pump.update(on=False, refill=None, since=None)
                self.say("先重启板子，约 7 秒后自动开始转" if self.again else "已停。板子重启了，几秒后恢复")
            else:
                s.write(c.encode() + b"\n"); self.asked = now
                self.say("命令发出去了，等板子回答")
        if self.again and now - self.again > 7:
            v = self.samples[-1] if self.samples else None
            if self.pump["refill"] is not None and v and v["t"] > self.again + 3:
                self.again = 0.0
                if v["leak"] != 0:
                    self.say("漏水检测在报警或读不到，不能开泵", True)
                else:
                    self.todo.append("t" if self.pump["refill"] else "D")
            elif now - self.again > 25:
                self.again = 0.0; self.say("重启后没读到板子，没有开始转", True)
        if self.asked and now - self.asked > 4:
            self.asked, self.used = 0.0, True
            self.say("板子没让泵转。今天的 300 mL 可能用完了：再点一次“开始”，会先重启再转", True)
        if self.pump["on"] and self.pump["since"] and now - self.pump["since"] > PUMP_MAX_S:
            self.todo.append("reset")

    def pump_line(self, text: str):
        if m := SW.search(text):
            self.pump["refill"] = m[1] == "1"
        if m := PUMP.search(text):
            on = m[1] == "1"
            if on and not self.pump["on"]:
                self.pump["since"], self.asked = time.time(), 0.0
                self.say("")
            elif not on and self.pump["on"]:
                self.pump["since"] = None
                if not self.pump["note"]:
                    self.say("泵停了")
            self.pump["on"] = on
        if "[事件] 补水完成" in text:
            ml = re.search(r"共 (\d+)", text)
            full = bool(ml) and int(ml[1]) < 299
            self.used = not full
            self.say("高位浮球断开，泵自动停了" if full else "80 秒到了，自动停了。现在各点量到 0V 是正常的，要量就再点一次开始")
        elif "水是满的" in text:
            self.asked = 0.0; self.say("高位浮球是“满”的，所以没转。把浮球放下再试", True)
        elif "不能排水" in text:
            self.asked = 0.0; self.say(text, True)
        elif "排水完成" in text:
            self.say("排水完成，自动停了")

    def session(self):
        s = serial.Serial(None, 115200, timeout=0.2)
        s.dtr = s.rts = False
        s.port = PORT
        s.open()
        try:
            self.state, buf, nxt, nst = "已连接", b"", 0.0, 0.0
            self.todo.clear()
            self.asked = self.again = 0.0
            self.pump.update(on=False, refill=None, since=None, note="", bad=False)
            while self.want:
                if time.time() >= nxt:
                    s.write(b"R\n"); nxt = time.time() + 0.25   # 按键要读得快，其他读数每秒只存一次
                self.pump_step(s)
                if time.time() >= nst:
                    s.write(b"s\n"); nst = time.time() + (0.5 if self.pump["on"] or self.asked else 2)   # 泵转没转在状态行里
                buf += s.read(4096)
                *done, buf = buf.split(b"\n")
                for b in done:
                    self.line(b.decode("utf-8", "replace").strip())
        finally:
            s.close()

    def line(self, text: str):
        v, now = parse(text), time.time()
        self.pump_line(text)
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
                               "presses": board.presses, "pump": board.pump, "pump_max": PUMP_MAX_S, "sensors": json.loads((LIVE / "sensors.json").read_text(encoding="utf-8"))})
        super().do_GET()

    def do_POST(self):
        if not self.local() or self.headers.get("X-Live") != "1":
            return self.reply({"error": "forbidden"}, 403)
        d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 4096)) or b"{}")
        if self.path == "/api/port":
            board.want = bool(d.get("on"))
            return self.reply({"ok": True})
        if self.path == "/api/pump":
            err = board.press(str(d.get("do", "")))
            return self.reply({"error": err} if err else {"ok": True})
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
