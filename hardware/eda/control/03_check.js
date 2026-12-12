// 第 3 步：等画布重建，读网表（Protel2）、跑 DRC、导出 BOM、保存
// DATA = { projectId, pages: [{name, uuid}], labels: { 页名: [[x, y], ...] } }
// 每段导线都带网络名，嘉立创EDA 会把名字写在导线中点上，满图都是 12V / GND；
// 这里把不在网络标签位置上的导线名隐藏（只改显示，不改连接）
const hidden = {};
for (const p of DATA.pages) {
  const tab = await eda.dmt_EditorControl.openDocument(p.uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab);
  const keep = new Set((DATA.labels?.[p.name] ?? []).map(([x, y]) => `${x},${y}`));
  let n = 0;
  // 画布上导线名是挂在导线下的 Name 属性（文件里叫 NET）；网络标签也是，但它在标签坐标上
  const attrs = [];
  for (const w of await eda.sch_PrimitiveWire.getAllPrimitiveId()) {
    const as = await eda.sch_PrimitiveAttribute.get(await eda.sch_PrimitiveAttribute.getAllPrimitiveId(w));
    attrs.push(...(Array.isArray(as) ? as : [as]));
  }
  for (const a of attrs) {
    if (!a || a.getState_Key() !== 'Name' || !a.getState_ValueVisible()) continue;
    if (keep.has(`${a.getState_X()},${a.getState_Y()}`)) continue;
    await eda.sch_PrimitiveAttribute.modify(a.getState_PrimitiveId(), { valueVisible: false });
    n++;
  }
  if (n) await eda.sch_Document.save?.();
  hidden[p.name] = n;
}
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 120000 });
const netlist = await eda.sch_Netlist.getNetlist('Protel2');
const drc = await eda.sch_Drc.check(true, false, true);
// EDA 的 BOM 导出在“删掉旧原理图再新建”的工程里会报内部错误（读不到 uuid）；
// 采购用的 BOM 由 tools/purchase.py 生成，这里导不出来只记下错误，不算失败
let bom = null, bomError = null;
try {
  const f = await eda.sch_ManufactureData.getBomFile('aiplant-control-bom', 'csv');
  bom = f ? await f.text() : null;
} catch (e) { bomError = String(e).slice(0, 200); }
// 在线模式：每页都打开再保存一次（2026-12-12 发现只存当前页时，窗口关掉后云端工程是空的）
const saved = {};
for (const p of DATA.pages) {
  const tab = await eda.dmt_EditorControl.openDocument(p.uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab);
  saved[p.name] = await eda.sch_Document.save?.();
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: DATA.projectId });
return { hidden, consistent, drc, netlist, bom, bomError, saved, persisted };
