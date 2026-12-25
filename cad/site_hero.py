"""网站首页的主图：读 cad/out/layout.html 里的零件和打印件网格 → docs/img/site/hero.jpg。

用法：.venv/Scripts/python.exe cad/site_hero.py      （先跑 cad/layout.py；设计改了想换图时再跑，不在一键全检里）
尺寸和打印件是真实设计数据；番茄植株、屏幕上的脸是示意。
截图用本机 Edge 无界面模式（单独的配置目录），three.js 从 jsDelivr 加载，需要联网。
"""
import json
import pathlib
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
EDGE = pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
OUT = ROOT / "docs/img/site/hero.jpg"
W, H = 1500, 1500


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    page = (ROOT / "cad/out/layout.html").read_text(encoding="utf-8")
    start = page.index("const DATA = ") + len("const DATA = ")
    data, _ = json.JSONDecoder().raw_decode(page[start:])
    data = {k: data[k] for k in ("parts", "meshes")}
    tpl = (ROOT / "cad/site_hero_template.html").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "hero.html").write_text(tpl.replace("/*DATA*/null", json.dumps(data, ensure_ascii=False)), encoding="utf-8")
        png = tmp / "hero.png"
        subprocess.run([str(EDGE), "--headless=new", "--hide-scrollbars", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                        f"--user-data-dir={tmp / 'edge'}", "--virtual-time-budget=60000", f"--window-size={W + 100},{H + 200}",
                        f"--screenshot={png}", (tmp / "hero.html").as_uri()], check=True, timeout=170, capture_output=True)
        if not png.exists():
            print("❌ 没有生成截图")
            return 1
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(png) as im:
            im.convert("RGB").crop((0, 0, W, H)).save(OUT, quality=88, optimize=True)
    print(f"写出 {OUT.relative_to(ROOT)}（{OUT.stat().st_size // 1024} KB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
