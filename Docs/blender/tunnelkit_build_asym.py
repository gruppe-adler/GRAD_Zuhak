"""Asymmetric TT tunnel kit builder (extends tunnelkit_build_clear.py).
Makes tunnel cross-sections asymmetric (off-center pointed crown, unequal left/right wall bulge & lean,
gentle walkable floor cross-tilt, stronger rock noise) while keeping the exact shared S/C/P socket rings
and plan geometry so every piece snaps together seamlessly.

Run (headless):
  blender.exe --factory-startup -b --python Docs/blender/tunnelkit_build_asym.py
Environment:
  CL_OUT_DIR=<folder>   default Docs/blender/redesign_staging/asym
  CL_ONLY=a,b           optional comma-separated name filter
"""
import math
import os
from mathutils import Vector, noise

ADDON = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
CLEAR_PY = os.path.join(ADDON, "Docs", "blender", "tunnelkit_build_clear.py")

CL_NORUN = True
globals()["CL_NORUN"] = True
exec(open(CLEAR_PY, encoding="utf-8").read(), globals())

OUT = os.environ.get("CL_OUT_DIR", os.path.join(ADDON, "Docs", "blender", "redesign_staging", "asym"))

# Stronger organic wall roughness (noise only moves away from the void, so clear size is preserved)
CLASSES["S"]["wall_amp"] = 0.22
CLASSES["C"]["wall_amp"] = 0.15
CLASSES["P"]["wall_amp"] = 0.07


def mk_asym_profile(hw_r, hw_l, H, r, peak_x=0.0, peak_boost=0.0, lean_r=0.0, lean_l=0.0, tilt=0.0, nf=4, na=6):
    """24-point asymmetric profile point-for-point compatible with mk_profile(nf=4, na=6)."""
    cr = min(0.24, min(hw_r, hw_l) * 0.35)
    zws_r = r + 0.52 * (H - r)
    zws_l = r + 0.58 * (H - r)

    right = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        x = hw_r - r + r * math.cos(a)
        z = r + r * math.sin(a) + tilt * (x / max(hw_r, 0.1))
        right.append((x, z))
    right.append((hw_r + lean_r, zws_r))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        t = i / na
        x = (cr + peak_x) + (hw_r + lean_r - (cr + peak_x)) * math.cos(a)
        z = zws_r + (H + peak_boost * (t ** 1.7) - zws_r) * math.sin(a)
        right.append((x, z))

    left = []
    for k in range(nf + 1):
        a = math.radians(-90 + 90 * k / nf)
        x = -(hw_l - r + r * math.cos(a))
        z = r + r * math.sin(a) + tilt * (x / max(hw_l, 0.1))
        left.append((x, z))
    left.append((-hw_l + lean_l, zws_l))
    for i in range(1, na + 1):
        a = math.radians(90 * i / na)
        t = i / na
        x = (-cr + peak_x) - (hw_l - lean_l + (-cr + peak_x)) * math.cos(a)
        z = zws_l + (H + peak_boost * (t ** 1.7) - zws_l) * math.sin(a)
        left.append((x, z))

    return right + list(reversed(left))


def corridor(piece, samples, variant="", bend_bias=0.0):
    c = CLASSES[piece.cls]
    v = VARIANTS[(piece.cls, variant)]
    piece.noise = v.get("noise", 1.0)
    var = variation(piece, samples, variant, bend_bias)
    piece.path = samples
    dist = arc_lengths(samples)
    L = dist[-1]
    ramp = max(0.25, min(W_RAMP, L / 2 - W_EASE))
    ph = seed_of(piece.name) * 6.283185

    inners = []
    for i, (hw, H, sh) in enumerate(var):
        s = dist[i]
        e = min(s, L - s)
        kw = smooth(clamp01((e - W_EASE) / ramp))
        if piece.cls == "S" and variant == "A":
            # Neck variant stays tight, but still gets subtle asymmetry & pointed roof
            n_asym = noise.noise(Vector((s * 0.4 + ph, 2.3, 1.1)))
            peak_x = kw * 0.14 * math.sin(s * 0.7 + ph)
            peak_boost = kw * 0.22
            tilt = kw * 0.03 * math.sin(s * 0.5 + ph)
            inners.append(mk_asym_profile(hw + kw * 0.05 * n_asym, hw - kw * 0.05 * n_asym, H, c["r"],
                                          peak_x=peak_x, peak_boost=peak_boost, tilt=tilt))
        else:
            n1 = noise.noise(Vector((s * 0.38 + ph, 1.7, 0.5)))
            n2 = noise.noise(Vector((s * 0.55 + ph * 1.7, 4.2, 2.1)))
            asym_w = kw * (0.18 * n1)
            # Keep minimum half-width safe (>= 0.66 m for S -> >= 1.32 m total)
            min_hw = 0.66 if piece.cls == "S" else (0.58 if piece.cls == "C" else 0.50)
            hw_r = max(min_hw, hw + asym_w)
            hw_l = max(min_hw, hw - asym_w * 0.8 + kw * 0.08 * n2)
            peak_x = kw * (0.24 * math.sin(s * 0.65 + ph))
            peak_boost = kw * (0.28 if piece.cls == "S" else (0.12 if piece.cls == "C" else 0.04))
            lean_r = kw * (0.14 * n2)
            lean_l = kw * (-0.16 * n1)
            tilt_amp = 0.055 if piece.cls == "S" else (0.035 if piece.cls == "C" else 0.015)
            tilt = kw * tilt_amp * math.sin(s * 0.55 + ph * 0.7)
            inners.append(mk_asym_profile(hw_r, hw_l, H, c["r"], peak_x=peak_x, peak_boost=peak_boost,
                                          lean_r=lean_r, lean_l=lean_l, tilt=tilt))

    # Towards the openings every section goes back to the shared ring, point for point. mk_asym_profile has its own crown width and
    # shoulder heights even with all its offsets at zero: unblended, the ends were up to 3.5 cm off the ring (the light arch line)
    for i, (hw, H, _) in enumerate(var):
        e = min(dist[i], L - dist[i])
        kw = smooth(clamp01((e - W_EASE) / ramp))
        inners[i] = lerp_profile(mk_profile(hw, H, c["r"]), inners[i], kw)

    outers = [offset(p, SHELL) for p in inners]
    sweep(piece.bm, samples, inners, outers, mat=MAT_EARTH, shifts=[sh for _, _, sh in var], us=tube_u(samples))
    piece.socket(samples[0][0], -samples[0][1], u_way=-1)
    piece.socket(samples[-1][0], samples[-1][1])
    return var


if __name__ == "__main__":
    run()
