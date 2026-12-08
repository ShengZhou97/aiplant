// 步骤 3：用 Source API 放置器件，并读取引脚几何
const { projectId, schematicName, pageName, lib, parts } = __CLI__.args;
const id = { projectId, schematicName, pageName };
const placed = [];
for (const p of parts) {
  const r = await eda.sch_SourcePrimitiveComponent.add({ ...id, libraryUuid: lib, name: p.name, x: p.x, y: p.y, designator: p.designator });
  if (!r.ok) throw new Error(`add ${p.name}: ${r.error.code} ${r.error.message}`);
  const primitiveId = r.value?.primitiveId ?? r.value?.id ?? r.value;
  const g = await eda.sch_SourcePin.getGeometry({ ...id, primitiveId });
  if (!g.ok) throw new Error(`geom ${p.name}: ${g.error.code} ${g.error.message}`);
  placed.push({ designator: p.designator, primitiveId, addValue: r.value, pins: g.value });
}
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId });
return { placed, persisted };
