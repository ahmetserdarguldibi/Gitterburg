"""Morph method follows the same inputs as the shared generator."""

from PySide6.QtWidgets import QApplication, QPlainTextEdit

from source_behavior_fixtures import behavior_window  # noqa: F401
from services.tpms_morph_field import MORPH_MODE


def test_morph_method_updates(window):
    window.switch_main_tab("tpms")
    window.switch_sub_tab(MORPH_MODE)
    group = window.page_meta[MORPH_MODE]["section_titles"]["morph_method"]
    group.setChecked(True)
    box = group.findChild(QPlainTextEdit, "morph_method")
    QApplication.processEvents()
    assert group.accessibleName() == "Method"
    assert box.isReadOnly() and box.isVisible()
    assert "F = w1 F1 + w2 F2" in box.toPlainText()
    assert "sin(X)*cos(Y)" in box.toPlainText()
    window.inputs["morph_blend_mode"].setCurrentIndex(1)
    window.inputs["morph_blend_ratio"].setText("35")
    assert "w1 = 0.65" in box.toPlainText()
    window.inputs["morph_material_3"].setCurrentText("Voronoi Cell")
    window.inputs["morph_third_ratio"].setText("20")
    assert "w2 = 0.28" in box.toPlainText()
    assert "w3(D3 - h/2)" in box.toPlainText()
    window.inputs["morph_porous_seed"].setText("17")
    assert "Seed = 17" in box.toPlainText()
    window.inputs[f"{MORPH_MODE}_cell"].clear()
    assert "Check Morph" in box.toPlainText()
    window.inputs[f"{MORPH_MODE}_cell"].setText("7")
    assert "Cell a = 7 mm" in box.toPlainText()
