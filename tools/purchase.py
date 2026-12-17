"""采购清单（第 6 步）：检查 + 生成。

用法：
    python tools/purchase.py           # 检查，并生成 docs/purchase.md、docs/purchase/lcsc-bom.csv
    python tools/purchase.py --check   # 只检查（CI 用）：生成的文件过期也算失败

检查项：
1. BOM 每一行都写了在哪里买（buy）和搜索词（search）
2. 控制板器件清单里标了 bom 的行，数量和 BOM 一致（如 6 个 AO3400A = BOM mos-driver 6）
3. 嘉立创编号格式正确（C + 数字），不用 C99 开头的社区条目

价格只从模块库 sourcing 里读（人核对过的标价 / 实付）；没有就写“待人核对”，不估算。
"""

from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bom_report import BOM, ROOT, load_library, price  # noqa: E402

BOARD = ROOT / "hardware" / "circuit" / "control_board.yaml"
DOC = ROOT / "docs" / "purchase.md"
CSV = ROOT / "docs" / "purchase" / "lcsc-bom.csv"
WHERE = {"taobao": "淘宝", "jlc": "立创商城（控制板元件，自己焊）", "print": "3D 打印", "have": "已有"}


def load():
    items = yaml.safe_load(BOM.read_text(encoding="utf-8"))["items"]
    board = yaml.safe_load(BOARD.read_text(encoding="utf-8"))["parts"]
    return items, board, load_library()


def designators(board) -> list[str]:
    n: dict[str, int] = {}
    out = []
    for p in board:
        start = n.get(p["ref"], 0) + 1
        n[p["ref"]] = start + p["qty"] - 1
        out.append(",".join(f"{p['ref']}{i}" for i in range(start, start + p["qty"])))
    return out


def check(items, board) -> list[str]:
    errors = []
    bom = {i["id"]: i for i in items}
    for i in items:
        if i.get("buy") not in WHERE:
            errors.append(f"{i['id']}: buy 必须是 {list(WHERE)}")
        if not i.get("search"):
            errors.append(f"{i['id']}: 缺少 search")
    for p in board:
        lc = p.get("lcsc")
        if lc and (not re.fullmatch(r"C\d+", lc) or re.fullmatch(r"C99\d{7,}", lc)):   # 社区条目是 C99 + 7 位以上
            errors.append(f"控制板 {p['value']}: 嘉立创编号 {lc} 不对（不用 C99 社区条目）")
        if p.get("bom"):
            if p["bom"] not in bom:
                errors.append(f"控制板 {p['value']}: BOM 里没有 {p['bom']}")
            elif bom[p["bom"]]["qty"] != p["qty"]:
                errors.append(f"控制板 {p['value']}: 数量 {p['qty']}，BOM {p['bom']} 是 {bom[p['bom']]['qty']}")
    return errors


EDA_BOM = ROOT / "hardware" / "eda" / "control" / "results" / "bom.csv"


def eda_designators() -> dict[str, str]:
    """嘉立创EDA 导出的 BOM（制表符分隔）：立创编号 → 板上真实位号，和原理图 / PCB 一致"""
    if not EDA_BOM.exists():
        return {}
    rows = csv.DictReader(io.StringIO(EDA_BOM.read_text(encoding="utf-8-sig")), delimiter="\t")
    return {r["Supplier Part"]: r["Designator"] for r in rows}


def render_csv(board, items=()) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Quantity"])
    real = eda_designators()
    for p, d in zip(board, designators(board)):
        d = real.get(p.get("lcsc")) or real.get(p.get("buy_lcsc")) or d   # EDA 里记的是图纸编号
        if p.get("lcsc"):   # buy_lcsc：图纸里的编号缺货 / 起订量太大时，下单换成同规格同封装的替代（图纸不用改）
            w.writerow([p["value"], d, p["package"], p.get("buy_lcsc") or p["lcsc"], p["qty"]])
    for i in items:          # 板外、在立创买的东西（有编号、不是待选的）
        if i["buy"] == "jlc" and i.get("lcsc") and i.get("status") != "todo":
            w.writerow([i["name"], "板外", "", i["lcsc"], i.get("order_qty", i["qty"])])
    return buf.getvalue()


def render_md(items, board, lib) -> str:
    L = ["# 采购清单", "",
         "> 由 `tools/purchase.py` 从 `hardware/bom.yaml`、`hardware/circuit/control_board.yaml` 和模块库生成，**不要手改**。",
         "> **付款、下单只由人操作**（第 8 步）。价格只写人核对过的；“待人核对”的请把商品页发给 AI，记到模块库。", ""]
    # 1. 嘉立创
    L += ["## 1. 控制板：嘉立创打样 PCB + 立创商城买元件（自己焊）", "",
          "PCB 画好后在嘉立创打样（不贴片）；元件用 [purchase/lcsc-bom.csv](purchase/lcsc-bom.csv) 上传立创商城下单。"
          "全部是电烙铁能焊的封装（电阻电容 0805）。", "",
          "| 位号 | 器件 | 封装 | 立创编号 | 数量 | 用途 |", "|---|---|---|---|---|---|"]
    real = eda_designators()
    for p, d in zip(board, designators(board)):
        d = real.get(p.get("lcsc")) or real.get(p.get("buy_lcsc")) or d   # EDA 里记的是图纸编号
        lc = p["lcsc"] or ("人已有" if p.get("have") else "**待选**")
        if p.get("buy_lcsc"):
            lc = f"{p['buy_lcsc']}（图纸是 {p['lcsc']}，下单换同规格同封装）"
        cls = {"basic": "（基础库）", "extended": "（扩展库）"}.get(p.get("class"), "")
        L.append(f"| {d} | {p['value']} | {p['package']} | {lc}{cls} | {p['qty']} | {p['why']} |")
    todo = [p["value"] for p in board if not p["lcsc"] and not p.get("have")]
    if todo:
        L += ["", f"还没选定编号的：{'、'.join(todo)}——画原理图时在嘉立创EDA 库里选。"]
    # 2. 淘宝
    L += ["", "## 2. 淘宝", "",
          "| 物料 | 数量 | 搜索词 | 必须核对 | 候选 / 价格 |", "|---|---|---|---|---|"]
    known, unknown = 0.0, 0
    for i in items:
        if i["buy"] != "taobao":
            continue
        e = lib.get(i.get("library") or "")
        pr = price(e) if e else "待核实"
        if pr == "待核实":
            pr, unknown = "待人核对", unknown + 1
        else:
            known += float(re.search(r"¥([\d.]+)", pr).group(1)) * i["qty"]
        L.append(f"| {i['name']} | {i['qty']} | {i['search']} | {i['need']} | {pr} |")
    L += ["", f"已核对价格合计 ¥{known:g}；还有 {unknown} 项价格待人核对，所以**总价还不能算**。"]
    # 3. 其他
    L += ["", "## 3. 3D 打印 / 已有", "", "| 物料 | 数量 | 说明 |", "|---|---|---|"]
    for i in items:
        if i["buy"] in ("print", "have"):
            L.append(f"| {i['name']} | {i['qty']} | {WHERE[i['buy']]}：{i['search']} |")
    return "\n".join(L) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    items, board, lib = load()
    errors = check(items, board)
    md, cs = render_md(items, board, lib), render_csv(board, items)
    if "--check" in sys.argv:
        for path, text in ((DOC, md), (CSV, cs)):
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                errors.append(f"{path.relative_to(ROOT).as_posix()} 已过期：运行 python tools/purchase.py 重新生成")
    else:
        CSV.parent.mkdir(parents=True, exist_ok=True)
        DOC.write_text(md, encoding="utf-8")
        CSV.write_text(cs, encoding="utf-8")
    for e in errors:
        print("❌", e)
    print(f"BOM {len(items)} 行，控制板器件 {len(board)} 种，问题 {len(errors)} 个")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
