"""在嘉立创EDA 专业版里画控制板原理图，并把 EDA 导出的网表和 netlist.json 对比

用法（先开一个无头会话：lceda-pro open --headless true，记下 sessionId）：
  python hardware/eda/control/draw.py --session <id>              在上次的工程里重画（第一次会新建 aiplant-control）
  python hardware/eda/control/draw.py --session <id> --project aiplant-control-v2   新建另一个工程画（改版时用，旧工程和它的 PCB 不动）
  python hardware/eda/control/draw.py --compare                   只对比 results/ 里已导出的网表
结果写到 hardware/eda/control/results/：
  run.json            每一步的返回
  netlist_protel2.net EDA 导出的网表
  drc.json            DRC 结果
  bom.csv             EDA 导出的 BOM
  P1.svg … P4.svg     四张图页（浏览器直接打开就能看）
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RESULTS = HERE / "results"
NETLIST = ROOT / "hardware" / "circuit" / "netlist.json"
LAYOUT = ROOT / "hardware" / "circuit" / "schematic.json"   # 功能块版面（hardware/circuit/schematic.py 生成）
PROJECT = "aiplant-control"


def invoke(session: str, script: str, data: dict, timeout_ms: int = 600000):
    exe = shutil.which("lceda-pro") or shutil.which("easyeda-pro")
    if not exe:
        raise SystemExit("找不到 lceda-pro（嘉立创EDA 专业版客户端）")
    code = "const DATA = " + json.dumps(data, ensure_ascii=False) + ";\n" + (HERE / script).read_text(encoding="utf-8")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
        path = f.name
    r = subprocess.run([exe, "invoke", "--session", session, "--code-file", path, "--timeout", str(timeout_ms)],
                       capture_output=True, timeout=timeout_ms / 1000 + 60)
    out = r.stdout.decode("utf-8", "replace").strip()
    try:
        env = json.loads(out)
    except json.JSONDecodeError:
        raise SystemExit(f"{script}: 输出不是 JSON：{out[:500]} {r.stderr.decode('utf-8', 'replace')[:500]}")
    if not env.get("ok"):
        raise SystemExit(f"{script}: {json.dumps(env.get('error'), ensure_ascii=False)[:800]}")
    return env["value"]


def parse_protel(text: str) -> dict[str, set[str]]:
    """Protel2 网表：( 网络名  位号-引脚 … ) → {网络名: {"位号.引脚"}}"""
    nets = {}
    for block in re.findall(r"\(\s*\n(.*?)\n\s*\)", text, re.S):
        lines = [x.strip() for x in block.splitlines() if x.strip()]
        if not lines:
            continue
        name, members = lines[0], lines[1:]
        nets[name] = {m.split()[0].replace("-", ".", 1) for m in members}  # 行格式：位号-引脚 器件名-引脚名 类型
    return nets


def compare(expected: dict[str, list[str]], got: dict[str, set[str]]) -> list[str]:
    problems = []
    for net, pins in expected.items():
        g = got.get(net)
        if g is None:
            problems.append(f"EDA 网表里没有网络 {net}")
        elif set(pins) != g:
            problems.append(f"网络 {net}：少 {sorted(set(pins) - g)}，多 {sorted(g - set(pins))}")
    for net in got:
        if net not in expected:
            problems.append(f"EDA 网表多出网络 {net}：{sorted(got[net])}")
    return problems


def drc_summary(drc) -> dict:
    counts = defaultdict(int)
    for item in drc if isinstance(drc, list) else []:
        counts[f"{item.get('type')}:{item.get('rule')}"] += 1
    return dict(counts)


def export_svg(session: str) -> None:
    z = zipfile.ZipFile(io.BytesIO(base64.b64decode(invoke(session, "04_export_svg.js", {}))))
    for name in z.namelist():
        page = re.search(r"-(P\d+)_", name)
        if page:
            (RESULTS / f"{page.group(1)}.svg").write_bytes(z.read(name))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--session")
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--project", help="新建这个名字的工程来画（不碰上次的工程）")
    ap.add_argument("--project-id", help="和 --project 一起用：这个工程已经建好了（上次中途失败），在里面重画")
    ap.add_argument("--canvas-wires", action="store_true",
                    help="云端（在线）工程用：导线用画布接口画并逐页保存——源数据接口画的导线在线模式下存不到云端")
    a = ap.parse_args()
    data = json.loads(NETLIST.read_text(encoding="utf-8"))
    RESULTS.mkdir(exist_ok=True)

    if not a.compare:
        if not a.session:
            raise SystemExit("需要 --session")
        run = {}
        args = {"name": a.project or PROJECT, "pages": list(data["pages"])}
        prev = RESULTS / "run.json"
        if a.project_id:
            args["projectId"] = a.project_id
        elif prev.exists() and not a.project:   # 重画：用上次的工程，换一张新原理图
            args["projectId"] = json.loads(prev.read_text(encoding="utf-8"))["create"]["projectId"]
        run["create"] = created = invoke(a.session, "01_create.js", args)
        print("工程", created["projectId"], created["schematics"], [p["name"] for p in created["pages"]])
        if created.get("extra"):
            raise SystemExit(f"工程里多出图页 {created['extra']}，请删掉工程重画")
        layout = json.loads(LAYOUT.read_text(encoding="utf-8"))
        for key in data["pages"]:
            res = invoke(a.session, "02_place_page.js", {
                "projectId": created["projectId"], "schematicName": created["schematicName"],
                "pageName": key, "page": layout[key], "skipWires": a.canvas_wires})
            run[f"place_{key}"] = res
            print(key, res)
            if a.canvas_wires:
                page = next(p for p in created["pages"] if p["name"] == key)
                cw = invoke(a.session, "05_canvas_wires.js", {
                    "page": page, "wires": layout[key]["wires"],
                    "labels": [[l["x"], l["y"]] for l in layout[key]["labels"]]}, timeout_ms=3600000)
                run[f"wires_{key}"] = cw
                print(key, "画布导线", cw)
        labels = {k: [[l["x"], l["y"]] for l in v["labels"]] for k, v in layout.items()}
        chk = invoke(a.session, "03_check.js", {"projectId": created["projectId"], "pages": created["pages"], "labels": labels})
        print("隐藏导线名", chk.get("hidden"))
        (RESULTS / "netlist_protel2.net").write_text(chk.pop("netlist") or "", encoding="utf-8")
        (RESULTS / "bom.csv").write_text(chk.pop("bom") or "", encoding="utf-8")
        (RESULTS / "drc.json").write_text(json.dumps(chk.get("drc"), ensure_ascii=False, indent=1), encoding="utf-8")
        run["check"] = {k: v for k, v in chk.items() if k != "drc"}
        run["drc_summary"] = drc_summary(chk.get("drc"))
        (RESULTS / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        export_svg(a.session)

    got = parse_protel((RESULTS / "netlist_protel2.net").read_text(encoding="utf-8"))
    problems = compare(data["nets"], got)
    drc = json.loads((RESULTS / "drc.json").read_text(encoding="utf-8"))
    summary = drc_summary(drc)
    errors = sum(n for k, n in summary.items() if k.startswith("error"))
    print(f"EDA 网表 {len(got)} 个网络，netlist.json {len(data['nets'])} 个，不一致 {len(problems)} 处；DRC {summary or '无问题'}")
    for p in problems[:40]:
        print("  -", p)
    return 1 if problems or errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
