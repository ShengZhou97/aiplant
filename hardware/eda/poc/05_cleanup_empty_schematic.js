// 步骤 5：删除客户端新建工程时自动生成的空原理图（Schematic1_1，不含任何器件）
const { projectId, schUuid } = __CLI__.args;
// 用 --path 打开的无头会话不会自动加载工程，需显式按 UUID 打开
if (!(await eda.dmt_Project.openProject(projectId))) throw new Error("openProject 失败");
await eda.dmt_Project.waitForReady(projectId, 60000);
const before = (await eda.dmt_Schematic.getAllSchematicsInfo()).map(s => s.name);
const info = await eda.dmt_Schematic.getSchematicInfo(schUuid);
if (info?.name !== 'Schematic1_1') throw new Error('目标不是 Schematic1_1，停止：' + info?.name);
const deleted = await eda.dmt_Schematic.deleteSchematic(schUuid);
await eda.dmt_Project.waitForReady(projectId);
const after = (await eda.dmt_Schematic.getAllSchematicsInfo()).map(s => s.name);
const persisted = await eda.sch_SourceDocument.waitForPersistReady({ projectId });
return { before, deleted, after, persisted };
