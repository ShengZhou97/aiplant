"""生成封面图：cad/out/cover.html（three.js 场景）→ docs/cover.png。

零件位置和尺寸全部来自 cad/out/layout.json（cad/layout.py 生成），
封面只换材质、灯光和相机；番茄、小鸟摄像头外壳是示意造型。

用法：python cad/cover.py [--no-png]
截图用本机 Edge 无界面模式（WebGL 走 SwiftShader 软件渲染），three.js 从 jsDelivr 加载，需要联网。
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EDGE = pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
W, H = 2400, 1350


def main():
    parts = json.loads((ROOT / "cad/out/layout.json").read_text(encoding="utf-8"))["parts"]
    tpl = (ROOT / "cad/cover_template.html").read_text(encoding="utf-8")
    html = ROOT / "cad/out/cover.html"
    html.write_text(tpl.replace("/*PARTS*/[]", json.dumps(parts, ensure_ascii=False)), encoding="utf-8", newline="\n")
    print(f"写出 {html.relative_to(ROOT)}")
    if "--no-png" in sys.argv:
        return
    png = ROOT / "docs/cover.png"
    subprocess.run([
        str(EDGE), "--headless=new", "--hide-scrollbars", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
        "--virtual-time-budget=60000", f"--window-size={W},{H}", f"--screenshot={png}", html.as_uri(),
    ], check=True, timeout=300, capture_output=True)
    print(f"写出 {png.relative_to(ROOT)}（{W}×{H}）")


if __name__ == "__main__":
    main()
