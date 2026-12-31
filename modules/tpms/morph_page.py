"""Compact inspector for the TPMS morph workspace; shared commands generate/export."""

from typing import Any, Callable

from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QLineEdit

from core.libraries import LATTICE_FUNCTIONS, TPMS_FUNCTIONS
from constants import SCHWARZ_DIAMOND_NAME
from modules.tpms.morph_density_controls import connect_morph_density_controls
from services.morph_porous import POROUS_MORPH
from services.tpms_morph_field import MORPH_MODE, VARIANTS
from ui_components.compact_inspector import PREVIOUS_SECTION_TITLES
from ui_components.form_controls import KEEP_FORM_WIDTH
from ui_components.gui_slices import drain_slices

PREFIX = "morph_"


def _add_family_selector(app, index):
    key = f"morph_material_{index}"
    meta = app.input_meta[key]
    structure = app.inputs[key]
    family = QComboBox(meta["row"])
    family.setObjectName(f"morph_family_{index}")
    family.setAccessibleName(f"Structure family {index}")
    structure.setAccessibleName(f"Structure {index}")
    if index == 3:
        family.addItem("None")
    family.addItems(["TPMS", "Truss Lattice", "Porous"])
    family.setStyleSheet(structure.styleSheet())
    family.view().setStyleSheet(structure.view().styleSheet())
    family.setFixedWidth(112)
    structure.setProperty(KEEP_FORM_WIDTH, True)
    structure.setMinimumWidth(90)
    structure.setMaximumWidth(200)
    meta["unit"].hide()
    row = meta["row"].layout()
    row.setSpacing(4)
    row.takeAt(row.count() - 1)  # Replace trailing stretch with the weight.
    row.setStretch(row.indexOf(structure), 1)
    meta["label"].hide()
    meta["row"].layout().insertWidget(0, family)
    meta["row"].setTabOrder(family, structure)

    connect_morph_family(family, structure)


def connect_morph_family(family, structure):
    # Keep stable indices for saved projects and batch selection. Re-Entrant
    # is a truss option available only for the first structure.
    groups = ["None" if structure.itemText(i) == "None" else
              "TPMS" if structure.itemText(i) in TPMS_FUNCTIONS else
              "Porous" if structure.itemText(i) in POROUS_MORPH else "Truss Lattice"
              for i in range(structure.count())]
    last = {}

    def select_family(name):
        for i, group in enumerate(groups):
            structure.view().setRowHidden(i, group != name)
            structure.model().item(i).setEnabled(group == name)
        structure.setCurrentIndex(last.get(name, groups.index(name)))
        structure.setEnabled(name != "None")

    def remember(i):
        if i >= 0:
            last[groups[i]] = i
            family.setCurrentText(groups[i])

    structure.currentIndexChanged.connect(remember)
    family.currentTextChanged.connect(select_family)
    family.activated.connect(lambda: structure.activated.emit(structure.currentIndex()))
    remember(structure.currentIndex())
    select_family(family.currentText())
    return remember


def _add_inline_weights(builder):
    app = builder.app
    mode = app.inputs["morph_blend_mode"]
    third = app.inputs["morph_material_3"]
    share = app.inputs["morph_third_ratio"]
    # Keep the saved pair-relative ratio for projects, DoE and generation.
    pair = app.inputs["morph_blend_ratio"]
    app.input_meta["morph_blend_ratio"]["row"].hide()
    editors = []
    for i in (1, 2, 3):
        key = f"morph_material_{i}"
        row = app.input_meta[key]["row"]
        if i == 3:
            meta = app.input_meta["morph_third_ratio"]
            meta["label"].hide()
            meta["unit"].setFixedWidth(16)
            policy = meta["row"].sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            meta["row"].setSizePolicy(policy)
            meta["row"].layout().setSpacing(2)
            row.layout().addWidget(meta["row"])
            editor = share
        else:
            editor = QLineEdit(row)
            editor.setStyleSheet(share.styleSheet())
            editor.setFixedHeight(share.height())
            editor.setValidator(builder._numeric_input_validator(key, "%"))
            editor.setPlaceholderText("Auto")
            editor.setToolTip("Field weight in %. Enter a value to use Fixed blend. "
                              "In a graded transition this weight varies with position.")
            row.layout().addWidget(editor)
            unit = app.input_meta[key]["unit"]
            unit.setText("%")
            unit.setFixedWidth(16)
            row.layout().addWidget(unit)
            unit.show()
            editors.append(editor)
        editor.validator().setRange(0, 100, 6)
        editor.setFixedWidth(64)
        editor.setObjectName(f"morph_weight_{i}")
        editor.setAccessibleName(f"Material {i} weight (%)")
        row.setTabOrder(app.inputs[key], editor)

    connect_morph_weights(mode, third, share, pair, editors)


def connect_morph_weights(mode, third, share, pair, editors):
    def remaining():
        return 100 - (float(share.text()) if third.currentIndex() > 0 else 0)

    editing = None

    def refresh():
        try:
            available = remaining()
            second = available * float(pair.text()) / 100
        except ValueError:
            return
        for editor, value in zip(editors, (available - second, second)):
            if editor is not editing:
                editor.setText(f"{value:.6f}".rstrip("0").rstrip(".") if mode.currentIndex() else "")

    def adjust(editor, text):
        nonlocal editing
        try:
            value = float(text)
            available = remaining()
        except ValueError:
            return
        if not 0 <= value <= 100:
            return
        editing = editor
        try:
            mode.setCurrentIndex(1)
            if value > available:
                share.setText(f"{100 - value:.10g}")
                available = value
            if available:
                second = value if editor is editors[1] else available - value
                pair.setText(f"{100 * second / available:.15g}")
            refresh()
        finally:
            editing = None

    for editor in editors:
        editor.textEdited.connect(lambda text, field=editor: adjust(field, text))
        editor.editingFinished.connect(refresh)
        editor.editingFinished.connect(pair.editingFinished.emit)
    pair.textChanged.connect(refresh)
    share.textChanged.connect(refresh)
    third.currentIndexChanged.connect(refresh)
    mode.currentIndexChanged.connect(refresh)
    refresh()
    return refresh


def morph_blend_summary(first, second, third, ratio, share):
    try:
        ratio = float(ratio)
        share = float(share) if third != "None" else 0.
        if not (0 <= ratio <= 100 and 0 <= share <= 100):
            raise ValueError()
        second_share = ratio * (100 - share) / 100
        summary = f"{first}: {100 - share - second_share:g}% / {second}: {second_share:g}%"
        return summary + (f" / {third}: {share:g}%" if share else "")
    except ValueError:
        return "Enter a blend ratio from 0 to 100%."


def _extra_geometry(app):
    values = {}
    third = app.inputs["morph_material_3"]
    if third.currentIndex() > 0:
        values["morph_material_3"] = third.currentText()
        values["morph_third_ratio"] = app.get_val("morph_third_ratio")
    if any(app.inputs[f"morph_material_{i}"].currentText() in POROUS_MORPH for i in (1, 2, 3)):
        values["morph_porous_seed"] = app.get_val("morph_porous_seed")
    if any(app.inputs[f"morph_material_{i}"].currentText() in LATTICE_FUNCTIONS for i in (1, 2, 3)):
        values["morph_diameter"] = app.get_val("morph_diameter")
    if app.inputs["morph_material_1"].currentText() == "Re-Entrant":
        for name in ("angle", "inclined", "vertical", "diameter"):
            values[PREFIX + name] = app.get_val(PREFIX + name)
    if app.inputs["morph_independent_periods"].isChecked():
        values["morph_independent_periods"] = True
        for axis in "xyz":
            key = "morph_period_" + axis
            values[key] = app.get_val(key)
    return values


def field_key(key):
    suffix = {"length": "lx", "width": "ly", "height": "lz", "mesh": "mesh", "cell": "cell"}.get(key)
    return f"{MORPH_MODE}_{suffix}" if suffix else PREFIX + key


def _collect_morph_geometry(app):
    fixed_blend = app.inputs["morph_blend_mode"].currentIndex() == 1
    dimensions = {key: app.get_val(field_key(key)) for key in ("length", "width", "height", "cell")}
    return {
        **dimensions,
        "morph_start": 0. if fixed_blend else app.get_val("morph_start"),
        "morph_end": 1. if fixed_blend else app.get_val("morph_end"),
        "morph_amplitude": app.get_val("morph_amplitude"),
        **{f"morph_phase_{axis}": app.get_val(f"morph_phase_{axis}") for axis in "xyz"},
        "morph_phase_target": app.inputs["morph_phase_target"].currentIndex() + 1,
        "morph_fixed_blend": fixed_blend,
        "morph_blend_ratio": app.get_val("morph_blend_ratio") if fixed_blend else 50.,
        "morph_axis": app.inputs["morph_axis"].currentText(),
        "morph_variant": VARIANTS[app.inputs["morph_variant"].currentIndex()],
        "morph_phase_enabled": app.inputs["morph_phase_enabled"].isChecked(),
        "morph_full_transition": app.inputs["morph_extent"].currentIndex() == 1,
        **_extra_geometry(app),
        "morph_material_1": app.inputs["morph_material_1"].currentText(),
        "morph_material_2": app.inputs["morph_material_2"].currentText(),
        "morph_cell_2": dimensions["cell"],
        "tpms": (app.inputs["morph_material_2"].currentText()
                 if app.inputs["morph_material_1"].currentText() == "Re-Entrant"
                 else app.inputs["morph_material_1"].currentText()), "lattice_family": "tpms", "boundary": "Cuboid", "radius": 0.,
    }


def collect_morph_values(app):
    values = {
        **_collect_morph_geometry(app),
        "density": app.get_val("morph_density"),
        "mesh": app.get_val(field_key("mesh")),
        "morph_thickness": app.get_val("morph_thickness"),
        "morph_match_density": app.inputs["morph_match_density"].isChecked(),
    }
    return app._with_sandwich(MORPH_MODE, values)


class MorphPageMixin:
    app: Any
    _make_scroll_page: Callable[..., Any]
    _add_mode_page_header: Callable[..., Any]
    _make_group: Callable[..., Any]
    add_input: Callable[..., Any]

    def _create_morph_page(self):
        return drain_slices(self._create_morph_page_steps())

    def _create_morph_page_steps(self):
        def set_field_tooltip(key, text):
            self.app.inputs[key].setToolTip(text)
            # Keep help reachable on the label/row when the input is disabled.
            meta = self.app.input_meta.get(key, {})
            for part in ("label", "unit", "row"):
                widget = meta.get(part)
                if widget is not None:
                    widget.setToolTip(text)

        scroll, _, layout = self._make_scroll_page()
        title, subtitle = self._add_mode_page_header(
            layout, MORPH_MODE, "Blend TPMS, truss and porous structures with a graded transition or fixed weights.")
        title.setText("Morph")
        materials = self._make_group("Structure")
        sample = self._make_group("Sample and Boundary")
        for group in (materials, sample):
            group.setProperty(PREVIOUS_SECTION_TITLES, ["Dimensions", "Sample and Boundary"])

        layout.addWidget(materials)
        layout.addWidget(sample)
        method, description = self._create_equation_group()
        method.setTitle("Method")
        description.setObjectName("morph_method")
        description.setAccessibleName("Morph method and parameters")
        layout.addWidget(method)
        self.app.page_meta[MORPH_MODE] = {
            "title": title, "subtitle": subtitle,
            "section_titles": {"parameters": materials, "sample": sample, "morph_method": method},
            "groups": [materials, sample, method],
        }
        layout.addStretch()
        yield
        if getattr(self, "_incremental_page_build", False):
            yield from self.group_empty_inspector_steps(MORPH_MODE, scroll)
        choices = [*TPMS_FUNCTIONS, *LATTICE_FUNCTIONS, *POROUS_MORPH]
        for index, default in ((1, "Gyroid"), (2, SCHWARZ_DIAMOND_NAME), (3, "None")):
            items = ["None", *choices] if index == 3 else choices
            self.add_input(materials.layout(), f"morph_material_{index}", f"Material {index}",
                           is_dropdown=True, combo_items=items + (["Re-Entrant"] if index == 1 else []), wide=172)
            selector = self.app.inputs[f"morph_material_{index}"]
            selector.setCurrentText(default)
            selector.view().setMinimumWidth(190)
            _add_family_selector(self.app, index)
            set_field_tooltip(f"morph_material_{index}", "Choose a TPMS sheet, truss lattice or porous structure.")
            yield
        self.add_input(materials.layout(), "morph_porous_seed", "Porous seed", 42)
        set_field_tooltip("morph_porous_seed", "Use the same integer seed to repeat a porous pattern.")
        self.add_input(materials.layout(), "morph_third_ratio", "Material 3 weight", 25, "%")
        set_field_tooltip("morph_third_ratio", "Uniform field weight. Materials 1 and 2 share the remaining weight.")
        form = sample.layout()
        for key, label, value in (("length", "Length X", 30), ("width", "Width Y", 30),
                                  ("height", "Core height Z", 30), ("mesh", "Mesh spacing", .2)):
            self.add_input(form, field_key(key), label, value, "mm")
            yield
        self.app.inputs["morph_mesh_auto"] = self.app.input_meta[field_key("mesh")]["auto"]
        self.app.inputs["morph_mesh_auto"].setChecked(False)
        self.app.inputs[field_key("mesh")].setText("0.20")
        form = materials.layout()
        self.add_input(materials.layout(), field_key("cell"), "Unit-cell size", 10, "mm")
        for key, label, value, unit in (
            ("angle", "Inward angle", 25, "deg"), ("inclined", "Inclined length", 5, "mm"),
            ("vertical", "Vertical length", 8, "mm"), ("diameter", "Strut diameter", 1, "mm"),
        ):
            self.add_input(materials.layout(), PREFIX + key, label, value, unit)
        set_field_tooltip("morph_angle", "Measured down from horizontal. Vertical length must exceed 2 L sin(angle).")
        set_field_tooltip("morph_diameter", "Fixed wall: actual diameter. Density matching: diameter at 1 mm wall thickness.")
        independent = QCheckBox("Material 2: independent XYZ periods")
        self.app.inputs["morph_independent_periods"] = independent
        materials.layout().addWidget(independent)
        for axis in "xyz":
            self.add_input(materials.layout(), "morph_period_" + axis, "Period " + axis.upper(), 10, "mm")
        self.add_input(form, "morph_blend_mode", "Blend mode", is_dropdown=True,
                       combo_items=["Graded transition", "Fixed blend"], wide=172)
        self.add_input(form, "morph_blend_ratio", "Blend ratio", 50, "%")
        set_field_tooltip("morph_blend_ratio",
                          "Contribution of the second structure within the first pair, uniform throughout the specimen. "
                          "50% means equal field weights; this is not a material volume fraction.")
        blend_summary = QLabel()
        blend_summary.setObjectName("morph_blend_summary")
        blend_summary.setWordWrap(True)
        form.addWidget(blend_summary)
        yield

        def update_blend_summary():
            blend_summary.setText(morph_blend_summary(
                *(self.app.inputs[f"morph_material_{i}"].currentText() for i in (1, 2, 3)),
                self.app.inputs["morph_blend_ratio"].text(), self.app.inputs["morph_third_ratio"].text()))

        self.app.inputs["morph_blend_ratio"].textChanged.connect(update_blend_summary)
        self.app.inputs["morph_third_ratio"].textChanged.connect(update_blend_summary)
        for index in (1, 2, 3):
            self.app.inputs[f"morph_material_{index}"].currentTextChanged.connect(update_blend_summary)
        update_blend_summary()
        _add_inline_weights(self)
        yield
        self.add_input(form, "morph_variant", "Geometry mode", is_dropdown=True,
                       combo_items=["Normal", "Persistent phase", "Local phase"], wide=172)
        mode_hints = (
            "Normal: only fixed X/Y/Z phase shifts; Phase amplitude is inactive.",
            "Persistent phase: extra phase modulation grows toward the selected structure and persists beyond the transition.",
            "Local phase: extra phase modulation peaks within the transition and vanishes outside it. "
            "In Fixed blend, modulation is applied throughout the specimen.",
        )
        set_field_tooltip("morph_variant", "\n".join(mode_hints))
        for index, hint in enumerate(mode_hints):
            self.app.inputs["morph_variant"].setItemData(index, hint, 3)
        self.add_input(form, "morph_phase_target", "Apply phase to", is_dropdown=True,
                       combo_items=["Gyroid", SCHWARZ_DIAMOND_NAME], wide=172)
        self.app.inputs["morph_phase_target"].setCurrentIndex(1)
        set_field_tooltip("morph_phase_target",
                          "Choose which structure receives the fixed X/Y/Z shifts and extra phase modulation.")

        def update_phase_targets():
            target = self.app.inputs["morph_phase_target"]
            for index in range(2):
                name = self.app.inputs[f"morph_material_{index + 1}"].currentText()
                target.setItemText(index, name)
                target.setItemData(index, f"{name} - {'start' if index == 0 else 'end'} structure", 3)

        for index in (1, 2):
            self.app.inputs[f"morph_material_{index}"].currentTextChanged.connect(update_phase_targets)
        yield
        for axis in "xyz":
            self.add_input(form, f"morph_phase_{axis}", f"Phase shift {axis.upper()}", 0, "%")
            set_field_tooltip(f"morph_phase_{axis}",
                f"Fixed phase shift along {axis.upper()} for the selected structure, independent of the other axes.\n"
                "25% = quarter unit cell; 100% = one full period; 0% = no shift. Negative values reverse the shift.\n"
                "Works in all modes, even when phase modulation is off; separate from Phase amplitude.")
            yield
        self.add_input(form, "morph_axis", "Transition direction", is_dropdown=True, combo_items=["Z", "X", "Y"])
        set_field_tooltip("morph_axis",
                          "Direction of the transition from material 1 to material 2; independent of the phase shift axes.")
        self.add_input(form, "morph_extent", "Transition extent", is_dropdown=True,
                       combo_items=["Custom", "Full specimen"])
        self.app.inputs["morph_extent"].setToolTip(
            "Full specimen: the complete sample is a smooth material 1 to material 2 transition. "
            "Start and End track the selected axis length. Edit either endpoint to return to Custom.")
        for key, label, value, unit in (
            ("start", "Transition start", 10, "mm"), ("end", "Transition end", 20, "mm"),
            ("amplitude", "Phase amplitude", .6, "rad"),
        ):
            self.add_input(form, PREFIX + key, label, value, unit)
            yield
        for key, text in (("phase_enabled", "Enable phase modulation"),
                          ("match_density", "Match relative density")):
            check = QCheckBox(text)
            check.setChecked(True)
            self.app.inputs[PREFIX + key] = check
            (form if key == "phase_enabled" else materials.layout()).addWidget(check)
        self.app.inputs["morph_phase_enabled"].setToolTip(
            "Enable extra spatial phase modulation in Persistent phase or Local phase mode.\n"
            "Fixed X/Y/Z phase shifts remain active when unchecked. Normal mode has no extra modulation.")
        density, thickness = self._add_density_thickness_row(
            materials.layout(), "morph_density", "morph_thickness", "Target density", 30, 1, input_width=64,
        )
        density.setValidator(self._numeric_input_validator("morph_density", "%"))
        thickness.setValidator(self._numeric_input_validator("morph_thickness", "mm"))
        density_hint = QLabel()
        density_hint.setWordWrap(True)
        density_hint.setObjectName("morph_density_hint")
        materials.layout().addWidget(density_hint)
        yield

        sample.layout().addWidget((yield from self._create_sandwich_row_steps(MORPH_MODE)))
        yield

        def update_phase_controls():
            enabled = (self.app.inputs["morph_variant"].currentIndex() > 0
                       and self.app.inputs["morph_phase_enabled"].isChecked())
            self.app.inputs["morph_amplitude"].setEnabled(enabled)
            if self.app.inputs["morph_variant"].currentIndex() == 0:
                reason = "Inactive in Normal mode. Choose Persistent phase or Local phase to use it."
            elif not enabled:
                reason = "Inactive: check Enable phase modulation to use it."
            else:
                reason = "0 rad = no extra modulation; larger values produce stronger modulation."
            set_field_tooltip("morph_amplitude",
                "Strength of the extra spatial phase modulation, in radians; separate from fixed X/Y/Z shifts.\n"
                + reason)

        def update_structure(*_):
            hybrid = self.app.inputs["morph_material_1"].currentText() == "Re-Entrant"
            names = [self.app.inputs[f"morph_material_{i}"].currentText() for i in (1, 2, 3)]
            self.app.input_meta["morph_porous_seed"]["row"].setVisible(any(n in POROUS_MORPH for n in names))
            self.app.input_meta["morph_third_ratio"]["row"].setVisible(names[2] != "None")
            self.app.input_meta["morph_diameter"]["row"].setVisible(
                hybrid or any(name in LATTICE_FUNCTIONS for name in names))
            for key in ("angle", "inclined", "vertical"):
                self.app.input_meta[PREFIX + key]["row"].setVisible(hybrid)
            for axis in "xyz":
                self.app.input_meta["morph_period_" + axis]["row"].setVisible(independent.isChecked())
            target = self.app.inputs["morph_phase_target"]
            if hybrid:
                target.setCurrentIndex(1)
            target.setEnabled(not hybrid)

        independent.toggled.connect(update_structure)
        for index in (1, 2, 3):
            self.app.inputs[f"morph_material_{index}"].currentTextChanged.connect(update_structure)
        update_structure()
        self.app.inputs["morph_variant"].currentIndexChanged.connect(update_phase_controls)
        self.app.inputs["morph_phase_enabled"].toggled.connect(update_phase_controls)
        update_phase_controls()

        from modules.tpms.morph_transition_controls import connect_transition_controls
        connect_transition_controls(self.app, materials.layout(), field_key)
        connect_morph_density_controls(
            self.app, density_hint, field_key, lambda: _collect_morph_geometry(self.app))
        from modules.tpms.morph_method import morph_method_text

        def refresh_method():
            try:
                text = morph_method_text(collect_morph_values(self.app))
            except (ValueError, OverflowError) as error:
                text = f"Check Morph parameters. {error}"
            self._set_equation_text(description, text)

        for key, control in self.app.inputs.items():
            if not key.startswith((PREFIX, MORPH_MODE + "_")):
                continue
            if isinstance(control, QComboBox):
                control.currentIndexChanged.connect(refresh_method)
            elif isinstance(control, QLineEdit):
                control.textChanged.connect(refresh_method)
            elif hasattr(control, "toggled"):
                control.toggled.connect(refresh_method)
        refresh_method()
        return scroll

