"""Single source of truth for the 8192x8192 Plaques atlas: every piece gets the SAME texel density (px/m) in both
directions, so circles stay circular and text keeps its proportions on the model.

Used by make_textures.py (what to draw where) and build_gate.py (UV mapping of Gate_Plaque).
Atlas units: u, v in [0, 1], v up. Physical units: metres.

Before 2026-12-01 the rectangles were chosen by eye: the monk/poem panels (1.38 x 3.35 m) had a 778 x 2744 px rect
(stretched 1.45x sideways), the arch strips 3932 x 491 px for about 10.9 x 0.55 m (stretched about 2.5x sideways) and
the crests were drawn as ellipses.
"""
import math

ATLAS_PX = 8192          # 8K sheet since 2026-12-01 (user's call): about 1,200 px/m on every piece, above the 1,024 px/m rule
MARGIN_PX = 16

# --- physical sizes (match build_gate.py) -----------------------------------------------------------------------
PANEL_W, PANEL_H = 1.38, 3.35            # OUTER_PLAQUE_W, OUTER_PLAQUE_Z1 - OUTER_PLAQUE_Z0
TURRET_W, TURRET_H = 0.74, 1.02          # TURRET_PLAQUE_W, TURRET_PLAQUE_Z1 - TURRET_PLAQUE_Z0
R_LO, R_HI = 8.73 + 0.10, 8.73 + 0.65    # ARCH_R_PANEL_LO / HI
ARCH_HALF_CHORD = 5.14 - 0.02            # strips span x in [-(ARCH_HW - 0.02), +(ARCH_HW - 0.02)]
R_MID = 0.5 * (R_LO + R_HI)
STRIP_H = R_HI - R_LO                    # 0.55 m radial band
THETA_MAX = math.asin(ARCH_HALF_CHORD / R_MID)          # half angle of the strip
N_SEG = 72                                              # segments along the strip, equal ARC length each
SEG_LEN = 2 * THETA_MAX * R_MID / N_SEG                 # m per segment
CREST_SEGS = 6                                          # centre piece (crest) covers 6 segments
SIDE_SEGS = (N_SEG - CREST_SEGS) // 2                   # 33 segments of text on each side
CREST_W = CREST_SEGS * SEG_LEN
SIDE_W = SIDE_SEGS * SEG_LEN

# pieces: key -> (width_m, height_m)
PIECES = {}
for strip in ("welcome", "farewell"):
    PIECES["arch_%s_L" % strip] = (SIDE_W, STRIP_H)
    PIECES["arch_%s_C" % strip] = (CREST_W, STRIP_H)
    PIECES["arch_%s_R" % strip] = (SIDE_W, STRIP_H)
for key in ("buddha_left", "buddha_right", "poem_left", "poem_right"):
    PIECES[key] = (PANEL_W, PANEL_H)
for key in ("turret_wl", "turret_wr", "turret_fl", "turret_fr"):
    PIECES[key] = (TURRET_W, TURRET_H)


def _pack(density):
    """Shelf packing, tallest first. Returns {key: (x_px, y_px_from_bottom, w_px, h_px)} or None if it does not fit."""
    sizes = {k: (int(round(w * density)), int(round(h * density))) for k, (w, h) in PIECES.items()}
    order = sorted(sizes, key=lambda k: -sizes[k][1])
    placed, x, y, shelf_h = {}, MARGIN_PX, MARGIN_PX, 0
    for k in order:
        w, h = sizes[k]
        if x + w + MARGIN_PX > ATLAS_PX:                      # new shelf
            x, y, shelf_h = MARGIN_PX, y + shelf_h + MARGIN_PX, 0
        if y + h + MARGIN_PX > ATLAS_PX or w + 2 * MARGIN_PX > ATLAS_PX:
            return None
        placed[k] = (x, y, w, h)
        x += w + MARGIN_PX
        shelf_h = max(shelf_h, h)
    return placed


def _best():
    for density in range(2000, 300, -2):
        placed = _pack(float(density))
        if placed:
            return float(density), placed
    raise RuntimeError("plaque pieces do not fit the atlas")


DENSITY, _PLACED = _best()            # px per metre, both directions
UM = DENSITY / ATLAS_PX               # atlas units per metre

# key -> (u0, v0, u1, v1)
UV_RECTS = {k: (x / ATLAS_PX, y / ATLAS_PX, (x + w) / ATLAS_PX, (y + h) / ATLAS_PX) for k, (x, y, w, h) in _PLACED.items()}


def rect_of(key):
    return UV_RECTS[key]


def to_uv(key, x_m, y_m):
    """Position in metres from the lower left corner of a piece -> atlas (u, v)."""
    u0, v0, _, _ = UV_RECTS[key]
    return u0 + x_m * UM, v0 + y_m * UM


if __name__ == "__main__":
    print("density %.0f px/m, atlas units per metre %.5f" % (DENSITY, UM))
    print("strip: arc half angle %.4f rad, segment %.4f m, side piece %.3f m, crest piece %.3f m, band %.2f m"
          % (THETA_MAX, SEG_LEN, SIDE_W, CREST_W, STRIP_H))
    used_top = max(v1 for (_, _, _, v1) in UV_RECTS.values())
    for k, (u0, v0, u1, v1) in sorted(UV_RECTS.items()):
        w_m, h_m = PIECES[k]
        print("  %-18s u %.4f..%.4f  v %.4f..%.4f   %4d x %4d px for %.3f x %.3f m  (aspect px %.4f vs m %.4f)"
              % (k, u0, u1, v0, v1, round((u1 - u0) * ATLAS_PX), round((v1 - v0) * ATLAS_PX), w_m, h_m,
                 (u1 - u0) / (v1 - v0), w_m / h_m))
    print("highest used v: %.4f" % used_top)
