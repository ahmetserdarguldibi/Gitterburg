"""Read-only description of the active Morph field and solid boundary."""

from core.libraries import TPMS_FUNCTIONS, get_lattice_equation
from services.morph_porous import POROUS_MORPH
from services.tpms_morph_field import MorphParameters


def _xyz(values):
    return ", ".join(f"{v:g}" for v in values)


def _weights(p):
    r = p.third_ratio
    if p.fixed_blend:
        weights = ((1-r)*(1-p.blend_ratio), (1-r)*p.blend_ratio, r)
        return ["Fixed blend", "   ".join(f"w{i} = {w:.6g}" for i, w in
                enumerate(weights[:len(p.materials)], 1))]
    return [
        f"Graded blend along {p.axis} ({p.start:g} to {p.end:g} mm)",
        f"t = clamp(({p.axis.lower()} - ({p.start:g})) / {p.end-p.start:g}, 0, 1)",
        "u = t^3 (10 - 15t + 6t^2)",
        f"w1 = (1-u)(1-r), w2 = u(1-r), w3 = r = {r:g}" if r else "w1 = 1-u, w2 = u",
    ]


def _coordinates(p):
    lines = [f"Cell a = {p.cell:g} mm, k = 2*pi/a", "(X, Y, Z) = k(x, y, z)"]
    if p.periods:
        lines += [f"Material 2 periods P = ({_xyz(p.periods)}) mm",
                  "Material 2 uses 2*pi*(x/Px, y/Py, z/Pz)"]
    modulated = p.variant != "Normal" and p.amplitude
    if any(p.phase_shift) or modulated:
        lines.append(f"Material {p.phase_target} shift = 2*pi*({_xyz(p.phase_shift)}) rad")
    if modulated:
        envelope = "u" if p.phase_target == 2 else "(1-u)"
        if p.variant == "TransitionPhase":
            envelope = "16u^2 (1-u)^2"
        lines += ["Local phase" if p.variant == "TransitionPhase" else "Persistent phase",
                  f"E = {'1' if p.fixed_blend else envelope}",
                  f"Add to Z: {p.amplitude:g} E sin(kx) sin(ky) sin(kz) rad"]
    return lines


def morph_method_text(values):
    p = MorphParameters.from_values(values)
    lines = []
    if p.distance_blend:
        terms = []
        for i, name in enumerate(p.materials, 1):
            radius = "h/2" if name in TPMS_FUNCTIONS or name in POROUS_MORPH else "d/2"
            terms.append(f"w{i}(D{i} - {radius})")
        lines += ["Solid boundary", " + ".join(terms) + " = 0"]
    else:
        lines += ["Blended surface F = w1 F1 + w2 F2",
                  "Solid: |F| / max(||grad F||, eps) <= h/2"]
    lines += ["", *_weights(p), "", *_coordinates(p)]
    if any(name in TPMS_FUNCTIONS for name in p.materials):
        native_pair = p.material_1 == "Re-Entrant" and not p.third_ratio
        lines.append("eps = 10^-6 * 2*pi/max(P)" if native_pair and p.periods
                     else "eps = 10^-6 k")
    for i, name in enumerate(p.materials, 1):
        lines += ["", f"Material {i} - {name}"]
        if name in TPMS_FUNCTIONS:
            lines.append(f"F{i} = {get_lattice_equation(name)}")
            if p.distance_blend:
                lines.append(f"D{i} = |F{i}| / max(||grad F{i}||, eps)")
        elif name in POROUS_MORPH:
            lines.append(f"Seed = {p.porous_seed:g}, L = geometric mean period")
            if name == "Gaussian Random Field":
                lines += [f"D{i} = L |sum cos(dot(v,j) + b)| / (2*pi*sqrt(12))",
                          "j = (X,Y,Z), 24 random unit vectors v and phases b"]
            else:
                n = 3 if name == "Stochastic Foam" else 2
                lines += [f"D{i} = L (r{n} - r1)/2", "r = sorted site distances in cell units"]
        else:
            lines.append(f"D{i} = distance to nearest strut axis")
            if name == "Re-Entrant":
                lines += [f"Inward angle = {p.angle:g} deg",
                          f"Inclined / vertical = {p.inclined:g} / {p.vertical:g} mm"]
    lines += ["", "Sample and boundary", f"X, Y, Z = ({_xyz(p.dimensions)}) mm",
              f"Mesh spacing = {p.spacing:g} mm",
              f"Solve h for relative density {100*p.target:g}%" if p.match_density
              else f"Wall thickness h = {p.thickness:g} mm"]
    if p.hybrid:
        lines.append(f"Strut diameter d = {p.diameter:g}" + (" h" if p.match_density else " mm"))
    if values.get("sandwich_enabled"):
        lines.append(f"Sandwich {values['sandwich_axis'].upper()} = {values['sandwich_thickness']:g} mm")
    return "\n".join(lines)
