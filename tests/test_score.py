"""打分脚本和关口检查（skills/on-demand-making/scripts）：分数自洽、空项目能建骨架、关口能拦住空模板"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/on-demand-making/scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_aiplant_score_is_consistent():
    score = load("score")
    items, s = score.score(ROOT, run=False)
    assert sum(i.full for i in items) == 100
    counted = [i for i in items if i.score is not None]
    assert all(0 <= i.score <= i.full for i in counted)
    assert abs(s["got"] - sum(i.score for i in counted)) < 0.2
    assert 0 <= s["score100"] <= 100


def test_more_human_found_errors_lower_the_score(tmp_path):
    score, project = load("score"), load("project")
    project.cmd_init(tmp_path, "测试设备")
    rec = tmp_path / "docs/score-record.yaml"
    base = {i.key: i.score for i in score.score(tmp_path, run=False)[0]}["D1"]
    rec.write_text(rec.read_text(encoding="utf-8").replace(
        "human_found: []", "human_found:\n  - {what: x, stage: build}\n  - {what: y, stage: design, safety: true}"),
        encoding="utf-8")
    worse = {i.key: i.score for i in score.score(tmp_path, run=False)[0]}["D1"]
    assert base == 15 and worse == 15 - 2.5 - 2


def test_init_then_gate_blocks_empty_brief(tmp_path):
    project = load("project")
    project.cmd_init(tmp_path, "测试设备")
    assert (tmp_path / "docs/status.md").exists()
    res = project.gate(tmp_path, 1, run=False)
    assert any(level == project.BAD for level, _ in res)
