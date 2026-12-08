// 步骤 2：器件选型
// batchSearchDevices 在本机（半离线、未登录）下报错，改用：
//   a) getByLcscIds —— 按立创 C 编号精确取器件（适合“已验证模块库”锁定型号）
//   b) search      —— 模糊搜索作为对照
const { lcsc, words } = __CLI__.args;
const out = { byLcsc: null, byLcscError: null, search: {} };
try { out.byLcsc = await eda.lib_Device.getByLcscIds(lcsc); } catch (e) { out.byLcscError = String(e?.message || e); }
for (const w of words) {
  try {
    const r = await eda.lib_Device.search(w, undefined, undefined, undefined, 3, 1);
    out.search[w] = r.map(i => ({ name: i.name, uuid: i.uuid, libraryUuid: i.libraryUuid, supplierId: i.supplierId }));
  } catch (e) { out.search[w] = 'ERR: ' + String(e?.message || e); }
}
return out;
