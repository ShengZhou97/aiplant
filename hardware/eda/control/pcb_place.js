// PCB 第 1 步：按 hardware/circuit/pcb.json 摆器件、画板框和安装孔
// DATA = { pcbUuid, layout: { board: {w_mil, h_mil, holes_mil, hole_d_mil}, parts: [{ref, x, y, rot, pads}] } }
// 器件放好后读回每个焊盘坐标，和布局脚本算的对比（差 0.2mil 以上就停；EDA 把焊盘坐标取整到 0.1mil），防止角度方向弄反
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const L = DATA.layout;
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byRef = Object.fromEntries(comps.map(c => [c.getState_Designator(), c]));
const mismatch = [];
for (const p of L.parts) {
  const c = byRef[p.ref];
  if (!c) throw new Error(`PCB 里没有 ${p.ref}（先从原理图导入）`);
  const id = c.getState_PrimitiveId();
  await eda.pcb_PrimitiveComponent.modify(id, { x: p.x, y: p.y, rotation: p.rot, layer: 1 });
  for (const pad of await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)) {
    const want = p.pads[pad.getState_PadNumber()];
    if (!want || Math.abs(want[0] - pad.getState_X()) > 0.2 || Math.abs(want[1] - pad.getState_Y()) > 0.2) {
      mismatch.push(`${p.ref}.${pad.getState_PadNumber()} 实际 (${pad.getState_X()},${pad.getState_Y()}) 布局 ${JSON.stringify(want)}`);
    }
  }
}
if (mismatch.length) throw new Error('焊盘位置和布局不一致：' + mismatch.slice(0, 8).join('；'));

// 旧的板框、安装孔（重画时）先删掉
for (const pl of await eda.pcb_PrimitivePolyline.getAll()) {
  if (pl.getState_Layer() === 11) await eda.pcb_PrimitivePolyline.delete(pl.getState_PrimitiveId());
}
for (const pad of await eda.pcb_PrimitivePad.getAll()) {
  if (String(pad.getState_PadNumber()).startsWith('MH')) await eda.pcb_PrimitivePad.delete(pad.getState_PrimitiveId());
}
// 板框：圆角矩形（圆角 2mm）
const outline = eda.pcb_MathPolygon.createPolygon(['R', 0, L.board.h_mil, L.board.w_mil, L.board.h_mil, 0, 78.74]);
const ol = await eda.pcb_PrimitivePolyline.create('', 11, outline, 10);
// M3 安装孔：不镀铜的通孔
const holes = [];
for (const [i, [x, y]] of L.board.holes_mil.entries()) {
  const d = L.board.hole_d_mil;
  holes.push(await eda.pcb_PrimitivePad.create(12, `MH${i + 1}`, x, y, 0, ['ELLIPSE', d, d], '', ['ROUND', d], 0, 0, 0, false));
}
// 插座用途写在底层丝印；嘉立创会自动把底层文字镜像（再传 mirror=true 就反了），翻过来正着读；字高 1.2mm
for (const t of await eda.pcb_PrimitiveString.getAll()) {
  if (t.getState_Layer() === 4) await eda.pcb_PrimitiveString.delete(t.getState_PrimitiveId());
}
let texts = 0;
for (const l of L.labels ?? []) {
  if (await eda.pcb_PrimitiveString.create(4, l.x, l.y, l.text, 'default', 47.24, 6, 5, l.rot, false, 0, false, false)) texts++;
}
await eda.pcb_Document.save?.();
return { placed: L.parts.length, outline: !!ol, holes: holes.filter(Boolean).length, texts };
