// 第 2 步：放一页的器件；每个接网络的引脚画一段短导线 + 网络标签（同名网络即连通），不接的引脚标 No-Connect
// DATA = { projectId, schematicName, pageName, comps: [{ref, lcsc, x, y, pins:{号:网络}, nc:[号]}] }
const id = { projectId: DATA.projectId, schematicName: DATA.schematicName, pageName: DATA.pageName };
const STUB = 20;
const devCache = {};
const placed = [];
for (const c of DATA.comps) {
  if (!devCache[c.lcsc]) {
    const d = await eda.lib_Device.getByLcscIds(c.lcsc);
    const dev = Array.isArray(d) ? d[0] : d;
    if (!dev) throw new Error(`${c.ref}: 嘉立创库里找不到 ${c.lcsc}`);
    devCache[c.lcsc] = dev;
  }
  const dev = devCache[c.lcsc];
  const r = await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: dev.libraryUuid, name: dev.name, x: c.x, y: c.y, designator: c.ref });
  if (!r.ok) throw new Error(`${c.ref} add: ${r.error.code} ${r.error.message}`);
  const primitiveId = r.value?.primitiveId ?? r.value?.id ?? r.value;
  const g = await eda.sch_SourcePin.getGeometry({ ...id, primitiveId });
  if (!g.ok) throw new Error(`${c.ref} geom: ${g.error.code} ${g.error.message}`);
  const pins = g.value;
  const missing = [...Object.keys(c.pins), ...c.nc].filter(n => !pins.some(p => p.pinNumber === n));
  if (missing.length) throw new Error(`${c.ref}（${c.lcsc}）没有引脚 ${missing.join(',')}`);
  const unassigned = pins.filter(p => !(p.pinNumber in c.pins) && !c.nc.includes(p.pinNumber)).map(p => p.pinNumber);
  if (unassigned.length) throw new Error(`${c.ref} 引脚 ${unassigned.join(',')} 既没接网络也没标不连接`);
  for (const p of pins) {
    const net = c.pins[p.pinNumber];
    if (net === undefined) {
      const n = await eda.sch_SourcePin.setNoConnect({ ...id, primitiveId, pinId: p.pinId, noConnect: true });
      if (!n.ok) throw new Error(`${c.ref}.${p.pinNumber} NC: ${n.error.code} ${n.error.message}`);
      continue;
    }
    // 引出方向：从本体中心指向引脚的那个方向（y 轴向上为正）
    const b = p.bodyBBox;
    const dx = p.x - (b.minX + b.maxX) / 2, dy = p.y - (b.minY + b.maxY) / 2;
    const [ux, uy] = Math.abs(dx) >= Math.abs(dy) ? [Math.sign(dx) || 1, 0] : [0, Math.sign(dy) || 1];
    // 标签文字总是水平、从锚点向右写：左侧引脚的导线要比文字长，文字才不会压到引脚号上
    const len = ux === -1 ? Math.max(STUB, Math.ceil((10 + 4.6 * net.length) / 10) * 10) : STUB;   // 取 10 的整数倍，端点落在格点上
    const end = [p.x + ux * len, p.y + uy * len];
    const w = await eda.sch_SourcePrimitiveWire.add({ ...id, line: [[p.x, p.y], end], net });
    if (!w.ok) throw new Error(`${c.ref}.${p.pinNumber} wire: ${w.error.code} ${w.error.message}`);
    const l = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ ...id, net, x: end[0], y: end[1], rotation: 0 });
    if (!l.ok) throw new Error(`${c.ref}.${p.pinNumber} label: ${l.error.code} ${l.error.message}`);
  }
  placed.push({ ref: c.ref, primitiveId, pins: pins.length });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: DATA.projectId });
return { page: DATA.pageName, placed: placed.length, persisted };
