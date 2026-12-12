// 读出每个器件的封装焊盘（器件挪到原点、0 度后读），给 hardware/circuit/pcb.py 用
// DATA = { projectId }；没有 PCB 就新建一块并和原理图配成板子，然后从原理图导入
await eda.dmt_Project.openProject(DATA.projectId);
await eda.dmt_Project.waitForReady(DATA.projectId, 60000);
let boards = await eda.dmt_Board.getAllBoardsInfo();
let board = boards.find(b => b.schematic && b.pcb);
if (!board) {
  const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
  if (schs.length !== 1) throw new Error('原理图不是 1 个：' + schs.length);
  let pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  let pcbUuid = pcbs[0]?.uuid ?? await eda.dmt_Pcb.createPcb();
  await eda.dmt_Project.waitForReady(DATA.projectId, 60000);
  for (const b of boards) await eda.dmt_Board.deleteBoard(b.name);
  await eda.dmt_Board.createBoard(schs[0].uuid, pcbUuid);
  await eda.dmt_Project.waitForReady(DATA.projectId, 60000);
  boards = await eda.dmt_Board.getAllBoardsInfo();
  board = boards.find(b => b.schematic && b.pcb);
}
const tab = await eda.dmt_EditorControl.openDocument(board.pcb.uuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const imported = await eda.pcb_Document.importChanges(undefined, true);
const comps = await eda.pcb_PrimitiveComponent.getAll();
const refs = {}, fps = {};
for (const c of comps) {
  const id = c.getState_PrimitiveId();
  const f = c.getState_Footprint();
  const name = f?.name ?? f?.title ?? JSON.stringify(f);
  refs[c.getState_Designator()] = name;
  if (fps[name]) continue;
  await eda.pcb_PrimitiveComponent.modify(id, { x: 0, y: 0, rotation: 0, layer: 1 });
  fps[name] = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)).map(p => ({
    n: String(p.getState_PadNumber()), x: p.getState_X(), y: p.getState_Y(), rot: p.getState_Rotation(),
    layer: p.getState_Layer(), pad: p.getState_Pad(), hole: p.getState_Hole?.() ?? null }));
}
await eda.pcb_Document.save?.();
return { board: board.name, pcbUuid: board.pcb.uuid, imported, count: comps.length, refs, footprints: fps };
