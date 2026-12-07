"""Automated agricultural canal spline extractor for Arma Reforger / Enfusion.

Detects irrigation channels in agricultural fields from an aligned satellite
imagery map + Enfusion terrain heightmap, skeletons and bridges tree-occluded
gaps into continuous downhill-oriented SplineShapeEntity splines, and writes a
non-destructive layer file (`worlds/gradzuhak_Layers/irrigationsystem_auto.layer`).
"""

from __future__ import annotations

import argparse
import hashlib
import heapq
import math
import os
import re
import struct
from collections import defaultdict, deque
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString
from shapely.ops import unary_union

Image.MAX_IMAGE_PIXELS = None

WORLD_SIZE_M = 2048.0
HEIGHT_SCALE = 0.007470000069588423
HEIGHT_OFFSET = -48.95091247558594

DEFAULT_SATMAP = r"C:\QGIS\ArmaTerrainExport\bamiyanhighway\2200\archive\satmap_20260913_221958.png"
DEFAULT_REPO = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
DEFAULT_OUT_LAYER = r"worlds\gradzuhak_Layers\irrigationsystem_auto.layer"


# ---------------------------------------------------------------------------
# Terrain & Enfusion Layer I/O
# ---------------------------------------------------------------------------

def load_terrain_heightmap(repo: str) -> np.ndarray:
    """Assemble the 2049x2049 world elevation array Y[Z, X] in meters."""
    tdata_dir = os.path.join(repo, "worlds", "Terrain", ".Data")
    h_raw = np.zeros((2049, 2049), dtype=np.uint16)
    for idx in range(256):
        tpath = os.path.join(tdata_dir, f"Terrain_{idx}.ttile")
        if not os.path.exists(tpath):
            continue
        with open(tpath, "rb") as f:
            tb = f.read()
        hp = tb.find(b"HGHT")
        if hp < 0:
            continue
        arr = np.frombuffer(tb[hp + 8 : hp + 8 + 33282], dtype="<u2").reshape((129, 129))
        tx = idx % 16
        tz = idx // 16
        h_raw[tz * 128 : tz * 128 + 129, tx * 128 : tx * 128 + 129] = arr
    return h_raw.astype(np.float64) * HEIGHT_SCALE + HEIGHT_OFFSET


def sample_elevation(y_grid: np.ndarray, x: float, z: float) -> float:
    """Bilinearly sample world elevation Y at world coordinates (x, z)."""
    fx = float(np.clip(x, 0.0, WORLD_SIZE_M - 1e-4))
    fz = float(np.clip(z, 0.0, WORLD_SIZE_M - 1e-4))
    x0 = int(math.floor(fx))
    z0 = int(math.floor(fz))
    x1 = min(x0 + 1, 2048)
    z1 = min(z0 + 1, 2048)
    tx = fx - x0
    tz = fz - z0
    v00 = y_grid[z0, x0]
    v10 = y_grid[z0, x1]
    v01 = y_grid[z1, x0]
    v11 = y_grid[z1, x1]
    return float(
        v00 * (1.0 - tx) * (1.0 - tz)
        + v10 * tx * (1.0 - tz)
        + v01 * (1.0 - tx) * tz
        + v11 * tx * tz
    )


def parse_layer_shapes(layer_path: str) -> List[Tuple[str, str, List[Tuple[float, float, float]]]]:
    """Parse PolylineShapeEntity and SplineShapeEntity point lists from a .layer file (applying entity yaw)."""
    if not os.path.exists(layer_path):
        return []
    with open(layer_path, "r", encoding="utf-8", errors="ignore") as f:
        txt = f.read()

    shapes: List[Tuple[str, str, List[Tuple[float, float, float]]]] = []
    pos_re = re.compile(r"Position\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)")
    hdr_re = re.compile(
        r"coords\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\n"
        r"(?:\s*angles\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\n)?"
        r"(?:[^{}\n]*\n){0,8}?\s*Points\s*\{"
    )
    for m in hdr_re.finditer(txt):
        cx, cy, cz = float(m.group(1)), float(m.group(2)), float(m.group(3))
        yaw = math.radians(float(m.group(5))) if m.group(5) else 0.0
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        depth = 1
        j = m.end()
        n = len(txt)
        while j < n and depth > 0:
            ch = txt[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            j += 1
        pbody = txt[m.end() : j - 1]
        pts = []
        for a, b, c in pos_re.findall(pbody):
            lx, ly, lz = float(a), float(b), float(c)
            wx = cx + (lx * cy_a + lz * sy_a)
            wz = cz + (-lx * sy_a + lz * cy_a)
            pts.append((wx, cy + ly, wz))
        if len(pts) >= 2:
            pre = txt[max(0, m.start() - 120) : m.start()]
            lines = [ln.strip() for ln in pre.splitlines() if ln.strip()]
            name = lines[-1].rstrip("{").strip() if lines else ""
            shapes.append(("Shape", name, pts))
    return shapes


def parse_existing_guids(layer_path: str) -> set:
    """Collect all 16-char GUIDs from an existing .layer file to avoid collisions."""
    if not os.path.exists(layer_path):
        return set()
    with open(layer_path, "r", encoding="utf-8", errors="ignore") as f:
        txt = f.read()
    return set(re.findall(r"\{([0-9A-Fa-f]{16})\}", txt)) | set(re.findall(r'"([0-9A-Fa-f]{16})"', txt))


def parse_building_coords(layers_dir: str) -> List[Tuple[float, float]]:
    """Extract (X, Z) coords of actual structure/building entities across town/village layers."""
    pts: List[Tuple[float, float]] = []
    pat = re.compile(
        r'([A-Za-z0-9_]+)\s*:\s*"[^"]*Prefabs/Structures/(?!Irrigation|Infrastructure/Bridges)[^"]+"\s*\{'
    )
    structure_layers = (
        "village.layer",
        "village_central.layer",
        "Town_east.layer",
        "houses.layer",
        "compounds.layer",
        "walls.layer",
        "womansgarden.layer",
    )
    for fn in structure_layers:
        p = os.path.join(layers_dir, fn)
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        for m in pat.finditer(txt):
            depth = 1
            j = m.end()
            n = len(txt)
            while j < n and depth > 0:
                ch = txt[j]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                j += 1
            block = txt[m.end() : j - 1]
            for a, _b, c in re.findall(r"^\s*coords\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", block, re.M):
                pts.append((float(a), float(c)))
    return pts


# ---------------------------------------------------------------------------
# Pure-NumPy Image Processing Primitives
# ---------------------------------------------------------------------------

def gaussian_kernel_1d(sigma: float, order: int = 0) -> np.ndarray:
    """Create 1D Gaussian or derivative-of-Gaussian kernel."""
    radius = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=np.float64)
    g = np.exp(-0.5 * (x / sigma) ** 2)
    g /= g.sum()
    if order == 0:
        return g
    if order == 1:
        return -(x / (sigma ** 2)) * g
    if order == 2:
        return ((x ** 2 - sigma ** 2) / (sigma ** 4)) * g
    raise ValueError(f"Unsupported derivative order {order}")


def convolve_sep(arr: np.ndarray, kx: np.ndarray, ky: np.ndarray) -> np.ndarray:
    """Separable 2D convolution using edge-replicated padding."""
    rx = len(kx) // 2
    ry = len(ky) // 2
    # Horizontal pass
    px = np.pad(arr, ((0, 0), (rx, rx)), mode="edge")
    out_x = np.zeros_like(arr, dtype=np.float64)
    for i, w in enumerate(kx):
        out_x += w * px[:, i : i + arr.shape[1]]
    # Vertical pass
    py = np.pad(out_x, ((ry, ry), (0, 0)), mode="edge")
    out_y = np.zeros_like(arr, dtype=np.float64)
    for j, w in enumerate(ky):
        out_y += w * py[j : j + arr.shape[0], :]
    return out_y

def gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    k = gaussian_kernel_1d(sigma, 0)
    return convolve_sep(arr, k, k)


def binary_box_dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    """Fast exact separable square dilation in pure NumPy."""
    if radius <= 0:
        return mask.copy()
    h, w = mask.shape
    r = int(radius)
    # Horizontal box sum
    padded = np.pad(mask.astype(np.int32), ((0, 0), (r, r)), mode="constant", constant_values=0)
    cs = np.cumsum(padded, axis=1)
    cs = np.pad(cs, ((0, 0), (1, 0)), mode="constant", constant_values=0)
    horiz = (cs[:, 2 * r + 1 : 2 * r + 1 + w] - cs[:, :w]) > 0
    # Vertical box sum
    padded_v = np.pad(horiz.astype(np.int32), ((r, r), (0, 0)), mode="constant", constant_values=0)
    csv = np.cumsum(padded_v, axis=0)
    csv = np.pad(csv, ((1, 0), (0, 0)), mode="constant", constant_values=0)
    return (csv[2 * r + 1 : 2 * r + 1 + h, :] - csv[:h, :]) > 0


def binary_box_erode(mask: np.ndarray, radius: int) -> np.ndarray:
    """Fast exact separable square erosion via duality."""
    return ~binary_box_dilate(~mask, radius)


def binary_disk_morph(mask: np.ndarray, radius: int, op: str) -> np.ndarray:
    """Fast octagon-approximated disk dilation/erosion using two box passes."""
    if radius <= 0:
        return mask.copy()
    # A box pass of radius r followed by a 3x3 cross/box smooths corners, or
    # for large radii in field mask, 2 box passes give near-circular support.
    if op == "close":
        return binary_box_erode(binary_box_dilate(mask, radius), radius)
    if op == "open":
        return binary_box_dilate(binary_box_erode(mask, radius), radius)
    if op == "dilate":
        return binary_box_dilate(mask, radius)
    if op == "erode":
        return binary_box_erode(mask, radius)
    raise ValueError(op)


def sample_bilinear(arr: np.ndarray, y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Vectorized bilinear interpolation on a 2D float64 array."""
    h, w = arr.shape
    xc = np.clip(x, 0.0, w - 1.0001)
    yc = np.clip(y, 0.0, h - 1.0001)
    x0 = xc.astype(np.int32)
    y0 = yc.astype(np.int32)
    x1 = x0 + 1
    y1 = y0 + 1
    fx = xc - x0
    fy = yc - y0
    return (
        arr[y0, x0] * (1.0 - fx) * (1.0 - fy)
        + arr[y0, x1] * fx * (1.0 - fy)
        + arr[y1, x0] * (1.0 - fx) * fy
        + arr[y1, x1] * fx * fy
    )


def hysteresis_threshold(score: np.ndarray, high_thr: float, low_thr: float) -> np.ndarray:
    """Connected-component hysteresis thresholding via iterative 8-neighbor growth."""
    low = score >= low_thr
    cur = score >= high_thr
    if not np.any(cur):
        return cur
    # Dilate cur by 1 px within low until convergence
    for _ in range(2500):
        p = np.pad(cur, 1, mode="constant", constant_values=False)
        dil = (
            p[:-2, :-2] | p[:-2, 1:-1] | p[:-2, 2:]
            | p[1:-1, :-2] | p[1:-1, 1:-1] | p[1:-1, 2:]
            | p[2:, :-2] | p[2:, 1:-1] | p[2:, 2:]
        )
        nxt = dil & low
        if np.array_equal(nxt, cur):
            break
        cur = nxt
    return cur


def zhang_suen_thin(binary: np.ndarray) -> np.ndarray:
    """Vectorized Zhang-Suen thinning returning a 1-pixel 8-connected skeleton."""
    img = binary.astype(np.uint8).copy()
    # Pad border with zeros so border pixels stay 0
    img[0, :] = 0
    img[-1, :] = 0
    img[:, 0] = 0
    img[:, -1] = 0

    for _ in range(80):
        changed = False
        for step in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]
            center = img[1:-1, 1:-1]

            b = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            # 0->1 transitions in p2,p3,p4,p5,p6,p7,p8,p9,p2
            a = (
                ((p2 == 0) & (p3 == 1)).astype(np.uint8)
                + ((p3 == 0) & (p4 == 1)).astype(np.uint8)
                + ((p4 == 0) & (p5 == 1)).astype(np.uint8)
                + ((p5 == 0) & (p6 == 1)).astype(np.uint8)
                + ((p6 == 0) & (p7 == 1)).astype(np.uint8)
                + ((p7 == 0) & (p8 == 1)).astype(np.uint8)
                + ((p8 == 0) & (p9 == 1)).astype(np.uint8)
                + ((p9 == 0) & (p2 == 1)).astype(np.uint8)
            )
            cond_base = (center == 1) & (b >= 2) & (b <= 6) & (a == 1)
            if step == 0:
                cond = cond_base & ((p2 * p4 * p6) == 0) & ((p4 * p6 * p8) == 0)
            else:
                cond = cond_base & ((p2 * p4 * p8) == 0) & ((p2 * p6 * p8) == 0)
            if np.any(cond):
                center[cond] = 0
                changed = True
        if not changed:
            break
    return img.astype(bool)


# ---------------------------------------------------------------------------
# Field Mask Construction (0.5 m/px = 4096x4096)
# ---------------------------------------------------------------------------

def build_field_mask(
    sat_4k: np.ndarray,
    y_grid: np.ndarray,
    roads: Sequence,
    paths: Sequence,
    rivers: Sequence,
    buildings: Sequence[Tuple[float, float]],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build agricultural field mask and auxiliary masks at 0.5 m/px without road-erosion dead zones."""
    y_north = np.flipud(y_grid[:2048, :2048])
    y_4k_im = Image.fromarray(y_north.astype(np.float32), mode="F").resize((4096, 4096), Image.BILINEAR)
    y_4k = np.array(y_4k_im, dtype=np.float64)

    y_sm = gaussian_blur(y_4k, sigma=4.0)
    dy, dx = np.gradient(y_sm, 0.5, 0.5)
    slope = np.hypot(dx, dy)

    flat_valley = (y_4k < -10.0) & (slope < 0.22)

    r = sat_4k[:, :, 0]
    g = sat_4k[:, :, 1]
    b = sat_4k[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    exg = 2.0 * g - r - b

    def w2p(wx: float, wz: float) -> Tuple[float, float]:
        return (wx * 2.0, (WORLD_SIZE_M - wz) * 2.0)

    def poly_len(pts_list: Sequence[Tuple[float, float, float]]) -> float:
        return sum(
            math.hypot(pts_list[i + 1][0] - pts_list[i][0], pts_list[i + 1][2] - pts_list[i][2])
            for i in range(len(pts_list) - 1)
        )

    # 1. Cultivated green seed across entire flat valley (NO road erosion before closing!)
    veg_seed = flat_valley & ((exg > 4.0) | (g > r + 0.5))
    veg_1k = veg_seed.reshape(1024, 4, 1024, 4).max(axis=(1, 3))
    closed_1k = binary_disk_morph(veg_1k, 16, "close")

    # 2. Separate north-of-highway arid scraps using perimeter highways + rivers on 1024x1024
    perim_im = Image.new("L", (1024, 1024), 0)
    pdr = ImageDraw.Draw(perim_im)
    for _t, _nm, pts in rivers:
        xy = [(p[0] * 0.5, (WORLD_SIZE_M - p[2]) * 0.5) for p in pts]
        if len(xy) >= 2:
            pdr.line(xy, fill=255, width=2)
    for _t, nm, pts in roads:
        if poly_len(pts) >= 500.0 or nm in ("mainhighway", "road_eastedge", "road_northeast", "road_southedge"):
            xy = [(p[0] * 0.5, (WORLD_SIZE_M - p[2]) * 0.5) for p in pts]
            if len(xy) >= 2:
                pdr.line(xy, fill=255, width=2)
    perim_bar_1k = np.array(perim_im, dtype=np.uint8) > 0

    # Connected components of closed_1k & ~perim_bar_1k: keep true agricultural regions
    sep_1k = closed_1k & (~perim_bar_1k)
    visited = np.zeros_like(sep_1k, dtype=bool)
    kept_1k = np.zeros_like(sep_1k, dtype=bool)
    ys_c, xs_c = np.nonzero(sep_1k)
    for sy, sx in zip(ys_c.tolist(), xs_c.tolist()):
        if visited[sy, sx]:
            continue
        comp = []
        q = deque([(sy, sx)])
        visited[sy, sx] = True
        veg_hits = 0
        while q:
            cy, cx = q.popleft()
            comp.append((cy, cx))
            if veg_1k[cy, cx]:
                veg_hits += 1
            for dy_c, dx_c in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny_c, nx_c = cy + dy_c, cx + dx_c
                if 0 <= ny_c < 1024 and 0 <= nx_c < 1024 and sep_1k[ny_c, nx_c] and not visited[ny_c, nx_c]:
                    visited[ny_c, nx_c] = True
                    q.append((ny_c, nx_c))
        area = len(comp)
        veg_frac = veg_hits / max(1, area)
        if area >= 1500 or (area >= 250 and veg_frac >= 0.42):
            for cy, cx in comp:
                kept_1k[cy, cx] = True

    # Heal the 2-px perimeter barrier splits inside kept agricultural zones
    kept_1k = binary_disk_morph(kept_1k, 2, "dilate") & closed_1k
    field_mask = np.repeat(np.repeat(kept_1k, 4, axis=0), 4, axis=1) & flat_valley

    # 3. Tree canopy detection & tight dense poplar forest subtraction
    lum_sm = gaussian_blur(lum, sigma=3.0)
    lum_sq_sm = gaussian_blur(lum * lum, sigma=3.0)
    lum_std = np.sqrt(np.maximum(0.0, lum_sq_sm - lum_sm * lum_sm))
    tree_raw = flat_valley & (g >= r - 6.0) & (
        ((lum < 50.0) & (exg < 17.0)) | ((lum < 86.0) & (lum_std > 10.5) & (exg < 14.0))
    )

    dense_seed = flat_valley & (g >= r - 6.0) & (lum < 58.0) & (exg < 16.0)
    tree_solid = binary_disk_morph(dense_seed, 3, "close")
    dense_forest = binary_disk_morph(tree_solid, 20, "open")
    dense_forest_buf = binary_disk_morph(dense_forest, 6, "dilate")
    field_mask &= ~dense_forest_buf

    # 4. Thin vector exclusions AFTER closing (no inflated dead zones!)
    rp_im = Image.new("L", (4096, 4096), 0)
    rp_dr = ImageDraw.Draw(rp_im)
    for _t, _name, pts in roads:
        xy = [w2p(p[0], p[2]) for p in pts]
        if len(xy) >= 2:
            rp_dr.line(xy, fill=255, width=14)  # 7 m road corridor
    for _t, _name, pts in paths:
        xy = [w2p(p[0], p[2]) for p in pts]
        if len(xy) >= 2:
            rp_dr.line(xy, fill=255, width=8)  # 4 m path corridor
    roads_paths_mask = np.array(rp_im, dtype=np.uint8) > 0

    riv_im = Image.new("L", (4096, 4096), 0)
    riv_dr = ImageDraw.Draw(riv_im)
    for _t, _name, pts in rivers:
        xy = [w2p(p[0], p[2]) for p in pts]
        if len(xy) >= 2:
            riv_dr.line(xy, fill=255, width=18)  # 9 m river corridor
    rivers_mask = np.array(riv_im, dtype=np.uint8) > 0

    bldg_im = Image.new("L", (4096, 4096), 0)
    bldg_dr = ImageDraw.Draw(bldg_im)
    for bx, bz in buildings:
        px, py = w2p(bx, bz)
        if 0 <= px < 4096 and 0 <= py < 4096:
            bldg_dr.ellipse((px - 12, py - 12, px + 12, py + 12), fill=255)  # 6 m radius per structure
    buildings_mask = np.array(bldg_im, dtype=np.uint8) > 0

    excl_mask = roads_paths_mask | rivers_mask | buildings_mask
    field_mask &= ~excl_mask
    field_mask = binary_disk_morph(field_mask, 2, "open")
    return field_mask, flat_valley, tree_raw, dense_forest_buf, excl_mask, buildings_mask, roads_paths_mask


# ---------------------------------------------------------------------------
# Multi-Scale Hessian & Multi-Cue Canal Scoring
# ---------------------------------------------------------------------------

def hessian_eig_2d(img: np.ndarray, sigma: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute sorted 2D Hessian eigenvalues (|l1| >= |l2|) and principal normal (nx, ny)."""
    g0 = gaussian_kernel_1d(sigma, 0)
    g1 = gaussian_kernel_1d(sigma, 1)
    g2 = gaussian_kernel_1d(sigma, 2)

    s2 = sigma * sigma
    hxx = convolve_sep(img, g2, g0) * s2
    hyy = convolve_sep(img, g0, g2) * s2
    hxy = convolve_sep(img, g1, g1) * s2

    tr = hxx + hyy
    diff = hxx - hyy
    disc = np.sqrt(diff * diff + 4.0 * hxy * hxy)
    ea = 0.5 * (tr + disc)
    eb = 0.5 * (tr - disc)

    swap = np.abs(eb) > np.abs(ea)
    l1 = np.where(swap, eb, ea)
    l2 = np.where(swap, ea, eb)

    # Principal eigenvector for l1: choose numerically stable branch of (H - l1*I)*v = 0
    vx1 = hxy
    vy1 = l1 - hxx
    vx2 = l1 - hyy
    vy2 = hxy
    use_first = (vx1 * vx1 + vy1 * vy1) >= (vx2 * vx2 + vy2 * vy2)
    vx = np.where(use_first, vx1, vx2)
    vy = np.where(use_first, vy1, vy2)
    norm = np.hypot(vx, vy)
    nx = np.where(norm > 1e-9, vx / (norm + 1e-9), 1.0)
    ny = np.where(norm > 1e-9, vy / (norm + 1e-9), 0.0)
    return l1, l2, nx, ny


def compute_canal_scores(
    sat_roi: np.ndarray,
    field_roi: np.ndarray,
    tree_roi: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, np.ndarray]]:
    """Compute primary (main water canal) and full (all field channels) detection scores."""
    r = sat_roi[:, :, 0]
    g = sat_roi[:, :, 1]
    b = sat_roi[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Soil-enhanced brightness suppresses green vegetation so bare-earth bunds/banks pop
    soil = lum - 0.55 * np.maximum(0.0, g - r)

    h, w = lum.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    bright_max = np.zeros_like(lum)
    dark_max = np.zeros_like(lum)
    best_nx = np.ones_like(lum)
    best_ny = np.zeros_like(lum)
    best_dark_nx = np.ones_like(lum)
    best_dark_ny = np.zeros_like(lum)

    for sigma in (1.0, 1.8, 2.8):
        l1_b, l2_b, nx_b, ny_b = hessian_eig_2d(soil, sigma)
        ratio_b = l2_b / (np.abs(l1_b) + 1e-6)
        tub_b = np.maximum(0.0, -l1_b) * np.exp(-0.5 * (ratio_b / 0.55) ** 2)
        upd_b = tub_b > bright_max
        bright_max = np.where(upd_b, tub_b, bright_max)
        best_nx = np.where(upd_b, nx_b, best_nx)
        best_ny = np.where(upd_b, ny_b, best_ny)

        l1_d, l2_d, nx_d, ny_d = hessian_eig_2d(lum, sigma)
        ratio_d = l2_d / (np.abs(l1_d) + 1e-6)
        tub_d = np.maximum(0.0, l1_d) * np.exp(-0.5 * (ratio_d / 0.55) ** 2)
        upd_d = tub_d > dark_max
        dark_max = np.where(upd_d, tub_d, dark_max)
        best_dark_nx = np.where(upd_d, nx_d, best_dark_nx)
        best_dark_ny = np.where(upd_d, ny_d, best_dark_ny)

    # Flanked-canal ("Oreo": bright earthen banks on BOTH sides of a dark water trough)
    flank_contrast = np.zeros_like(lum)
    for d in (2.5, 4.0):
        sl = sample_bilinear(soil, yy + d * best_dark_ny, xx + d * best_dark_nx)
        sr = sample_bilinear(soil, yy - d * best_dark_ny, xx - d * best_dark_nx)
        fc = np.minimum(sl, sr) - lum
        flank_contrast = np.maximum(flank_contrast, np.maximum(0.0, fc))

    # Parcel-boundary color contrast across +-8 px (+-4 m) perpendicular to bright ridge
    r_sm = gaussian_blur(r, 1.5)
    g_sm = gaussian_blur(g, 1.5)
    b_sm = gaussian_blur(b, 1.5)
    c_diff = np.sqrt(
        (sample_bilinear(r_sm, yy + 8.0 * best_ny, xx + 8.0 * best_nx)
         - sample_bilinear(r_sm, yy - 8.0 * best_ny, xx - 8.0 * best_nx)) ** 2
        + (sample_bilinear(g_sm, yy + 8.0 * best_ny, xx + 8.0 * best_nx)
           - sample_bilinear(g_sm, yy - 8.0 * best_ny, xx - 8.0 * best_nx)) ** 2
        + (sample_bilinear(b_sm, yy + 8.0 * best_ny, xx + 8.0 * best_nx)
           - sample_bilinear(b_sm, yy - 8.0 * best_ny, xx - 8.0 * best_nx)) ** 2
    )

    # Parallel plow-furrow suppressor: periodic repeating ridges inside same-color field
    rb_p4 = sample_bilinear(bright_max, yy + 4.0 * best_ny, xx + 4.0 * best_nx)
    rb_m4 = sample_bilinear(bright_max, yy - 4.0 * best_ny, xx - 4.0 * best_nx)
    rb_p7 = sample_bilinear(bright_max, yy + 7.0 * best_ny, xx + 7.0 * best_nx)
    rb_m7 = sample_bilinear(bright_max, yy - 7.0 * best_ny, xx - 7.0 * best_nx)
    periodic_strength = np.minimum(np.minimum(rb_p4, rb_m4), np.maximum(rb_p7, rb_m7))
    # Suppress only when parcel contrast across boundary is low (uniform interior field)
    furrow_penalty = np.exp(-0.5 * (np.maximum(0.0, periodic_strength - 4.0) / 8.0) ** 2 * np.clip(1.0 - c_diff / 35.0, 0.0, 1.0))

    # Tree-shadow suppressor on dark trough: require either bright flanks OR parcel boundary contrast
    d_cdiff = np.sqrt(
        (sample_bilinear(r_sm, yy + 8.0 * best_dark_ny, xx + 8.0 * best_dark_nx)
         - sample_bilinear(r_sm, yy - 8.0 * best_dark_ny, xx - 8.0 * best_dark_nx)) ** 2
        + (sample_bilinear(g_sm, yy + 8.0 * best_dark_ny, xx + 8.0 * best_dark_nx)
           - sample_bilinear(g_sm, yy - 8.0 * best_dark_ny, xx - 8.0 * best_dark_nx)) ** 2
        + (sample_bilinear(b_sm, yy + 8.0 * best_dark_ny, xx + 8.0 * best_dark_nx)
           - sample_bilinear(b_sm, yy - 8.0 * best_dark_ny, xx - 8.0 * best_dark_nx)) ** 2
    )
    oreo_gate = np.clip(flank_contrast / 13.0, 0.0, 2.2)
    dark_canal_score = dark_max * (0.18 + oreo_gate + 0.40 * np.clip(d_cdiff / 28.0, 0.0, 1.0))
    # Suppress inside tree canopies unless flanked
    dark_canal_score *= np.where(tree_roi & (flank_contrast < 10.0), 0.30, 1.0)

    # Locally normalized + boundary-aware bright bund score so dark-green fields match fallow fields
    local_lum = gaussian_blur(lum, sigma=8.0)
    weber_boost = np.clip(125.0 / (local_lum + 50.0), 0.85, 1.45)
    boundary_boost = 0.70 + 0.85 * np.clip(c_diff / 25.0, 0.0, 1.6)
    bright_canal_score = bright_max * weber_boost * boundary_boost * furrow_penalty
    bright_canal_score *= np.where(tree_roi, np.where(c_diff > 18.0, 0.45, 0.25), 1.0)

    primary_score = np.where(field_roi, np.maximum(dark_canal_score, 0.55 * bright_canal_score), 0.0)
    full_score = np.where(field_roi, np.maximum(dark_canal_score, bright_canal_score), 0.0)

    diag = {
        "bright_max": bright_max,
        "dark_max": dark_max,
        "flank_contrast": flank_contrast,
        "c_diff": c_diff,
        "primary_score": primary_score,
        "full_score": full_score,
    }
    return primary_score, full_score, diag


# ---------------------------------------------------------------------------
# Skeleton Graph Extraction, Pruning, Tree-Gap Bridging & Junction Merging
# ---------------------------------------------------------------------------

NEIGHBORS_8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _chain_length(pts: Sequence[Tuple[float, float]]) -> float:
    total = 0.0
    for i in range(len(pts) - 1):
        total += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
    return total


def extract_skeleton_graph(skel: np.ndarray) -> Tuple[Dict[int, Tuple[float, float]], List[Dict]]:
    """Convert a 1-pixel binary skeleton into a topological multigraph of nodes and pixel-chain edges."""
    h, w = skel.shape
    ys, xs = np.nonzero(skel)
    pix_set = set(zip(ys.tolist(), xs.tolist()))
    if not pix_set:
        return {}, []

    # Neighbor list per pixel
    nbrs: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
    for py, px in pix_set:
        nl = []
        for dy, dx in NEIGHBORS_8:
            nb = (py + dy, px + dx)
            if nb in pix_set:
                nl.append(nb)
        nbrs[(py, px)] = nl

    # Nodes are pixels with deg != 2 (endpoints deg==1 or junctions deg>=3)
    node_pixels = {p for p, nl in nbrs.items() if len(nl) != 2}

    # Collapse adjacent node pixels (e.g. 2x2 junction clusters) into single nodes
    pix_to_node: Dict[Tuple[int, int], int] = {}
    nodes: Dict[int, Tuple[float, float]] = {}
    nid = 0
    for p in sorted(node_pixels):
        if p in pix_to_node:
            continue
        comp = []
        q = deque([p])
        pix_to_node[p] = nid
        while q:
            cur = q.popleft()
            comp.append(cur)
            for nb in nbrs[cur]:
                if nb in node_pixels and nb not in pix_to_node:
                    pix_to_node[nb] = nid
                    q.append(nb)
        cy = sum(c[0] for c in comp) / len(comp)
        cx = sum(c[1] for c in comp) / len(comp)
        nodes[nid] = (cy, cx)
        nid += 1

    # Trace edges between nodes (and handle isolated closed loops)
    edges: List[Dict] = []
    visited_deg2: set = set()
    visited_node_pairs: set = set()

    for npix, u in pix_to_node.items():
        for nb in nbrs[npix]:
            if nb in pix_to_node:
                v = pix_to_node[nb]
                if u == v:
                    continue
                key = (min(u, v), max(u, v))
                if key in visited_node_pairs:
                    continue
                visited_node_pairs.add(key)
                edges.append({"u": u, "v": v, "pts": [nodes[u], nodes[v]]})
            elif nb not in visited_deg2:
                chain = [nodes[u], (float(nb[0]), float(nb[1]))]
                prev = npix
                cur = nb
                visited_deg2.add(cur)
                while True:
                    cands = [x for x in nbrs[cur] if x != prev]
                    if not cands:
                        # Dead end without hitting a node (shouldn't happen)
                        v = nid
                        nodes[v] = (float(cur[0]), float(cur[1]))
                        nid += 1
                        break
                    nxt = cands[0]
                    if nxt in pix_to_node:
                        v = pix_to_node[nxt]
                        chain.append(nodes[v])
                        break
                    if nxt in visited_deg2:
                        # Connected back to already visited branch
                        v = nid
                        nodes[v] = (float(nxt[0]), float(nxt[1]))
                        chain.append(nodes[v])
                        nid += 1
                        break
                    visited_deg2.add(nxt)
                    chain.append((float(nxt[0]), float(nxt[1])))
                    prev, cur = cur, nxt
                edges.append({"u": u, "v": v, "pts": chain})

    # Isolated closed loops (every pixel has deg == 2)
    for p in sorted(pix_set):
        if p in pix_to_node or p in visited_deg2:
            continue
        chain = [(float(p[0]), float(p[1]))]
        visited_deg2.add(p)
        prev = None
        cur = p
        while True:
            cands = [x for x in nbrs[cur] if x != prev and x not in visited_deg2]
            if not cands:
                break
            nxt = cands[0]
            visited_deg2.add(nxt)
            chain.append((float(nxt[0]), float(nxt[1])))
            prev, cur = cur, nxt
        if len(chain) >= 4:
            u = nid
            nodes[u] = chain[0]
            nid += 1
            v = nid
            nodes[v] = chain[-1]
            nid += 1
            edges.append({"u": u, "v": v, "pts": chain})

    return nodes, edges


def _incident_map(edges: List[Dict]) -> Dict[int, List[int]]:
    inc: Dict[int, List[int]] = defaultdict(list)
    for idx, e in enumerate(edges):
        if e is not None:
            inc[e["u"]].append(idx)
            inc[e["v"]].append(idx)
    return inc


def prune_short_spurs(nodes: Dict[int, Tuple[float, float]], edges: List[Optional[Dict]], min_spur_px: float) -> List[Dict]:
    """Iteratively remove dangling degree-1 edges shorter than min_spur_px, and fuse degree-2 joints."""
    changed = True
    while changed:
        changed = False
        inc = _incident_map(edges)
        for idx, e in enumerate(edges):
            if e is None:
                continue
            du = len(inc[e["u"]])
            dv = len(inc[e["v"]])
            if (du == 1 or dv == 1) and _chain_length(e["pts"]) < min_spur_px:
                edges[idx] = None
                changed = True
                continue
            # Also drop tiny self-loops
            if e["u"] == e["v"] and _chain_length(e["pts"]) < min_spur_px * 1.5:
                edges[idx] = None
                changed = True

    # Collapse any degree-2 nodes left after pruning spurs
    collapsed = True
    while collapsed:
        collapsed = False
        inc = _incident_map(edges)
        for u, eidxs in list(inc.items()):
            if len(eidxs) != 2:
                continue
            i1, i2 = eidxs
            if i1 == i2 or edges[i1] is None or edges[i2] is None:
                continue
            e1, e2 = edges[i1], edges[i2]
            p1 = e1["pts"] if e1["v"] == u else list(reversed(e1["pts"]))
            p2 = e2["pts"] if e2["u"] == u else list(reversed(e2["pts"]))
            u1 = e1["u"] if e1["v"] == u else e1["v"]
            u2 = e2["v"] if e2["u"] == u else e2["u"]
            if u1 == u2:
                continue
            merged_pts = p1[:-1] + p2
            edges[i1] = {"u": u1, "v": u2, "pts": merged_pts}
            edges[i2] = None
            collapsed = True
            break

    return [e for e in edges if e is not None]


def _outgoing_tangent(pts: List[Tuple[float, float]], from_start: bool, span_px: float = 16.0) -> Tuple[float, float]:
    """Unit vector pointing OUTWARD from an endpoint along the spline."""
    seq = pts if from_start else list(reversed(pts))
    p0 = seq[0]
    acc = 0.0
    p1 = seq[-1]
    for i in range(len(seq) - 1):
        d = math.hypot(seq[i + 1][0] - seq[i][0], seq[i + 1][1] - seq[i][1])
        acc += d
        p1 = seq[i + 1]
        if acc >= span_px:
            break
    # Outgoing points opposite to inward vector (p0 -> p1)
    vy = p0[0] - p1[0]
    vx = p0[1] - p1[1]
    n = math.hypot(vy, vx)
    if n < 1e-6:
        return (0.0, 0.0)
    return (vy / n, vx / n)


def bridge_tree_gaps(
    nodes: Dict[int, Tuple[float, float]],
    edges: List[Dict],
    tree_roi: np.ndarray,
    max_gap_px: float = 44.0,  # 22 m at 0.5 m/px
    max_angle_deg: float = 34.0,
) -> List[Dict]:
    """Connect collinear endpoint pairs separated by tree canopies or small gaps."""
    inc = _incident_map(edges)
    endpoints = []
    for idx, e in enumerate(edges):
        for is_start, nid in ((True, e["u"]), (False, e["v"])):
            if len(inc[nid]) == 1:
                pos = e["pts"][0] if is_start else e["pts"][-1]
                tan = _outgoing_tangent(e["pts"], is_start)
                if tan != (0.0, 0.0):
                    endpoints.append((nid, idx, pos, tan))

    h, w = tree_roi.shape
    candidates = []
    cos_min = math.cos(math.radians(max_angle_deg))

    for i in range(len(endpoints)):
        u, ei, pu, tu = endpoints[i]
        for j in range(i + 1, len(endpoints)):
            v, ej, pv, tv = endpoints[j]
            if ei == ej:
                continue
            dy = pv[0] - pu[0]
            dx = pv[1] - pu[1]
            dist = math.hypot(dy, dx)
            if dist < 4.0 or dist > max_gap_px:
                continue
            uy, ux = dy / dist, dx / dist
            dot1 = tu[0] * uy + tu[1] * ux
            dot2 = -(tv[0] * uy + tv[1] * ux)
            if dot1 < cos_min or dot2 < cos_min:
                continue
            # Sample tree/shadow fraction along bridge segment
            ns = max(3, int(dist))
            tree_hits = 0
            for k in range(ns):
                t = k / max(1, ns - 1)
                sy = int(np.clip(round(pu[0] + t * dy), 0, h - 1))
                sx = int(np.clip(round(pu[1] + t * dx), 0, w - 1))
                if tree_roi[sy, sx]:
                    tree_hits += 1
            tree_frac = tree_hits / ns
            # Allow longer bridges only if tree canopy or strong collinearity supports them
            if dist > 20.0 and tree_frac < 0.15 and min(dot1, dot2) < math.cos(math.radians(20.0)):
                continue
            cost = dist - 14.0 * tree_frac - 10.0 * min(dot1, dot2)
            candidates.append((cost, u, v, pu, pv))

    candidates.sort(key=lambda x: x[0])
    used = set()
    new_edges = list(edges)
    for _cost, u, v, pu, pv in candidates:
        if u in used or v in used:
            continue
        used.add(u)
        used.add(v)
        new_edges.append({"u": u, "v": v, "pts": [pu, pv]})

    return prune_short_spurs(nodes, new_edges, min_spur_px=0.0)


def snap_endpoints_to_junctions(
    nodes: Dict[int, Tuple[float, float]],
    edges: List[Dict],
    max_snap_px: float = 28.0,  # 14 m at 0.5 m/px
    max_angle_deg: float = 38.0,
) -> List[Dict]:
    """Snap remaining dangling endpoints straight ahead onto nearby edges to form T-junctions."""
    inc = _incident_map(edges)
    cos_min = math.cos(math.radians(max_angle_deg))
    next_nid = (max(nodes.keys()) + 1) if nodes else 0

    # Collect dangling endpoints
    dangling = []
    for ei, e in enumerate(edges):
        for is_start, nid in ((True, e["u"]), (False, e["v"])):
            if len(inc[nid]) == 1:
                pos = e["pts"][0] if is_start else e["pts"][-1]
                tan = _outgoing_tangent(e["pts"], is_start)
                if tan != (0.0, 0.0):
                    dangling.append((nid, ei, pos, tan))

    # Build proposals (dist, ep_nid, ep_ei, ep_pos, target_ei, target_k, target_pos)
    proposals = []
    for nid, ei, pos, tan in dangling:
        best = None
        for tj, te in enumerate(edges):
            if tj == ei:
                continue
            pts = te["pts"]
            # Sample every 2nd vertex for speed
            for k in range(0, len(pts), 2):
                tp = pts[k]
                dy = tp[0] - pos[0]
                dx = tp[1] - pos[1]
                d = math.hypot(dy, dx)
                if d < 2.0 or d > max_snap_px:
                    continue
                dot = (dy / d) * tan[0] + (dx / d) * tan[1]
                if dot < cos_min:
                    continue
                score = d - 6.0 * dot
                if best is None or score < best[0]:
                    best = (score, nid, ei, pos, tj, k, tp)
        if best is not None:
            proposals.append(best)

    proposals.sort(key=lambda x: x[0])
    # Track splits per target edge so we only split a target edge once per pass
    split_targets = set()
    used_eps = set()
    additions: List[Dict] = []
    replacements: Dict[int, List[Dict]] = {}

    for _sc, nid, ei, pos, tj, k, tp in proposals:
        if nid in used_eps or tj in split_targets or ei in split_targets:
            continue
        te = edges[tj]
        pts = te["pts"]
        if k == 0:
            jnid = te["u"]
        elif k == len(pts) - 1:
            jnid = te["v"]
        else:
            jnid = next_nid
            next_nid += 1
            nodes[jnid] = tp
            replacements[tj] = [
                {"u": te["u"], "v": jnid, "pts": pts[: k + 1]},
                {"u": jnid, "v": te["v"], "pts": pts[k:]},
            ]
            split_targets.add(tj)
        used_eps.add(nid)
        additions.append({"u": nid, "v": jnid, "pts": [pos, nodes[jnid]]})

    out_edges: List[Dict] = []
    for idx, e in enumerate(edges):
        if idx in replacements:
            out_edges.extend(replacements[idx])
        else:
            out_edges.append(e)
    out_edges.extend(additions)
    return prune_short_spurs(nodes, out_edges, min_spur_px=0.0)


def prune_tiny_loops(edges: List[Dict], min_loop_px: float = 95.0) -> List[Dict]:
    """Remove tiny isolated closed loops and tiny parallel double-edges."""
    out = []
    seen_pairs: Dict[Tuple[int, int], float] = {}
    for e in edges:
        length = _chain_length(e["pts"])
        if e["u"] == e["v"] and length < min_loop_px:
            continue
        key = (min(e["u"], e["v"]), max(e["u"], e["v"]))
        if key in seen_pairs and length < min_loop_px * 0.7:
            # Drop shorter duplicate chord forming a tiny sliver loop
            continue
        seen_pairs[key] = length
        out.append(e)
    return out


# ---------------------------------------------------------------------------
# Hydraulic Connectivity Router (1.0 m/px Downhill Canal-Aware Dijkstra)
# ---------------------------------------------------------------------------

def _densify_edge_pts(pts: List[Tuple[float, float]], max_step_px: float = 4.0) -> List[Tuple[float, float]]:
    out = [pts[0]]
    for i in range(len(pts) - 1):
        y0, x0 = pts[i]
        y1, x1 = pts[i + 1]
        d = math.hypot(y1 - y0, x1 - x0)
        if d > max_step_px:
            n_sub = int(math.ceil(d / max_step_px))
            for k in range(1, n_sub):
                t = k / n_sub
                out.append((y0 + t * (y1 - y0), x0 + t * (x1 - x0)))
        out.append((y1, x1))
    return out


def _apply_edge_splits(
    nodes: Dict[int, Tuple[float, float]],
    edges: List[Dict],
    splits: Dict[int, List[Tuple[int, int]]],
    new_edges: List[Dict],
) -> List[Dict]:
    """Split target edges at requested vertex indices and append new_edges."""
    if not splits and not new_edges:
        return edges
    out: List[Dict] = []
    for ei, e in enumerate(edges):
        if ei not in splits:
            out.append(e)
            continue
        pts = e["pts"]
        # Sort split positions ascending, deduplicating k
        k_to_nid: Dict[int, int] = {}
        for k, nid in sorted(splits[ei], key=lambda x: x[0]):
            k_to_nid[k] = nid
        ks = sorted(k_to_nid.keys())
        cur_u = e["u"]
        cur_k = 0
        for k in ks:
            if k <= cur_k:
                continue
            nid = k_to_nid[k]
            if k < len(pts) - 1:
                out.append({
                    "u": cur_u,
                    "v": nid,
                    "pts": pts[cur_k : k + 1],
                    "is_connector": e.get("is_connector", False),
                })
                cur_u = nid
                cur_k = k
        if cur_k < len(pts) - 1:
            out.append({
                "u": cur_u,
                "v": e["v"],
                "pts": pts[cur_k:],
                "is_connector": e.get("is_connector", False),
            })
    out.extend(new_edges)
    return out


def enforce_hydraulic_connectivity(
    nodes: Dict[int, Tuple[float, float]],
    edges: List[Dict],
    roi_bounds: Tuple[int, int, int, int],
    flat_valley: np.ndarray,
    buildings_mask: np.ndarray,
    tree_raw: np.ndarray,
    dense_forest_buf: np.ndarray,
    roads_paths_mask: np.ndarray,
    full_score: np.ndarray,
    y_grid: np.ndarray,
    rivers: Sequence,
    gt_irrig: Sequence,
) -> Tuple[Dict[int, Tuple[float, float]], List[Dict], Dict[int, float], Dict[int, float], List[List[Tuple[float, float]]]]:
    """Connect extracted canal network to real water sources via downhill canal-aware Dijkstra.

    Returns (nodes, connected_edges, node_dist_m, edge_downstream_m, connector_paths_roi05).
    """
    y0, y1, x0, x1 = roi_bounds
    h_roi, w_roi = y1 - y0, x1 - x0
    h2, w2 = h_roi // 2, w_roi // 2  # 1.0 m/px grid

    for e in edges:
        e["pts"] = _densify_edge_pts(e["pts"], max_step_px=4.0)
        e.setdefault("is_connector", False)

    # 1. Build 1.0 m/px ROI grids
    flat_1m = flat_valley[y0 : y0 + h2 * 2, x0 : x0 + w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))
    bldg_1m = buildings_mask[y0 : y0 + h2 * 2, x0 : x0 + w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))
    tree_1m = tree_raw[y0 : y0 + h2 * 2, x0 : x0 + w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))
    dfor_1m = dense_forest_buf[y0 : y0 + h2 * 2, x0 : x0 + w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))
    rp_1m = roads_paths_mask[y0 : y0 + h2 * 2, x0 : x0 + w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))
    score_1m = full_score[: h2 * 2, : w2 * 2].reshape(h2, 2, w2, 2).max(axis=(1, 3))

    y_north = np.flipud(y_grid[:2048, :2048])
    y0_1m, x0_1m = y0 // 2, x0 // 2
    y_1m = y_north[y0_1m : y0_1m + h2, x0_1m : x0_1m + w2].astype(np.float64)

    # Precompute pixel traversal cost multiplier on 1.0 m/px grid
    vis_cost = 1.0 / (0.12 + score_1m / 9.0)
    mult = vis_cost.copy()
    mult[tree_1m & (~dfor_1m)] *= 0.65
    mult[dfor_1m] *= 2.5
    mult[rp_1m] *= 1.8
    blocked = (~flat_1m) | bldg_1m
    mult_flat = mult.ravel()
    blocked_flat = blocked.ravel()
    y_flat = y_1m.ravel()

    # 2. Build water_sources mask (1.0 m/px) & Shapely source lines (0.5 m/px ROI coords)
    ws_im = Image.new("L", (w2, h2), 0)
    wdr = ImageDraw.Draw(ws_im)
    ws_lines_05: List[LineString] = []

    def w2roi05(wx: float, wz: float) -> Tuple[float, float]:
        return ((WORLD_SIZE_M - wz) * 2.0 - y0, wx * 2.0 - x0)  # (py_roi, px_roi)

    for _t, _nm, pts in list(rivers) + list(gt_irrig):
        xy_1m = [(p[0] - x0_1m, (WORLD_SIZE_M - p[2]) - y0_1m) for p in pts]
        if len(xy_1m) >= 2:
            wdr.line(xy_1m, fill=255, width=4)
            ws_lines_05.append(LineString([w2roi05(p[0], p[2]) for p in pts]))

    water_src_1m = np.array(ws_im, dtype=np.uint8) > 0
    # Upstream valley inflows: West inflow (wx <= 12 m) and SE inflow (wz <= 480 m & wx >= 1750 m)
    gx_1m = np.arange(w2)[None, :] + x0_1m
    gz_1m = WORLD_SIZE_M - (np.arange(h2)[:, None] + y0_1m)
    inflow_mask = flat_1m & ((gx_1m <= 12) | ((gz_1m <= 480) & (gx_1m >= 1750)))
    water_src_1m |= inflow_mask
    # Ensure water source pixels aren't blocked for seeding
    ws_union_05 = unary_union(ws_lines_05) if ws_lines_05 else None

    next_nid = (max(nodes.keys()) + 1) if nodes else 0
    root_nodes: set = set()
    connector_paths: List[List[Tuple[float, float]]] = []

    # Helper to compute connected components of current graph
    def graph_components(cur_edges: List[Dict]) -> Tuple[List[List[int]], Dict[int, int]]:
        adj: Dict[int, List[int]] = defaultdict(list)
        for ei, e in enumerate(cur_edges):
            adj[e["u"]].append(ei)
            adj[e["v"]].append(ei)
        vis_e = set()
        comps: List[List[int]] = []
        edge_to_comp: Dict[int, int] = {}
        for ei in range(len(cur_edges)):
            if ei in vis_e:
                continue
            comp_e = []
            q = deque([ei])
            vis_e.add(ei)
            while q:
                ce = q.popleft()
                comp_e.append(ce)
                edge_to_comp[ce] = len(comps)
                for nid in (cur_edges[ce]["u"], cur_edges[ce]["v"]):
                    for ne in adj[nid]:
                        if ne not in vis_e:
                            vis_e.add(ne)
                            q.append(ne)
            comps.append(comp_e)
        return comps, edge_to_comp

    # 3. Seed directly intersecting nodes (already touching water_sources_1m), then attach at most ONE
    # short intake connector (<= 14 m) per remaining unconnected component.
    from shapely.geometry import Point
    from shapely.ops import nearest_points

    for nid, (py, px) in list(nodes.items()):
        iy = int(np.clip(round(py * 0.5), 0, h2 - 1))
        ix = int(np.clip(round(px * 0.5), 0, w2 - 1))
        if water_src_1m[iy, ix]:
            root_nodes.add(nid)

    def connected_edge_set(cur_edges: List[Dict], roots: set) -> set:
        adj_loc: Dict[int, List[int]] = defaultdict(list)
        for ei, e in enumerate(cur_edges):
            adj_loc[e["u"]].append(ei)
            adj_loc[e["v"]].append(ei)
        conn_e = set()
        vis_n = set(roots)
        q = deque(roots)
        while q:
            u = q.popleft()
            for ei in adj_loc[u]:
                conn_e.add(ei)
                v = cur_edges[ei]["v"] if cur_edges[ei]["u"] == u else cur_edges[ei]["u"]
                if v not in vis_n:
                    vis_n.add(v)
                    q.append(v)
        return conn_e

    # Snap at most ONE closest vertex (<= 14 m) per currently unconnected component to water_sources
    conn_e = connected_edge_set(edges, root_nodes)
    if ws_union_05 is not None:
        splits_0: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
        new_e_0: List[Dict] = []
        comps, _ = graph_components(edges)
        for comp_e in comps:
            if any(ei in conn_e for ei in comp_e):
                continue
            if sum(_chain_length(edges[ei]["pts"]) for ei in comp_e) < 50.0:
                continue
            best = None
            for ei in comp_e:
                pts = edges[ei]["pts"]
                for k, (py, px) in enumerate(pts):
                    p0 = Point(py, px)
                    d = ws_union_05.distance(p0)
                    if d <= 28.0 and (best is None or d < best[0]):
                        best = (d, ei, k, p0)
            if best is not None:
                d_min, ei, k, p0 = best
                pts = edges[ei]["pts"]
                if k == 0:
                    vnid = edges[ei]["u"]
                elif k == len(pts) - 1:
                    vnid = edges[ei]["v"]
                else:
                    vnid = next_nid
                    next_nid += 1
                    nodes[vnid] = pts[k]
                    splits_0[ei].append((k, vnid))
                if d_min <= 4.0:
                    root_nodes.add(vnid)
                else:
                    _, np_pt = nearest_points(p0, ws_union_05)
                    ry_r, rx_r = float(np_pt.x), float(np_pt.y)
                    rnid = next_nid
                    next_nid += 1
                    nodes[rnid] = (ry_r, rx_r)
                    root_nodes.add(rnid)
                    conn = [(ry_r, rx_r), nodes[vnid]]
                    new_e_0.append({"u": rnid, "v": vnid, "pts": conn, "is_connector": True})
                    connector_paths.append(conn)
        edges = _apply_edge_splits(nodes, edges, splits_0, new_e_0)

    # 4. Iterative multi-source downhill Dijkstra (up to 3 rounds)
    nbrs_8 = [
        (-1, -1, 1.4142), (-1, 0, 1.0), (-1, 1, 1.4142),
        (0, -1, 1.0),                    (0, 1, 1.0),
        (1, -1, 1.4142),  (1, 0, 1.0),  (1, 1, 1.4142),
    ]
    ws_ys, ws_xs = np.nonzero(water_src_1m)
    max_cost = 320.0

    for _rnd in range(3):
        conn_e = connected_edge_set(edges, root_nodes)
        comps, _ = graph_components(edges)
        disc_comps = [
            ce for ce in comps
            if not any(ei in conn_e for ei in ce) and sum(_chain_length(edges[ei]["pts"]) for ei in ce) >= 70.0
        ]
        if not disc_comps:
            break

        dist = np.full(h2 * w2, np.inf, dtype=np.float64)
        prev = np.full(h2 * w2, -1, dtype=np.int32)
        src_tag: Dict[int, Tuple] = {}
        pq: List[Tuple[float, int]] = []

        # Seed water sources
        for sy, sx in zip(ws_ys.tolist(), ws_xs.tolist()):
            idx = sy * w2 + sx
            if dist[idx] > 0.0:
                dist[idx] = 0.0
                src_tag[idx] = ("source", sy, sx)
                heapq.heappush(pq, (0.0, idx))

        # Seed all connected canal edge vertices
        for ei in conn_e:
            pts = edges[ei]["pts"]
            for k, (py, px) in enumerate(pts):
                iy = int(np.clip(round(py * 0.5), 0, h2 - 1))
                ix = int(np.clip(round(px * 0.5), 0, w2 - 1))
                idx = iy * w2 + ix
                if dist[idx] > 0.0:
                    dist[idx] = 0.0
                    src_tag[idx] = ("edge", ei, k)
                    heapq.heappush(pq, (0.0, idx))

        # Bounded Dijkstra
        while pq:
            d_u, u_idx = heapq.heappop(pq)
            if d_u > dist[u_idx]:
                continue
            if d_u >= max_cost:
                break
            uy = u_idx // w2
            ux = u_idx - uy * w2
            yu = y_flat[u_idx]
            for dy_n, dx_n, ds in nbrs_8:
                vy = uy + dy_n
                vx = ux + dx_n
                if 0 <= vy < h2 and 0 <= vx < w2:
                    v_idx = vy * w2 + vx
                    if blocked_flat[v_idx]:
                        continue
                    dy_m = y_flat[v_idx] - yu
                    grav = 22.0 * dy_m if dy_m > 0.08 else 0.0
                    nc = d_u + ds * mult_flat[v_idx] + grav
                    if nc < dist[v_idx] and nc <= max_cost:
                        dist[v_idx] = nc
                        prev[v_idx] = u_idx
                        heapq.heappush(pq, (nc, v_idx))

        # Attach each disconnected component via its lowest-cost valid hydraulic path
        splits_r: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
        new_e_r: List[Dict] = []
        added_any = False

        for comp_e in disc_comps:
            best = None
            for ei in comp_e:
                pts = edges[ei]["pts"]
                for k, (py, px) in enumerate(pts):
                    iy = int(np.clip(round(py * 0.5), 0, h2 - 1))
                    ix = int(np.clip(round(px * 0.5), 0, w2 - 1))
                    idx = iy * w2 + ix
                    c = dist[idx]
                    if c < max_cost and (best is None or c < best[0]):
                        best = (c, ei, k, idx)
            if best is None:
                continue
            _c, d_ei, d_k, end_idx = best

            # Backtrack path from end_idx -> source pixel
            path_idx = [end_idx]
            cur = end_idx
            while prev[cur] != -1:
                cur = int(prev[cur])
                path_idx.append(cur)
                if len(path_idx) > 400:
                    break
            if cur not in src_tag:
                continue
            path_idx.reverse()

            # Check physical length (<= 140 m) and net uphill rise (Y[entry] - Y[src] <= 1.2 m)
            phys_len = 0.0
            for p_i in range(len(path_idx) - 1):
                a, b = path_idx[p_i], path_idx[p_i + 1]
                ay, ax = a // w2, a % w2
                by, bx = b // w2, b % w2
                phys_len += math.hypot(by - ay, bx - ax)
            net_rise = y_flat[end_idx] - y_flat[cur]
            if phys_len > 140.0 or net_rise > 1.2:
                continue

            # Build path in 0.5 m/px ROI coords
            p_roi = [(float((idx // w2) * 2), float((idx % w2) * 2)) for idx in path_idx]
            # Endpoint on disconnected component
            d_pts = edges[d_ei]["pts"]
            if d_k == 0:
                v_disc = edges[d_ei]["u"]
            elif d_k == len(d_pts) - 1:
                v_disc = edges[d_ei]["v"]
            else:
                v_disc = next_nid
                next_nid += 1
                nodes[v_disc] = d_pts[d_k]
                splits_r[d_ei].append((d_k, v_disc))

            # Endpoint on source / connected graph
            tag = src_tag[cur]
            if tag[0] == "source":
                sy_r, sx_r = float(tag[1] * 2), float(tag[2] * 2)
                if ws_union_05 is not None:
                    p_s = Point(sy_r, sx_r)
                    if ws_union_05.distance(p_s) <= 8.0:
                        _, np_s = nearest_points(p_s, ws_union_05)
                        sy_r, sx_r = float(np_s.x), float(np_s.y)
                v_src = next_nid
                next_nid += 1
                nodes[v_src] = (sy_r, sx_r)
                root_nodes.add(v_src)
            else:
                _, s_ei, s_k = tag
                s_pts = edges[s_ei]["pts"]
                if s_k == 0:
                    v_src = edges[s_ei]["u"]
                elif s_k == len(s_pts) - 1:
                    v_src = edges[s_ei]["v"]
                else:
                    v_src = next_nid
                    next_nid += 1
                    nodes[v_src] = s_pts[s_k]
                    splits_r[s_ei].append((s_k, v_src))

            # Pin ends to exact node coordinates and lightly smooth/simplify connector
            p_roi[0] = nodes[v_src]
            p_roi[-1] = nodes[v_disc]
            if len(p_roi) > 2:
                ls_p = LineString(p_roi).simplify(1.2, preserve_topology=True)
                p_roi = [(float(py), float(px)) for py, px in ls_p.coords]
                p_roi[0] = nodes[v_src]
                p_roi[-1] = nodes[v_disc]
            new_e_r.append({"u": v_src, "v": v_disc, "pts": p_roi, "is_connector": True})
            connector_paths.append(p_roi)
            added_any = True

        edges = _apply_edge_splits(nodes, edges, splits_r, new_e_r)
        if not added_any:
            break

    # 5. Final strict prune: keep ONLY edges reachable from water_sources roots
    conn_final = connected_edge_set(edges, root_nodes)
    edges = [e for ei, e in enumerate(edges) if ei in conn_final]

    # Shortest-path tree from root_nodes to compute distance-from-source & downstream flow load
    adj_f: Dict[int, List[Tuple[int, int, float]]] = defaultdict(list)
    for ei, e in enumerate(edges):
        l_m = _chain_length(e["pts"]) * 0.5
        adj_f[e["u"]].append((ei, e["v"], l_m))
        adj_f[e["v"]].append((ei, e["u"], l_m))

    node_dist_m: Dict[int, float] = {}
    parent_edge: Dict[int, Tuple[int, int, float]] = {}  # nid -> (parent_nid, ei, edge_len_m)
    pq_f: List[Tuple[float, int]] = []
    for rn in root_nodes:
        node_dist_m[rn] = 0.0
        heapq.heappush(pq_f, (0.0, rn))
    order: List[int] = []
    while pq_f:
        d, u = heapq.heappop(pq_f)
        if d > node_dist_m.get(u, float("inf")):
            continue
        order.append(u)
        for ei, v, l_m in adj_f[u]:
            nd = d + l_m
            if nd < node_dist_m.get(v, float("inf")):
                node_dist_m[v] = nd
                parent_edge[v] = (u, ei, l_m)
                heapq.heappush(pq_f, (nd, v))

    # Bottom-up accumulation of downstream channel length along shortest-path tree
    subtree_m: Dict[int, float] = defaultdict(float)
    edge_downstream_m: Dict[int, float] = defaultdict(float)
    for u in reversed(order):
        if u in parent_edge:
            p, ei, l_m = parent_edge[u]
            flow = l_m + subtree_m[u]
            edge_downstream_m[ei] = flow
            subtree_m[p] += flow

    return nodes, edges, node_dist_m, edge_downstream_m, connector_paths


def merge_through_junctions(
    edges: List[Dict],
    primary_score: np.ndarray,
    edge_downstream_m: Optional[Dict[int, float]] = None,
    node_dist_m: Optional[Dict[int, float]] = None,
    max_turn_deg: float = 48.0,
) -> List[Tuple[List[Tuple[float, float]], bool, bool, bool]]:
    """Pair collinear branches at junctions into continuous splines.

    Returns list of (pts, is_primary, start_is_upstream, has_connector).
    """
    inc = _incident_map(edges)

    def edge_score(e: Dict) -> float:
        h, w = primary_score.shape
        vals = []
        for py, px in e["pts"][::2]:
            iy = int(np.clip(round(py), 0, h - 1))
            ix = int(np.clip(round(px), 0, w - 1))
            vals.append(float(primary_score[iy, ix]))
        return float(np.median(vals)) if vals else 0.0

    e_scores = [edge_score(e) for e in edges]

    paired: Dict[Tuple[int, bool], Tuple[int, bool]] = {}
    cos_lim = math.cos(math.radians(180.0 - max_turn_deg))

    for u, eidxs in inc.items():
        if len(eidxs) < 3:
            continue
        ends = []
        for ei in eidxs:
            e = edges[ei]
            if e["u"] == u:
                ends.append((ei, True, _outgoing_tangent(e["pts"], True)))
            if e["v"] == u:
                ends.append((ei, False, _outgoing_tangent(e["pts"], False)))
        pairs = []
        for a in range(len(ends)):
            ei, si, ti = ends[a]
            for b in range(a + 1, len(ends)):
                ej, sj, tj = ends[b]
                if ei == ej:
                    continue
                dot = ti[0] * tj[0] + ti[1] * tj[1]
                if dot <= cos_lim:
                    tier_diff = abs(e_scores[ei] - e_scores[ej])
                    pairs.append((dot + 0.004 * tier_diff, ei, si, ej, sj))
        pairs.sort(key=lambda x: x[0])
        used_ends = set()
        for _cost, ei, si, ej, sj in pairs:
            if (ei, si) in used_ends or (ej, sj) in used_ends:
                continue
            used_ends.add((ei, si))
            used_ends.add((ej, sj))
            paired[(ei, si)] = (ej, sj)
            paired[(ej, sj)] = (ei, si)

    used_edges = set()
    chains: List[Tuple[List[Tuple[float, float]], bool, bool]] = []

    def extend_from(ei: int, forward: bool) -> Tuple[List[Tuple[float, float]], int, int, List[int]]:
        pts = list(edges[ei]["pts"]) if forward else list(reversed(edges[ei]["pts"]))
        start_nid = edges[ei]["u"] if forward else edges[ei]["v"]
        end_nid = edges[ei]["v"] if forward else edges[ei]["u"]
        chain_eis = [ei]
        cur_ei = ei
        cur_end_is_start = False if forward else True
        while (cur_ei, cur_end_is_start) in paired:
            nxt_ei, nxt_is_start = paired[(cur_ei, cur_end_is_start)]
            if nxt_ei in used_edges:
                break
            used_edges.add(nxt_ei)
            chain_eis.append(nxt_ei)
            npts = list(edges[nxt_ei]["pts"]) if nxt_is_start else list(reversed(edges[nxt_ei]["pts"]))
            end_nid = edges[nxt_ei]["v"] if nxt_is_start else edges[nxt_ei]["u"]
            pts.extend(npts[1:])
            cur_ei = nxt_ei
            cur_end_is_start = not nxt_is_start
        return pts, start_nid, end_nid, chain_eis

    def classify_and_orient(pts: List[Tuple[float, float]], start_nid: int, end_nid: int, chain_eis: List[int]) -> Tuple[List[Tuple[float, float]], bool, bool, bool]:
        med = float(np.median([
            primary_score[
                int(np.clip(round(p[0]), 0, primary_score.shape[0] - 1)),
                int(np.clip(round(p[1]), 0, primary_score.shape[1] - 1)),
            ]
            for p in pts[::2]
        ]))
        max_ds = max((edge_downstream_m.get(cei, 0.0) for cei in chain_eis), default=0.0) if edge_downstream_m else 0.0
        has_conn = any(edges[cei].get("is_connector", False) for cei in chain_eis)
        is_prim = (med >= 13.5) or (max_ds >= 300.0)
        start_upstream = True
        if node_dist_m is not None:
            du = node_dist_m.get(start_nid, float("inf"))
            dv = node_dist_m.get(end_nid, float("inf"))
            if dv < du:
                pts = list(reversed(pts))
                start_upstream = True
        return pts, is_prim, start_upstream, has_conn

    for ei in range(len(edges)):
        if ei in used_edges:
            continue
        for start_is_start in (True, False):
            if (ei, start_is_start) not in paired:
                used_edges.add(ei)
                pts, sn, en, ceis = extend_from(ei, forward=start_is_start)
                chains.append(classify_and_orient(pts, sn, en, ceis))
                break

    for ei in range(len(edges)):
        if ei in used_edges:
            continue
        used_edges.add(ei)
        pts, sn, en, ceis = extend_from(ei, forward=True)
        chains.append(classify_and_orient(pts, sn, en, ceis))

    return chains


# ---------------------------------------------------------------------------
# Spline Formatting, Elevation Snapping & Enfusion Layer Export
# ---------------------------------------------------------------------------

def smooth_polyline_2d(pts: List[Tuple[float, float]], iters: int = 2) -> List[Tuple[float, float]]:
    """Light Laplacian smoothing with endpoints pinned to remove 0.5m pixel staircase."""
    if len(pts) <= 2:
        return list(pts)
    cur = list(pts)
    for _ in range(iters):
        nxt = [cur[0]]
        for i in range(1, len(cur) - 1):
            x = 0.25 * cur[i - 1][0] + 0.5 * cur[i][0] + 0.25 * cur[i + 1][0]
            z = 0.25 * cur[i - 1][1] + 0.5 * cur[i][1] + 0.25 * cur[i + 1][1]
            nxt.append((x, z))
        nxt.append(cur[-1])
        cur = nxt
    return cur


def simplify_and_subdivide(
    pts_xz: List[Tuple[float, float]],
    tol_m: float = 0.85,
    max_seg_m: float = 22.0,
) -> List[Tuple[float, float]]:
    """Simplify vertices with Shapely and subdivide long straight spans for terrain following."""
    if len(pts_xz) < 2:
        return pts_xz
    ls = LineString(pts_xz).simplify(tol_m, preserve_topology=True)
    coords = list(ls.coords)
    out = [coords[0]]
    for i in range(len(coords) - 1):
        x0, z0 = coords[i]
        x1, z1 = coords[i + 1]
        d = math.hypot(x1 - x0, z1 - z0)
        if d > max_seg_m:
            n_sub = int(math.ceil(d / max_seg_m))
            for k in range(1, n_sub):
                t = k / n_sub
                out.append((x0 + t * (x1 - x0), z0 + t * (z1 - z0)))
        out.append((x1, z1))
    return out


def compute_clamped_tangents(pts_3d: List[Tuple[float, float, float]]) -> List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]]:
    """Compute clamped half-chord Catmull-Rom InTangent/OutTangent tuples in local space."""
    n = len(pts_3d)
    res = []
    for i in range(n):
        if i == 0 or i == n - 1:
            res.append(((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
            continue
        px0, py0, pz0 = pts_3d[i - 1]
        px1, py1, pz1 = pts_3d[i]
        px2, py2, pz2 = pts_3d[i + 1]
        d_prev = math.sqrt((px1 - px0) ** 2 + (py1 - py0) ** 2 + (pz1 - pz0) ** 2)
        d_next = math.sqrt((px2 - px1) ** 2 + (py2 - py1) ** 2 + (pz2 - pz1) ** 2)
        tx = 0.5 * (px2 - px0)
        ty = 0.5 * (py2 - py0)
        tz = 0.5 * (pz2 - pz0)
        t_len = math.sqrt(tx * tx + ty * ty + tz * tz)
        max_len = 0.4 * min(d_prev, d_next)
        if t_len > max_len and t_len > 1e-6:
            s = max_len / t_len
            tx *= s
            ty *= s
            tz *= s
        res.append(((tx, ty, tz), (tx, ty, tz)))
    return res


def make_guid(tag: str, existing_guids: set) -> str:
    """Deterministic 16-hex-char uppercase GUID not present in existing_guids."""
    salt = 0
    while True:
        h = hashlib.sha1(f"GZ_AUTOCANAL|{tag}|{salt}".encode("utf-8")).hexdigest()[:16].upper()
        if h not in existing_guids:
            existing_guids.add(h)
            return h
        salt += 1


def write_enfusion_layer(
    out_path: str,
    splines: List[Tuple[str, bool, List[Tuple[float, float, float]]]],
    existing_guids: set,
    with_water: bool = False,
) -> None:
    """Write splines as a valid Enfusion $grp SplineShapeEntity .layer file."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    lines = ["$grp SplineShapeEntity {"]
    for name, is_primary, pts in splines:
        x0, y0, z0 = pts[0]
        tangents = compute_clamped_tangents(pts)
        lines.append(f" {name} {{")
        lines.append(f"  coords {x0:.3f} {y0:.3f} {z0:.3f}")
        lines.append("  Points {")
        for idx, (px, py, pz) in enumerate(pts):
            guid = make_guid(f"{name}|pt|{idx}", existing_guids)
            dx, dy, dz = px - x0, py - y0, pz - z0
            (itx, ity, itz), (otx, oty, otz) = tangents[idx]
            lines.append(f'   ShapePoint "{{{guid}}}" {{')
            lines.append(f"    Position {dx:.3f} {dy:.3f} {dz:.3f}")
            lines.append("    Data {")
            lines.append("     SplinePointData SplinePointData {")
            lines.append(f"      InTangent {itx:.3f} {ity:.3f} {itz:.3f}")
            lines.append(f"      OutTangent {otx:.3f} {oty:.3f} {otz:.3f}")
            lines.append("     }")
            lines.append("    }")
            lines.append("   }")
        lines.append("  }")
        if is_primary:
            lines.append("  LineColor 0 0.9 1 1")
        else:
            lines.append("  LineColor 0.3 1 0.3 1")
        if with_water:
            rguid = make_guid(f"{name}|river", existing_guids)
            lines.append("  {")
            lines.append('   RiverEntity : "{DBFC6B2C12D5ED5A}PrefabLibrary/DefaultLibrary/Generators/Water/River/R_RiverMedium_01.et" {')
            lines.append("    coords 0 0 0")
            lines.append("    Width 0.5")
            lines.append("    SplineOffsetUp 0.02")
            lines.append('    Material "{18FB447FA0C7B8BB}Terrains/Common/Water/River/IrrigationWater.emat"')
            lines.append(f'    GUID "{rguid}"')
            lines.append("   }")
            lines.append("  }")
        lines.append(" }")
    lines.append("}")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Diagnostics & Verification Previews
# ---------------------------------------------------------------------------

def save_diagnostics(
    debug_dir: str,
    sat_4k: np.ndarray,
    field_mask: np.ndarray,
    roi_bounds: Tuple[int, int, int, int],
    diag: Dict[str, np.ndarray],
    splines_all: List[Tuple[str, bool, List[Tuple[float, float, float]]]],
    gt_irrig: Sequence,
    rivers: Sequence = (),
    connectors_xz: Sequence[List[Tuple[float, float]]] = (),
) -> None:
    os.makedirs(debug_dir, exist_ok=True)
    y0, y1, x0, x1 = roi_bounds

    # 1. Field mask overview (1024x1024)
    ov = Image.fromarray(sat_4k.astype(np.uint8)).resize((1024, 1024), Image.BILINEAR)
    ov_arr = np.array(ov, dtype=np.float32)
    fm_1k = field_mask.reshape(1024, 4, 1024, 4).max(axis=(1, 3))
    ov_arr[fm_1k, 1] = np.clip(ov_arr[fm_1k, 1] * 0.6 + 90.0, 0, 255)
    ov_arr[~fm_1k] *= 0.45
    Image.fromarray(ov_arr.astype(np.uint8)).save(os.path.join(debug_dir, "01_field_mask.png"))

    # 2. Score heatmap inside ROI
    ps = np.clip(diag["primary_score"] * 5.0, 0, 255).astype(np.uint8)
    fs = np.clip(diag["full_score"] * 5.0, 0, 255).astype(np.uint8)
    sc_rgb = np.stack([fs, ps, np.zeros_like(ps)], axis=-1)
    Image.fromarray(sc_rgb).resize((min(2048, sc_rgb.shape[1]), min(2048, sc_rgb.shape[0])), Image.BILINEAR).save(
        os.path.join(debug_dir, "02_score_map.png")
    )

    # 3. Full splines overview (2048x2048)
    ov2 = Image.fromarray(sat_4k.astype(np.uint8)).resize((2048, 2048), Image.BILINEAR)
    dr = ImageDraw.Draw(ov2)
    for _t, _nm, pts in rivers:
        xy = [(p[0], WORLD_SIZE_M - p[2]) for p in pts]
        if len(xy) >= 2:
            dr.line(xy, fill=(40, 110, 255), width=3)
    for _t, _nm, pts in gt_irrig:
        xy = [(p[0], WORLD_SIZE_M - p[2]) for p in pts]
        if len(xy) >= 2:
            dr.line(xy, fill=(255, 255, 0), width=4)
    for _name, is_prim, pts in splines_all:
        xy = [(p[0], WORLD_SIZE_M - p[2]) for p in pts]
        col = (0, 240, 255) if is_prim else (80, 255, 80)
        if len(xy) >= 2:
            dr.line(xy, fill=col, width=2 if not is_prim else 3)
    for cpts in connectors_xz:
        xy = [(x, WORLD_SIZE_M - z) for x, z in cpts]
        if len(xy) >= 2:
            dr.line(xy, fill=(255, 60, 220), width=3)
    ov2.save(os.path.join(debug_dir, "03_splines_overview.png"))

    # 4-7. High-res 0.5m/px crops matching key field zones
    crops = [
        ("04_crop_sw_groundtruth.png", 0, 380, 440, 680),
        ("05_crop_midfields.png", 440, 520, 940, 920),
        ("06_crop_eastfields.png", 940, 680, 1440, 1080),
        ("07_crop_ne_fields.png", 1420, 820, 1940, 1340),
    ]
    sat_4k_im = Image.fromarray(sat_4k.astype(np.uint8))
    for fn, wx0, wz0, wx1, wz1 in crops:
        px0, px1 = int(wx0 * 2), int(wx1 * 2)
        py0, py1 = int((WORLD_SIZE_M - wz1) * 2), int((WORLD_SIZE_M - wz0) * 2)
        cim = sat_4k_im.crop((px0, py0, px1, py1)).resize(((px1 - px0) * 2, (py1 - py0) * 2), Image.BILINEAR)
        cdr = ImageDraw.Draw(cim)
        for _t, _nm, pts in rivers:
            xy = [(p[0] * 4 - px0 * 2, (WORLD_SIZE_M - p[2]) * 4 - py0 * 2) for p in pts]
            if len(xy) >= 2:
                cdr.line(xy, fill=(40, 110, 255), width=4)
        for _t, _nm, pts in gt_irrig:
            xy = [(p[0] * 4 - px0 * 2, (WORLD_SIZE_M - p[2]) * 4 - py0 * 2) for p in pts]
            if len(xy) >= 2:
                cdr.line(xy, fill=(255, 255, 0), width=5)
        for _name, is_prim, pts in splines_all:
            xy = [(p[0] * 4 - px0 * 2, (WORLD_SIZE_M - p[2]) * 4 - py0 * 2) for p in pts]
            col = (0, 240, 255) if is_prim else (80, 255, 80)
            if len(xy) >= 2:
                cdr.line(xy, fill=col, width=3 if is_prim else 2)
        for cpts in connectors_xz:
            xy = [(x * 4 - px0 * 2, (WORLD_SIZE_M - z) * 4 - py0 * 2) for x, z in cpts]
            if len(xy) >= 2:
                cdr.line(xy, fill=(255, 60, 220), width=3)
        cim.save(os.path.join(debug_dir, fn))


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def run_pipeline(args: argparse.Namespace) -> None:
    repo = os.path.abspath(args.repo)
    out_layer = args.out_layer if os.path.isabs(args.out_layer) else os.path.join(repo, args.out_layer)

    print(f"Loading terrain heightmap from {repo}...")
    y_grid = load_terrain_heightmap(repo)

    print(f"Loading satmap {args.satmap}...")
    sat_full = Image.open(args.satmap).convert("RGB")
    sat_4k = np.array(sat_full.resize((4096, 4096), Image.BILINEAR), dtype=np.float64)

    layers_dir = os.path.join(repo, "worlds", "gradzuhak_Layers")
    roads = parse_layer_shapes(os.path.join(layers_dir, "roads.layer"))
    paths = parse_layer_shapes(os.path.join(layers_dir, "paths.layer"))
    rivers = parse_layer_shapes(os.path.join(layers_dir, "river.layer"))
    gt_irrig = parse_layer_shapes(os.path.join(layers_dir, "irrigationsystem.layer"))
    buildings = parse_building_coords(layers_dir)
    print(f"Loaded shapes: roads={len(roads)}, paths={len(paths)}, rivers={len(rivers)}, existing_irrig={len(gt_irrig)}, structures={len(buildings)}")

    print("Building agricultural field mask (0.5 m/px)...")
    field_mask, flat_valley, tree_raw, dense_forest_buf, _excl, buildings_mask, roads_paths_mask = build_field_mask(
        sat_4k, y_grid, roads, paths, rivers, buildings
    )
    ys, xs = np.nonzero(field_mask)
    if len(ys) == 0:
        raise RuntimeError("Field mask is empty; check terrain elevation / satmap thresholds.")
    pad = 32
    y0 = max(0, (int(ys.min()) - pad) & ~1)
    y1 = min(4096, ((int(ys.max()) + pad + 2) & ~1))
    x0 = max(0, (int(xs.min()) - pad) & ~1)
    x1 = min(4096, ((int(xs.max()) + pad + 2) & ~1))
    print(f"Field mask coverage: {len(ys)} px ({len(ys)*0.25/1e4:.1f} ha), ROI=[{x0}:{x1}, {y0}:{y1}]")

    sat_roi = sat_4k[y0:y1, x0:x1]
    field_roi = field_mask[y0:y1, x0:x1]
    tree_roi = tree_raw[y0:y1, x0:x1]

    print("Computing multi-scale Hessian + flanked-canal + boundary scores...")
    primary_score, full_score, diag = compute_canal_scores(sat_roi, field_roi, tree_roi)

    target_score = primary_score if args.tier == "primary" else full_score
    hi_thr = 19.5 if args.tier == "primary" else 17.5
    lo_thr = 8.8 if args.tier == "primary" else 7.8

    print(f"Hysteresis thresholding (tier={args.tier}, hi={hi_thr}, lo={lo_thr}) & thinning...")
    bin_mask = hysteresis_threshold(target_score, hi_thr, lo_thr)
    bin_mask = binary_disk_morph(bin_mask, 1, "close")
    skel = zhang_suen_thin(bin_mask)

    print("Extracting skeleton graph, pruning spurs, bridging tree gaps & T-junctions...")
    nodes, edges = extract_skeleton_graph(skel)
    spur_px = 26.0 if args.tier == "primary" else 22.0
    edges = prune_short_spurs(nodes, edges, min_spur_px=spur_px)
    edges = bridge_tree_gaps(nodes, edges, tree_roi, max_gap_px=48.0, max_angle_deg=35.0)
    edges = snap_endpoints_to_junctions(nodes, edges, max_snap_px=24.0, max_angle_deg=34.0)
    edges = prune_tiny_loops(edges, min_loop_px=60.0)
    edges = prune_short_spurs(nodes, edges, min_spur_px=spur_px)

    print("Enforcing hydraulic connectivity to water sources (1.0 m/px downhill Dijkstra)...")
    nodes, edges, node_dist_m, edge_downstream_m, connector_paths_roi05 = enforce_hydraulic_connectivity(
        nodes,
        edges,
        (y0, y1, x0, x1),
        flat_valley,
        buildings_mask,
        tree_raw,
        dense_forest_buf,
        roads_paths_mask,
        full_score,
        y_grid,
        rivers,
        gt_irrig,
    )
    connectors_xz = [
        [((px + x0) * 0.5, WORLD_SIZE_M - (py + y0) * 0.5) for py, px in cp]
        for cp in connector_paths_roi05
    ]
    print(f"Connected graph: {len(edges)} edges, {len(connectors_xz)} hydraulic connectors/intakes added.")

    chains = merge_through_junctions(
        edges,
        primary_score,
        edge_downstream_m=edge_downstream_m,
        node_dist_m=node_dist_m,
        max_turn_deg=48.0,
    )

    # Convert to world splines, simplify, snap Y, orient downhill
    splines_raw: List[Tuple[str, bool, bool, List[Tuple[float, float, float]]]] = []
    prim_idx = 0
    sec_idx = 0
    for pts_px, is_prim, _up, has_conn in chains:
        pts_xz = [((px + x0) * 0.5, WORLD_SIZE_M - (py + y0) * 0.5) for py, px in pts_px]
        pts_xz = smooth_polyline_2d(pts_xz, iters=2)
        pts_xz = simplify_and_subdivide(pts_xz, tol_m=0.85, max_seg_m=22.0)
        if len(pts_xz) < 2:
            continue
        length_m = LineString(pts_xz).length
        # Keep short edges ONLY if they contain a hydraulic connector/bridge (or exceed min_length)
        if length_m < args.min_length and not (has_conn and length_m >= 3.0):
            continue
        pts_3d = [(x, sample_elevation(y_grid, x, z), z) for x, z in pts_xz]
        # Orient downhill (Y_start >= Y_end)
        if pts_3d[0][1] < pts_3d[-1][1]:
            pts_3d.reverse()
        if is_prim:
            prim_idx += 1
            name = f"auto_canal_primary_{prim_idx:03d}"
        else:
            sec_idx += 1
            name = f"auto_canal_field_{sec_idx:03d}"
        splines_raw.append((name, is_prim, has_conn, pts_3d))

    # Post-simplify topological connectivity filter on exported splines so 100% connect to water sources
    ws_all_lines = [LineString([(p[0], p[2]) for p in pts]) for _, _, pts in (list(rivers) + list(gt_irrig))]
    ws_all_union = unary_union(ws_all_lines) if ws_all_lines else None

    def prune_disconnected_splines(items: List[Tuple[str, bool, bool, List[Tuple[float, float, float]]]]) -> List[Tuple[str, bool, List[Tuple[float, float, float]]]]:
        if not items or ws_all_union is None:
            return [(n, p, pts) for n, p, _hc, pts in items]
        lines = [LineString([(pt[0], pt[2]) for pt in pts]) for _, _, _, pts in items]
        bufs = [l.buffer(4.0) for l in lines]
        adj_s: Dict[int, List[int]] = defaultdict(list)
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                if lines[i].intersects(bufs[j]):
                    adj_s[i].append(j)
                    adj_s[j].append(i)
        roots_s = []
        for i, l in enumerate(lines):
            if l.distance(ws_all_union) <= 4.0 or any(x <= 14.0 or (z <= 485.0 and x >= 1745.0) for x, z in l.coords):
                roots_s.append(i)
        vis_s = set(roots_s)
        q_s = deque(roots_s)
        while q_s:
            u = q_s.popleft()
            for v in adj_s[u]:
                if v not in vis_s:
                    vis_s.add(v)
                    q_s.append(v)
        # Iteratively drop dangling short connector-only stubs (< min_length, degree <= 1 in vis_s)
        kept = set(vis_s)
        changed = True
        while changed:
            changed = False
            for i in list(kept):
                if lines[i].length < args.min_length:
                    deg = sum(1 for j in adj_s[i] if j in kept)
                    if deg <= 1:
                        kept.remove(i)
                        changed = True
        # Re-run BFS after stub pruning to guarantee 0 disconnected splines
        roots_final = [i for i in roots_s if i in kept]
        vis_f = set(roots_final)
        q_f = deque(roots_final)
        while q_f:
            u = q_f.popleft()
            for v in adj_s[u]:
                if v in kept and v not in vis_f:
                    vis_f.add(v)
                    q_f.append(v)
        return [(items[i][0], items[i][1], items[i][3]) for i in sorted(vis_f)]

    splines_all = prune_disconnected_splines(splines_raw)
    print(f"Post-simplify connectivity prune: kept {len(splines_all)} / {len(splines_raw)} splines (100% connected).")

    # Evaluate ground-truth recall vs existing SW berm splines in irrigationsystem.layer
    sw_gt_lines = [
        LineString([(p[0], p[2]) for p in pts])
        for _t, name, pts in gt_irrig
        if "kerb" not in name and "middle" not in name and "canal_north" not in name
    ]
    if sw_gt_lines and splines_all:
        auto_union = unary_union([LineString([(p[0], p[2]) for p in pts]) for _, _, pts in splines_all])
        auto_buf = auto_union.buffer(6.0)
        gt_total = sum(l.length for l in sw_gt_lines)
        gt_covered = sum(l.intersection(auto_buf).length for l in sw_gt_lines)
        print(f"SW ground-truth recall (within 6m): {gt_covered:.1f} / {gt_total:.1f} m ({100.0 * gt_covered / max(gt_total, 1e-6):.1f}%)")

    # Save debug visuals BEFORE skip-existing filtering so ground-truth overlay shows all detections
    if args.debug_dir:
        print(f"Saving verification PNGs to {args.debug_dir}...")
        save_diagnostics(
            args.debug_dir,
            sat_4k,
            field_mask,
            (y0, y1, x0, x1),
            diag,
            splines_all,
            gt_irrig,
            rivers=rivers,
            connectors_xz=connectors_xz,
        )

    # Optionally skip splines mostly overlapping existing irrigationsystem.layer
    # (never skip a spline if doing so would orphan downstream branches!)
    splines_export = splines_all
    if args.skip_existing and gt_irrig:
        gt_union = unary_union([LineString([(p[0], p[2]) for p in pts]) for _, _, pts in gt_irrig]).buffer(6.0)
        candidates_keep = []
        skipped = 0
        for item in splines_all:
            ls = LineString([(p[0], p[2]) for p in item[2]])
            if ls.length > 0 and (ls.intersection(gt_union).length / ls.length) > 0.75:
                skipped += 1
            else:
                candidates_keep.append(item)
        # Re-verify connectivity of candidates_keep against ws_all_union (since gt_irrig IS in ws_all_union,
        # downstream branches touching gt_irrig stay rooted; drop any rare branch that lost an intermediate bridge)
        splines_export = prune_disconnected_splines([(n, p, False, pts) for n, p, pts in candidates_keep])
        print(f"Skipped {len(splines_all) - len(splines_export)} splines covered by irrigationsystem.layer (all remaining 100% connected).")

    existing_guids = parse_existing_guids(os.path.join(layers_dir, "irrigationsystem.layer"))
    write_enfusion_layer(out_layer, splines_export, existing_guids, with_water=args.with_water)

    total_m = sum(LineString([(p[0], p[2]) for p in pts]).length for _, _, pts in splines_export)
    n_prim = sum(1 for _, p, _ in splines_export if p)
    n_sec = len(splines_export) - n_prim
    print(f"Wrote {len(splines_export)} splines ({n_prim} primary, {n_sec} secondary), total length {total_m/1000.0:.2f} km -> {out_layer}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract agricultural canal splines from satmap.")
    parser.add_argument("--satmap", default=DEFAULT_SATMAP, help="Path to aligned 8192x8192 satmap PNG")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="Path to Shashpul addon repo")
    parser.add_argument("--out-layer", default=DEFAULT_OUT_LAYER, help="Output .layer path")
    parser.add_argument("--debug-dir", default="", help="Directory for diagnostic preview PNGs (outside repo)")
    parser.add_argument("--tier", choices=["all", "primary"], default="all", help="Extract all field channels or primary canals only")
    parser.add_argument("--min-length", type=float, default=25.0, help="Minimum spline length in meters")
    parser.add_argument("--skip-existing", dest="skip_existing", action="store_true", default=True, help="Skip splines overlapping existing irrigationsystem.layer")
    parser.add_argument("--no-skip-existing", dest="skip_existing", action="store_false", help="Include splines even if overlapping irrigationsystem.layer")
    parser.add_argument("--with-water", action="store_true", default=False, help="Attach RiverEntity water to each exported spline")
    args = parser.parse_args()
    run_pipeline(args)


if __name__ == "__main__":
    main()
