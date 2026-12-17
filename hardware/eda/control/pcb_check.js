// PCB 第 3 步：重铺铜、跑 DRC、数还没连上的飞线、导出 PCB 网表（Protel2，和原理图连接表对比）
// DATA = { pcbUuid }
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
try { await eda.pcb_PrimitivePour?.rebuildAll?.(); } catch (e) { /* 没有这个接口就跳过 */ }
const drc = await eda.pcb_Drc.check(true, false, true);
const rat = [];
let cursor;
for (let i = 0; i < 50; i++) {
  const page = await eda.pcb_Document.getRatlines(cursor ? { cursor } : {});
  for (const r of page?.items ?? []) rat.push(r.net ?? r.netName ?? JSON.stringify(r).slice(0, 80));
  if (!page?.hasMore) break;
  cursor = page.nextCursor;
}
const f = await eda.pcb_ManufactureData.getNetlistFile('aiplant-control-pcb', 'Protel2');
const netlist = f ? await f.text() : null;
const lines = await eda.pcb_PrimitiveLine?.getAll?.() ?? [];
const vias = await eda.pcb_PrimitiveVia?.getAll?.() ?? [];
await eda.pcb_Document.save?.();
// DRC 结果是分组的树（错误类型 → 对象类型 → 具体错误），展开成一条条
const items = [];
const walk = n => { if (Array.isArray(n)) n.forEach(walk); else if (n?.list) walk(n.list); else if (n) items.push(n); };
walk(drc);
const counts = {};
for (const d of items) {
  const k = `${d.errorType ?? ''}:${d.ruleName ?? d.errorObjType ?? ''}`;
  counts[k] = (counts[k] ?? 0) + 1;
}
// 过孔尺寸统计（mil）：2oz 要求焊环 ≥ 0.254mm（10mil）
const viaSizes = {};
let minRing = Infinity;
for (const v of vias) {
  const d = v.getState_Diameter?.(), h = v.getState_HoleDiameter?.();
  const k = `${(d * 0.0254).toFixed(2)}/${(h * 0.0254).toFixed(2)}mm`;
  viaSizes[k] = (viaSizes[k] ?? 0) + 1;
  minRing = Math.min(minRing, (d - h) / 2 * 0.0254);
}
return { summary: { drc: items.length, drcByType: counts, ratlines: rat.length, viaSizes, minRingMm: +minRing.toFixed(3),
                    unroutedNets: [...new Set(rat)].slice(0, 40), tracks: lines.length, vias: vias.length },
         drc: Array.isArray(drc) ? drc.slice(0, 200) : drc, netlist };
