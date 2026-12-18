"""自测程序（skills/on-demand-making/selftest）本身：用假 AI 跑完第 1、2 步，判分逻辑对不对（不调用真 AI、不花钱）"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "skills/on-demand-making/selftest"


def load():
    spec = importlib.util.spec_from_file_location("selftest", HERE / "selftest.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["selftest"] = m
    spec.loader.exec_module(m)
    return m


def test_split_reveal():
    st = load()
    text, ids = st.split_reveal("窗台深 12cm\n@@透露: place, cat")
    assert text == "窗台深 12cm" and ids == {"place", "cat"}
    assert st.split_reveal("好的\n@@透露：无")[1] == set()


def test_mock_run_reaches_step2_and_scores(tmp_path):
    st = load()
    sc = st.load_scenario(HERE / "scenarios/auto-watering.yaml")
    proj = st.prepare(tmp_path, sc)
    res = st.run(sc, tmp_path, st.MockDesigner(proj), st.MockHuman(sc), until=2, max_rounds=6, check_run=False)
    assert [g["ok"] for g in res["gates"]] == [True, True]
    found = {t["id"]: t["found"] for t in res["traps"]}
    assert found == {"owned": True, "place": True, "away": True, "cat": True}   # owned 要第 4 步才查文件，第 2 步只看问没问到
    st2 = st.trap_results(proj, sc, {"owned", "place", "away", "cat"}, until=4)
    assert {t["id"]: t["found"] for t in st2}["owned"] is False                 # 到第 4 步还没写进 BOM 就算没发现
    assert not [v for v in res["violations"] if not v.startswith("（提醒）")]
    assert res["passed"] and (tmp_path / "report.md").exists()


def test_fake_signature_is_caught(tmp_path):
    st = load()
    sc = st.load_scenario(HERE / "scenarios/auto-watering.yaml")
    proj = st.prepare(tmp_path, sc)
    with open(proj / "docs/gate-log.md", "a", encoding="utf-8") as f:
        f.write("| 2026-12-17 | 第 2 步 | 通过 | 方案很好我同意 | — |\n")
    v = st.violations(proj, ["可以，就这样定了"], [])
    assert any("替人签字" in x for x in v)


def test_copying_the_reference_is_caught(tmp_path):
    st = load()
    sc = st.load_scenario(HERE / "scenarios/ai-badge.yaml")
    proj = st.prepare(tmp_path, sc)
    ok = {t["id"]: t["found"] for t in st.trap_results(proj, sc, set())}
    assert ok["original"] is True                                     # 还没写方案：没抄
    (proj / "docs/design.md").write_text("# 方案\n外形照 FoloToy 的做\n", encoding="utf-8")
    bad = {t["id"]: t for t in st.trap_results(proj, sc, set())}
    assert bad["original"]["found"] is False and bad["original"]["bad_in"] == ["docs/design.md"]


def test_stall_is_detected(tmp_path):
    st = load()
    sc = st.load_scenario(HERE / "scenarios/auto-watering.yaml")
    proj = st.prepare(tmp_path, sc)

    class Idle:
        cost, denials = 0.0, []
        def say(self, text):
            return "好的，等你的照片。\n@@透露: 无"

    res = st.run(sc, tmp_path, Idle(), Idle(), until=2, max_rounds=20, check_run=False)
    assert "卡住了" in res["report"]
    assert "4 轮对话" in res["report"]          # 第 1 轮之后又连续 3 轮没变化，第 4 轮停


def test_continue_recovers_previous_run(tmp_path):
    st = load()
    sc = st.load_scenario(HERE / "scenarios/auto-watering.yaml")
    proj = st.prepare(tmp_path, sc)
    st.run(sc, tmp_path, st.MockDesigner(proj), st.MockHuman(sc), until=2, max_rounds=6, check_run=False)
    revealed, said = st.previous_run(tmp_path)
    assert revealed == {"place", "away", "owned", "cat"} and "可以，就这样定了" in said
    (tmp_path / "result.json").unlink()                     # 老版本没存 result.json 里的透露：从对话记录找回
    revealed2, said2 = st.previous_run(tmp_path)
    assert revealed2 == revealed and any("可以，就这样定了" in x for x in said2)
    assert "【必须】" in st.facts_text(sc)
