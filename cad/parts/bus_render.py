"""番茄巴士效果图：读 cad/out/bus/*.stl → cad/out/bus/render.html（three.js）→ docs/bus_*.png。

先运行 cad/parts/bus.py。用法：.venv/Scripts/python.exe cad/parts/bus_render.py
截图用本机 Edge 无界面模式（WebGL 走 SwiftShader 软件渲染），three.js 从 jsDelivr 加载，需要联网。
三张图：front（车头 3/4）、rear（车尾 3/4）、inside（拆掉车顶和隔仓盖，蓝色半透明块是内部零件占位）。
"""
import base64
import json
import pathlib
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "cad/out/bus"
EDGE = pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
W, H = 1600, 1100

COLORS = {"body": "#e8553f", "roof": "#e8553f", "ear_left": "#e8553f", "ear_right": "#e8553f",
          "bay_lid": "#4a4a4a", "fuel_cap": "#ffd35a", "calyx": "#3f8f3a", "paw": "#5a2b22"}

TPL = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;overflow:hidden;background:#f3ede2}</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
"three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script></head><body>
<script type="module">
import * as THREE from 'three';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { toCreasedNormals } from 'three/addons/utils/BufferGeometryUtils.js';
const PARTS = /*PARTS*/{};
const DUMMIES = /*DUMMIES*/{};
const VIEW = (location.hash || '#front').slice(1);
const W = innerWidth, H = innerHeight;
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
r.setSize(W, H); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.0;
document.body.appendChild(r.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color('#f3ede2');
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(250, 400, 300); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -300, right: 300, top: 300, bottom: -300, near: 1, far: 1500 });
scene.add(sun);
const back = new THREE.DirectionalLight(0xfff1e0, .9); back.position.set(-200, 250, -500); scene.add(back);
scene.add(new THREE.HemisphereLight(0xffffff, 0xd8c8b0, .5));
const root = new THREE.Group(); root.rotation.x = -Math.PI / 2; scene.add(root);   // 设计坐标 z 向上 → three y 向上
const ground = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), new THREE.ShadowMaterial({ opacity: .18 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -10; ground.receiveShadow = true; scene.add(ground);
const loader = new STLLoader();
const hide = VIEW === 'inside' ? ['roof', 'ear_left', 'ear_right', 'calyx', 'bay_lid'] : [];
for (const [name, b64] of Object.entries(PARTS)) {
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
  if (hide.includes(name)) continue;
  const g = toCreasedNormals(loader.parse(bin), Math.PI / 6);
  const key = name.startsWith('paw') ? 'paw' : name;
  const mat = new THREE.MeshPhysicalMaterial({ color: (/*COLORS*/{})[key] || '#e8553f', roughness: .55, clearcoat: .25, clearcoatRoughness: .4 });
  const m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true;
  root.add(m);
}
// 屏幕：画一张界面贴在窗后
{
  const c = document.createElement('canvas'); c.width = 640; c.height = 480; const g = c.getContext('2d');
  // 默认界面：一双眼睛（以后按状态换表情；按翻页键看数据）
  g.fillStyle = '#20303a'; g.fillRect(0, 0, 640, 480);
  for (const ex of [195, 445]) {
    g.fillStyle = '#fdf8ee'; g.beginPath(); g.ellipse(ex, 235, 92, 120, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#2a1d18'; g.beginPath(); g.ellipse(ex + 8, 255, 62, 80, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#ffffff'; g.beginPath(); g.arc(ex + 30, 215, 22, 0, Math.PI * 2); g.fill();
    g.beginPath(); g.arc(ex - 8, 290, 9, 0, Math.PI * 2); g.fill();
  }
  g.fillStyle = 'rgba(255,140,140,.45)';
  for (const ex of [95, 545]) { g.beginPath(); g.ellipse(ex, 400, 50, 24, 0, 0, Math.PI * 2); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Mesh(new THREE.PlaneGeometry(50.66, 38.42), new THREE.MeshStandardMaterial({ map: t, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: .55 }));
  s.rotation.x = Math.PI / 2; s.position.set(60, 2.6, 79.36); root.add(s);
}
// 按键帽（浅黄，车灯）
for (const [x, d, col] of [[22, 11.8, '#fff6c8'], [60, 11.8, '#ffd35a'], [98, 11.8, '#fff6c8']]) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(d / 2, d / 2, 4, 40), new THREE.MeshPhysicalMaterial({ color: col, roughness: .3, clearcoat: .8, emissive: col, emissiveIntensity: .15 }));
  m.position.set(x, 0.5, 45); root.add(m);
}
if (VIEW === 'inside') {
  const pal = ['#4f8edc', '#7fb3ff', '#9e9e9e', '#333', '#2f8f83', '#6c757d', '#3355ff', '#ff9f43', '#ffe08a', '#ffe08a', '#ffe08a'];
  let i = 0;
  for (const [n, b] of Object.entries(DUMMIES)) {
    const [x0, y0, z0, x1, y1, z1] = b;
    const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), new THREE.MeshStandardMaterial({ color: pal[i++ % pal.length], transparent: true, opacity: .85 }));
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); m.castShadow = true; root.add(m);
  }
}
const cams = {
  front: [[270, 230, 310], [58, 68, -100]],
  rear: [[320, 220, -500], [62, 68, -110]],
  inside: [[240, 400, -330], [60, 40, -100]],
};
const [p, t] = cams[VIEW] || cams.front;
const cam = new THREE.PerspectiveCamera(30, W / H, 1, 3000); cam.position.set(...p); cam.lookAt(...t);
r.render(scene, cam);
document.title = 'done';
</script></body></html>
"""


def main():
    parts = {}
    for f in sorted(OUT.glob("*.stl")):
        parts[f.stem] = base64.b64encode(f.read_bytes()).decode()
    info = json.loads((OUT / "info.json").read_text(encoding="utf-8"))
    html = (TPL.replace("/*PARTS*/{}", json.dumps(parts))
            .replace("/*DUMMIES*/{}", json.dumps(info["内部零件占位（xmin,ymin,zmin,xmax,ymax,zmax）"], ensure_ascii=False))
            .replace("(/*COLORS*/{})", json.dumps(COLORS)))
    page = OUT / "render.html"
    page.write_text(html, encoding="utf-8", newline="\n")
    print(f"写出 {page.relative_to(ROOT)}")
    for view in ("front", "rear", "inside"):
        png = ROOT / f"docs/bus_{view}.png"
        png.unlink(missing_ok=True)
        subprocess.run([str(EDGE), "--headless", "--hide-scrollbars", f"--user-data-dir={pathlib.Path(tempfile.mkdtemp(prefix='aiplant-edge-'))}",  # 单独的配置：人的 Edge 开着时截图不会悄悄失败
                         "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                        "--virtual-time-budget=60000", f"--window-size={W},{H}", f"--screenshot={png}", page.as_uri() + "#" + view],
                       check=True, timeout=300, capture_output=True)
        for _ in range(120):               # Edge 有时把截图交给后台进程做，命令先返回：等文件出来
            if png.exists() and png.stat().st_size > 0:
                break
            time.sleep(1)
        if not png.exists():
            raise SystemExit(f"❌ {png.name} 没生成（Edge 截图失败）")
        print(f"写出 {png.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
