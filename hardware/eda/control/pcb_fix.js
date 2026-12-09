// PCB 第 2b 步：极速引擎偶尔把线压到相邻焊盘上（2.5mm 间距的 XH 插座附近）。
// 跑 DRC，删掉有间距错误的走线，再用常规引擎（遵守 DRC 间距）只重布这些网络
// DATA = { pcbUuid }
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const drc = await eda.pcb_Drc.check(true, false, true);
const items = [];
const walk = n => { if (Array.isArray(n)) n.forEach(walk); else if (n?.list) walk(n.list); else if (n) items.push(n); };
walk(drc);
const ids = new Set();
for (const d of items) {
  if (d.errorType !== 'Clearance Error') continue;
  for (const id of d.objs ?? []) ids.add(id);
}
const nets = new Set();
let removed = 0;
for (const id of ids) {
  const l = await eda.pcb_PrimitiveLine.get(id);
  if (!l || l.getState_PrimitiveLock?.()) continue;      // 手画的大电流铜是锁定的，不删
  nets.add(l.getState_Net());
  await eda.pcb_PrimitiveLine.delete(id);
  removed++;
}
let result = null;
if (nets.size) {
  result = await eda.pcb_Document.autoRouting({ RoutingNets: [...nets], optimization: 1, existingPrimitiveMode: 'keep' });
}
await eda.pcb_Document.save?.();
return { clearanceItems: items.length, removed, nets: [...nets], result };
