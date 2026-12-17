// 底层丝印图案（2026-12-17 人要求）：人的照片（雪人 + 两个人）描成高对比黑白，加“桌面番茄”和“SZ · 2026.12.17”，
// 黑线白底 PNG → 嘉立创EDA 描摹成矢量轮廓 → 放到底层丝印（层 4）。先删掉本脚本以前放的图案，可重复运行
// DATA = { pcbUuid, png, pxW, pxH, x, y, w, h, mirror }（x / y：BBox 左上角，单位 mil；png 为 base64）
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
let removed = 0;
for (const im of await eda.pcb_PrimitiveImage.getAll()) {
  if (im.getState_Layer() === 4) { await eda.pcb_PrimitiveImage.delete(im.getState_PrimitiveId()); removed++; }
}
const bin = atob(DATA.png);
const buf = new Uint8Array(bin.length);
for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
const blob = new Blob([buf], { type: 'image/png' });
// 参数：容差、简化、平滑、去斑、白色当背景、反相
const poly = await eda.pcb_MathPolygon.convertImageToComplexPolygon(blob, DATA.pxW, DATA.pxH, DATA.tol ?? 0.5, DATA.simp ?? 0.2, DATA.smooth ?? 1, DATA.despeckle ?? 2, true, false);
const img = await eda.pcb_PrimitiveImage.create(DATA.x, DATA.y, poly, 4, DATA.w, DATA.h, 0, DATA.mirror, true);
await eda.pcb_Document.save?.();
return { removed, created: !!img, id: img?.getState_PrimitiveId?.(), x: img?.getState_X?.(), y: img?.getState_Y?.(),
         w: img?.getState_Width?.(), h: img?.getState_Height?.(), mirror: img?.getState_HorizonMirror?.(),
         parts: poly?.getSourceStrictComplex?.()?.length };
