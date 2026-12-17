"""在嘉立创EDA 里画控制板 PCB（第 6 步）

用法：python hardware/eda/control/pcb_run.py --session <会话 ID> [--step place|route|check|all]
- place：按 hardware/circuit/pcb.json 摆器件、画板框和安装孔（先从原理图导入变更）
- route：自动布线（大电流网络加宽）+ 铺地；再用常规引擎修补极速引擎压到焊盘上的线
- check：DRC、读回网络连通情况、导出预览
结果写到 hardware/eda/control/results/pcb_*.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from draw import compare, invoke, parse_protel  # noqa: E402

LAYOUT = ROOT / "hardware/circuit/pcb.json"
RESULTS = HERE / "results"


def board_info(session: str) -> dict:
    return invoke(session, "pcb_board.js", {})


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--step", default="all", choices=["place", "route", "check", "all"])
    a = ap.parse_args()
    boards = board_info(a.session)
    board = next(b for b in boards if b.get("schematic") and b.get("pcb"))
    pcb = board["pcb"]["uuid"]
    print("板子", board["name"], "原理图", board["schematic"]["name"], "PCB", board["pcb"]["name"])
    if a.step in ("place", "all"):
        res = invoke(a.session, "pcb_import.js", {"pcbUuid": pcb})
        print("导入", res)
        res = invoke(a.session, "pcb_place.js", {"pcbUuid": pcb, "layout": json.loads(LAYOUT.read_text(encoding="utf-8"))})
        print("摆放", res)
    if a.step in ("route", "all"):
        res = invoke(a.session, "pcb_rules.js", {"pcbUuid": pcb, "viaD": 0.81, "viaH": 0.30})
        print("规则", res["ok"], res["after"])
        lay = json.loads(LAYOUT.read_text(encoding="utf-8"))
        res = invoke(a.session, "pcb_route.js", {"pcbUuid": pcb, "copper": lay["copper"], "keepouts": lay.get("keepouts", [])})
        (RESULTS / "pcb_route.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("布线", {k: v for k, v in res.items() if k != "log"})
        for _ in range(3):
            fix = invoke(a.session, "pcb_fix.js", {"pcbUuid": pcb})
            print("修补", fix)
            if not fix["removed"]:
                break
    if a.step in ("check", "all"):
        res = invoke(a.session, "pcb_check.js", {"pcbUuid": pcb})
        net_text = res.pop("netlist") or ""
        (RESULTS / "pcb_netlist_protel2.net").write_text(net_text, encoding="utf-8")
        nets = json.loads((ROOT / "hardware/circuit/netlist.json").read_text(encoding="utf-8"))["nets"]
        diff = compare(nets, parse_protel(net_text))
        res["summary"]["netlistDiff"] = diff
        (RESULTS / "pcb_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("检查", json.dumps(res.get("summary"), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
