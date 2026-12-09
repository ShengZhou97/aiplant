// 打开 PCB 的 3D 预览，截渲染区域的图（PNG，base64 返回）
// DATA = { pcbUuid, waitMs, camera }
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const pv = await eda.dmt_EditorControl.openPcb3DPreview(tab);
if (!pv) throw new Error('3D 预览打不开');
const sleep = ms => new Promise(r => setTimeout(r, ms));
await sleep(DATA.waitMs ?? 8000);
let cam = null;
try { cam = await eda.pcb_3DPreview.getCamera(); } catch (e) { cam = String(e).slice(0, 200); }
if (DATA.camera) { await eda.pcb_3DPreview.setCamera(DATA.camera); await sleep(3000); }
const img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(pv);
if (!img) throw new Error('没截到图');
const buf = new Uint8Array(await img.arrayBuffer());
let s = '';
for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
return { type: img.type, size: img.size, cam, b64: btoa(s) };
