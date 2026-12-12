// 第 2 步：按 hardware/circuit/schematic.json 画一页（功能块版面）
// DATA = { projectId, schematicName, pageName, page: { parts, wires, flags, labels, rects, texts } }
// - 器件按给定坐标 / 角度 / 镜像放置，放完核对每个引脚的实际坐标和版面计算的一样（不一样就停）
// - 导线带网络名（块内没有标签的网络也有名字，导出网表才能逐个网络对比）
// - 电源 / 地用电源符号，离开功能块的信号用网络标签；每个功能块一个框和标题
const id = { projectId: DATA.projectId, schematicName: DATA.schematicName, pageName: DATA.pageName };
const P = DATA.page;
const ok = (r, what) => { if (!r || !r.ok) throw new Error(`${what}: ${r?.error?.code} ${r?.error?.message}`); return r.value; };
const devCache = {};
const mismatch = [];
for (const c of P.parts) {
  if (!devCache[c.lcsc]) {
    const d = await eda.lib_Device.getByLcscIds(c.lcsc);
    const dev = Array.isArray(d) ? d[0] : d;
    if (!dev) throw new Error(`${c.ref}: 嘉立创库里找不到 ${c.lcsc}`);
    devCache[c.lcsc] = dev;
  }
  const dev = devCache[c.lcsc];
  const v = ok(await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: dev.libraryUuid, name: dev.name,
    x: c.x, y: c.y, rotation: c.rot, mirror: c.mirror, designator: c.ref }), `${c.ref} add`);
  const primitiveId = v?.primitiveId ?? v?.id ?? v;
  const pins = ok(await eda.sch_SourcePin.getGeometry({ ...id, primitiveId }), `${c.ref} geom`);
  for (const p of pins) {
    const want = c.pins[p.pinNumber];
    if (!want || Math.abs(want[0] - p.x) > 0.01 || Math.abs(want[1] - p.y) > 0.01) {
      mismatch.push(`${c.ref}.${p.pinNumber} 实际 (${p.x},${p.y}) 版面 ${JSON.stringify(want)}`);
    }
    if (c.nc.includes(p.pinNumber)) {
      ok(await eda.sch_SourcePin.setNoConnect({ ...id, primitiveId, pinId: p.pinId, noConnect: true }), `${c.ref}.${p.pinNumber} NC`);
    }
  }
}
if (mismatch.length) throw new Error('引脚位置和版面不一致：' + mismatch.slice(0, 10).join('；'));
for (const w of (DATA.skipWires ? [] : P.wires)) {   // 云端工程：导线改由 05_canvas_wires.js 在画布上画（源数据导线存不到云端）
  // 源数据接口按网络名把导线连起来（不按端点重合），所以每段导线都要带网络名；显示出来的名字在 03_check.js 里隐藏
  ok(await eda.sch_SourcePrimitiveWire.add({ ...id, line: w.pts, net: w.net }), `wire ${w.net}`);
}
for (const f of P.flags) {
  ok(await eda.sch_SourcePrimitiveComponent.addNetFlag({ ...id, type: f.type, net: f.net, x: f.x, y: f.y, rotation: f.rot }), `flag ${f.net}`);
}
for (const l of P.labels) {
  ok(await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...id, net: l.net, x: l.x, y: l.y, rotation: 0 }), `label ${l.net}`);
}
for (const r of P.rects) {
  ok(await eda.sch_SourcePrimitiveRectangle.add({ ...id, x: r.x, y: r.y, width: r.w, height: r.h }), 'rect');
}
for (const t of P.texts) {
  ok(await eda.sch_SourcePrimitiveText.add({ ...id, text: t.text, x: t.x, y: t.y }), 'text');
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: DATA.projectId });
return { page: DATA.pageName, parts: P.parts.length, wires: P.wires.length, flags: P.flags.length,
         labels: P.labels.length, persisted };
