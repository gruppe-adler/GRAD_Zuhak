"""How the roofs move in the wind: the same sums as in Scripts/Game/Clothesline/GZ_CanopyWindComponent.c, for previews and for the check that no pole comes through.
Bones are named by what they do: panel = cloth between two rafters, gable = what stands out over the last rafter, flap = hem hanging between two cords, corner = hem beyond the last cord."""
import math
LIFT, GABLE, FLAP = 0.045, 0.060, 0.070


def blow(speed, calm=2.5, full=15.0): t = min(1.0, max(0.0, (speed - calm) / (full - calm))); return t * t * (3 - 2 * t)


def offset(name, i, rest, d, k, ph):
    """rest = (across, up, along), d = wind direction (across, along), k = blow(), ph = running phase -> (across, up, along) in metres"""
    s = 1.0 if rest[0] > 0 else -1.0; gust = 0.72 + 0.28 * math.sin(ph * 0.37) * math.sin(ph * 0.23 + 1.3); a = ph * 2.1 - (rest[0] * d[0] + rest[2] * d[1]) * 1.6 + i * 0.7; w = 0.62 * math.sin(a) + 0.30 * math.sin(a * 1.83 + i * 1.9); out = s * d[0]; g = k * gust
    if name.startswith('panel'): v = min(0.060, max(-0.004, LIFT * g * (0.45 + 0.35 * out + 0.55 * w) + 0.0015 * w)); return s * 0.25 * v, 0.97 * v, 0.0
    if name.startswith('gable'): v = min(0.070, max(-0.002, GABLE * g * (0.30 + 0.70 * w) + 0.0020 * w)); return s * 0.20 * v, 0.98 * v, 0.0
    v = min(0.090, max(-0.002, FLAP * g * (0.50 * out + 0.60 * w) * (1.2 if name.startswith('corner') else 1.0) + 0.0020 * w)); return s * v, 0.25 * max(v, 0.0), 0.0
