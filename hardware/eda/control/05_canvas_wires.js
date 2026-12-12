// 在线模式补画导线（2026-12-12 加）：云端工程里用源数据接口 sch_SourcePrimitiveWire.add 画的导线不会存到云端
// （器件、电源符号存上了，导线全丢），所以改用画布接口 sch_PrimitiveWire.create 在打开的图页上画，再逐页保存。
// DATA = { page: {uuid, name}, wires: [{net, pts: [[x,y],...]}], labels: [[x,y],...] }
// 导线名只是显示，连接看端点；画完把不在网络标签位置上的导线名隐藏（和 03_check.js 一样）
const tab = await eda.dmt_EditorControl.openDocument(DATA.page.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const old = await eda.sch_PrimitiveWire.getAllPrimitiveId();
if (old.length) { await eda.sch_PrimitiveWire.delete(old); await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 }); }
const t0 = Date.now();
// 新建的图页偶尔还没准备好，第一次画会整页 create failed：等画布一致后把失败的再画，最多 3 轮
let todo = DATA.wires, failed = [];
for (let round = 0; round < 3 && todo.length; round++) {
 if (round) await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });
 failed = [];
 for (const w of todo) {
  let r = null, err = '';
  try { r = await eda.sch_PrimitiveWire.create(w.pts.flat(), w.net); } catch (e) { err = String(e && e.message || e); }
  if (!r) failed.push({ net: w.net, pts: w.pts, err });
 }
 todo = DATA.wires.filter(w => failed.some(f => f.pts === w.pts));
}
const tCreate = Date.now() - t0;
await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 120000 });
const keep = new Set((DATA.labels ?? []).map(([x, y]) => `${x},${y}`));
let hidden = 0;
for (const id of await eda.sch_PrimitiveWire.getAllPrimitiveId()) {
  const as = await eda.sch_PrimitiveAttribute.get(await eda.sch_PrimitiveAttribute.getAllPrimitiveId(id));
  for (const a of Array.isArray(as) ? as : [as]) {
    if (!a || a.getState_Key() !== 'Name' || !a.getState_ValueVisible()) continue;
    if (keep.has(`${a.getState_X()},${a.getState_Y()}`)) continue;
    await eda.sch_PrimitiveAttribute.modify(a.getState_PrimitiveId(), { valueVisible: false });
    hidden++;
  }
}
const saved = await eda.sch_Document.save();
return { seconds: [Math.round(tCreate / 1000), Math.round((Date.now() - t0) / 1000)], page: DATA.page.name, wires: DATA.wires.length, onCanvas: (await eda.sch_PrimitiveWire.getAllPrimitiveId()).length, failed, hidden, saved };
