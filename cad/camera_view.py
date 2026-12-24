"""小鸟摄像头能不能看到番茄：侧视图（从右边看，前门在左）。

运行：.venv/Scripts/python.exe cad/camera_view.py [--check]
输出：docs/camera_view.png

只算几何遮挡（顶板前沿、铝板 / 灯板前沿），读 cad/out/layout.json。
镜头视场角（FOV）现在没有可靠数据（微雪资料没写这颗 OV5640 镜头的视场角）→ 图里只画“能看进箱子的最浅角度”，
不画视场范围；到货后用手机拍一张摄像头照片对着网格量，或查镜头型号。
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
L = json.loads((ROOT / "cad/out/layout.json").read_text(encoding="utf-8"))
PP = {p["name"].split("（")[0]: p for p in L["parts"]}
plt.rcParams["font.family"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]


def part(prefix):
    return next(p for p in L["parts"] if p["name"].startswith(prefix))


H_TOP = part("密度板顶板")
BOARD_Z0 = H_TOP["z"]                       # 顶板底面
BOARD_Y0 = H_TOP["y"]                       # 顶板前沿（比亚克力多 5mm）
PLATE = part("灯板散热铝板")
LAMP = part("LED 植物灯板")
BIRD = part("小鸟")
ORIGIN = BIRD["mesh"]["origin"]
LENS_BIRD = tuple(json.loads((ROOT / "cad/out/bird/info.json").read_text(encoding="utf-8"))["镜头"])   # 镜头最前面在小鸟坐标里的 (y, z)，bird.py 算的
LID_Z = part("水箱盖").get("z")
PLANT_TOP = LAMP["z"] - 140                 # “植株顶到灯 ≥ 140mm” 那条检查用的株高上限
CUP = part("定植杯")
GRID = part("后板内侧 1cm 网格纸")


def need_angle(ly, lz):
    """镜头在 (ly, lz)：要看进箱子，视线至少要往下多少度（顶板前沿和灯板前沿两处挡）。"""
    a1 = math.degrees(math.atan2(lz - BOARD_Z0, BOARD_Y0 - ly))
    edge_y, edge_z = min(PLATE["y"], LAMP["cy"] - LAMP["dia"] / 2), LAMP["z"]
    a2 = math.degrees(math.atan2(lz - edge_z, edge_y - ly))
    return max(a1, a2)


def angle_to(ly, lz, y, z):
    return math.degrees(math.atan2(lz - z, y - ly))


def scene(ax, shift, tilt, title):
    ly, lz = ORIGIN[1] + LENS_BIRD[0] - shift, ORIGIN[2] + LENS_BIRD[1]
    # 箱体
    ax.add_patch(plt.Rectangle((0, 0), 255, BOARD_Z0, fill=False, ec="#7aa7d6", lw=1.5))
    ax.add_patch(plt.Rectangle((BOARD_Y0, BOARD_Z0), 265, H_TOP["h"], color="#b98d5a"))
    ax.add_patch(plt.Rectangle((PLATE["y"], PLATE["z"]), PLATE["d"], PLATE["h"], color="#999"))
    ax.add_patch(plt.Rectangle((LAMP["cy"] - LAMP["dia"] / 2, LAMP["z"]), LAMP["dia"], LAMP["h"], color="#e9cf6a"))
    ax.add_patch(plt.Rectangle((GRID["y"] - 3, GRID["z"]), 3, GRID["h"], color="#c9d9f2"))
    # 番茄（株高上限那么高，冠幅按 160mm 画）
    ax.add_patch(plt.Rectangle((CUP["cy"] - 80, LID_Z), 160, PLANT_TOP - LID_Z, color="#7cc47f", alpha=.55))
    ax.text(CUP["cy"], (LID_Z + PLANT_TOP) / 2, "番茄\n（株高上限）", ha="center", va="center", fontsize=10)
    ax.text(GRID["y"] - 6, GRID["z"] + GRID["h"] / 2, "网格纸", rotation=90, ha="right", va="center", fontsize=8)
    # 小鸟（圆）和镜头
    bz = ORIGIN[2] + 34
    ax.add_patch(plt.Circle((ORIGIN[1] - 5 - shift, bz), 30, color="#f6c344", alpha=.9))
    ax.plot(ly, lz, "ko", ms=4)
    # 视线
    need = need_angle(ly, lz)
    far = 520
    for ang, c, lab in ((need, "#d33", f"最浅能看进箱子：{need:.0f}°"), (tilt, "#333", f"镜头朝向：{tilt:.0f}°")):
        r = math.radians(ang)
        ax.plot([ly, ly + far * math.cos(r)], [lz, lz - far * math.sin(r)], color=c, lw=1.4,
                ls="-" if c == "#333" else "--", label=lab)
    top = angle_to(ly, lz, CUP["cy"] + 80, PLANT_TOP)        # 植株最远、最高的点：要的视线最浅
    base = angle_to(ly, lz, CUP["cy"] - 80, LID_Z)           # 植株最近、最低的点：要的视线最陡
    hidden = max(0.0, PLANT_TOP - (lz - (CUP["cy"] - ly) * math.tan(math.radians(need))))   # 主茎那一竖线上被挡住多少
    ax.set_title(f"{title}\n看到整株要 {top:.0f}°–{base:.0f}°（视场 ≥ {base - top:.0f}°）；"
                 + (f"主茎上面 {hidden:.0f}mm 被顶板挡住" if hidden > 0 else "整株都不被挡"), fontsize=11)
    ax.set_xlim(-140, 270); ax.set_ylim(150, 720); ax.set_aspect("equal")
    ax.set_xlabel("离前门 mm（左边是前门外）"); ax.legend(loc="lower left", fontsize=9)
    ax.axvline(0, color="#7aa7d6", lw=1)
    ax.text(2, 160, "前门", color="#4a7fb8", fontsize=9)
    return need, top, base, hidden


def mesh_blocked(lens_layout):
    """用真实网格逐条检查：镜头到植株（和后板网格纸）上采样点的每条视线，有没有先打在小鸟自己身上或树枝上。
    返回 (被挡条数, 总条数, 挡住的零件名集合)。STL 不在（没生成）返回 None。"""
    import numpy as np
    sys.path.insert(0, str(ROOT / "cad"))
    import mesh_lite
    names = ["perch", "bird_front", "bird_back", "beak", "eye_left", "eye_right", "crest", "cam_clip"]
    files = [ROOT / f"cad/out/bird/{n}.stl" for n in names]
    if not all(f.exists() for f in files):
        return None
    o = np.array(ORIGIN, dtype=float)
    tris, owner = [], []
    for n, f in zip(names, files):
        t = mesh_lite.load_stl(f) + o                    # 小鸟坐标 → 布局坐标
        tris.append(t); owner += [n] * len(t)
    T = np.concatenate(tris); owner = np.array(owner)
    v0, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    L = np.array(lens_layout, dtype=float)
    ys = np.linspace(CUP["cy"] - 80, CUP["cy"] + 80, 5)
    xs = np.linspace(CUP["cx"] - 80, CUP["cx"] + 80, 5)
    zs = np.linspace(LID_Z, PLANT_TOP, 6)
    pts = [(x, y, z) for x in xs for y in ys for z in zs]
    pts += [(x, GRID["y"], z) for x in np.linspace(60, 195, 4) for z in np.linspace(GRID["z"], GRID["z"] + GRID["h"], 4)]
    blocked, who = 0, set()
    for q in pts:
        d = np.array(q) - L
        dist = np.linalg.norm(d); d /= dist
        start = L + d * 0.2                              # 从镜头玻璃开始算：镜头孔边、喙、树枝挡不挡都查得到
        pv = np.cross(d, e2); det = (e1 * pv).sum(1)
        ok = np.abs(det) > 1e-9
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        tv = start - v0
        u = (tv * pv).sum(1) * inv
        qv = np.cross(tv, e1)
        v = (qv * d).sum(1) * inv
        t = (qv * e2).sum(1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < dist)
        if hit.any():
            blocked += 1; who |= set(owner[hit])
    return blocked, len(pts), who


def bird_tilt():
    import re
    m = re.search(r"^CAM_TILT = ([\d.]+)", (ROOT / "cad/parts/bird.py").read_text(encoding="utf-8"), re.M)
    return float(m.group(1))


def main():
    """左：原设计（12-12：树枝短 50mm、镜头 35°）；右：现在（读 layout.json 和 bird.py）。
    --check：现在的设计主茎被挡、或镜头朝向不在“整株要的角度”中间 ±10° → 失败。"""
    tilt = bird_tilt()
    ly, lz = ORIGIN[1] + LENS_BIRD[0], ORIGIN[2] + LENS_BIRD[1]
    need, top, base = need_angle(ly, lz), angle_to(ly, lz, CUP["cy"] + 80, PLANT_TOP), angle_to(ly, lz, CUP["cy"] - 80, LID_Z)
    lo = max(need, top)
    hidden = max(0.0, PLANT_TOP - (lz - (CUP["cy"] - ly) * math.tan(math.radians(need))))
    mb = mesh_blocked((ORIGIN[0], ly, lz))
    ok = hidden == 0 and abs(tilt - (lo + base) / 2) <= 10 and (mb is None or mb[0] == 0)
    mesh_msg = ("（小鸟 STL 没生成，没查自身和树枝遮挡）" if mb is None else
                f"；{mb[1]} 条视线逐条查小鸟自身和树枝：" + ("都不挡" if mb[0] == 0 else f"{mb[0]} 条被 {'、'.join(sorted(mb[2]))} 挡住"))
    msg = (f"镜头往下 {tilt:.0f}°，最浅 {need:.0f}° 就能从顶板前沿下面看进箱子，整株要 {lo:.0f}–{base:.0f}°（视场 ≥ {base - lo:.0f}°，镜头视场角待查）；"
           + (f"主茎上面 {hidden:.0f}mm 被顶板挡" if hidden else "顶板、灯板不挡") + mesh_msg)
    if "--check" in sys.argv:
        print(("✅ " if ok else "❌ ") + "小鸟摄像头看得到整株：" + msg)
        return 0 if ok else 1
    fig, axs = plt.subplots(1, 2, figsize=(15, 8.5))
    scene(axs[0], -50, 35, "原设计（12-12）：树枝短 50mm，镜头往下 35°")
    scene(axs[1], 0, tilt, f"现在（12-24 改）：树枝加长 62mm、小鸟抬高 19mm，镜头往下 {tilt:.0f}°")
    fig.suptitle("小鸟摄像头能看到番茄吗？（侧视，从右边看；只算遮挡，视场角待查）", fontsize=13)
    plt.tight_layout()
    out = ROOT / "docs/camera_view.png"
    plt.savefig(out, dpi=90)
    print(("✅ " if ok else "❌ ") + msg + f" → {out.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
