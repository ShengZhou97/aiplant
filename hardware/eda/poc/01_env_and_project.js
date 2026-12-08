// 步骤 1：读取环境信息，创建验证工程与原理图
const env = {
  version: eda.sys_Environment.getEditorCurrentVersion(),
  isClient: eda.sys_Environment.isClient(),
  projectsPaths: await eda.sys_FileSystem.getProjectsPaths(),
};
const projectUuid = await eda.dmt_Project.createProject(
  'aiplant-poc', 'aiplant-poc', undefined, undefined, 'AI 桌面番茄：EDA 自动化验证工程'
);
if (!projectUuid) throw new Error('createProject 失败');
const opened = await eda.dmt_Project.openProject(projectUuid);
await eda.dmt_Project.waitForReady(projectUuid);
const schUuid = await eda.dmt_Schematic.createSchematic();
await eda.dmt_Project.waitForReady(projectUuid);
const sch = await eda.dmt_Schematic.getSchematicInfo(schUuid);
return { env, projectUuid, opened, schUuid, schName: sch?.name, pages: sch?.page?.map(p => ({ name: p.name, uuid: p.uuid })) };
