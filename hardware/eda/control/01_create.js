// 第 1 步：准备工程 aiplant-control，得到一张干净的原理图（图页 P1–P4）
// DATA = { name, pages: ["P1","P2","P3","P4"], projectId?: 上次画的工程 }
// 工程已存在（重画）：在里面新建原理图，再删掉旧原理图（本客户端半离线模式 deleteProject 返回 false，删不掉工程）
const sleep = ms => new Promise(r => setTimeout(r, ms));
let projectId = DATA.projectId;
let fresh = false;
if (projectId) {
  // 在线模式下 getProjectInfo 有时返回 null（工程已在本窗口打开时），这时看当前工程
  let info = await eda.dmt_Project.getProjectInfo(projectId);
  if (!info) { const cur = await eda.dmt_Project.getCurrentProjectInfo(); if (cur && cur.uuid === projectId) info = cur; }
  if (!info || info.friendlyName !== DATA.name) { const cur = await eda.dmt_Project.getCurrentProjectInfo(); if (cur && cur.uuid === projectId) info = cur; }
  const nm = info && (info.friendlyName ?? info.name ?? '');
  if (!info || (nm !== DATA.name && !nm.endsWith('/' + DATA.name))) throw new Error('projectId 对应的不是 ' + DATA.name + '：' + nm);
} else {
  projectId = await eda.dmt_Project.createProject(DATA.name, DATA.name, undefined, undefined, 'AI 桌面番茄：控制板原理图（由 hardware/circuit/netlist.json 生成）');
  if (!projectId) throw new Error('createProject 失败（同名工程已存在？把 results/run.json 里的 projectId 传进来重画）');
  fresh = true;
}
const curNow = await eda.dmt_Project.getCurrentProjectInfo();
if (!(curNow && curNow.uuid === projectId) && !(await eda.dmt_Project.openProject(projectId))) throw new Error('openProject 失败');
await eda.dmt_Project.waitForReady(projectId, 60000);

// 新工程的默认原理图是异步生成的：等它出现，免得后面又冒出来
let old = [];
for (let i = 0; i < 60; i++) {
  old = await eda.dmt_Schematic.getAllSchematicsInfo();
  if (old.length && old.every(s => s.page.length)) break;
  await sleep(500);
}
let schUuid;
if (fresh && old.length === 1) {
  schUuid = old[0].uuid;
} else {
  schUuid = await eda.dmt_Schematic.createSchematic();
  await eda.dmt_Project.waitForReady(projectId, 60000);
  for (const s of old) {
    if (!(await eda.dmt_Schematic.deleteSchematic(s.uuid))) throw new Error('删不掉旧原理图 ' + s.name);
  }
  await eda.dmt_Project.waitForReady(projectId, 60000);
}
let info;
for (let i = 0; i < 60; i++) {
  info = await eda.dmt_Schematic.getSchematicInfo(schUuid);
  if (info && info.page.length) break;
  await sleep(500);
}
for (let i = info.page.length; i < DATA.pages.length; i++) {
  await eda.dmt_Schematic.createSchematicPage(schUuid);
}
await eda.dmt_Project.waitForReady(projectId, 60000);
info = await eda.dmt_Schematic.getSchematicInfo(schUuid);
const pages = info.page.map(p => ({ name: p.name, uuid: p.uuid })).sort((a, b) => a.name.localeCompare(b.name));
const missing = DATA.pages.filter(n => !pages.some(p => p.name === n));
if (missing.length) throw new Error('缺图页 ' + missing.join(',') + '，实际 ' + pages.map(p => p.name).join(','));
const schematics = (await eda.dmt_Schematic.getAllSchematicsInfo()).map(s => s.name);
return { projectId, schematicName: info.name, schematicUuid: info.uuid, schematics,
         pages: pages.filter(p => DATA.pages.includes(p.name)), extra: pages.filter(p => !DATA.pages.includes(p.name)) };
