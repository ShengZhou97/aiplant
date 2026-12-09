// 打开 PCB，从同一块板子的原理图导入变更（force：不弹窗、全量导入、等导入完成）
// DATA = { pcbUuid }
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const imported = await eda.pcb_Document.importChanges(undefined, true);
const comps = await eda.pcb_PrimitiveComponent.getAll();
return { imported, components: comps.length };
