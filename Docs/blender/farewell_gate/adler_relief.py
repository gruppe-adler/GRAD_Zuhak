"""Reconstruct 3D sandstone bas-relief heightfield & masks from _scratch/monk_eagle_ref.jpg.

Builds the abstract monk-robed facepalming winged eagle relief (NEVER reuses any other asset):
  - Silhouette stele mask via warm sandstone chroma vs neutral grey backdrop
  - De-inking 3x3 dilation pass at native resolution to suppress 2D sketch outlines
  - Fast O(N) separable 3-pass box blur (Gaussian approximation) in pure numpy
  - True 3D anatomical macro-volume + multi-band high-pass chisel, feather, drapery, and rock detail
"""
import os
import numpy as np
from tiff_io import load_image_rgba

HERE = os.path.dirname(os.path.abspath(__file__))
REF_PATH = os.path.join(HERE, "_scratch", "monk_eagle_ref.jpg")


def _bilinear_resample(arr, out_h, out_w):
    """Bilinearly resample (H, W) or (H, W, C) float32 array to (out_h, out_w[, C])."""
    h, w = arr.shape[:2]
    if h == out_h and w == out_w:
        return arr.copy()
    ys = np.linspace(0.0, h - 1.0, out_h, dtype=np.float32)
    xs = np.linspace(0.0, w - 1.0, out_w, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)
    wy = (ys - y0)[:, None]
    wx = (xs - x0)[None, :]
    if arr.ndim == 2:
        top = arr[y0[:, None], x0[None, :]] * (1.0 - wx) + arr[y0[:, None], x1[None, :]] * wx
        bot = arr[y1[:, None], x0[None, :]] * (1.0 - wx) + arr[y1[:, None], x1[None, :]] * wx
        return (top * (1.0 - wy) + bot * wy).astype(np.float32)
    wy = wy[..., None]
    wx = wx[..., None]
    top = arr[y0[:, None], x0[None, :], :] * (1.0 - wx) + arr[y0[:, None], x1[None, :], :] * wx
    bot = arr[y1[:, None], x0[None, :], :] * (1.0 - wx) + arr[y1[:, None], x1[None, :], :] * wx
    return (top * (1.0 - wy) + bot * wy).astype(np.float32)


def _box_blur_1d(arr, radius, axis):
    if radius <= 0:
        return arr
    k = 2 * radius + 1
    pad_width = [(0, 0)] * arr.ndim
    pad_width[axis] = (radius + 1, radius)
    p = np.pad(arr, pad_width, mode="edge")
    cs = np.cumsum(p, axis=axis, dtype=np.float64)
    sl_hi = [slice(None)] * arr.ndim
    sl_lo = [slice(None)] * arr.ndim
    sl_hi[axis] = slice(k, None)
    sl_lo[axis] = slice(0, -k)
    return ((cs[tuple(sl_hi)] - cs[tuple(sl_lo)]) / float(k)).astype(np.float32)


def blur2d(arr, radius_px):
    """Fast O(N) 3-pass separable box blur (smooth Gaussian approximation)."""
    r = int(round(radius_px))
    if r <= 0:
        return arr.copy()
    out = arr.astype(np.float32)
    for _ in range(3):
        out = _box_blur_1d(out, r, axis=0)
        out = _box_blur_1d(out, r, axis=1)
    return out


def _max_filter_3x3(arr):
    p = np.pad(arr, 1, mode="edge")
    out = p[1:-1, 1:-1].copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            y0, y1 = 1 + dy, p.shape[0] - 1 + dy
            x0, x1 = 1 + dx, p.shape[1] - 1 + dx
            out = np.maximum(out, p[y0:y1, x0:x1])
    return out


def build_adler_height_and_masks(out_w, out_h):
    """Return (height_m_full, height_m_mesh, stele, cove) top-to-bottom float32 arrays."""
    rgb = load_image_rgba(REF_PATH)[..., :3]
    # Native-resolution warm sandstone stele segmentation & outline-only de-inking
    stele_nat = np.clip(((rgb[..., 0] - rgb[..., 2]) - 0.032) / 0.040, 0.0, 1.0)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    lum_max3 = _max_filter_3x3(lum)
    w_ink = np.clip((lum_max3 - lum - 0.11) / 0.16, 0.0, 0.60)
    clean_lum_nat = lum * (1.0 - w_ink) + lum_max3 * w_ink

    # Smoothly upsample de-inked luminance & stele mask to target resolution
    clean_lum = _bilinear_resample(clean_lum_nat, out_h, out_w)
    lum_n = np.clip((clean_lum - 0.16) / 0.56, 0.0, 1.0)
    stele = np.clip(_bilinear_resample(stele_nat, out_h, out_w), 0.0, 1.0)

    # Normalized coordinates: u in [-1, +1] left-to-right, v in [0, 1] top-to-bottom
    u = np.linspace(-1.0, 1.0, out_w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, out_h, dtype=np.float32)[:, None]

    # Inner recessed arched alcove mask (smooth 4% edge)
    arch_r2 = (u / 0.71) ** 2 + (np.maximum(0.0, 0.39 - v) / 0.28) ** 2
    cove_arch = np.clip((1.0 - np.sqrt(np.maximum(arch_r2, 1e-8))) / 0.06, 0.0, 1.0)
    cove_side = np.clip((0.71 - np.abs(u)) / 0.04, 0.0, 1.0)
    cove_bot = np.clip((0.89 - v) / 0.04, 0.0, 1.0)
    cove = np.where(v < 0.39, cove_arch, cove_side) * cove_bot * stele

    # Outer rock-cut arched stele frame & bottom plinth ledge
    ledge = np.clip((v - 0.88) / 0.03, 0.0, 1.0) * 0.025
    frame_h = (0.042 + ledge) * stele * (1.0 - cove)

    # Anatomical macro-volumes inside alcove (heights above -0.125m back wall)
    # 1. Left & right spread sandstone wings (+0.065m)
    lw_taper = -0.61 + 0.08 * np.clip((v - 0.45) / 0.32, 0.0, 1.0)
    lw_arch = ((u + 0.41) / 0.21) ** 2 + (np.maximum(0.0, 0.38 - v) / 0.10) ** 2
    lw_in = ((u >= lw_taper) & (u <= -0.20) & (v >= 0.28) & (v <= 0.77) & (lw_arch < 1.0)).astype(np.float32)

    rw_taper = 0.64 - 0.08 * np.clip((v - 0.45) / 0.33, 0.0, 1.0)
    rw_arch = ((u - 0.42) / 0.22) ** 2 + (np.maximum(0.0, 0.38 - v) / 0.10) ** 2
    rw_in = ((u >= 0.20) & (u <= rw_taper) & (v >= 0.28) & (v <= 0.78) & (rw_arch < 1.0)).astype(np.float32)
    h_wings = 0.065 * np.maximum(lw_in, rw_in)

    # 2. Monk-robed torso & skirt (+0.165m rounded half-cylinder)
    t_body = np.clip((v - 0.36) / 0.47, 0.0, 1.0)
    hw_body = 0.27 - 0.03 * np.sin(t_body * np.pi)
    body_mask = ((v >= 0.36) & (v <= 0.83)).astype(np.float32)
    h_body = 0.165 * np.sqrt(np.maximum(0.0, 1.0 - (u / hw_body) ** 2)) * body_mask

    # 3. Eagle head & beak (+0.175m)
    h_head = 0.175 * np.sqrt(np.maximum(0.0, 1.0 - (u / 0.14) ** 2 - ((v - 0.31) / 0.085) ** 2))

    # 4. Raised right sleeve & facepalming feathered hand (+0.205m highest focal relief)
    h_elbow = 0.185 * np.sqrt(np.maximum(0.0, 1.0 - ((u + 0.26) / 0.13) ** 2 - ((v - 0.47) / 0.09) ** 2))
    # Interpolated forearm segment between (-0.26, 0.47) and (-0.12, 0.30)
    h_arm_r = np.zeros((out_h, out_w), dtype=np.float32)
    for k in range(5):
        s = k / 4.0
        uc = -0.26 + 0.14 * s
        vc = 0.47 - 0.17 * s
        amp = 0.185 + 0.020 * s
        h_arm_r = np.maximum(
            h_arm_r,
            amp * np.sqrt(np.maximum(0.0, 1.0 - ((u - uc) / 0.13) ** 2 - ((v - vc) / 0.092) ** 2)),
        )

    # 5. Lowered left sleeve & feathered wing-hand (+0.175m)
    h_arm_l = np.zeros((out_h, out_w), dtype=np.float32)
    for vc in np.linspace(0.43, 0.69, 6):
        h_arm_l = np.maximum(
            h_arm_l,
            0.175 * np.sqrt(np.maximum(0.0, 1.0 - ((u - 0.27) / 0.10) ** 2 - ((v - vc) / 0.075) ** 2)),
        )

    # 6. Two taloned feet on plinth (+0.155m)
    h_foot_l = 0.155 * np.sqrt(np.maximum(0.0, 1.0 - ((u + 0.19) / 0.13) ** 2 - ((v - 0.86) / 0.05) ** 2))
    h_foot_r = 0.155 * np.sqrt(np.maximum(0.0, 1.0 - ((u - 0.20) / 0.13) ** 2 - ((v - 0.86) / 0.05) ** 2))

    fig_above_wall = np.maximum.reduce([h_wings, h_body, h_head, h_elbow, h_arm_r, h_arm_l, h_foot_l, h_foot_r])
    fig_above_wall = blur2d(fig_above_wall, max(1, int(round(out_w * 0.007))))

    alcove_h = (-0.130 + 0.72 * fig_above_wall) * cove
    macro_h = frame_h + alcove_h

    # Multi-scale sculptural relief & chisel, feather, drapery, and rock fracture detail from monk_eagle_ref.jpg
    lum_broad = blur2d(lum_n, max(2, int(round(out_w * 0.032))))
    lum_med = blur2d(lum_n, max(1, int(round(out_w * 0.006))))
    sculpt_h = stele * (
        0.068 * (lum_n - 0.42) * cove +
        0.062 * (lum_med - lum_broad) +
        0.042 * (lum_n - lum_med)
    )

    height_m_full = np.clip(macro_h + sculpt_h, -0.145, 0.135).astype(np.float32)
    height_m_mesh = blur2d(height_m_full, max(1, int(round(out_w * 0.0035)))).astype(np.float32)
    return height_m_full, height_m_mesh, stele.astype(np.float32), cove.astype(np.float32)
