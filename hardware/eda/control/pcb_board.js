// 读工程里的板子（原理图 + PCB 的配对）。
// draw.py 重画原理图时会新建原理图、删旧的，旧板子就只剩 PCB；这时把新原理图和这块 PCB 重新配成一块板子
let boards = await eda.dmt_Board.getAllBoardsInfo();
if (!boards.some(b => b.schematic && b.pcb)) {
  const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
  const pcbs = await eda.dmt_Pcb.getAllPcbsInfo();
  if (schs.length !== 1 || pcbs.length !== 1) throw new Error(`原理图 ${schs.length} 个、PCB ${pcbs.length} 个，不知道该怎么配`);
  for (const b of boards) await eda.dmt_Board.deleteBoard(b.name);
  await eda.dmt_Project.waitForReady?.();
  await eda.dmt_Board.createBoard(schs[0].uuid, pcbs[0].uuid);
  await eda.dmt_Project.waitForReady?.();
  boards = await eda.dmt_Board.getAllBoardsInfo();
}
return boards;
