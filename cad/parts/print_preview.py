"""把 cad/out/<件>/ 里的 STL 画成预览图 preview.png（matplotlib，不用浏览器）。
用法：.venv/Scripts/python.exe cad/parts/print_preview.py exhaust_hood intake_cap ...
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad"))
import mesh_lite  # noqa: E402

plt.rcParams["font.family"] = ["Microsoft YaHei"]
COL = [(0.85, 0.33, 0.25), (0.35, 0.55, 0.8), (0.4, 0.7, 0.45), (0.8, 0.7, 0.3)]


def render(name: str, views=((25, -60), (-30, 120))) -> Path:
    d = ROOT / "cad/out" / name
    stls = sorted(p for p in d.glob("*.stl") if not p.stem.startswith("test"))
    fig = plt.figure(figsize=(6 * len(views), 5.5))
    allp = np.concatenate([mesh_lite.load_stl(p).reshape(-1, 3) for p in stls])
    lo, hi = allp.min(0), allp.max(0)
    for k, (el, az) in enumerate(views):
        ax = fig.add_subplot(1, len(views), k + 1, projection="3d")
        for i, p in enumerate(stls):
            t = mesh_lite.load_stl(p)
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
            sh = 0.35 + 0.65 * np.abs(n @ np.array([0.4, -0.6, 0.7]))
            c = np.array(COL[i % len(COL)])
            ax.add_collection3d(Poly3DCollection(t, facecolors=[tuple(c * s) for s in sh], edgecolor="none"))
        ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
        ax.set_box_aspect(tuple(np.maximum(hi - lo, 1))); ax.view_init(el, az)
        ax.set_title(f"{name}：" + "、".join(p.stem for p in stls) if k == 0 else "从下 / 后面看", fontsize=10)
    plt.tight_layout(); out = d / "preview.png"; plt.savefig(out, dpi=80); plt.close(fig)
    return out


if __name__ == "__main__":
    for n in sys.argv[1:]:
        print(render(n))
