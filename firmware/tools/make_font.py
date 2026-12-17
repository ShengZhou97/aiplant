"""从 BDF 点阵字体里，只挑出固件用到的字，生成 control/font_data.h（M6）。

为什么只挑用到的：完整的中文字库有几万个字、好几 MB；我们屏幕上只说几十句话，
用到的字不到两百个，挑出来只要几 KB（课程第 35 课）。

用法（在 firmware 文件夹里）：
    .venv\\Scripts\\python tools\\make_font.py 字体文件.bdf --gb2312

加 --gb2312：再放进 GB2312 的全部常用字（约 7000 个，约 230 KB），电脑发来的任何常用字都能显示。
不加：只放源代码里用到的字（几 KB）。

字体文件：待人定（下载前要问人）。要求：BDF 格式、12 像素左右、开源许可允许嵌入固件（比如 OFL）。
会扫描下面 SOURCES 里所有 "..." 字符串，把里面的字（加上全部 ASCII）放进去。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ["lib/aiplant_core/src/mood.cpp", "lib/aiplant_core/src/safety.cpp", "control/ui.cpp", "control/main.cpp"]
OUT = ROOT / "control" / "font_data.h"


def gb2312_chars() -> set[int]:
    """GB2312 里的全部字符（6763 个汉字 + 标点符号等）。电脑发来的日程、提醒可能用到任何常用字。"""
    out = set()
    for hi in range(0xA1, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                out.add(ord(bytes([hi, lo]).decode("gb2312")))
            except UnicodeDecodeError:
                pass
    return out


def wanted_chars(with_gb2312: bool) -> set[int]:
    chars = set(range(0x20, 0x7F))
    if with_gb2312:
        chars |= gb2312_chars()
    for f in SOURCES:
        text = (ROOT / f).read_text(encoding="utf-8")
        for s in re.findall(r'"((?:[^"\\]|\\.)*)"', text):
            chars.update(ord(c) for c in s if ord(c) >= 0x80)
    return chars


def parse_bdf(path: Path):
    """返回 {码位: (宽, 高, x偏移, y偏移, 每行的整数列表, 前进宽度)}、字体的 ascent 和 descent。"""
    glyphs, ascent, descent = {}, None, 0
    cp = bbx = None
    dwidth = None
    rows, in_bitmap = [], False
    for line in path.read_text(encoding="latin-1").splitlines():
        parts = line.split()
        if not parts:
            continue
        key = parts[0]
        if key == "FONT_ASCENT":
            ascent = int(parts[1])
        elif key == "FONT_DESCENT":
            descent = int(parts[1])
        elif key == "DWIDTH":
            dwidth = int(parts[1])     # 画完这个字，笔往右挪多少（比例字体每个字不一样宽）
        elif key == "ENCODING":
            cp = int(parts[1])
        elif key == "BBX":
            bbx = tuple(int(v) for v in parts[1:5])
        elif key == "BITMAP":
            in_bitmap, rows = True, []
        elif key == "ENDCHAR":
            if cp is not None and cp >= 0 and bbx:
                glyphs[cp] = (*bbx, rows, dwidth)
            in_bitmap, cp, bbx, dwidth = False, None, None, None
        elif in_bitmap:
            rows.append(int(key, 16))
    return glyphs, ascent, descent


def main():
    sys.stdout.reconfigure(encoding="utf-8")   # Windows 的终端默认不是 UTF-8，打印中文会出错
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    glyphs, ascent, descent = parse_bdf(Path(sys.argv[1]))
    want = sorted(wanted_chars("--gb2312" in sys.argv))
    if ascent is None:
        sys.exit("字体文件里没有 FONT_ASCENT")
    H = ascent + descent                              # 一行的高度 = 基线以上 + 基线以下（g、y 的尾巴）
    out_glyphs, bits, missing = [], [], []
    for cp in want:
        if cp not in glyphs:
            missing.append(chr(cp))
            continue
        w, h, xo, yo, rows, dw = glyphs[cp]
        cell_w = max(dw if dw else w + max(xo, 0), w + max(xo, 0), 1)
        stride = (cell_w + 7) // 8
        cell = [[0] * cell_w for _ in range(H)]
        top = ascent - (h + yo)                       # 字在格子里从第几行开始
        src_stride = (w + 7) // 8
        for j, row in enumerate(rows):
            for i in range(w):
                if row & (1 << (src_stride * 8 - 1 - i)):
                    y, x = top + j, i + max(xo, 0)
                    if 0 <= y < H and 0 <= x < cell_w:
                        cell[y][x] = 1
        off = len(bits)
        for y in range(H):
            for b in range(stride):
                v = 0
                for k in range(8):
                    x = b * 8 + k
                    if x < cell_w and cell[y][x]:
                        v |= 0x80 >> k
                bits.append(v)
        out_glyphs.append((cp, cell_w, off))
    lines = [
        "// 由 tools/make_font.py 自动生成，不要手改。",
        f"// 字体：{Path(sys.argv[1]).name}；{len(out_glyphs)} 个字；缺 {len(missing)} 个"
        + (f"：{''.join(missing)}" if len(missing) <= 200 else "（太多不列出）"),
        "#pragma once",
        "#include <stdint.h>",
        "namespace font {",
        f"constexpr int H = {H};",
        "struct Glyph { uint32_t cp; uint8_t w; uint32_t off; };",
        "// 放在闪存里，不占内存（const 数组在 ESP32 上默认就在闪存）",
        f"constexpr int COUNT = {len(out_glyphs)};",
        "static const Glyph glyphs[] = {",
        *[f"  {{0x{cp:04X}, {w}, {off}}}," for cp, w, off in out_glyphs],
        "};",
        "static const uint8_t bits[] = {",
        *["  " + ", ".join(f"0x{v:02X}" for v in bits[i:i + 16]) + "," for i in range(0, len(bits), 16)],
        "};",
        "}  // namespace font",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写好了 {OUT}：{len(out_glyphs)} 个字，{len(bits)} 字节；缺：{''.join(missing) or '无'}")


if __name__ == "__main__":
    main()
