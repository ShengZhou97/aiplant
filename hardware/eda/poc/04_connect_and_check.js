// 步骤 4：按“连接表”给引脚画带网络名的短导线（同名网络即连通），
// 然后等画布重建，读网表、跑 DRC、导出 BOM
const { projectId, schematicName, pageName, pageUuid, connections } = __CLI__.args;
const id = { projectId, schematicName, pageName };
const STUB = 20;
const dir = { left: [-1, 0], right: [1, 0], top: [0, -1], bottom: [0, 1] };
const geomCache = {};
const wires = [];
for (const c of connections) {
  if (!geomCache[c.primitiveId]) {
    const g = await eda.sch_SourcePin.getGeometry({ ...id, primitiveId: c.primitiveId });
    if (!g.ok) throw new Error(`geom: ${g.error.code}`);
    geomCache[c.primitiveId] = g.value;
  }
  const pin = geomCache[c.primitiveId].find(p => p.pinNumber === c.pin);
  if (!pin) throw new Error(`pin ${c.pin} not found on ${c.primitiveId}`);
  // 注：这是 2026-12-08 实测时运行的原版写法，引出方向的计算比较绕；
  // 实测发现 y 轴向上为正（Q1 的 top 引脚 y 值大于本体 maxY），后续应改为按“引脚相对本体中心的方向”计算
  const [dx, dy] = dir[pin.side] ?? [0, 0];
  const line = [[pin.x, pin.y], [pin.x + dx * STUB, pin.y + dy * STUB * (pin.y < pin.bodyBBox?.minY || pin.y > pin.bodyBBox?.maxY ? Math.sign(pin.y - (pin.bodyBBox.minY + pin.bodyBBox.maxY) / 2) * dy : 1)]];
  const r = await eda.sch_SourcePrimitiveWire.add({ ...id, line, net: c.net });
  if (!r.ok) throw new Error(`wire ${c.net}: ${r.error.code} ${r.error.message}`);
  wires.push({ ...c, side: pin.side, line });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId });

// 画布相关检查需要原理图编辑器处于激活状态
const tabId = await eda.dmt_EditorControl.openDocument(pageUuid);
const ready = await eda.dmt_EditorControl.waitForDocumentReady(tabId);
const consistent = await eda.sch_Document.waitForAllDocsConsistent({ timeoutMs: 60000 });

const netlistProtel = await eda.sch_Netlist.getNetlist('Protel2');
const drc = await eda.sch_Drc.check(true, false, true);

const toText = async (f) => f ? await f.text() : null;
const bom = await toText(await eda.sch_ManufactureData.getBomFile('aiplant-poc-bom', 'csv'));
const saved = await eda.sch_Document.save?.();
return { wires: wires.length, persisted, ready, consistent, saved, drc, netlistProtel, bom };
