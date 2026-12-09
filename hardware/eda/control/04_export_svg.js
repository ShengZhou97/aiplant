// 第 4 步：导出全部图页的 SVG（客户端返回一个 zip），转成 base64 交给 Python 解包
const f = await eda.sch_ManufactureData.getSvgFile('aiplant-control');
if (!f) throw new Error('getSvgFile 没有返回文件');
const b = new Uint8Array(await f.arrayBuffer());
let s = '';
for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
return btoa(s);
