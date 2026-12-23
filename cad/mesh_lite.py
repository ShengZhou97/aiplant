"""把打印件的 STL 压成很小的网格，嵌进 3D 预览（cad/out/layout.html）。

做法：顶点按 grid（mm）网格合并（vertex clustering），去掉退化三角形，坐标存成整数（单位 0.1mm）。
只用于看效果；打印永远用 cad/out/<零件>/ 里原始的 STL。
"""
from __future__ import annotations

import base64
import struct
from pathlib import Path

import numpy as np


def load_stl(path: Path) -> np.ndarray:
    b = path.read_bytes()
    if b[:5] == b"solid" and b"facet" in b[:400]:
        v = [list(map(float, l.split()[1:])) for l in b.decode(errors="ignore").splitlines()
             if l.strip().startswith("vertex")]
        return np.array(v, dtype=np.float64).reshape(-1, 3, 3)
    n = struct.unpack("<I", b[80:84])[0]
    rec = np.frombuffer(b[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    return rec["v"].astype(np.float64).reshape(-1, 3, 3)


def simplify(tri: np.ndarray, grid: float) -> tuple[np.ndarray, np.ndarray]:
    v = tri.reshape(-1, 3)
    key = np.round(v / grid).astype(np.int64)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    # 每个格子取格内顶点的平均位置，形状比取格点中心更准
    pos = np.zeros((len(uniq), 3))
    np.add.at(pos, inv, v)
    pos /= np.bincount(inv, minlength=len(uniq))[:, None]
    faces = inv.reshape(-1, 3)
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    return pos, faces


def transform(tri: np.ndarray, rot: float = 0.0, flipz: bool = False) -> np.ndarray:
    """先上下翻（打印时倒放导出的 STL 翻回来），再绕 z 轴转 rot 度。"""
    t = tri.copy()
    if flipz:
        t[..., 2] *= -1
        t = t[:, ::-1]                   # 翻面后三角形顶点顺序反过来，法线才朝外
    if rot:
        c, s = np.cos(np.radians(rot)), np.sin(np.radians(rot))
        x, y = t[..., 0].copy(), t[..., 1].copy()
        t[..., 0], t[..., 1] = c * x - s * y, s * x + c * y
    return t


def pack(path: Path, grid: float = 1.0, rot: float = 0.0, flipz: bool = False) -> dict:
    """返回 {"v": base64(int16 xyz，单位 0.1mm), "f": base64(uint16/uint32 索引), "i32": bool, "bbox": [...]}"""
    pos, faces = simplify(transform(load_stl(path), rot, flipz), grid)
    q = np.round(pos * 10).astype("<i2")
    i32 = len(pos) > 65535
    idx = faces.astype("<u4" if i32 else "<u2")
    lo, hi = pos.min(0), pos.max(0)
    return {"v": base64.b64encode(q.tobytes()).decode(), "f": base64.b64encode(idx.tobytes()).decode(),
            "i32": i32, "bbox": [*lo.round(1).tolist(), *hi.round(1).tolist()], "tris": int(len(faces))}


if __name__ == "__main__":
    import sys
    root = Path(__file__).resolve().parents[1]
    g = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    tot = 0
    for p in sorted((root / "cad/out/bird").glob("*.stl")):
        d = pack(p, g)
        n = len(d["v"]) + len(d["f"])
        tot += n
        print(f"{p.name:16s} {d['tris']:6d} 三角形  {n / 1024:6.1f} KB")
    print(f"合计 {tot / 1024:.0f} KB（grid {g} mm）")
