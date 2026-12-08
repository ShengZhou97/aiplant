"""案例：3D 布局的尺寸检查（植株到灯、水箱放得下、液面、开孔位置……）全部通过。"""
import layout


def test_all_layout_checks_pass():
    failed = [(n, d) for n, ok, d in layout.checks() if not ok]
    assert not failed, failed


def test_no_holes_in_acrylic_or_bottom():
    holes = {p.get("hole_in") for p in layout.parts if p.get("hole_in")}
    assert holes <= {"wood_top", "lid"}
