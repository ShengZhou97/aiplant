// 导出 Gerber（zip，base64 返回），给 pcb_view.py 画预览，也是下单用的制版文件
// DATA = { pcbUuid }
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const f = await eda.pcb_ManufactureData.getGerberFile('aiplant-control', false, 'mm', { integerNumber: 4, decimalNumber: 6 });
if (!f) throw new Error('Gerber 导出失败');
const buf = new Uint8Array(await f.arrayBuffer());
let s = '';
for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
return btoa(s);
