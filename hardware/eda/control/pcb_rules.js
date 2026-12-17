// PCB 设计规则：过孔加大（2026-12-17）。下单选 2oz 铜，嘉立创 2oz 焊环要 ≥ 0.254mm，
// 默认过孔 0.305 / 0.61（焊环 0.152）不够 → 默认改 0.3 / 0.81，最小外径也设 0.81，DRC 会抓出小过孔
// 只改当前 PCB 的规则（overwriteCurrentRuleConfiguration），不动系统的“嘉立创工艺”配置
// DATA = { pcbUuid, viaD, viaH }（mm）
const tab = await eda.dmt_EditorControl.openDocument(DATA.pcbUuid);
await eda.dmt_EditorControl.waitForDocumentReady(tab);
const cur = await eda.pcb_Drc.getCurrentRuleConfiguration();
const cfg = cur.config;
const before = JSON.parse(JSON.stringify(cfg.Physics['Via Size']));
for (const rule of Object.values(cfg.Physics['Via Size'])) {
  rule.form.viaOuterdiameterDefault = DATA.viaD;
  rule.form.viaOuterdiameterMin = DATA.viaD - 0.001;
  rule.form.viaInnerdiameterDefault = DATA.viaH;
}
const ok = await eda.pcb_Drc.overwriteCurrentRuleConfiguration(cfg);
await eda.pcb_Document.save?.();
const after = (await eda.pcb_Drc.getCurrentRuleConfiguration()).config.Physics['Via Size'];
return { ok, name: cur.name, before, after };
