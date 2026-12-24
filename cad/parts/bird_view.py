"""小鸟透视图：外壳 + 里面的开发板、摄像头、排线、喇叭 → docs/bird_view.html（可以转、透明、拆开）和 docs/bird_xray.png。

用法：先跑 cad/parts/bird.py，再 .venv/Scripts/python.exe -X utf8 cad/parts/bird_view.py
板子上的元件按官方尺寸图和人拍的照片画，只为看位置，不用来打印。
"""
import base64, json, math, pathlib, subprocess, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import cadquery as cq
import bird as B
from bird import blk, cyl, cam_local

ROOT = B.ROOT
Y, Z0 = B.B_Y, B.B_Z0


def fpc():
    """排线：直一段硬的，再弯 55° 接到模组下边。"""
    t = math.radians(B.CAM_TILT); R = B.FPC_FLEX / t
    y0, z0 = Y + B.FPC_H, B.FPC_OUT_Z + B.FPC_STIFF
    p = [(y0 + R * (1 - math.cos(a)), z0 + R * math.sin(a)) for a in [t * i / 16 for i in range(17)]]
    n = [(math.cos(a), -math.sin(a)) for a in [t * i / 16 for i in range(17)]]
    q = [(a + 0.25 * u, z + 0.25 * v) for (a, z), (u, v) in zip(p, n)]
    return cq.Workplane("YZ").polyline(p + q[::-1]).close().extrude(6.6).translate((-3.3, 0, 0))


def inside():
    b = Y - 1.6
    pcb = blk(-18.5, 18.5, b, Y, Z0, Z0 + 37).edges("|Y").fillet(2.25)
    for sx in (-1, 1):
        for sz in (-1, 1):
            pcb = pcb.cut(cyl((sx * B.HOLE, b - 1, B.B_ZC + sz * B.HOLE), (0, 1, 0), 2.6, 5))
    met = blk(-7.7, 8.2, Y, Y + 2, Z0 + 19, Z0 + 34.4)
    met = met.union(blk(-4.5, 4.5, b - 3.2, b, Z0 - 1.5, Z0 + 5.8))                                   # USB-C
    for s in (-1, 1):
        met = met.union(blk(s * 17 - 1.4, s * 17 + 1.4, Y, Y + 1, Z0 + 18.3, Z0 + 22))                # 麦克风
    white = blk(-8, 8, Y, Y + 2, Z0 + 9.5, Z0 + 13.3)                                                 # 排线座
    for z in (24.5, 14.5):
        white = white.union(blk(12.5, 18.3, b - 4.5, b, Z0 + z, Z0 + z + 7.5))                       # SPK / BAT
    for s in (-1, 1):
        white = white.union(blk(s * 11.1 - 2, s * 11.1 + 2, Y, Y + 2, Z0 + 0.4, Z0 + 3.4))
    chips = blk(-4, 3.5, b - 0.9, b, Z0 + 21, Z0 + 28.5).union(blk(-11.5, -6.5, b - 1.5, b, Z0 + 25, Z0 + 31))
    chips = chips.union(blk(-6.5, 6.5, Y + 0.6, Y + 1.8, B.FPC_OUT_Z, B.FPC_OUT_Z + B.FPC_STIFF))
    w = B.CAM_W / 2
    cam = cam_local(blk(-w, w, 0, B.CAM_BASE, -w, w).union(cyl((0, 0, 0), (0, 1, 0), B.CAM_BARREL, B.CAM_L).edges().fillet(0.3)))
    lens = cam_local(cyl((0, B.CAM_L - 0.6, 0), (0, 1, 0), 4.0, 0.8).edges(">Y").fillet(0.3))
    z = B.SPK_ZC
    spk = blk(-12.5, 12.5, B.SPK_Y0 - 5, B.SPK_Y0, z - 12.5, z + 12.5).edges("|Y").fillet(1.5)
    cone = cyl((0, B.SPK_Y0 - 5.2, z), (0, 1, 0), 20, 0.4)
    scr = None
    for sx in (-1, 1):
        for sz in (-1, 1):
            c = (sx * B.HOLE, b, B.B_ZC + sz * B.HOLE)
            s = cyl(c, (0, 1, 0), 1.9, 8).union(cyl((c[0], b - 1.3, c[2]), (0, 1, 0), 3.6, 1.3))
            scr = s if scr is None else scr.union(s)
    return {"板子": (pcb, "#16324a"), "金属件": (met, "#c9ccd1"), "插座": (white, "#f3f0e6"), "芯片": (chips, "#1b1b1d"),
            "摄像头": (cam, "#17181b"), "镜头玻璃": (lens, "#5b7fd6"), "排线": (fpc(), "#e59a1c"),
            "喇叭": (spk, "#2b2d31"), "喇叭纸盆": (cone, "#7b8088"), "螺丝": (scr, "#a9adb3")}


HTML = r"""<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小鸟里面</title>
<style>html,body{margin:0;height:100%;overflow:hidden;background:#f3ede2;font:15px "Microsoft YaHei",sans-serif;color:#3a2b20}
#ui{position:fixed;left:16px;top:14px;background:#fffaf0e8;border-radius:14px;padding:12px 16px;box-shadow:0 2px 12px #0002;max-width:290px}
h1{font-size:18px;margin:0 0 8px}button{font:inherit;border:0;border-radius:9px;padding:7px 11px;margin:3px 3px 3px 0;background:#eadfcb;color:inherit;cursor:pointer}
button:focus-visible{outline:2px solid #b3261e}label{display:block;margin-top:8px}input{width:100%;accent-color:#d7332b}
#k span{display:inline-block;margin:2px 10px 0 0;font-size:13px}#k i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;border:1px solid #0003}</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script></head><body>
<div id="ui"><h1>小鸟里面</h1><div>按住拖动可以转，滚轮放大</div>
<div style="margin-top:8px"><button data-v="front">胸口</button><button data-v="side">侧面</button><button data-v="back">背后</button></div>
<label>外壳深浅（左 = 看不见） <input id="op" type="range" min="0" max="100" value="11"></label>
<label>拆开 <input id="ex" type="range" min="0" max="100" value="0"></label><div id="k" style="margin-top:8px"></div></div>
<script type="module">
import * as T from 'three';import{STLLoader}from'three/addons/loaders/STLLoader.js';import{OrbitControls}from'three/addons/controls/OrbitControls.js';
import{RoomEnvironment}from'three/addons/environments/RoomEnvironment.js';import{toCreasedNormals}from'three/addons/utils/BufferGeometryUtils.js';
const D=/*DATA*/[];
const r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setPixelRatio(Math.min(devicePixelRatio,2));r.toneMapping=T.ACESFilmicToneMapping;document.body.appendChild(r.domElement);
const s=new T.Scene();s.background=new T.Color('#f3ede2');s.environment=new T.PMREMGenerator(r).fromScene(new RoomEnvironment(),.04).texture;
const L=new T.DirectionalLight(0xffffff,1.4);L.position.set(150,300,-200);s.add(L);
const g=new T.Group();g.rotation.x=-Math.PI/2;s.add(g);const M=[],ld=new STLLoader();
for(const p of D){const geo=toCreasedNormals(ld.parse(Uint8Array.from(atob(p.b),c=>c.charCodeAt(0)).buffer),Math.PI/6);
 const m=new T.Mesh(geo,new T.MeshPhysicalMaterial({color:p.c,roughness:p.n==='镜头玻璃'?.05:.5,metalness:['金属件','螺丝'].includes(p.n)?.7:0,transparent:!!p.shell,side:p.shell?T.DoubleSide:T.FrontSide}));
 m.renderOrder=p.shell?2:1;g.add(m);M.push([m,p]);}
const cam=new T.PerspectiveCamera(30,1,1,2000),o=new OrbitControls(cam,r.domElement);o.enableDamping=true;o.target.set(0,30,0);
const V={front:[95,45,-170],side:[205,45,-15],back:[95,70,185]};
const op=document.getElementById('op'),ex=document.getElementById('ex');
function upd(){for(const[m,p]of M){if(p.shell){const a=op.value/100;m.material.opacity=a;m.material.depthWrite=a>.95;m.visible=a>.01}m.position.y=p.e*ex.value/100;}}
op.oninput=ex.oninput=upd;document.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>cam.position.set(...V[b.dataset.v]));
const h=new URLSearchParams(location.hash.slice(1));if(h.has('ex'))ex.value=h.get('ex');if(h.has('op'))op.value=h.get('op');cam.position.set(...(V[h.get('v')]||V.front));
document.getElementById('k').innerHTML=[['开发板','#16324a'],['摄像头','#17181b'],['排线','#e59a1c'],['摄像头支架','#e9e2d0'],['喇叭','#7b8088']].map(a=>`<span><i style="background:${a[1]}"></i>${a[0]}</span>`).join('');
function size(){r.setSize(innerWidth,innerHeight);cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix()}onresize=size;size();upd();
r.setAnimationLoop(()=>{o.update();r.render(s,cam)});
</script></body></html>"""


def main():
    data = []
    red = "#d7332b"
    for n, c, e in [("bird_front", red, 38), ("bird_back", red, -45), ("beak", "#ef7d2d", 38), ("eye_left", "#1d1a18", 38),
                    ("eye_right", "#1d1a18", 38), ("crest", "#3f8f3a", 0)]:
        data.append(dict(n=n, c=c, e=e, shell=1, b=base64.b64encode((B.OUT / f"{n}.stl").read_bytes()).decode()))
    data.append(dict(n="支架", c="#e9e2d0", e=14, b=base64.b64encode((B.OUT / "cam_clip.stl").read_bytes()).decode()))
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bird-view-"))
    for n, (w, c) in inside().items():
        f = tmp / f"{len(data)}.stl"
        cq.exporters.export(w, str(f), tolerance=0.05, angularTolerance=0.2)
        e = 14 if n in ("摄像头", "镜头玻璃") else -20 if n.startswith("喇叭") else 7 if n == "排线" else -8 if n == "螺丝" else 0
        data.append(dict(n=n, c=c, e=e, b=base64.b64encode(f.read_bytes()).decode()))
    page = ROOT / "docs/bird_view.html"
    page.write_text(HTML.replace("/*DATA*/[]", json.dumps(data, ensure_ascii=False)), encoding="utf-8", newline="\n")
    print("写出", page.relative_to(ROOT), f"{page.stat().st_size / 1e6:.1f} MB")
    edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    ps = []
    for name, h in (("bird_xray", "v=front"), ("bird_xray_side", "v=side"), ("bird_explode", "v=side&ex=100&op=100")):
        png = ROOT / f"docs/{name}.png"
        png.unlink(missing_ok=True)
        ps.append((png, subprocess.Popen([edge, "--headless", "--hide-scrollbars", f"--user-data-dir={tempfile.mkdtemp(prefix='aiplant-edge-')}", "--use-angle=swiftshader",
                  "--enable-unsafe-swiftshader", "--virtual-time-budget=15000", "--window-size=1300,900", f"--screenshot={png}", page.as_uri() + "#" + h],
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
    end = time.time() + 70
    while time.time() < end and not all(p.exists() and p.stat().st_size for p, _ in ps):
        time.sleep(1)
    for p, _ in ps:
        print("写出" if p.exists() else "❌ 没生成", p.name)


if __name__ == "__main__":
    main()
