"""小鸟效果图：读 cad/out/bird/*.stl → cad/out/bird/render.html（three.js）→ docs/bird_*.png。

先运行 cad/parts/bird.py。截图方法同 bus_render.py（本机 Edge 无界面 + SwiftShader，three.js 从 jsDelivr 加载）。
三张图：back（人看到的背面：喇叭格栅和尾巴）、face（侧前方：眼睛、喙、胸口镜头）、inside（拆掉后半，彩色块是板子、喇叭、摄像头占位）。
"""
import base64
import json
import pathlib
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "cad/out/bird"
EDGE = pathlib.Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
W, H = 1400, 1100

COLORS = {"bird_front": "#f6c344", "bird_back": "#f6c344", "beak": "#ef7d2d", "eye": "#1d1a18",
          "crest": "#3f8f3a", "perch": "#8a5a3b", "cam_clip": "#e9e2d0"}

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
const VIEW = (location.hash || '#back').slice(1);
const W = innerWidth, H = innerHeight;
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
r.setSize(W, H); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.0;
document.body.appendChild(r.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color('#f3ede2');
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(250, 400, 300); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -150, right: 150, top: 150, bottom: -150, near: 1, far: 1500 });
scene.add(sun);
const back = new THREE.DirectionalLight(0xfff1e0, .9); back.position.set(-200, 250, -500); scene.add(back);
scene.add(new THREE.HemisphereLight(0xffffff, 0xd8c8b0, .5));
const root = new THREE.Group(); root.rotation.x = -Math.PI / 2; scene.add(root);   // 设计坐标 z 向上 → three y 向上
const ground = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), new THREE.ShadowMaterial({ opacity: .18 }));
ground.rotation.x = -Math.PI / 2; ground.position.y = -14; ground.receiveShadow = true; scene.add(ground);
const loader = new STLLoader();
const hide = VIEW === 'inside' ? ['bird_back'] : VIEW === 'cam' ? ['bird_back', 'bird_front', 'beak', 'eye_left', 'eye_right', 'crest', 'perch'] : [];
for (const [name, b64] of Object.entries(PARTS)) {
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
  if (hide.includes(name)) continue;
  const g = toCreasedNormals(loader.parse(bin), Math.PI / 6);
  const key = name.startsWith('eye') ? 'eye' : name;
  const mat = new THREE.MeshPhysicalMaterial({ color: (/*COLORS*/{})[key] || '#e8553f', roughness: .55, clearcoat: .25, clearcoatRoughness: .4 });
  const m = new THREE.Mesh(g, mat); m.castShadow = m.receiveShadow = true;
  root.add(m);
}
if (VIEW === 'inside' || VIEW === 'cam') {
  const pal = ['#4f8edc', '#7fb3ff', '#9e9e9e', '#333', '#2f8f83', '#6c757d', '#3355ff', '#ff9f43', '#ffe08a', '#ffe08a', '#ffe08a'];
  let i = 0;
  for (const [n, b] of Object.entries(DUMMIES)) {
    const [x0, y0, z0, x1, y1, z1] = b;
    const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), new THREE.MeshStandardMaterial({ color: pal[i++ % pal.length], transparent: true, opacity: .85 }));
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); m.castShadow = true; root.add(m);
  }
}
const cams = {
  back: [[95, 85, 190], [0, 26, 10]],
  face: [[160, 75, -110], [0, 26, 0]],
  inside: [[70, 70, 160], [0, 28, 0]],
  cam: [[70, 45, -75], [0, 30, -6]],
  front: [[25, 5, -190], [0, 26, 0]],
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
    for view in ("back", "face", "inside", "front", "cam"):
        png = ROOT / f"docs/bird_{view}.png"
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
