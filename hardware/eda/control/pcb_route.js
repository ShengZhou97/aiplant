// PCB 第 2 步：自动布线（嘉立创EDA 极速引擎，作业模式），地网络整面铺在底层
// DATA = { pcbUuid, copper: { tracks: [{net, layer, w, pts}], vias: [{net, x, y, hole, dia}] } }（单位 mil）
// 先清掉旧走线，画好锁定的大电流铜（hardware/circuit/pcb.py 的 power_copper），再让自动布线保留它们、布其余网络
// 线宽（mil）：12V、PTC、加热垫这几条大电流 80mil（2mm）；5V 和其余负载回路 40mil；3V3 24mil；信号 12mil
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
await eda.pcb_Document.clearRouting?.();
for (const l of await eda.pcb_PrimitiveLine.getAll()) await eda.pcb_PrimitiveLine.delete(l.getState_PrimitiveId());
for (const v of await eda.pcb_PrimitiveVia.getAll()) await eda.pcb_PrimitiveVia.delete(v.getState_PrimitiveId());
for (const p of await eda.pcb_PrimitivePour.getAll()) await eda.pcb_PrimitivePour.delete(p.getState_PrimitiveId());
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
    rules: { clearance: 10, padClearance: 10, edge: 25 },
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
return { drawn, jobId: job.jobId, status: st, seconds: Math.round((Date.now() - t0) / 1000),
         log: JSON.stringify(log ?? null).slice(-4000) };
