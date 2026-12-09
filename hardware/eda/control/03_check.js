// 第 3 步：等画布重建，读网表（Protel2）、跑 DRC、导出 BOM、保存
// DATA = { projectId, pages: [{name, uuid}] }
for (const p of DATA.pages) {
  const tab = await eda.dmt_EditorControl.openDocument(p.uuid);
  await eda.dmt_EditorControl.waitForDocumentReady(tab);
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
const saved = await eda.sch_Document.save?.();
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId: DATA.projectId });
return { consistent, drc, netlist, bom, bomError, saved, persisted };
