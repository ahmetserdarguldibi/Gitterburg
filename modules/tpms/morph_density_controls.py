"""Keep the Morph density and nominal sheet thickness inputs paired."""

from dataclasses import replace
from math import isfinite

from services.tpms_morph_field import MorphParameters, sample_morph_wall_distances


def connect_morph_density_controls(app, hint, field_key, collect_geometry):
    inputs = app.inputs
    density, thickness = inputs["morph_density"], inputs["morph_thickness"]
    match = inputs["morph_match_density"]
    cached_geometry, distances = None, None

    def show_source(by_density):
        hint.setText("Estimated thickness from target density."
                     if by_density else "Estimated density from sheet thickness.")

    def update():
        nonlocal cached_geometry, distances
        by_density = match.isChecked()
        source, result = (density, thickness) if by_density else (thickness, density)
        try:
            value = float(source.text())
            if not isfinite(value) or value <= 0 or (by_density and value >= 100):
                raise ValueError
            geometry = MorphParameters.from_values({
                **collect_geometry(), "mesh": .2, "density": 30.,
                "morph_match_density": by_density, "morph_thickness": 1. if by_density else value,
            })
        except ValueError:
            hint.setText("Enter valid Morph inputs to update the estimate.")
            return
        # Only struts use the trial thickness in their distance field.
        # Pure sheet and porous blends can reuse one sample in both directions.
        if not geometry.hybrid and not by_density:
            geometry = replace(geometry, match_density=True, thickness=1.)
        if geometry != cached_geometry:
            try:
                distances = sample_morph_wall_distances(geometry).ravel()
                distances.sort()
            except (ValueError, TypeError) as exc:
                hint.setText(str(exc))
                return
            cached_geometry = geometry
        if by_density:
            # Same linear interpolation as np.quantile, without copying and
            # partitioning the entire grid on each keystroke.
            position = (distances.size - 1) * (value / 100)
            lower = int(position)
            upper = min(lower + 1, distances.size - 1)
            estimate = distances[lower] + (position - lower) * (distances[upper] - distances[lower])
        else:
            estimate = 100 * distances.searchsorted(value, side="right") / distances.size
        result.setText(f"{estimate:.6g}")
        show_source(by_density)
        if geometry.hybrid and by_density:
            hint.setText(f"Estimated wall and strut diameter scale together. Diameter {estimate*geometry.diameter:.3g} mm.")

    def edit(by_density):
        match.setChecked(by_density)
        update()

    match.setToolTip("The last edited field drives generation. Density uses a mesh-volume solver. "
                     "Thickness uses the entered nominal wall thickness.")
    density.setToolTip("Relative solid volume in percent. Edit this field to set the generation target.")
    thickness.setToolTip("Nominal sheet thickness in mm. Edit this field to use it for generation.")
    match.toggled.connect(show_source)
    match.clicked.connect(lambda: update())
    density.textEdited.connect(lambda: edit(True))
    thickness.textEdited.connect(lambda: edit(False))
    for key in ("length", "width", "height", "cell", "start", "end", "amplitude",
                "angle", "inclined", "vertical", "diameter", "period_x", "period_y", "period_z",
                "blend_ratio", "third_ratio", "porous_seed", "phase_x", "phase_y", "phase_z"):
        inputs[field_key(key)].editingFinished.connect(update)
    for key in ("material_1", "material_2", "material_3", "variant", "phase_target", "axis", "extent", "blend_mode"):
        inputs[f"morph_{key}"].activated.connect(lambda: update())
    inputs["morph_independent_periods"].clicked.connect(lambda: update())
    inputs["morph_phase_enabled"].clicked.connect(lambda: update())
    update()
