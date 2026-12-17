// PCB 第 2 步：自动布线（嘉立创EDA 极速引擎，作业模式），地网络整面铺在底层
// DATA = { pcbUuid, copper: { tracks: [{net, layer, w, pts}], vias: [{net, x, y, hole, dia}] }, keepouts: [[x0,y0,x1,y1]] }（单位 mil）
// keepouts：ESP32 开发板 PCB 天线下面，两层都禁止布线和铺铜
// 先清掉旧走线，画好锁定的大电流铜（hardware/circuit/pcb.py 的 power_copper），再让自动布线保留它们、布其余网络
// 线宽（mil）：12V、PTC、加热垫这几条大电流 80mil（2mm）；5V 和其余负载回路 40mil；3V3 24mil；信号 12mil
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
await eda.pcb_Document.clearRouting?.();
// 上次手画的大电流铜是锁定的，锁定的图元删不掉：逐个先解锁再删，重复到删干净
for (let pass = 0; pass < 5; pass++) {
  for (const cls of [eda.pcb_PrimitiveLine, eda.pcb_PrimitiveVia, eda.pcb_PrimitiveRegion]) {
    for (const o of ((await cls.getAll?.()) ?? []).filter(Boolean)) {
      const id = o.getState_PrimitiveId();
      try { if (o.getState_PrimitiveLock?.()) await cls.modify(id, { primitiveLock: false }); } catch (e) { /* 区域可能没有锁定属性 */ }
      try { await cls.delete(id); } catch (e) { /* 下一轮再试 */ }
    }
  }
  if (!(await eda.pcb_PrimitiveLine.getAll()).length && !(await eda.pcb_PrimitiveVia.getAll()).length) break;
}
const left = (await eda.pcb_PrimitiveLine.getAll()).length + (await eda.pcb_PrimitiveVia.getAll()).length;
if (left) throw new Error(`还有 ${left} 条旧走线 / 过孔删不掉`);
for (const p of await eda.pcb_PrimitivePour.getAll()) await eda.pcb_PrimitivePour.delete(p.getState_PrimitiveId());
let regions = 0;
for (const [x0, y0, x1, y1] of DATA.keepouts ?? []) {
  const poly = eda.pcb_MathPolygon.createPolygon(['R', x0, y1, x1 - x0, y1 - y0, 0, 0]);
  if (await eda.pcb_PrimitiveRegion.create(12, poly, [5, 7], '天线禁布区', 10, true)) regions++;
}
let drawn = 0;
for (const t of DATA.copper.tracks) {
  for (let i = 0; i + 1 < t.pts.length; i++) {
    const [a, b] = [t.pts[i], t.pts[i + 1]];
    if (await eda.pcb_PrimitiveLine.create(t.net, t.layer, a[0], a[1], b[0], b[1], t.w, true)) drawn++;
  }
}
for (const v of DATA.copper.vias) {
  if (await eda.pcb_PrimitiveVia.create(v.net, v.x, v.y, v.hole, v.dia, undefined, null, null, true)) drawn++;
}
const classes = [
  // neck：在 2.5mm 间距的 XH 插座焊盘之间允许缩到 10mil，否则宽线会直接压到相邻焊盘上（DRC 报 0mil 间距）
  { name: 'HI', nets: ['12V', 'PTC_LS', 'HEAT_LS'], width: 80, neck: 10, priority: 40 },
  { name: 'LOAD', nets: ['5V', '*_LS'], width: 40, neck: 10, priority: 30 },
  { name: 'P3V3', nets: ['3V3'], width: 24, neck: 10, priority: 20 },
  { name: 'SIG', nets: ['*'], width: 12, neck: 10, priority: 10 },
];
const job = await eda.pcb_Document.startAutoRouting({
  optimization: 2,                 // ULTRA_FAST：只有它认 engineConfig 里的线宽
  existingPrimitiveMode: 'keep',
  engineConfig: {
    layers: [{ id: 1 }, { id: 2 }],
    classes,
    pours: [{ layer: 2, net: 'GND' }, { layer: 1, net: 'GND' }],
    keepExisting: true,
    // 过孔 0.81 / 0.3mm（2oz 焊环 ≥ 0.254mm，2026-12-17）；单位 mil
    rules: { clearance: 10, padClearance: 10, edge: 25, via: { d: 31.89, h: 11.81 } },
  },
});
const sleep = ms => new Promise(r => setTimeout(r, ms));
let st = null;
const t0 = Date.now();
for (;;) {
  st = await eda.pcb_Document.getAutoJobStatus(job.jobId);
  if (!st || ['completed', 'failed', 'cancelled', 'canceled', 'error'].includes(st.state ?? st.status)) break;
  if (Date.now() - t0 > 540000) break;
  await sleep(3000);
}
const log = await eda.pcb_Document.getAutoJobLog?.(job.jobId);
await eda.pcb_Document.save?.();
return { regions, drawn, jobId: job.jobId, status: st, seconds: Math.round((Date.now() - t0) / 1000),
         log: JSON.stringify(log ?? null).slice(-4000) };
