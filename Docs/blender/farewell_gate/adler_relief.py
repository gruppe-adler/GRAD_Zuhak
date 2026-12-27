"""The monk-robed facepalming eagle relief on the welcome side: one height map for the mesh and for the texture (NEVER reuses any other asset).

Until 2026-12-26 the figure was a stack of ellipses with the picture's brightness on top; the two did not line up, which showed as a blurred double image."""
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HEIGHT = os.path.join(HERE, "adler_height.npz")          # made by adler_depth.py from the reference picture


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


def build_adler_height_and_masks(out_w, out_h):
    """(height_m_full, height_m_mesh, stele, cove), top to bottom, float32. height_m_mesh is what a mesh with 1 cm cells can show; the texture's
    normals carry only full minus mesh, or every fold would be shaded twice."""
    z = np.load(HEIGHT)
    full = z["height"].astype(np.float32) / 65535.0 * 0.4 - 0.2
    cell = full.shape[1] / 138.0                       # source pixels per centimetre
    mesh = blur2d(full, cell * 0.5)
    step = max(int(full.shape[1] / out_w * 0.5), 0)          # going down in size: average first
    pre = (lambda a: blur2d(a, step)) if step > 1 else (lambda a: a)
    return (_bilinear_resample(pre(full), out_h, out_w), _bilinear_resample(mesh, out_h, out_w),
            _bilinear_resample(z["stele"].astype(np.float32) / 255.0, out_h, out_w), _bilinear_resample(z["cove"].astype(np.float32) / 255.0, out_h, out_w))
