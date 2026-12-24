"""挖孔审计：所有 3D 打印件里的每一次“挖”（cadquery 的 .cut），都查两件事。

为什么要有它（2026-12-19）：暖风盒的 M4 长圆孔从第一版起就没打穿——挖孔的那一刀整段落在空气里，
零件照样生成、碰撞检查照样通过，直到人打印前看图才发现。原来的检查只查“零件之间撞没撞”，从来不查“孔真的在不在”。

查的两件事：
1. 挖在空气里：这一刀一点材料都没挖掉（挖掉 < 0.05 mm³）——多半是坐标或方向写错了，孔根本不存在。
2. 后来又被填上：这一刀挖完以后，后面的步骤又把这块地方补上了材料（最终零件里刀的位置还有 > 1 mm³ 的材料）——
   多半是先挖孔、后加了别的东西把孔堵了。

怎么做：运行每个打印件脚本的时候，把 cadquery 的 cut 和 export 换成会记账的版本；脚本本身不用改。
有些刀本来就是“保险刀”（为了保证某块地方一定是空的，可能刚好已经是空的），逐条看过以后写进下面的 OK 表，写清为什么没问题。

运行：.venv/Scripts/python.exe -X utf8 cad/cut_audit.py [零件名 ...]      （不写零件名 = 全部；巴士要几分钟）
输出：cad/out/cut_audit.json；有没看过的问题，退出码 1。
"""
from __future__ import annotations

import json
import runpy
import sys
import time
import traceback
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
PARTS = ["heater_box", "lamp_hanger", "tank_tray", "stake_collar", "float_hanger", "door_catch", "exhaust_hood", "intake_cap", "motor_clip",
         "sensor_shade", "cable_trough", "bird", "bus"]

# 逐条看过、确认没问题的刀：键 = “文件名::那一行代码（去掉首尾空格）”，值 = 为什么没问题
OK: dict[str, str] = {
    # 掏空外壳：先挖空，后面再往里面加筋、座、柱子，“又被填上”是本来就要的（2026-12-19 逐条看过）
    "bus.py::return outer.cut(inner)": "巴士外壳掏空，里面再加隔仓、托板滑轨、座子",
    "bird.py::b = outer().cut(inner())": "小鸟外壳掏空，里面再加摄像头座、螺丝柱",
    "exhaust_hood.py::b = blk(0, O, 0, O, 0, BH).cut(blk(I0, I1, I0, I1, -1, BH + 1))": "排气扇罩掏空，里面再加百叶和挡板轴座",
    "sensor_shade.py::s = blk(-O, O, -O, O, 0, H).cut(blk(-IN / 2, IN / 2, -IN / 2, IN / 2, -1, H - WL))": "传感器罩掏空，里面再加百叶",
    # 先按外形切齐底面，再加插销：插销本来就要伸进切掉的那块地方
    "bus.py::tri = tri.cut(outer_solid())": "猫耳底面按车顶曲面切齐，插销再伸下去插进车顶的孔",
    "bird.py::dome = cq.Workplane().sphere(3.8).translate((s * (ex - 1.2), EYE[1], EYE[2])).cut(outer())": "眼睛按头的曲面切齐，插销再伸进头里的孔",
    "bird.py::pad = pad.cut(cyl((18.3 * math.cos(a), -4 + 18.3 * math.sin(a), z0), (0, 0, 1), 1.8, z1 - z0))": "树桩的树皮浅沟：朝树枝的几条被树枝接口盖住，只是装饰",
    "bird.py::p = p.cut(blk(0, S + w, AY - w, AY + w, -D - 1, -D + SLOT_H))": "树枝底面的线槽：后面加 6 个挡线小舌头，每个 19 mm³；2026-12-24 量过，槽里只剩这 6 个，没有别的东西堵",
    "bird.py::p = p.cut(blk(S - w, S + w, AY - w, AY + n2 + 1, -30 + za, za - 8 + SLOT_H).rotate((S, AY, za), (S + 1, AY, za), ang))": "树枝底面的线槽：后面加 6 个挡线小舌头，每个 19 mm³；2026-12-24 量过，槽里只剩这 6 个，没有别的东西堵",
    # 看过、影响很小、不改
    "bus.py::b = b.cut(rrect_x(yc, z, x0 - 2, d - 8, 3.0, T + 4, 1.4))": "左侧最后一个侧窗的百叶缝（y 166–186）里面被控制板托板的后滑轨（y 175.5–183）挡住 7.5mm：剩下 12.5mm 照样通风；左侧贴着展示盒，基本看不到；滑轨跟着控制板走，挪不了",
    "bus.py::b = b.cut(rrect_y(x, MOUTH_ZC, -2, 3.0, 15, T + 4, 1.4))": "格栅最左、最中间偏左两条缝（x 34、50）的里口被蜂鸣器座圆环挡住 1.3mm 宽：缝在车壳上照样是通的，声音照样出来，从外面看不出来",
}

EMPTY_MM3, REFILL_MM3 = 0.05, 1.0
_cuts: list[dict] = []
_findings: list[dict] = []
_orig_cut = cq.Workplane.cut
_orig_export = cq.exporters.export


def _vol(wp) -> float:
    try:
        return sum(s.Volume() for s in wp.solids().vals())
    except Exception:
        return 0.0


def _where():
    for fr in reversed(traceback.extract_stack()[:-2]):
        p = Path(fr.filename)
        if p.parent == ROOT / "cad" / "parts":
            return p.name, fr.lineno, (fr.line or "").strip()
    return "?", 0, ""


def _cut(self, toCut, clean=True, tol=None):
    res = _orig_cut(self, toCut, clean, tol) if tol is not None else _orig_cut(self, toCut, clean)
    fn, ln, src = _where()
    tool = toCut.val() if isinstance(toCut, cq.Workplane) else toCut
    removed = _vol(self) - _vol(res)
    _cuts.append(dict(file=fn, line=ln, src=src, removed=removed, tool=tool, res=id(res), ref=res))
    return res


def _lineage(wp) -> set[int]:
    ids = set()
    while wp is not None:
        ids.add(id(wp))
        wp = getattr(wp, "parent", None)
    return ids


def _export(w, fname, *a, **k):
    if isinstance(w, cq.Workplane) and str(fname).endswith(".stl") and Path(fname).parent.name != "print":   # print/ 里是转过打印方向的同一个零件，不重复查
        final = w.val()
        mine = _lineage(w)
        for c in _cuts:
            if c["res"] not in mine or c["removed"] < EMPTY_MM3:
                continue
            try:
                ov = final.intersect(c["tool"])
                left = ov.Volume()
            except Exception:
                continue
            if left > REFILL_MM3:
                bb = ov.BoundingBox()
                _findings.append(dict(kind="后来又被填上", file=c["file"], line=c["line"], src=c["src"],
                                      detail=f"刀的位置在成品 {Path(fname).name} 里还有 {left:.1f} mm³ 材料，"
                                             f"在 x {bb.xmin:.1f}–{bb.xmax:.1f}，y {bb.ymin:.1f}–{bb.ymax:.1f}，z {bb.zmin:.1f}–{bb.zmax:.1f}"))
    return _orig_export(w, fname, *a, **k)


def run(part: str) -> None:
    _cuts.clear()
    t0 = time.time()
    n0 = len(_findings)
    try:
        runpy.run_path(str(ROOT / "cad/parts" / f"{part}.py"), run_name="__main__")
    except SystemExit:
        pass
    except Exception as e:  # noqa: BLE001
        _findings.append(dict(kind="脚本出错", file=f"{part}.py", line=0, src="", detail=repr(e)))
    for c in _cuts:
        if c["removed"] < EMPTY_MM3:
            _findings.append(dict(kind="挖在空气里", file=c["file"], line=c["line"], src=c["src"],
                                  detail=f"这一刀只挖掉 {c['removed']:.3f} mm³"))
    print(f"   {part}：{len(_cuts)} 刀，新发现 {len(_findings) - n0} 条（{time.time() - t0:.0f} s）", flush=True)


def main() -> int:
    sys.path.insert(0, str(ROOT / "cad/parts"))
    cq.Workplane.cut = _cut
    cq.exporters.export = _export
    parts = sys.argv[1:] or PARTS
    for p in parts:
        run(p)
    seen, todo, accepted = set(), [], []
    for f in _findings:
        key = f"{f['file']}::{f['src']}"
        if (key, f["kind"]) in seen:
            continue
        seen.add((key, f["kind"]))
        (accepted if key in OK else todo).append({**f, "ok": OK.get(key)})
    out = ROOT / "cad/out/cut_audit.json"
    if not sys.argv[1:]:
        out.write_text(json.dumps({"要看": todo, "看过没问题": accepted}, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in todo:
        print(f"❌ {f['kind']}：{f['file']}:{f['line']}  {f['src']}\n      {f['detail']}")
    print(("✅" if not todo else "❌") + f" 挖孔审计：{len(parts)} 个打印件，要看 {len(todo)} 条，看过没问题 {len(accepted)} 条")
    return 1 if todo else 0


if __name__ == "__main__":
    sys.exit(main())
