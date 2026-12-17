"""生成立创商城“BOM 配单”上传用的表：docs/purchase/lcsc-mall-bom.csv

数据来自 docs/purchase/lcsc-order.md 的清单表（人看过的下单清单，“建议买”含备用）。
位号和封装来自 docs/purchase/lcsc-bom.csv（tools/purchase.py 按 EDA 真实位号生成）。
立创配单页面（bom.szlcsc.com，2026-12-17 看）：支持 xls / xlsx / csv，表头不限、自动识别；
这里用 UTF-8 带 BOM 的 csv（Excel 直接打开不乱码），“商品编号”列放 C 编号，配单最准。

用法：python tools/lcsc_mall_bom.py [输出路径]
"""
from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = ROOT / "docs" / "purchase" / "lcsc-order.md"
BOARD = ROOT / "docs" / "purchase" / "lcsc-bom.csv"
OUT = ROOT / "docs" / "purchase" / "lcsc-mall-bom.csv"

HEAD = ["序号", "商品编号", "数量", "名称 / 规格", "封装", "位号", "备注"]


def rows() -> list[list[str]]:
    board = {r["LCSC Part #"]: r for r in csv.DictReader(io.StringIO(BOARD.read_text(encoding="utf-8")))}
    out = []
    for line in ORDER.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 8 or not cells[0].isdigit():
            continue
        n, name, code, _on_board, buy, _price, _sub, note = cells[:8]
        if not re.fullmatch(r"C\d+", code):
            raise SystemExit(f"第 {n} 行立创编号不对：{code}")
        b = board.get(code, {})
        out.append([n, code, buy, name, b.get("Footprint", ""), b.get("Designator", ""),
                    re.sub(r"\*\*", "", note)])
    if not out:
        raise SystemExit("lcsc-order.md 里没读到清单表")
    missing = set(board) - {r[1] for r in out}
    if missing:
        raise SystemExit(f"lcsc-bom.csv 里有、下单清单里没有：{sorted(missing)}")
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    data = rows()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(HEAD)
    w.writerows(data)
    out.write_text(buf.getvalue(), encoding="utf-8-sig")
    print(f"写出 {out}：{len(data)} 种，共 {sum(int(r[2]) for r in data)} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
