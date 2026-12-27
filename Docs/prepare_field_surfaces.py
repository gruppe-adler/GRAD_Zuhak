"""Automated non-destructive agricultural terrain surface assignment for Arma Reforger / Enfusion.

Reads the existing Enfusion terrain surface layers (`Terrain.terr` MATS table,
`.Data/Terrain_*.ttile` LRS2 block material lists, and `.EditorData/Terrain_*_layer.dds`
5-bit packed weights), partitions the agricultural field zone into locked
(already-painted) vs unpainted target areas, classifies unpainted field parcels
and margins from the aligned 8192x8192 satmap, enforces Enfusion's max-4-materials-
per-32m-block constraint without altering any existing block materials, and exports
diagnostic previews + Workbench-ready 8192x8192 grayscale masks to a scratch directory
outside the addon repo.

NEVER modifies anything inside `worlds/Terrain/`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import sys
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# Reuse terrain heightmap, layer parsing, field mask & pure-NumPy morphology from extract_canals.py
_DOCS_DIR = os.path.dirname(os.path.abspath(__file__))
if _DOCS_DIR not in sys.path:
    sys.path.insert(0, _DOCS_DIR)

import extract_canals as ec  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

WORLD_SIZE_M = 2048.0
DEFAULT_SATMAP = r"C:\QGIS\ArmaTerrainExport\bamiyanhighway\2200\archive\satmap_20260913_221958.png"
DEFAULT_REPO = r"C:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul"
DEFAULT_OUT_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\462ece6a-2e77-482b-8784-07005f67b568\scratch\field_surfaces"

# Material groups by name (resolved dynamically against Terrain.terr MATS table)
DIRT_BASE_MATS = {
    "DirtTakistan_Dark",
    "GZ_GravelDirt_01",
    "GZ_HillDirt_01",
    "GZ_PackedEarth_01",
    "GZ_LooseEarth_01",
    "Dirt_01",
    "Dirt_02",
    "Dirt_03",
    "GZ_GreySandstoneDirt_01",
    "TanSandstoneDirt_01",
}

PAINTED_VEG_CLAY_ROCK_MATS = {
    "RockTakistan_Desert",
    "DebrisTakistan_Rock",
    "CliffDustyTransition",
    "CliffFootDebris",
    "clay_without_bricks_terrain_01",
    "clay_without_bricks_terrain_02",
    "Heather_01",
    "Crop_Field_01",
    "Crop_Field_02",
    "Crop_Field_Takistan",
    "Grass_03_coastal",
    "Grass_03",
    "ForestClearing_Deciduous_01",
    "GZ_Grass_Green_01_Long",
    "GZ_Grass_Green_02_Long",
    "GZ_Grass_Green_03_Long",
    "GZ_Grass_Green_04_Long",
    "GZ_Crop_Field_01_Ripe",
    "GZ_Crop_Field_02_Green",
    "GZ_Crop_Field_03_Green",
    "Grass_01",
    "GrassTakistan_Light",
    "MountainGrass_01",
    "Grass_02_aut",
}

# Candidate materials we assign automatically to unpainted agricultural areas
ASSIGNABLE_CROP_MATS = [
    "GZ_Crop_Field_01_Ripe",
    "GZ_Crop_Field_02_Green",
    "GZ_Crop_Field_03_Green",
    "Crop_Field_Takistan",
    "Crop_Field_01",
    "Crop_Field_02",
]

ASSIGNABLE_GRASS_MATS = [
    "GZ_Grass_Green_01_Long",
    "GZ_Grass_Green_02_Long",
    "GZ_Grass_Green_03_Long",
    "GZ_Grass_Green_04_Long",
]

ALL_ASSIGNABLE_MATS = ASSIGNABLE_CROP_MATS + ASSIGNABLE_GRASS_MATS

# Distinct diagnostic colors for 02_proposed_material_assignment.png
MAT_VIS_COLORS: Dict[str, Tuple[int, int, int]] = {
    "GZ_Crop_Field_01_Ripe": (255, 210, 30),     # Golden wheat
    "GZ_Crop_Field_02_Green": (35, 195, 55),     # Lush deep green crop
    "GZ_Crop_Field_03_Green": (125, 235, 85),    # Lighter/young green crop
    "Crop_Field_Takistan": (145, 95, 50),        # Rich brown plowed soil
    "Crop_Field_01": (190, 145, 85),             # Medium tan fallow
    "Crop_Field_02": (160, 155, 100),            # Olive-grey fallow/stubble
    "GZ_Grass_Green_01_Long": (70, 235, 195),    # Warm green verge
    "GZ_Grass_Green_02_Long": (20, 185, 155),    # Medium olive verge
    "GZ_Grass_Green_03_Long": (0, 225, 240),     # Vivid wet ditch grass
    "GZ_Grass_Green_04_Long": (15, 125, 130),    # Deep shaded tree-line grass
}


# ---------------------------------------------------------------------------
# Terrain Surface Decoding (Read-Only)
# ---------------------------------------------------------------------------

def load_terrain_mats(repo: str) -> Tuple[List[str], List[str]]:
    """Parse Terrain.terr MATS chunk to return (short_names, full_resource_paths)."""
    terr_path = os.path.join(repo, "worlds", "Terrain", "Terrain.terr")
    with open(terr_path, "rb") as f:
        data = f.read()
    idx = data.find(b"MATS")
    if idx < 0:
        raise RuntimeError(f"MATS chunk not found in {terr_path}")
    sz = struct.unpack(">I", data[idx + 4 : idx + 8])[0]
    mdata = data[idx + 8 : idx + 8 + sz]
    full_paths: List[str] = []
    short_names: List[str] = []
    for m in re.finditer(rb"\{[0-9A-F]{16}\}[^\x00]+", mdata):
        res = m.group(0).decode("utf-8", errors="replace")
        full_paths.append(res)
        short_names.append(res.split("}")[-1].split("/")[-1].replace(".emat", ""))
    return short_names, full_paths


def decode_existing_terrain_surfaces(
    repo: str,
    mats_names: Sequence[str],
) -> Tuple[np.ndarray, Dict[Tuple[int, int], List[int]], Dict[Tuple[int, int], List[int]], Dict[int, np.ndarray]]:
    """Decode all 256 tiles' LRS2 + 5-bit packed _layer.dds into North-Up 8192x8192 maps.

    Returns:
        dom_8k: (8192, 8192) uint8 dominant material ID per 0.25 m pixel (North-Up).
        lrs_mats_by_blk: {(bx, bz): [mat_ids]} from LRS2 (Z-up block coords bx,bz in 0..63).
        active_mats_by_blk: {(bx, bz): [mat_ids with >0 pixel weight]} in DDS.
        mat_weights_8k: {mat_id: (8192, 8192) uint8 weight 0..255} (North-Up) for all materials present.
    """
    tdata_dir = os.path.join(repo, "worlds", "Terrain", ".Data")
    edata_dir = os.path.join(repo, "worlds", "Terrain", ".EditorData")

    n_mats = len(mats_names)
    lrs_mats_by_blk: Dict[Tuple[int, int], List[int]] = {}
    active_mats_by_blk: Dict[Tuple[int, int], List[int]] = {}
    dom_raw = np.zeros((8192, 8192), dtype=np.uint8)
    # Allocate per-material 8-bit weight maps lazily only for used materials
    weights_raw: Dict[int, np.ndarray] = {}

    def get_wbuf(mid: int) -> np.ndarray:
        if mid not in weights_raw:
            weights_raw[mid] = np.zeros((8192, 8192), dtype=np.uint8)
        return weights_raw[mid]

    for tidx in range(256):
        tpath = os.path.join(tdata_dir, f"Terrain_{tidx}.ttile")
        with open(tpath, "rb") as f:
            tb = f.read()
        p = 12
        lrs = None
        while p + 8 <= len(tb):
            tag = tb[p : p + 4]
            csz = struct.unpack(">I", tb[p + 4 : p + 8])[0]
            if tag == b"LRS2":
                lrs = tb[p + 8 : p + 8 + csz]
                break
            p += 8 + csz
        if lrs is None:
            raise RuntimeError(f"Missing LRS2 chunk in {tpath}")

        lp = 0
        while lp + 6 <= len(lrs):
            b_id, _u2, cnt = struct.unpack("<HHH", lrs[lp : lp + 6])
            mats = list(struct.unpack(f"<{cnt}H", lrs[lp + 6 : lp + 6 + 2 * cnt]))
            bx, bz = b_id % 64, b_id // 64
            lrs_mats_by_blk[(bx, bz)] = mats
            lp += 6 + 2 * cnt

        tx, tz = tidx % 16, tidx // 16
        dpath = os.path.join(edata_dir, f"Terrain_{tidx}_layer.dds")
        if not os.path.exists(dpath):
            for bz_loc in range(4):
                for bx_loc in range(4):
                    bx, bz = tx * 4 + bx_loc, tz * 4 + bz_loc
                    m0 = lrs_mats_by_blk[(bx, bz)][0]
                    active_mats_by_blk[(bx, bz)] = [m0]
                    y0, y1 = tz * 512 + bz_loc * 128, tz * 512 + (bz_loc + 1) * 128
                    x0, x1 = tx * 512 + bx_loc * 128, tx * 512 + (bx_loc + 1) * 128
                    dom_raw[y0:y1, x0:x1] = m0
                    get_wbuf(m0)[y0:y1, x0:x1] = 255
            continue

        with open(dpath, "rb") as f:
            dds = f.read()
        off = 148 if dds[84:88] == b"DX10" else 128
        pix = np.frombuffer(dds[off : off + 512 * 512 * 4], dtype="<u4").reshape((512, 512))

        for bz_loc in range(4):
            for bx_loc in range(4):
                bx, bz = tx * 4 + bx_loc, tz * 4 + bz_loc
                mats = lrs_mats_by_blk[(bx, bz)]
                cnt = len(mats)
                y0, y1 = tz * 512 + bz_loc * 128, tz * 512 + (bz_loc + 1) * 128
                x0, x1 = tx * 512 + bx_loc * 128, tx * 512 + (bx_loc + 1) * 128
                if cnt == 1:
                    m0 = mats[0]
                    active_mats_by_blk[(bx, bz)] = [m0]
                    dom_raw[y0:y1, x0:x1] = m0
                    get_wbuf(m0)[y0:y1, x0:x1] = 255
                    continue

                sub = pix[bz_loc * 128 : (bz_loc + 1) * 128, bx_loc * 128 : (bx_loc + 1) * 128]
                w = np.zeros((cnt, 128, 128), dtype=np.int16)
                rem = np.full((128, 128), 31, dtype=np.int16)
                for k in range(cnt - 1):
                    wk = ((sub >> (5 * k)) & 0x1F).astype(np.int16)
                    w[k] = wk
                    rem -= wk
                w[cnt - 1] = rem

                act: List[int] = []
                for k, mid in enumerate(mats):
                    if np.any(w[k] > 0):
                        act.append(mid)
                        # Scale 0..31 -> 0..255
                        w_u8 = np.rint(w[k].astype(np.float32) * (255.0 / 31.0)).astype(np.uint8)
                        get_wbuf(mid)[y0:y1, x0:x1] = w_u8
                active_mats_by_blk[(bx, bz)] = act

                best_slot = np.argmax(w, axis=0)
                mats_arr = np.array(mats, dtype=np.uint8)
                dom_raw[y0:y1, x0:x1] = mats_arr[best_slot]

    # Flip Z-up -> North-Up (py = (2048 - Z) * 4)
    dom_8k = np.flipud(dom_raw)
    mat_weights_8k = {mid: np.flipud(buf) for mid, buf in weights_raw.items()}
    return dom_8k, lrs_mats_by_blk, active_mats_by_blk, mat_weights_8k


# ---------------------------------------------------------------------------
# Feature Extraction & Satmap-to-Material Classification (0.5 m/px = 4096x4096)
# ---------------------------------------------------------------------------

def fast_gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    """Separable 2D Gaussian blur via extract_canals.gaussian_blur."""
    if sigma <= 0.0:
        return arr.astype(np.float64)
    return ec.gaussian_blur(arr.astype(np.float64), float(sigma))


def exclude_non_valley_fringes(
    field_mask: np.ndarray,
    roads: Sequence,
    buildings_mask: np.ndarray,
    sat_4k: np.ndarray,
) -> np.ndarray:
    """Exclude dry roadside/compound fringes north of mainhighway and east of road_eastedge."""
    out = field_mask.copy()
    # Build polyline Z(X) boundary for mainhighway (north border) and road_eastedge (east compound border)
    for _t, nm, pts in roads:
        if nm == "mainhighway" and len(pts) >= 2:
            # Interpolate Z(x) along highway X span and mask out north of (Z + 4 m)
            pts_sorted = sorted([(p[0], p[2]) for p in pts], key=lambda t: t[0])
            xs_h = np.array([p[0] for p in pts_sorted], dtype=np.float64)
            zs_h = np.array([p[1] for p in pts_sorted], dtype=np.float64)
            wx = np.arange(4096, dtype=np.float64) * 0.5
            in_span = (wx >= xs_h[0] - 8.0) & (wx <= xs_h[-1] + 8.0)
            z_bound = np.interp(wx, xs_h, zs_h) + 3.0
            # North-up row y: Z = 2048 - y*0.5 -> north of z_bound means y < (2048 - z_bound)*2
            y_cut = np.clip((WORLD_SIZE_M - z_bound) * 2.0, 0.0, 4096.0).astype(np.int32)
            for col in np.nonzero(in_span)[0]:
                out[: y_cut[col], col] = False
        elif nm == "road_eastedge" and len(pts) >= 2:
            # East of road_eastedge and Z > 980 (y < 2136) is dry gravel compounds
            pts_sorted = sorted([(p[2], p[0]) for p in pts], key=lambda t: t[0])
            zs_e = np.array([p[0] for p in pts_sorted], dtype=np.float64)
            xs_e = np.array([p[1] for p in pts_sorted], dtype=np.float64)
            wz = WORLD_SIZE_M - np.arange(4096, dtype=np.float64) * 0.5
            in_span = (wz >= 980.0) & (wz <= zs_e[-1] + 20.0)
            x_bound = np.interp(wz, zs_e, xs_e) - 3.0
            x_cut = np.clip(x_bound * 2.0, 0.0, 4096.0).astype(np.int32)
            for row in np.nonzero(in_span)[0]:
                out[row, x_cut[row] :] = False

    # Also exclude bare dry compound dirt (ExG < 2.5) within 12 m of buildings
    bldg_halo = ec.binary_disk_morph(buildings_mask, 12, "dilate")
    exg = 2.0 * sat_4k[:, :, 1] - sat_4k[:, :, 0] - sat_4k[:, :, 2]
    lum = 0.299 * sat_4k[:, :, 0] + 0.587 * sat_4k[:, :, 1] + 0.114 * sat_4k[:, :, 2]
    out &= ~(bldg_halo & (exg < 2.5))

    # Exclude barren dry sandy/gravel highway shoulders (within 45 m south of mainhighway / road_northeast)
    hw_im = Image.new("L", (4096, 4096), 0)
    hw_dr = ImageDraw.Draw(hw_im)
    for _t, nm, pts in roads:
        if nm in ("mainhighway", "road_northeast", "road_eastedge") and len(pts) >= 2:
            xy = [(p[0] * 2.0, (WORLD_SIZE_M - p[2]) * 2.0) for p in pts]
            hw_dr.line(xy, fill=255, width=180)  # ~45 m half-width corridor
    hw_corridor = np.array(hw_im, dtype=np.uint8) > 0
    out &= ~(hw_corridor & (exg < 3.0) & (lum > 132.0))
    return ec.binary_disk_morph(out, 2, "open")


def compute_satmap_features(sat_4k: np.ndarray) -> Dict[str, np.ndarray]:
    """Compute smoothed RGB, Luminance, ExG, HSV, and parcel-boundary cues at 4096x4096."""
    r = sat_4k[:, :, 0]
    g = sat_4k[:, :, 1]
    b = sat_4k[:, :, 2]

    # Parcel-interior smoothed channels (sigma=3.5 px = 1.75 m) reduce plow-furrow noise
    r_sm = fast_gaussian_blur(r, 3.5)
    g_sm = fast_gaussian_blur(g, 3.5)
    b_sm = fast_gaussian_blur(b, 3.5)

    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lum_sm = 0.299 * r_sm + 0.587 * g_sm + 0.114 * b_sm
    exg_sm = 2.0 * g_sm - r_sm - b_sm
    gr_sm = g_sm - r_sm
    rb_sm = r_sm - b_sm

    # Local texture variance (for distinguishing smooth tilled/crop interiors vs rough edges)
    lum_sq_sm = fast_gaussian_blur(lum * lum, 2.5)
    lum_l2 = fast_gaussian_blur(lum, 2.5)
    lum_std = np.sqrt(np.maximum(0.0, lum_sq_sm - lum_l2 * lum_l2))

    # Color gradient across parcel boundaries (edges between differing crops/bunds)
    dy_r, dx_r = np.gradient(fast_gaussian_blur(r, 1.5))
    dy_g, dx_g = np.gradient(fast_gaussian_blur(g, 1.5))
    dy_b, dx_b = np.gradient(fast_gaussian_blur(b, 1.5))
    grad_mag = np.sqrt(dx_r**2 + dy_r**2 + dx_g**2 + dy_g**2 + dx_b**2 + dy_b**2)

    return {
        "r_sm": r_sm,
        "g_sm": g_sm,
        "b_sm": b_sm,
        "lum_sm": lum_sm,
        "exg_sm": exg_sm,
        "gr_sm": gr_sm,
        "rb_sm": rb_sm,
        "lum_std": lum_std,
        "grad_mag": grad_mag,
    }


def build_verge_mask(
    sat_4k: np.ndarray,
    feats: Dict[str, np.ndarray],
    field_mask: np.ndarray,
    tree_raw: np.ndarray,
    excl_mask: np.ndarray,
    canals_all: Sequence,
) -> np.ndarray:
    """Detect crisp 1.5-2.5 m grass verges, hedgerows, tree lines, parcel bunds, and canal banks."""
    # 1. Tree-line / hedgerow understories inside agricultural zone (0.5 m halo around tree_raw)
    tree_verge = ec.binary_disk_morph(tree_raw & field_mask, 1, "dilate")

    # 2. Road / path / river verges (1.0 m green/grassy buffer outside excl_mask)
    excl_halo = ec.binary_disk_morph(excl_mask, 2, "dilate") & (~excl_mask)
    road_river_verge = excl_halo & field_mask

    # 3. Irrigation canal bank verges (existing + auto-extracted canals, 1.0 m half-width = 2 px)
    canal_im = Image.new("L", (4096, 4096), 0)
    cdr = ImageDraw.Draw(canal_im)
    for _t, _nm, pts in canals_all:
        xy = [(p[0] * 2.0, (WORLD_SIZE_M - p[2]) * 2.0) for p in pts]
        if len(xy) >= 2:
            cdr.line(xy, fill=255, width=4)  # 2 m total corridor (1 m each side)
    canal_verge = (np.array(canal_im, dtype=np.uint8) > 0) & field_mask

    # 4. Crisp parcel-boundary bunds (strong color edge + local contrast, not plow furrows)
    edge_verge = (feats["grad_mag"] > 13.5) & (feats["lum_std"] > 7.5) & field_mask

    verge = (tree_verge | road_river_verge | canal_verge | edge_verge) & field_mask
    return verge


def compute_material_affinities(
    feats: Dict[str, np.ndarray],
    verge_mask: np.ndarray,
    tree_raw: np.ndarray,
    mat_name_to_id: Dict[str, int],
) -> Dict[int, np.ndarray]:
    """Compute per-pixel affinity scores (4096x4096 float32) for all 10 assignable materials.

    Calibrated against the user's existing painted GZ_Crop_Field_*, Crop_Field_*,
    and GZ_Grass_Green_* parcels + satmap_20260913_221958.png distributions.
    """
    lum = feats["lum_sm"]
    exg = feats["exg_sm"]
    rb = feats["rb_sm"]

    aff: Dict[int, np.ndarray] = {}

    # --- Interior Crop / Fallow Materials (suppressed on verge pixels) ---
    interior_gate = np.where(verge_mask, 0.05, 1.0).astype(np.float32)

    # 1. GZ_Crop_Field_01_Ripe: bright golden/cream/straw harvested or ripe wheat fields (Lum >= 136, warm R-B)
    s_ripe = (
        np.exp(-0.5 * ((np.maximum(0.0, 154.0 - lum)) / 12.0) ** 2)
        * np.exp(-0.5 * ((np.maximum(0.0, 6.0 - rb)) / 6.0) ** 2)
        * np.exp(-0.5 * ((np.maximum(0.0, exg - 11.0)) / 6.0) ** 2)
    )
    aff[mat_name_to_id["GZ_Crop_Field_01_Ripe"]] = (1.12 * s_ripe * interior_gate).astype(np.float32)

    # 2. GZ_Crop_Field_02_Green: lush deep-green wheat (high ExG >= 15, darker/richer canopy Lum ~ 45..95)
    s_green2 = (
        np.exp(-0.5 * ((np.maximum(0.0, 15.5 - exg)) / 5.0) ** 2)
        * np.exp(-0.5 * ((lum - 72.0) / 22.0) ** 2)
    )
    aff[mat_name_to_id["GZ_Crop_Field_02_Green"]] = (1.18 * s_green2 * interior_gate).astype(np.float32)

    # 3. GZ_Crop_Field_03_Green: lighter / younger green crop (ExG 7..16, mid-bright Lum ~ 82..126)
    s_green3 = (
        np.exp(-0.5 * ((exg - 11.5) / 5.0) ** 2)
        * np.exp(-0.5 * ((lum - 98.0) / 24.0) ** 2)
    )
    aff[mat_name_to_id["GZ_Crop_Field_03_Green"]] = (1.15 * s_green3 * interior_gate).astype(np.float32)

    # 4. Crop_Field_Takistan: dark/medium brown tilled / plowed fallow soil (ExG < 6, Lum 50..108)
    s_cf_tak = (
        np.exp(-0.5 * ((exg - 0.0) / 5.5) ** 2)
        * np.exp(-0.5 * ((lum - 82.0) / 22.0) ** 2)
    )
    aff[mat_name_to_id["Crop_Field_Takistan"]] = (1.22 * s_cf_tak * interior_gate).astype(np.float32)

    # 5. Crop_Field_01: medium warm tan fallow / stubble (ExG < 6, Lum 108..138, warm R-B)
    s_cf1 = (
        np.exp(-0.5 * ((exg - 1.5) / 5.0) ** 2)
        * np.exp(-0.5 * ((lum - 124.0) / 14.0) ** 2)
        * np.exp(-0.5 * ((np.maximum(0.0, 2.0 - rb)) / 6.0) ** 2)
    )
    aff[mat_name_to_id["Crop_Field_01"]] = (1.18 * s_cf1 * interior_gate).astype(np.float32)

    # 6. Crop_Field_02: cooler / olive-taupe fallow / transitional field (ExG 2..8, Lum 85..124)
    s_cf2 = (
        np.exp(-0.5 * ((exg - 4.5) / 4.2) ** 2)
        * np.exp(-0.5 * ((lum - 104.0) / 18.0) ** 2)
        * np.exp(-0.5 * ((np.maximum(0.0, rb - 3.0)) / 6.0) ** 2)
    )
    aff[mat_name_to_id["Crop_Field_02"]] = (1.12 * s_cf2 * interior_gate).astype(np.float32)

    # --- Verge / Margin Grass Materials (boosted on verge pixels) ---
    verge_gate = np.where(verge_mask, 1.30, 0.01).astype(np.float32)
    tree_dil = ec.binary_disk_morph(tree_raw, 1, "dilate")

    # GZ_Grass_Green_01_Long: warm sunlit/yellow-green verge
    s_g1 = np.exp(-0.5 * ((lum - 120.0) / 24.0) ** 2) * np.exp(-0.5 * ((exg - 8.0) / 10.0) ** 2)
    aff[mat_name_to_id["GZ_Grass_Green_01_Long"]] = (0.95 * s_g1 * verge_gate).astype(np.float32)

    # GZ_Grass_Green_02_Long: medium olive-green verge (general field margin)
    s_g2 = np.exp(-0.5 * ((lum - 88.0) / 22.0) ** 2) * np.exp(-0.5 * ((exg - 11.0) / 8.0) ** 2)
    aff[mat_name_to_id["GZ_Grass_Green_02_Long"]] = (1.12 * s_g2 * verge_gate).astype(np.float32)

    # GZ_Grass_Green_03_Long: vivid lush wet ditch/canal grass (high ExG)
    s_g3 = np.exp(-0.5 * ((np.maximum(0.0, 16.0 - exg)) / 7.0) ** 2) * np.exp(-0.5 * ((lum - 80.0) / 22.0) ** 2)
    aff[mat_name_to_id["GZ_Grass_Green_03_Long"]] = (1.05 * s_g3 * verge_gate).astype(np.float32)

    # GZ_Grass_Green_04_Long: deep shaded green under tree rows / dark hedgerows
    tree_boost = np.where(tree_dil, 1.25, 0.65)
    s_g4 = np.exp(-0.5 * ((lum - 52.0) / 18.0) ** 2) * tree_boost
    aff[mat_name_to_id["GZ_Grass_Green_04_Long"]] = (1.10 * s_g4 * verge_gate).astype(np.float32)

    # Smooth affinities slightly so parcel assignments are spatially coherent (fast C Gaussian blur)
    for mid in list(aff.keys()):
        if mid in [mat_name_to_id[n] for n in ASSIGNABLE_CROP_MATS]:
            aff[mid] = fast_gaussian_blur(aff[mid], 3.0).astype(np.float32)
        else:
            aff[mid] = fast_gaussian_blur(aff[mid], 1.0).astype(np.float32)

    return aff


# ---------------------------------------------------------------------------
# Block-Budgeted Assignment (Enforcing Max 4 Materials Per 32m Block)
# ---------------------------------------------------------------------------

def assign_surfaces_with_block_cap(
    target_4k: np.ndarray,
    dom_4k: np.ndarray,
    mat_weights_8k: Dict[int, np.ndarray],
    affinities: Dict[int, np.ndarray],
    mat_name_to_id: Dict[str, int],
    max_mats_per_block: int = 4,
) -> Tuple[np.ndarray, Dict[str, int], Dict[Tuple[int, int], List[int]]]:
    """Assign target pixels to materials while strictly respecting max 4 materials per 32m block.

    Every locked pixel (outside target_4k) keeps 100% of its existing materials untouched.
    For each 32m block (64x64 px at 4K), existing materials present on non-target pixels
    remain locked in that block; only `max(0, 4 - len(locked_mats))` new materials may
    be introduced in that block.

    Returns:
        assigned_4k: (4096, 4096) int16 material ID for target pixels (-1 where not assigned/locked).
        stats: summary counters of blocks and compliance.
        final_mats_by_blk: {(bx, bz): sorted list of final material IDs present in block}.
    """
    all_cands = [mat_name_to_id[n] for n in ALL_ASSIGNABLE_MATS]
    crop_cands = [mat_name_to_id[n] for n in ASSIGNABLE_CROP_MATS]
    grass_cands = [mat_name_to_id[n] for n in ASSIGNABLE_GRASS_MATS]
    compatible_reuse_ids = set(all_cands) | {
        mat_name_to_id[n]
        for n in ("Grass_01", "GrassTakistan_Light", "Grass_03", "Grass_03_coastal", "Heather_01", "ForestClearing_Deciduous_01")
        if n in mat_name_to_id
    }

    # Stack candidate affinities: shape (10, 4096, 4096)
    cand_stack = np.stack([affinities[mid] for mid in all_cands], axis=0)
    assigned_4k = np.full((4096, 4096), -1, dtype=np.int16)

    # Precompute 4K presence per material from 8K weights (2x2 max pooling) to know exact locked materials per block
    mat_present_4k: Dict[int, np.ndarray] = {}
    for mid, w8 in mat_weights_8k.items():
        mat_present_4k[mid] = (w8.reshape(4096, 2, 4096, 2).max(axis=(1, 3)) > 0)

    stats = {
        "blocks_with_target": 0,
        "blocks_painted": 0,
        "blocks_reused_existing_only": 0,
        "blocks_left_untouched_full": 0,
        "blocks_preexisting_over4": 0,
        "target_pixels_assigned": 0,
        "target_pixels_skipped_full_block": 0,
        "violations_over4_new": 0,
    }
    final_mats_by_blk: Dict[Tuple[int, int], List[int]] = {}

    for bz in range(64):
        y_top = 4096 - (bz + 1) * 64
        y_bot = 4096 - bz * 64
        for bx in range(64):
            x0 = bx * 64
            x1 = (bx + 1) * 64

            # Materials currently present on ANY pixel in block
            orig_mats = sorted(
                mid for mid, pres in mat_present_4k.items()
                if np.any(pres[y_top:y_bot, x0:x1])
            )
            tgt_blk = target_4k[y_top:y_bot, x0:x1]
            if not np.any(tgt_blk):
                final_mats_by_blk[(bx, bz)] = orig_mats
                continue

            stats["blocks_with_target"] += 1
            non_tgt_blk = ~tgt_blk

            # Locked materials = materials that actually exist on non-target pixels in this block
            locked_mats: Set[int] = set()
            if np.any(non_tgt_blk):
                for mid in orig_mats:
                    if np.any(mat_present_4k[mid][y_top:y_bot, x0:x1] & non_tgt_blk):
                        locked_mats.add(mid)

            if len(orig_mats) > max_mats_per_block:
                stats["blocks_preexisting_over4"] += 1

            free_slots = max(0, max_mats_per_block - len(locked_mats))

            # Score each candidate material by total affinity & win count on target pixels in this block
            sub_aff = cand_stack[:, y_top:y_bot, x0:x1]  # (10, 64, 64)
            tgt_aff = sub_aff[:, tgt_blk]  # (10, N_tgt)
            raw_best = np.argmax(tgt_aff, axis=0)

            chosen_new: List[int] = []
            if free_slots > 0:
                # Count wins per candidate
                counts = np.bincount(raw_best, minlength=len(all_cands))
                # Pick top crop/grass candidates while ensuring diversity if >=2 slots & significant verge/crop share
                ranked = sorted(
                    range(len(all_cands)),
                    key=lambda idx: (counts[idx], float(tgt_aff[idx].sum())),
                    reverse=True,
                )
                # Prefer at most 1 grass verge if free_slots <= 2 so crops aren't crowded out
                grass_idx_set = {all_cands.index(m) for m in grass_cands}
                crop_idx_set = {all_cands.index(m) for m in crop_cands}
                picked_indices: List[int] = []
                # Pick best crop first if any crop has >=10% of target pixels
                crop_shares = sum(counts[i] for i in crop_idx_set)
                grass_shares = sum(counts[i] for i in grass_idx_set)
                if crop_shares > 0:
                    best_c = max(crop_idx_set, key=lambda i: (counts[i], float(tgt_aff[i].sum())))
                    if counts[best_c] > 0 or free_slots == 1:
                        picked_indices.append(best_c)
                if free_slots >= 2 and grass_shares >= 0.08 * tgt_blk.sum():
                    best_g = max(grass_idx_set, key=lambda i: (counts[i], float(tgt_aff[i].sum())))
                    if counts[best_g] > 0 and best_g not in picked_indices:
                        picked_indices.append(best_g)
                for idx in ranked:
                    if len(picked_indices) >= free_slots:
                        break
                    if idx not in picked_indices and (counts[idx] > 0 or not picked_indices):
                        # If <= 2 free slots, avoid taking a 2nd grass verge over a 2nd crop if crop exists
                        if free_slots <= 2 and idx in grass_idx_set and any(p in grass_idx_set for p in picked_indices):
                            continue
                        picked_indices.append(idx)
                chosen_new = [all_cands[i] for i in picked_indices if all_cands[i] not in locked_mats]

            # Also allow reusing compatible agricultural/grass materials already locked in this block
            reusable_locked = [m for m in sorted(locked_mats) if m in compatible_reuse_ids]
            allowed_mats = list(dict.fromkeys(chosen_new + reusable_locked))

            if not allowed_mats:
                # Block is already full (>=4 non-compatible locked materials); leave target pixels untouched
                stats["blocks_left_untouched_full"] += 1
                stats["target_pixels_skipped_full_block"] += int(tgt_blk.sum())
                final_mats_by_blk[(bx, bz)] = orig_mats
                continue

            if not chosen_new:
                stats["blocks_reused_existing_only"] += 1
            else:
                stats["blocks_painted"] += 1

            # Build local score matrix for allowed_mats
            local_scores = np.zeros((len(allowed_mats), 64, 64), dtype=np.float32)
            for k, mid in enumerate(allowed_mats):
                if mid in affinities:
                    local_scores[k] = affinities[mid][y_top:y_bot, x0:x1]
                else:
                    # Compatible existing generic grass (e.g., Grass_01 / GrassTakistan_Light) gets gentle baseline
                    local_scores[k] = 0.35 * (affinities[mat_name_to_id["GZ_Grass_Green_02_Long"]][y_top:y_bot, x0:x1] + 0.15)

            best_k = np.argmax(local_scores, axis=0)
            allowed_arr = np.array(allowed_mats, dtype=np.int16)
            blk_assign = np.where(tgt_blk, allowed_arr[best_k], -1)
            assigned_4k[y_top:y_bot, x0:x1] = blk_assign
            stats["target_pixels_assigned"] += int(tgt_blk.sum())

            used_new = set(int(v) for v in np.unique(blk_assign) if v >= 0)
            final_mats = sorted(locked_mats | used_new)
            final_mats_by_blk[(bx, bz)] = final_mats

            # Verify compliance: if block originally had <= 4 mats, final MUST be <= 4;
            # if block originally had > 4 mats, zero new mats may be added.
            if len(orig_mats) <= max_mats_per_block and len(final_mats) > max_mats_per_block:
                stats["violations_over4_new"] += 1
            elif len(orig_mats) > max_mats_per_block and (used_new - set(orig_mats)):
                stats["violations_over4_new"] += 1

    return assigned_4k, stats, final_mats_by_blk


# ---------------------------------------------------------------------------
# Mask Export & Diagnostic Visualizations
# ---------------------------------------------------------------------------

def export_workbench_masks(
    out_dir: str,
    assigned_4k: np.ndarray,
    target_4k: np.ndarray,
    mat_weights_8k: Dict[int, np.ndarray],
    mats_names: Sequence[str],
    mat_name_to_id: Dict[str, int],
    final_mats_by_blk: Dict[Tuple[int, int], List[int]],
) -> Tuple[List[str], List[str]]:
    """Export 8192x8192 8-bit grayscale masks (merged_safe, delta_only, existing_backup)."""
    merged_dir = os.path.join(out_dir, "masks_merged_safe")
    delta_dir = os.path.join(out_dir, "masks_delta_only")
    backup_dir = os.path.join(out_dir, "masks_existing_backup")
    os.makedirs(merged_dir, exist_ok=True)
    os.makedirs(delta_dir, exist_ok=True)
    os.makedirs(backup_dir, exist_ok=True)

    # Upsample assigned_4k & target_4k to exact 8192x8192 native layer grid (0.25 m/px)
    assigned_8k = np.repeat(np.repeat(assigned_4k, 2, axis=0), 2, axis=1)
    # Build per-block allowed mask at 8K? Even cleaner: compute soft feather strictly WITHIN each pixel's block-allowed set
    # We compute smoothed indicator per assignable material and zero it out in blocks where that material isn't in final_mats_by_blk!
    touched_ids = sorted(int(v) for v in np.unique(assigned_4k) if v >= 0)
    target_8k = (assigned_8k >= 0)

    # Allowed 32m-block map at 8K (each 32m block = 128x128 px at 8K)
    block_allowed_8k: Dict[int, np.ndarray] = {mid: np.zeros((8192, 8192), dtype=bool) for mid in touched_ids}
    for (bx, bz), fmats in final_mats_by_blk.items():
        y_top = 8192 - (bz + 1) * 128
        y_bot = 8192 - bz * 128
        x0, x1 = bx * 128, (bx + 1) * 128
        for mid in fmats:
            if mid in block_allowed_8k:
                block_allowed_8k[mid][y_top:y_bot, x0:x1] = True

    # Soft-feather transitions (~0.75 m sigma = 1.5 px at 4K, upsampled to 8K) strictly masked by block_allowed & target
    soft_weights_8k: Dict[int, np.ndarray] = {}
    weight_sum_8k = np.zeros((8192, 8192), dtype=np.float32)

    for mid in touched_ids:
        ind_4k = (assigned_4k == mid).astype(np.float64)
        sm_4k = fast_gaussian_blur(ind_4k, 1.4).astype(np.float32)
        sm_8k = np.repeat(np.repeat(sm_4k, 2, axis=0), 2, axis=1)
        # Enforce strict zero outside target pixels AND outside blocks where mid is permitted
        sm_8k *= (target_8k & block_allowed_8k[mid])
        soft_weights_8k[mid] = sm_8k
        weight_sum_8k += sm_8k

    # Fallback where blur-masking zeroed all candidates (rare 1px edge): restore hard assigned_8k
    zero_fallback = target_8k & (weight_sum_8k <= 1e-6)
    if np.any(zero_fallback):
        for mid in touched_ids:
            fb = zero_fallback & (assigned_8k == mid)
            if np.any(fb):
                soft_weights_8k[mid][fb] = 1.0
                weight_sum_8k[fb] = 1.0

    norm_denom = np.where(weight_sum_8k > 1e-6, weight_sum_8k, 1.0)

    merged_paths: List[str] = []
    delta_paths: List[str] = []

    for mid in touched_ids:
        mname = mats_names[mid]
        delta_f = np.where(target_8k, (soft_weights_8k[mid] / norm_denom) * 255.0, 0.0)
        delta_u8 = np.clip(np.rint(delta_f), 0, 255).astype(np.uint8)

        d_out = os.path.join(delta_dir, f"{mname}.png")
        Image.fromarray(delta_u8, mode="L").save(d_out)
        delta_paths.append(d_out)

        existing_u8 = mat_weights_8k.get(mid, np.zeros((8192, 8192), dtype=np.uint8))
        # On target pixels, existing_u8 for touched materials is 0 (unless reused in a full block);
        # on locked pixels, delta_u8 is 0, so existing_u8 is preserved bit-for-bit!
        merged_u8 = np.where(target_8k, np.maximum(existing_u8, delta_u8), existing_u8).astype(np.uint8)
        m_out = os.path.join(merged_dir, f"{mname}.png")
        Image.fromarray(merged_u8, mode="L").save(m_out)
        merged_paths.append(m_out)

    # Export backups of all existing non-default materials for safety
    for mid, w_u8 in mat_weights_8k.items():
        if mid == 0:
            continue
        mname = mats_names[mid]
        Image.fromarray(w_u8, mode="L").save(os.path.join(backup_dir, f"{mname}.png"))

    return merged_paths, delta_paths


def write_workbench_export_helper_script(out_dir: str) -> str:
    """Write an Enforce WorldEditorPlugin helper using verified WorldEditorAPI methods."""
    script_path = os.path.join(out_dir, "ExportSurfaceMasksHelperPlugin.c")
    content = '''// Verified against Arma Reforger Tools EnfusionScriptAPI (interfaceWorldEditorAPI.html).
// Note: WorldEditorAPI exposes ExportSurfaceMasks() and GetSurfaceMaterials() for
// inspection/backup, but does NOT expose programmatic per-pixel surface painting or
// ImportSurfaceMasks() in Enforce Script. Use Workbench Terrain Tool -> Paint -> Import
// with the generated `masks_merged_safe/*.png` files after backing up with this plugin.

[WorkbenchPluginAttribute(
\tname: "Export Existing Surface Masks (Backup)",
\tdescription: "Exports current terrain surface masks and logs material slot order via WorldEditorAPI.",
\twbModules: {"WorldEditor"}
)]
class ExportSurfaceMasksHelperPlugin : WorkbenchPlugin
{
\t[Attribute("C:/temp/Shashpul_SurfaceMaskBackup", UIWidgets.EditBox, "Export directory for current surface PNG masks")]
\tprotected string m_ExportDir;

\toverride void Run()
\t{
\t\tWorldEditor we = Workbench.GetModule(WorldEditor);
\t\tif (!we)
\t\t\treturn;
\t\tWorldEditorAPI api = we.GetApi();
\t\tif (!api)
\t\t\treturn;

\t\tarray<ResourceName> mats = {};
\t\tapi.GetSurfaceMaterials(0, mats);
\t\tPrint(string.Format("[SurfaceBackup] Terrain 0 has %1 surface materials:", mats.Count()), LogLevel.NORMAL);
\t\tfor (int i = 0; i < mats.Count(); i++)
\t\t{
\t\t\tPrint(string.Format("  [%1] %2", i, mats[i]), LogLevel.NORMAL);
\t\t}

\t\tbool ok = api.ExportSurfaceMasks(0, m_ExportDir);
\t\tPrint(string.Format("[SurfaceBackup] ExportSurfaceMasks('%1') -> %2", m_ExportDir, ok), LogLevel.NORMAL);
\t}

\toverride void Configure()
\t{
\t\tWorkbench.ScriptDialog("Export Existing Surface Masks", "Choose backup folder:", this);
\t}

\t[ButtonAttribute("OK")]
\tbool OkButton() { return true; }
}
'''
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(content)
    return script_path


def save_diagnostic_visuals(
    out_dir: str,
    sat_4k: np.ndarray,
    field_mask: np.ndarray,
    target_4k: np.ndarray,
    dom_4k: np.ndarray,
    assigned_4k: np.ndarray,
    mats_names: Sequence[str],
    mat_name_to_id: Dict[str, int],
) -> Tuple[str, str]:
    """Render `01_already_painted_vs_unpainted.png` and `02_proposed_material_assignment.png`."""
    # Crop vertically to valley bounds for clearer inspection (with generous margin)
    ys_f, xs_f = np.nonzero(field_mask)
    vy0 = max(0, int(ys_f.min()) - 80)
    vy1 = min(4096, int(ys_f.max()) + 80)

    # 1. 01_already_painted_vs_unpainted.png (2048px wide valley view)
    sat_2k = (sat_4k[vy0:vy1:2, ::2]).astype(np.uint8)
    fm_2k = field_mask[vy0:vy1:2, ::2]
    tgt_2k = target_4k[vy0:vy1:2, ::2]
    dom_2k = dom_4k[vy0:vy1:2, ::2]

    locked_fld = fm_2k & (~tgt_2k)
    locked_crop_gz = locked_fld & np.isin(
        dom_2k,
        [mat_name_to_id[n] for n in (
            "Crop_Field_01", "Crop_Field_02", "Crop_Field_Takistan",
            "GZ_Crop_Field_01_Ripe", "GZ_Crop_Field_02_Green", "GZ_Crop_Field_03_Green",
            "GZ_Grass_Green_01_Long", "GZ_Grass_Green_02_Long", "GZ_Grass_Green_03_Long", "GZ_Grass_Green_04_Long",
        ) if n in mat_name_to_id],
    )
    locked_other = locked_fld & (~locked_crop_gz)
    tgt_default = tgt_2k & (dom_2k == 0)
    tgt_basedirt = tgt_2k & (dom_2k != 0)

    ov1 = sat_2k.copy()
    ov1[locked_crop_gz] = [0, 230, 255]    # Cyan: already painted Crop/GZ
    ov1[locked_other] = [50, 200, 90]      # Green: already painted Grass/Clay/Rock/Deliberate Dirt
    ov1[tgt_default] = [255, 40, 210]      # Magenta: unpainted default(0) target
    ov1[tgt_basedirt] = [255, 165, 30]     # Orange: unpainted base-dirt target

    im1_arr = (0.42 * sat_2k + 0.58 * ov1).astype(np.uint8)
    im1 = Image.fromarray(im1_arr)
    # Add legend bar at bottom
    bar_h = 84
    canvas1 = Image.new("RGB", (im1.width, im1.height + bar_h), (22, 24, 28))
    canvas1.paste(im1, (0, 0))
    dr1 = ImageDraw.Draw(canvas1)
    y_leg = im1.height + 16
    items1 = [
        ((0, 230, 255), f"Locked: Existing Crop / GZ ({locked_crop_gz.sum()*1.0/1e4:.1f} ha)"),
        ((50, 200, 90), f"Locked: Existing Grass / Clay / Dirt ({locked_other.sum()*1.0/1e4:.1f} ha)"),
        ((255, 40, 210), f"Target: Unpainted default(0) ({tgt_default.sum()*1.0/1e4:.1f} ha)"),
        ((255, 165, 30), f"Target: Unpainted Base-Dirt Blocks ({tgt_basedirt.sum()*1.0/1e4:.1f} ha)"),
    ]
    x_cur = 24
    for col, lbl in items1:
        dr1.rectangle((x_cur, y_leg, x_cur + 22, y_leg + 22), fill=col, outline=(255, 255, 255))
        dr1.text((x_cur + 30, y_leg + 4), lbl, fill=(235, 238, 242))
        x_cur += 470
    p1 = os.path.join(out_dir, "01_already_painted_vs_unpainted.png")
    canvas1.save(p1)

    # 2. 02_proposed_material_assignment.png: top = valley overview, bottom = 2 zoomed crops (SW + Mid-East) + legend
    sat_v = (sat_4k[vy0:vy1:2, ::2]).astype(np.uint8)
    asg_v = assigned_4k[vy0:vy1:2, ::2]
    ov2 = sat_v.copy()
    # Keep locked fields slightly tinted cool-gray/neutral outline or show existing vs proposed
    for mname, col in MAT_VIS_COLORS.items():
        mid = mat_name_to_id[mname]
        m = (asg_v == mid)
        ov2[m] = col
    # Mark already-painted Crop/Grass in subtle blue-tinted original so focus is on new assignment
    locked_2k = field_mask[vy0:vy1:2, ::2] & (~target_4k[vy0:vy1:2, ::2])
    ov2[locked_2k] = (0.55 * sat_v[locked_2k] + 0.45 * np.array([130, 145, 175])).astype(np.uint8)

    ov2_blend = (0.35 * sat_v + 0.65 * ov2).astype(np.uint8)
    ov2_im = Image.fromarray(ov2_blend)

    # Create two high-res 0.5m/px zoomed detail crops (satmap left, proposed right):
    # Crop A: SW central fields X=200..650, Z=460..760 -> 4K px x=[400..1300], y=[2576..3176]
    # Crop B: Mid-East fields X=950..1400, Z=780..1080 -> 4K px x=[1900..2800], y=[1936..2536]
    def make_zoom(wx0: int, wz0: int, wx1: int, wz1: int, target_w: int, target_h: int) -> Image.Image:
        px0, px1 = wx0 * 2, wx1 * 2
        py0, py1 = (2048 - wz1) * 2, (2048 - wz0) * 2
        s_crop = sat_4k[py0:py1, px0:px1].astype(np.uint8)
        a_crop = assigned_4k[py0:py1, px0:px1]
        l_crop = field_mask[py0:py1, px0:px1] & (~target_4k[py0:py1, px0:px1])
        o_crop = s_crop.copy()
        for mn, cc in MAT_VIS_COLORS.items():
            o_crop[a_crop == mat_name_to_id[mn]] = cc
        o_crop[l_crop] = (0.6 * s_crop[l_crop] + 0.4 * np.array([140, 155, 185])).astype(np.uint8)
        bl = (0.35 * s_crop + 0.65 * o_crop).astype(np.uint8)
        pair = np.concatenate([s_crop, bl], axis=1)
        return Image.fromarray(pair).resize((target_w, target_h), Image.BILINEAR)

    zoom_w = ov2_im.width // 2
    zoom_h = int(zoom_w * 300 / 900)  # each zoom is 450x300 m doubled horizontally (900x300 aspect)
    z_a = make_zoom(200, 460, 650, 760, zoom_w, zoom_h)
    z_b = make_zoom(950, 780, 1400, 1080, zoom_w, zoom_h)

    leg_h = 115
    canvas2 = Image.new("RGB", (ov2_im.width, ov2_im.height + zoom_h + leg_h + 26), (22, 24, 28))
    canvas2.paste(ov2_im, (0, 0))
    canvas2.paste(z_a, (0, ov2_im.height + 24))
    canvas2.paste(z_b, (zoom_w, ov2_im.height + 24))

    dr2 = ImageDraw.Draw(canvas2)
    dr2.text((12, ov2_im.height + 5), "Detail Crop A (SW Central Fields X=200..650, Z=460..760): Satmap | Proposed", fill=(230, 235, 240))
    dr2.text((zoom_w + 12, ov2_im.height + 5), "Detail Crop B (Mid-East Fields X=950..1400, Z=780..1080): Satmap | Proposed", fill=(230, 235, 240))

    y0_leg = ov2_im.height + zoom_h + 36
    # Draw 2 rows of 5 legend swatches + locked swatch
    all_leg = list(MAT_VIS_COLORS.items()) + [("Locked (Already Painted)", (130, 145, 175))]
    for idx_l, (mn, col) in enumerate(all_leg):
        row = idx_l // 6
        col_i = idx_l % 6
        lx = 20 + col_i * 335
        ly = y0_leg + row * 38
        dr2.rectangle((lx, ly, lx + 20, ly + 20), fill=col, outline=(255, 255, 255))
        ha = float((assigned_4k == mat_name_to_id[mn]).sum() * 0.25 / 1e4) if mn in mat_name_to_id else float((field_mask & (~target_4k)).sum() * 0.25 / 1e4)
        dr2.text((lx + 28, ly + 3), f"{mn} ({ha:.2f} ha)", fill=(235, 238, 242))

    p2 = os.path.join(out_dir, "02_proposed_material_assignment.png")
    canvas2.save(p2)
    return p1, p2


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def run_pipeline(args: argparse.Namespace) -> None:
    repo = os.path.abspath(args.repo)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    print(f"Loading MATS table from {repo}/worlds/Terrain/Terrain.terr...")
    mats_names, mats_paths = load_terrain_mats(repo)
    mat_name_to_id = {name: i for i, name in enumerate(mats_names)}
    for req in ALL_ASSIGNABLE_MATS:
        if req not in mat_name_to_id:
            raise RuntimeError(f"Required material '{req}' missing from Terrain.terr MATS table.")

    print("Decoding existing 256 terrain tiles (LRS2 + _layer.dds)...")
    dom_8k, lrs_mats_by_blk, active_mats_by_blk, mat_weights_8k = decode_existing_terrain_surfaces(repo, mats_names)
    dom_4k = dom_8k[::2, ::2]

    print(f"Loading heightmap and satmap {args.satmap}...")
    y_grid = ec.load_terrain_heightmap(repo)
    sat_8k_im = Image.open(args.satmap).convert("RGB")
    if sat_8k_im.size != (8192, 8192):
        raise RuntimeError(f"Expected 8192x8192 satmap, got {sat_8k_im.size}")
    sat_4k = np.array(sat_8k_im.resize((4096, 4096), Image.BILINEAR), dtype=np.float64)

    layers_dir = os.path.join(repo, "worlds", "gradzuhak_Layers")
    roads = ec.parse_layer_shapes(os.path.join(layers_dir, "roads.layer"))
    paths = ec.parse_layer_shapes(os.path.join(layers_dir, "paths.layer"))
    rivers = ec.parse_layer_shapes(os.path.join(layers_dir, "river.layer"))
    gt_irrig = ec.parse_layer_shapes(os.path.join(layers_dir, "irrigationsystem.layer"))
    auto_irrig = ec.parse_layer_shapes(os.path.join(layers_dir, "irrigationsystem_auto.layer"))
    buildings = ec.parse_building_coords(layers_dir)

    print("Computing agricultural field zone mask (reusing extract_canals.py logic)...")
    field_mask, flat_valley, tree_raw, dense_forest_buf, excl_mask, buildings_mask, roads_paths_mask = ec.build_field_mask(
        sat_4k, y_grid, roads, paths, rivers, buildings
    )
    field_mask = exclude_non_valley_fringes(field_mask, roads, buildings_mask, sat_4k)

    # Determine which 32m blocks already have user-painted vegetation / clay / rock
    dirt_ids = {mat_name_to_id[n] for n in DIRT_BASE_MATS if n in mat_name_to_id}
    painted_non_dirt_ids = {mat_name_to_id[n] for n in PAINTED_VEG_CLAY_ROCK_MATS if n in mat_name_to_id}

    has_painted_non_dirt_4k = np.zeros((4096, 4096), dtype=bool)
    for bz in range(64):
        y_top, y_bot = 4096 - (bz + 1) * 64, 4096 - bz * 64
        for bx in range(64):
            x0, x1 = bx * 64, (bx + 1) * 64
            act = set(active_mats_by_blk[(bx, bz)])
            if act & painted_non_dirt_ids:
                has_painted_non_dirt_4k[y_top:y_bot, x0:x1] = True

    is_default = (dom_4k == 0)
    is_base_dirt = (~has_painted_non_dirt_4k) & np.isin(dom_4k, list(dirt_ids))
    if args.target_mode == "default_only":
        target_4k = field_mask & is_default
    else:
        target_4k = field_mask & (is_default | is_base_dirt)

    locked_4k = field_mask & (~target_4k)
    total_fld_ha = float(field_mask.sum()) * 0.25 / 1e4
    tgt_ha = float(target_4k.sum()) * 0.25 / 1e4
    locked_ha = float(locked_4k.sum()) * 0.25 / 1e4
    def_ha = float((field_mask & is_default).sum()) * 0.25 / 1e4
    bd_ha = float((field_mask & is_base_dirt).sum()) * 0.25 / 1e4

    print(
        f"Field zone: {total_fld_ha:.2f} ha | Locked (already painted): {locked_ha:.2f} ha ({100*locked_ha/total_fld_ha:.1f}%) "
        f"| Unpainted target: {tgt_ha:.2f} ha ({100*tgt_ha/total_fld_ha:.1f}% -> default={def_ha:.2f} ha, base_dirt={bd_ha:.2f} ha)"
    )

    print("Computing satmap features, verge masks, and material affinities...")
    feats = compute_satmap_features(sat_4k)
    verge_mask = build_verge_mask(sat_4k, feats, field_mask, tree_raw, excl_mask, list(gt_irrig) + list(auto_irrig))
    affinities = compute_material_affinities(feats, verge_mask, tree_raw, mat_name_to_id)

    print("Assigning materials with strict max-4-materials-per-32m-block enforcement...")
    assigned_4k, blk_stats, final_mats_by_blk = assign_surfaces_with_block_cap(
        target_4k, dom_4k, mat_weights_8k, affinities, mat_name_to_id, max_mats_per_block=4
    )
    print("Block stats:", blk_stats)

    # Material area breakdown
    mat_area_ha: Dict[str, float] = {}
    for mname in ALL_ASSIGNABLE_MATS:
        mid = mat_name_to_id[mname]
        ha = float((assigned_4k == mid).sum()) * 0.25 / 1e4
        if ha > 0:
            mat_area_ha[mname] = round(ha, 3)
    # Check any reused generic grass
    for mid in sorted(int(v) for v in np.unique(assigned_4k) if v >= 0):
        mname = mats_names[mid]
        if mname not in mat_area_ha:
            mat_area_ha[mname] = round(float((assigned_4k == mid).sum()) * 0.25 / 1e4, 3)

    print("Assigned areas (ha):", mat_area_ha)

    print(f"Exporting 8192x8192 Workbench surface masks & Enforce helper to {out_dir}...")
    merged_paths, delta_paths = export_workbench_masks(
        out_dir, assigned_4k, target_4k, mat_weights_8k, mats_names, mat_name_to_id, final_mats_by_blk
    )
    plugin_path = write_workbench_export_helper_script(out_dir)

    print("Rendering diagnostic previews...")
    p1, p2 = save_diagnostic_visuals(
        out_dir, sat_4k, field_mask, target_4k, dom_4k, assigned_4k, mats_names, mat_name_to_id
    )

    summary = {
        "field_zone_ha": round(total_fld_ha, 3),
        "locked_already_painted_ha": round(locked_ha, 3),
        "locked_pct": round(100.0 * locked_ha / max(total_fld_ha, 1e-6), 2),
        "target_unpainted_ha": round(tgt_ha, 3),
        "target_pct": round(100.0 * tgt_ha / max(total_fld_ha, 1e-6), 2),
        "target_default_ha": round(def_ha, 3),
        "target_base_dirt_ha": round(bd_ha, 3),
        "target_mode": args.target_mode,
        "block_stats": blk_stats,
        "assigned_area_ha": mat_area_ha,
        "merged_masks": merged_paths,
        "delta_masks": delta_paths,
        "plugin_helper": plugin_path,
        "previews": [p1, p2],
    }
    with open(os.path.join(out_dir, "surface_assignment_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("Done! Summary written to surface_assignment_summary.json")


def blk_bounds_inc_8129(bx: int, by: int) -> Tuple[int, int, int, int]:
    """Exact inclusive 128x128 pixel bounds on 8129x8129 (64*127 + 1) grid."""
    return bx * 127, (bx + 1) * 127 + 1, by * 127, (by + 1) * 127 + 1


def _block_pixel_owners(x: int, y: int) -> List[Tuple[int, int]]:
    """Return all (bx, by) blocks owning pixel (x, y) on the shared-border 8129x8129 grid."""
    bxs = [x // 127 - 1, x // 127] if (x % 127 == 0 and 0 < x < 8128) else [min(63, x // 127)]
    bys = [y // 127 - 1, y // 127] if (y % 127 == 0 and 0 < y < 8128) else [min(63, y // 127)]
    return [(bx, by) for by in bys for bx in bxs]


def _pick_wb_block_palette(
    bx: int,
    by: int,
    locked_mats: Set[int],
    all_cands: Sequence[int],
    crop_idx_set: Set[int],
    grass_idx_set: Set[int],
    compatible_reuse_ids: Set[int],
    counts: np.ndarray,
    affinity_sums: np.ndarray,
    tgt_count: int,
    budget: Dict[Tuple[int, int], Set[int]],
) -> List[int]:
    """Select newly added materials for one 128x128 block targeting <=5 total (max 6)."""
    reusable_locked = [m for m in sorted(locked_mats) if m in compatible_reuse_ids]
    n_locked = len(locked_mats)
    if n_locked <= 4:
        free_slots = min(5 - n_locked, 3)  # cap new mats at 3 (<=2 crop + <=1 grass)
    elif n_locked == 5:
        free_slots = 0 if reusable_locked else 1
    else:
        return []

    if free_slots <= 0 or tgt_count == 0:
        return []

    nb_mats: Set[int] = set()
    if bx > 0:
        nb_mats |= budget.get((bx - 1, by), set())
    if by > 0:
        nb_mats |= budget.get((bx, by - 1), set())

    def cand_score(idx: int) -> Tuple[float, float]:
        mid = all_cands[idx]
        if mid in locked_mats:
            return (-1.0, -1.0)
        mult = (1.45 if idx in grass_idx_set else 1.25) if mid in nb_mats else 1.0
        return (float(counts[idx]) * mult, float(affinity_sums[idx]) * mult)

    ranked = sorted(range(len(all_cands)), key=cand_score, reverse=True)
    picked: List[int] = []

    # First pick top crop if crops are present (or free_slots == 1 and crop beats grass)
    crop_shares = sum(int(counts[i]) for i in crop_idx_set)
    grass_shares = sum(int(counts[i]) for i in grass_idx_set)
    if crop_shares > 0:
        best_c = max(crop_idx_set, key=cand_score)
        if all_cands[best_c] not in locked_mats and (counts[best_c] > 0 or free_slots == 1):
            picked.append(best_c)

    # Pick at most 1 grass verge if significant verge area and slots permit
    if free_slots >= 2 and len(picked) < free_slots and grass_shares >= 0.08 * tgt_count:
        best_g = max(grass_idx_set, key=cand_score)
        if all_cands[best_g] not in locked_mats and counts[best_g] > 0 and best_g not in picked:
            picked.append(best_g)

    # Fill up to free_slots enforcing at most 2 crop + 1 grass
    for idx in ranked:
        if len(picked) >= free_slots:
            break
        mid = all_cands[idx]
        if mid in locked_mats or idx in picked:
            continue
        if counts[idx] == 0 and picked:
            continue
        n_crop = sum(1 for p in picked if p in crop_idx_set)
        n_grass = sum(1 for p in picked if p in grass_idx_set)
        if idx in crop_idx_set and n_crop >= 2:
            continue
        if idx in grass_idx_set and n_grass >= 1:
            continue
        picked.append(idx)

    return [all_cands[i] for i in picked]


def _enforce_shared_border_coherence(
    budget: Dict[Tuple[int, int], Set[int]],
    locked_all: Dict[Tuple[int, int], Set[int]],
    blk_tgt_count: Dict[Tuple[int, int], int],
    blk_aff_sum: Dict[Tuple[int, int], Dict[int, float]],
    compatible_reuse_ids: Set[int],
    all_cands: Sequence[int],
    target_8129: np.ndarray,
) -> int:
    """Ensure adjacent blocks sharing target border pixels share >=1 compatible material when possible."""
    swaps_or_adds = 0
    cand_set = set(all_cands)

    # Collect all adjacent pairs whose shared 1-px border contains target pixels
    adj_pairs: List[Tuple[Tuple[int, int], Tuple[int, int]]] = []
    for by in range(64):
        for bx in range(64):
            x0, x1, y0, y1 = blk_bounds_inc_8129(bx, by)
            if bx + 1 < 64 and np.any(target_8129[y0:y1, x1 - 1]):
                adj_pairs.append(((bx, by), (bx + 1, by)))
            if by + 1 < 64 and np.any(target_8129[y1 - 1, x0:x1]):
                adj_pairs.append(((bx, by), (bx, by + 1)))

    def score_mat_for_blk(blk: Tuple[int, int], mid: int) -> float:
        return blk_aff_sum.get(blk, {}).get(mid, 0.05)

    for _sweep in range(2):
        for a, b in adj_pairs:
            if (budget[a] & budget[b]) & compatible_reuse_ids:
                continue
            added = False
            for max_cap in (5, 6):
                candidates_to_add: List[Tuple[float, Tuple[int, int], int]] = []
                for blk, other in ((a, b), (b, a)):
                    if blk_tgt_count.get(blk, 0) > 0 and len(budget[blk]) < max_cap:
                        pool = sorted((budget[other] & compatible_reuse_ids) - budget[blk])
                        if pool:
                            best_m = max(pool, key=lambda m: score_mat_for_blk(blk, m))
                            candidates_to_add.append((score_mat_for_blk(blk, best_m), blk, best_m))
                if candidates_to_add:
                    _sc, blk, best_m = max(candidates_to_add, key=lambda t: t[0])
                    budget[blk].add(best_m)
                    swaps_or_adds += 1
                    added = True
                    break
            if added:
                continue

            # Try swapping least-used newly added material when block already has >=2 new mats
            for blk, other in ((a, b), (b, a)):
                new_mats = sorted((budget[blk] - locked_all[blk]) & cand_set)
                pool = sorted((budget[other] & compatible_reuse_ids) - budget[blk])
                if len(new_mats) >= 2 and pool:
                    drop_m = min(new_mats, key=lambda m: score_mat_for_blk(blk, m))
                    add_m = max(pool, key=lambda m: score_mat_for_blk(blk, m))
                    budget[blk].remove(drop_m)
                    budget[blk].add(add_m)
                    swaps_or_adds += 1
                    break

    return swaps_or_adds


def _assign_pixels_from_budgets(
    target_8129: np.ndarray,
    budget: Dict[Tuple[int, int], Set[int]],
    compat_list: Sequence[int],
    compat_stack_4k: np.ndarray,
) -> np.ndarray:
    """Assign each target pixel on 8129x8129 to the highest-affinity material allowed by ALL owner blocks."""
    compat_bitmask = np.where(target_8129, np.uint16((1 << len(compat_list)) - 1), np.uint16(0))
    for by in range(64):
        y0, y1 = by * 127, (by + 1) * 127 + 1
        for bx in range(64):
            x0, x1 = bx * 127, (bx + 1) * 127 + 1
            bset = budget[(bx, by)]
            mask_u16 = np.uint16(0)
            for k, mid in enumerate(compat_list):
                if mid in bset:
                    mask_u16 |= np.uint16(1 << k)
            compat_bitmask[y0:y1, x0:x1] &= mask_u16

    assigned_8129 = np.full((8129, 8129), -1, dtype=np.int16)
    compat_arr = np.array(compat_list, dtype=np.int16)
    bit_masks = np.array([1 << k for k in range(len(compat_list))], dtype=np.uint16)[:, None, None]

    # Process in 127-px interior stripes + shared borders using exact integer 4K lookup
    for by in range(64):
        y0, y1 = by * 127, (8129 if by == 63 else (by + 1) * 127)
        ky = (np.arange(y0, y1) * 4096) // 8129
        for bx in range(64):
            x0, x1 = bx * 127, (8129 if bx == 63 else (bx + 1) * 127)
            sub_bm = compat_bitmask[y0:y1, x0:x1]
            nonzero = sub_bm != 0
            if not np.any(nonzero):
                continue
            kx = (np.arange(x0, x1) * 4096) // 8129
            # Exact pixel scores from 4K affinity stack; mask disallowed bits per pixel
            scores = compat_stack_4k[:, ky[:, None], kx[None, :]].copy()
            allowed_k = (sub_bm[None, :, :] & bit_masks) != 0
            scores[~allowed_k] = -1.0
            best_k = np.argmax(scores, axis=0)
            assigned_8129[y0:y1, x0:x1] = np.where(nonzero, compat_arr[best_k], -1)

    return assigned_8129


def sanitize_preexisting_edge_overflows(
    final_weights: Dict[int, np.ndarray],
    n_mats: int,
) -> int:
    """Eliminate pre-existing >7 material blocks caused strictly by 1-px Workbench export edge bleed."""
    keep_sets: Dict[Tuple[int, int], Set[int]] = {}
    orig_sets: Dict[Tuple[int, int], Set[int]] = {}
    overflow_blks: List[Tuple[int, int]] = []

    for by in range(64):
        for bx in range(64):
            x0, x1, y0, y1 = blk_bounds_inc_8129(bx, by)
            present: List[Tuple[int, int]] = []
            inner: Set[int] = set()
            for mid in range(n_mats):
                sub = final_weights[mid][y0:y1, x0:x1]
                nz = int(np.count_nonzero(sub))
                if nz > 0:
                    present.append((nz, mid))
                    if np.any(sub[1:-1, 1:-1] > 0):
                        inner.add(mid)
            orig_set = {m for _nz, m in present}
            orig_sets[(bx, by)] = orig_set
            if len(orig_set) > 7:
                overflow_blks.append((bx, by))
                keep = set(inner)
                if len(keep) > 7:
                    raise RuntimeError(f"Block ({bx},{63-by}) has {len(keep)} inner materials (>7).")
                for _nz, mid in sorted(present, reverse=True):
                    if len(keep) >= 7:
                        break
                    if mid not in keep:
                        keep.add(mid)
                keep_sets[(bx, by)] = keep

    def allowed_set_for(blk: Tuple[int, int]) -> Set[int]:
        return keep_sets.get(blk, orig_sets[blk])

    sanitized_px = 0
    for bx, by in overflow_blks:
        x0, x1, y0, y1 = blk_bounds_inc_8129(bx, by)
        keep7 = keep_sets[(bx, by)]
        bad_mats = sorted(orig_sets[(bx, by)] - keep7)
        # Collect outer 1-px ring coordinates
        ring_coords: List[Tuple[int, int]] = []
        for x in range(x0, x1):
            ring_coords.append((x, y0))
            ring_coords.append((x, y1 - 1))
        for y in range(y0 + 1, y1 - 1):
            ring_coords.append((x0, y))
            ring_coords.append((x1 - 1, y))

        for x, y in ring_coords:
            bad_w = sum(int(final_weights[m][y, x]) for m in bad_mats)
            if bad_w == 0:
                continue
            owners = _block_pixel_owners(x, y)
            common = set(keep7)
            for ob in owners:
                common &= allowed_set_for(ob)
            if not common:
                raise RuntimeError(
                    f"Cannot sanitize pre-existing shared-edge pixel ({x},{y}) for blk ({bx},{63-by}): empty common set"
                )
            # Pick common material with highest weight on pixel (tie-break: 3x3 neighborhood weight)
            ny0, ny1 = max(0, y - 1), min(8129, y + 2)
            nx0, nx1 = max(0, x - 1), min(8129, x + 2)
            m_dst = max(
                sorted(common),
                key=lambda m: (int(final_weights[m][y, x]), int(final_weights[m][ny0:ny1, nx0:nx1].sum())),
            )
            for m in bad_mats:
                w = int(final_weights[m][y, x])
                if w > 0:
                    final_weights[m_dst][y, x] = np.uint8(min(255, int(final_weights[m_dst][y, x]) + w))
                    final_weights[m][y, x] = 0
            sanitized_px += 1

    return sanitized_px


def run_wb_export_pipeline(args: argparse.Namespace) -> None:
    """Build ready-to-import 8129x8129 masks directly from Workbench's own exported PNGs."""
    repo = os.path.abspath(args.repo)
    wb_dir = os.path.abspath(args.wb_export_dir)
    out_import_dir = os.path.abspath(args.out_import_dir)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_import_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    print(f"Loading MATS table from {repo}/worlds/Terrain/Terrain.terr...")
    mats_names, _mats_paths = load_terrain_mats(repo)
    n_mats = len(mats_names)
    mat_name_to_id = {name: i for i, name in enumerate(mats_names)}
    for req in ALL_ASSIGNABLE_MATS:
        if req not in mat_name_to_id:
            raise RuntimeError(f"Required material '{req}' missing from Terrain.terr MATS table.")

    # 1. Load all 31 official Workbench 8129x8129 PNGs (read-only originals)
    print(f"Loading 31 Workbench-exported 8129x8129 masks from {wb_dir}...")
    wb_weights: Dict[int, np.ndarray] = {}
    for mid, mname in enumerate(mats_names):
        p = os.path.join(wb_dir, f"{mname}.png")
        if not os.path.exists(p):
            raise RuntimeError(f"Missing Workbench exported mask: {p}")
        im = Image.open(p)
        if im.size != (8129, 8129) or im.mode != "L":
            raise RuntimeError(f"Expected 8129x8129 mode='L' for {p}, got {im.size} {im.mode}")
        wb_weights[mid] = np.array(im, dtype=np.uint8)

    # Sanitize pre-existing >7 shared-edge Workbench export bleed on a working copy BEFORE building targets/budgets
    work_weights: Dict[int, np.ndarray] = {mid: wb_weights[mid].copy() for mid in range(n_mats)}
    sanitized_edge_px = sanitize_preexisting_edge_overflows(work_weights, n_mats)
    print(f"Sanitized pre-existing >7 shared-edge bleed pixels upfront (outside interiors): {sanitized_edge_px}")

    # 2. Compute agricultural field mask & satmap features at 4K
    print(f"Loading heightmap and satmap {args.satmap}...")
    y_grid = ec.load_terrain_heightmap(repo)
    sat_8k_im = Image.open(args.satmap).convert("RGB")
    if sat_8k_im.size != (8192, 8192):
        raise RuntimeError(f"Expected 8192x8192 satmap, got {sat_8k_im.size}")
    sat_4k = np.array(sat_8k_im.resize((4096, 4096), Image.BILINEAR), dtype=np.float64)

    layers_dir = os.path.join(repo, "worlds", "gradzuhak_Layers")
    roads = ec.parse_layer_shapes(os.path.join(layers_dir, "roads.layer"))
    paths = ec.parse_layer_shapes(os.path.join(layers_dir, "paths.layer"))
    rivers = ec.parse_layer_shapes(os.path.join(layers_dir, "river.layer"))
    gt_irrig = ec.parse_layer_shapes(os.path.join(layers_dir, "irrigationsystem.layer"))
    auto_irrig = ec.parse_layer_shapes(os.path.join(layers_dir, "irrigationsystem_auto.layer"))
    buildings = ec.parse_building_coords(layers_dir)

    print("Computing agricultural field zone mask...")
    field_mask, _flat, tree_raw, _df, excl_mask, buildings_mask, _rp = ec.build_field_mask(
        sat_4k, y_grid, roads, paths, rivers, buildings
    )
    field_mask = exclude_non_valley_fringes(field_mask, roads, buildings_mask, sat_4k)

    field_8129 = np.array(
        Image.fromarray((field_mask * 255).astype(np.uint8), mode="L").resize((8129, 8129), Image.NEAREST),
        dtype=np.uint8,
    ) > 0
    default_8129 = work_weights[0]
    target_8129 = field_8129 & (default_8129 > 0)
    target_4k = np.array(
        Image.fromarray((target_8129 * 255).astype(np.uint8), mode="L").resize((4096, 4096), Image.NEAREST),
        dtype=np.uint8,
    ) > 0

    total_fld_ha = float(field_8129.sum()) * (2048.0 / 8129.0) ** 2 / 1e4
    tgt_ha = float(target_8129.sum()) * (2048.0 / 8129.0) ** 2 / 1e4
    locked_ha = total_fld_ha - tgt_ha
    print(f"Field zone: {total_fld_ha:.2f} ha | Already painted (locked): {locked_ha:.2f} ha | Unpainted default>0 target: {tgt_ha:.2f} ha")

    print("Computing satmap features, verge masks, and material affinities...")
    feats = compute_satmap_features(sat_4k)
    verge_mask = build_verge_mask(sat_4k, feats, field_mask, tree_raw, excl_mask, list(gt_irrig) + list(auto_irrig))
    affinities = compute_material_affinities(feats, verge_mask, tree_raw, mat_name_to_id)

    # 3. Exact inclusive 128x128 block budgets (counting ALL 31 materials including default=0)
    all_cands = [mat_name_to_id[n] for n in ALL_ASSIGNABLE_MATS]
    crop_idx_set = {all_cands.index(mat_name_to_id[n]) for n in ASSIGNABLE_CROP_MATS}
    grass_idx_set = {all_cands.index(mat_name_to_id[n]) for n in ASSIGNABLE_GRASS_MATS}
    compatible_reuse_ids = set(all_cands) | {
        mat_name_to_id[n]
        for n in ("Grass_01", "GrassTakistan_Light", "Grass_03", "Grass_03_coastal", "Heather_01", "ForestClearing_Deciduous_01")
        if n in mat_name_to_id
    }
    compat_list = sorted(compatible_reuse_ids)
    cand_stack = np.stack([affinities[mid] for mid in all_cands], axis=0)

    # Build 4K affinity stack for all compatible materials (reused generic grasses get baseline score)
    grass_fallback_aff = affinities[mat_name_to_id["GZ_Grass_Green_02_Long"]]
    compat_affs = []
    for mid in compat_list:
        if mid in affinities:
            compat_affs.append(affinities[mid])
        else:
            compat_affs.append((0.35 * (grass_fallback_aff + 0.15)).astype(np.float32))
    compat_stack_4k = np.stack(compat_affs, axis=0)

    locked_all: Dict[Tuple[int, int], Set[int]] = {}
    orig_all: Dict[Tuple[int, int], Set[int]] = {}
    budget: Dict[Tuple[int, int], Set[int]] = {}
    blk_tgt_count: Dict[Tuple[int, int], int] = {}
    blk_aff_sum: Dict[Tuple[int, int], Dict[int, float]] = {}

    for by in range(64):
        y0, y1 = by * 127, (by + 1) * 127 + 1
        ky = (np.arange(y0, y1) * 4096) // 8129
        for bx in range(64):
            x0, x1 = bx * 127, (bx + 1) * 127 + 1
            tgt_blk = target_8129[y0:y1, x0:x1]
            orig_mats = {mid for mid in range(n_mats) if np.any(work_weights[mid][y0:y1, x0:x1] > 0)}
            orig_all[(bx, by)] = orig_mats

            if not np.any(tgt_blk):
                locked_all[(bx, by)] = orig_mats
                budget[(bx, by)] = set(orig_mats)
                blk_tgt_count[(bx, by)] = 0
                continue

            non_tgt_blk = ~tgt_blk
            # Every non-default material (mid > 0) keeps wb_weights[mid] even on target pixels,
            # so ALL mid > 0 present anywhere in the block are permanently locked; only default (0) can vanish.
            locked = {mid for mid in orig_mats if mid != 0}
            if 0 in orig_mats and np.any((default_8129[y0:y1, x0:x1] > 0) & non_tgt_blk):
                locked.add(0)
            locked_all[(bx, by)] = locked
            blk_tgt_count[(bx, by)] = int(tgt_blk.sum())

            kx = (np.arange(x0, x1) * 4096) // 8129
            tgt_aff = cand_stack[:, ky[:, None], kx[None, :]][:, tgt_blk]
            raw_best = np.argmax(tgt_aff, axis=0)
            counts = np.bincount(raw_best, minlength=len(all_cands))
            aff_sums = tgt_aff.sum(axis=1)

            # Cache affinity sums per compatible material for coherence & default-safety pruning
            comp_tgt = compat_stack_4k[:, ky[:, None], kx[None, :]][:, tgt_blk]
            comp_sums = comp_tgt.sum(axis=1)
            blk_aff_sum[(bx, by)] = {compat_list[k]: float(comp_sums[k]) for k in range(len(compat_list))}

            chosen_new = _pick_wb_block_palette(
                bx, by, locked, all_cands, crop_idx_set, grass_idx_set,
                compatible_reuse_ids, counts, aff_sums, int(tgt_blk.sum()), budget,
            )
            budget[(bx, by)] = set(locked) | set(chosen_new)

    coherence_edits = _enforce_shared_border_coherence(
        budget, locked_all, blk_tgt_count, blk_aff_sum, compatible_reuse_ids, all_cands, target_8129
    )

    # 4. Shared-border assignment with iterative default(0)-safety check
    default_safety_adjustments = 0
    for _it in range(8):
        assigned_8129 = _assign_pixels_from_budgets(target_8129, budget, compat_list, compat_stack_4k)
        changed_any = False
        for by in range(64):
            y0, y1 = by * 127, (by + 1) * 127 + 1
            for bx in range(64):
                if blk_tgt_count[(bx, by)] == 0 or 0 in budget[(bx, by)]:
                    continue
                x0, x1 = bx * 127, (bx + 1) * 127 + 1
                has_rem_def = np.any((default_8129[y0:y1, x0:x1] > 0) & (assigned_8129[y0:y1, x0:x1] < 0))
                if not has_rem_def:
                    continue
                # default > 0 remains on an edge/full-neighbor pixel: add 0 and keep block <= cap
                budget[(bx, by)].add(0)
                cap = 5 if len(locked_all[(bx, by)]) <= 4 else 6
                if len(budget[(bx, by)]) > cap:
                    # Drop least-used newly added compatible material while preserving >=1 if possible
                    asg_blk = assigned_8129[y0:y1, x0:x1]
                    while len(budget[(bx, by)]) > cap:
                        removable = sorted(budget[(bx, by)] - locked_all[(bx, by)] - {0})
                        if not removable:
                            break
                        drop_m = min(
                            removable,
                            key=lambda m: (int(np.count_nonzero(asg_blk == m)), blk_aff_sum[(bx, by)].get(m, 0.0)),
                        )
                        budget[(bx, by)].remove(drop_m)
                default_safety_adjustments += 1
                changed_any = True
        if not changed_any:
            break
    else:
        assigned_8129 = _assign_pixels_from_budgets(target_8129, budget, compat_list, compat_stack_4k)

    valid_target_8129 = target_8129 & (assigned_8129 >= 0)
    touched_ids = sorted(int(v) for v in np.unique(assigned_8129) if v >= 0)
    skipped_tgt_px = int((target_8129 & (~valid_target_8129)).sum())
    print(
        f"Coherence edits: {coherence_edits} | default-safety edits: {default_safety_adjustments} | "
        f"Assigned px: {int(valid_target_8129.sum())} ({100.0*valid_target_8129.sum()/max(int(target_8129.sum()),1):.2f}%), "
        f"Skipped border/full px: {skipped_tgt_px}"
    )

    # 5. Soft feathering strictly clamped by shared-border intersections
    assigned_4k = np.array(
        Image.fromarray((assigned_8129 + 1).astype(np.uint8), mode="L").resize((4096, 4096), Image.NEAREST),
        dtype=np.int16,
    ) - 1

    pixel_allowed_8129: Dict[int, np.ndarray] = {}
    soft_weights_8129: Dict[int, np.ndarray] = {}
    weight_sum_8129 = np.zeros((8129, 8129), dtype=np.float32)

    for mid in touched_ids:
        # Inverse construction guarantees exact intersection across all shared borders and corners
        allowed = valid_target_8129.copy()
        for by in range(64):
            y0, y1 = by * 127, (by + 1) * 127 + 1
            for bx in range(64):
                if mid not in budget[(bx, by)]:
                    x0, x1 = bx * 127, (bx + 1) * 127 + 1
                    allowed[y0:y1, x0:x1] = False
        pixel_allowed_8129[mid] = allowed

        ind_4k = (assigned_4k == mid).astype(np.float64)
        sm_4k = fast_gaussian_blur(ind_4k, 1.2).astype(np.float32)
        sm_8129 = np.array(Image.fromarray(sm_4k, mode="F").resize((8129, 8129), Image.BILINEAR), dtype=np.float32)
        sm_8129 *= allowed
        soft_weights_8129[mid] = sm_8129
        weight_sum_8129 += sm_8129

    zero_fb = valid_target_8129 & (weight_sum_8129 <= 1e-6)
    if np.any(zero_fb):
        for mid in touched_ids:
            fb = zero_fb & (assigned_8129 == mid) & pixel_allowed_8129[mid]
            if np.any(fb):
                soft_weights_8129[mid][fb] = 1.0
                weight_sum_8129[fb] = 1.0

    # Exact integer weight transfer from default_8129 -> touched_ids so pixel sum stays 255 everywhere
    denom = np.where(weight_sum_8129 > 1e-6, weight_sum_8129, 1.0)
    avail_w = np.where(valid_target_8129, default_8129.astype(np.int32), 0)
    added_int: Dict[int, np.ndarray] = {}
    added_sum = np.zeros((8129, 8129), dtype=np.int32)
    for mid in touched_ids:
        add_arr = np.floor((soft_weights_8129[mid] / denom) * avail_w).astype(np.int32)
        added_int[mid] = add_arr
        added_sum += add_arr

    rem = avail_w - added_sum
    for mid in touched_ids:
        m_dom = valid_target_8129 & (assigned_8129 == mid) & pixel_allowed_8129[mid] & (rem > 0)
        if np.any(m_dom):
            added_int[mid][m_dom] += rem[m_dom]
            rem[m_dom] = 0
    if np.any(rem > 0):
        # Fallback if fallback edge pixel used another allowed material
        for mid in touched_ids:
            m_any = valid_target_8129 & pixel_allowed_8129[mid] & (rem > 0)
            if np.any(m_any):
                added_int[mid][m_any] += rem[m_any]
                rem[m_any] = 0

    # Build final in-memory weight arrays from sanitized working base
    touched_set = set(touched_ids)
    final_weights: Dict[int, np.ndarray] = {}
    for mid in range(n_mats):
        if mid == 0:
            final_weights[0] = np.where(valid_target_8129, 0, default_8129).astype(np.uint8)
        elif mid in touched_set:
            final_weights[mid] = np.clip(work_weights[mid].astype(np.int32) + added_int[mid], 0, 255).astype(np.uint8)
        else:
            final_weights[mid] = work_weights[mid].copy()

    # 6. Mandatory pre-flight validator across ALL 4,096 blocks (inclusive 128x128, all 31 mats incl default)
    global_hist: Dict[int, int] = {}
    touched_hist: Dict[int, int] = {}
    newly_painted_over6: List[Tuple[int, int, int]] = []
    over7_blocks: List[Tuple[int, int, int]] = []

    for by in range(64):
        bz = 63 - by
        y0, y1 = by * 127, (by + 1) * 127 + 1
        for bx in range(64):
            x0, x1 = bx * 127, (bx + 1) * 127 + 1
            active_mats = {mid for mid in range(n_mats) if np.any(final_weights[mid][y0:y1, x0:x1] > 0)}
            cnt = len(active_mats)
            global_hist[cnt] = global_hist.get(cnt, 0) + 1
            if cnt > 7:
                over7_blocks.append((bx, bz, cnt))

            has_painted = np.any(valid_target_8129[y0:y1, x0:x1])
            if has_painted:
                touched_hist[cnt] = touched_hist.get(cnt, 0) + 1
                added_new = active_mats - orig_all[(bx, by)]
                if cnt > 6 and added_new:
                    newly_painted_over6.append((bx, bz, cnt))

    total_sum = np.zeros((8129, 8129), dtype=np.int32)
    any_non_target_diff = np.zeros((8129, 8129), dtype=bool)
    for mid in range(n_mats):
        total_sum += final_weights[mid]
        any_non_target_diff |= (~valid_target_8129) & (final_weights[mid] != wb_weights[mid])

    # Check interior pixels outside valid_target_8129 are 100% unchanged
    interior_mask = np.ones((8129, 8129), dtype=bool)
    interior_mask[0::127, :] = False
    interior_mask[:, 0::127] = False
    altered_non_tgt_interior = int(np.count_nonzero(any_non_target_diff & interior_mask))
    altered_non_tgt_total = int(np.count_nonzero(any_non_target_diff))
    sum_min, sum_max = int(total_sum.min()), int(total_sum.max())

    print("Global 4096-block layer histogram (inclusive 128x128, incl default):", dict(sorted(global_hist.items())))
    print("Touched field-block layer histogram:", dict(sorted(touched_hist.items())))
    print(f"Pre-flight checks: blocks>7={len(over7_blocks)}, newly_painted>6={len(newly_painted_over6)}, "
          f"sum=[{sum_min},{sum_max}], non_tgt_altered_total={altered_non_tgt_total}, non_tgt_altered_interior={altered_non_tgt_interior}")

    if over7_blocks:
        raise RuntimeError(f"Pre-flight validation FAILED: {len(over7_blocks)} blocks exceed 7 layers: {over7_blocks[:10]}")
    if newly_painted_over6:
        raise RuntimeError(f"Pre-flight validation FAILED: {len(newly_painted_over6)} newly painted blocks exceed 6 layers: {newly_painted_over6[:10]}")
    if sum_min != 255 or sum_max != 255:
        raise RuntimeError(f"Pre-flight validation FAILED: pixel weight sum [{sum_min}, {sum_max}] != 255")
    if altered_non_tgt_interior != 0:
        raise RuntimeError(f"Pre-flight validation FAILED: {altered_non_tgt_interior} non-target interior pixels altered")

    # 7. Save all 31 PNGs cleanly
    print(f"Writing all 31 validated 8129x8129 masks to {out_import_dir}...")
    area_px_ha = (2048.0 / 8129.0) ** 2 / 1e4
    mat_area_ha: Dict[str, float] = {}
    for mid, mname in enumerate(mats_names):
        dst_p = os.path.join(out_import_dir, f"{mname}.png")
        Image.fromarray(final_weights[mid], mode="L").save(dst_p)
        if mid in touched_set:
            ha = float((assigned_8129 == mid).sum()) * area_px_ha
            if ha > 0:
                mat_area_ha[mname] = round(ha, 3)

    print("Assigned areas (ha):", mat_area_ha)

    # Render updated preview PNGs using valid_target_8129 & exact assigned_4k
    target_4k_valid = np.array(
        Image.fromarray((valid_target_8129 * 255).astype(np.uint8), mode="L").resize((4096, 4096), Image.NEAREST),
        dtype=np.uint8,
    ) > 0
    dom_4k_wb = np.where(
        np.array(Image.fromarray(default_8129, mode="L").resize((4096, 4096), Image.NEAREST)) > 0,
        0,
        1,
    )
    crop_gz_ids = {
        mat_name_to_id[n] for n in (
            "Crop_Field_01", "Crop_Field_02", "Crop_Field_Takistan",
            "GZ_Crop_Field_01_Ripe", "GZ_Crop_Field_02_Green", "GZ_Crop_Field_03_Green",
            "GZ_Grass_Green_01_Long", "GZ_Grass_Green_02_Long", "GZ_Grass_Green_03_Long", "GZ_Grass_Green_04_Long",
        ) if n in mat_name_to_id
    }
    has_crop_gz_8129 = np.zeros((8129, 8129), dtype=bool)
    for mid in crop_gz_ids:
        has_crop_gz_8129 |= (wb_weights[mid] > 30)
    has_crop_gz_4k = np.array(
        Image.fromarray((has_crop_gz_8129 * 255).astype(np.uint8), mode="L").resize((4096, 4096), Image.NEAREST),
        dtype=np.uint8,
    ) > 0
    sample_cg = next(iter(crop_gz_ids))
    dom_4k_vis = np.where(dom_4k_wb == 0, 0, np.where(has_crop_gz_4k, sample_cg, 1)).astype(np.int16)

    p1, p2 = save_diagnostic_visuals(
        out_dir, sat_4k, field_mask, target_4k_valid, dom_4k_vis, assigned_4k, mats_names, mat_name_to_id
    )
    p1_wb = os.path.join(out_dir, "01_wb_unpainted_target.png")
    p2_wb = os.path.join(out_dir, "02_wb_proposed_assignment.png")
    shutil.move(p1, p1_wb)
    shutil.move(p2, p2_wb)

    stats = {
        "coherence_edits": coherence_edits,
        "default_safety_edits": default_safety_adjustments,
        "assigned_8129_px": int(valid_target_8129.sum()),
        "assigned_8129_ha": round(float(valid_target_8129.sum()) * area_px_ha, 3),
        "skipped_border_full_px": skipped_tgt_px,
        "sanitized_preexisting_edge_px": sanitized_edge_px,
        "global_block_layer_hist": {str(k): v for k, v in sorted(global_hist.items())},
        "touched_block_layer_hist": {str(k): v for k, v in sorted(touched_hist.items())},
        "blocks_over7": len(over7_blocks),
        "newly_painted_over6": len(newly_painted_over6),
        "non_tgt_altered_total": altered_non_tgt_total,
        "non_tgt_altered_interior": altered_non_tgt_interior,
    }
    summary = {
        "mode": "wb_export_merge",
        "wb_export_dir": wb_dir,
        "out_import_dir": out_import_dir,
        "field_zone_ha": round(total_fld_ha, 3),
        "locked_already_painted_ha": round(locked_ha, 3),
        "target_unpainted_default_ha": round(tgt_ha, 3),
        "block_stats": stats,
        "assigned_area_ha": mat_area_ha,
        "previews": [p1_wb, p2_wb],
    }
    with open(os.path.join(out_dir, "wb_surface_assignment_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Done! Ready-to-import folder: {out_import_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare non-destructive field surface masks for Arma Reforger.")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="Path to Shashpul addon repo")
    parser.add_argument("--satmap", default=DEFAULT_SATMAP, help="Path to 8192x8192 aligned satmap PNG")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Scratch preview directory (outside repo)")
    parser.add_argument("--wb-export-dir", default="", help="Directory of Workbench-exported 8129x8129 PNGs to merge onto (recommended)")
    parser.add_argument("--out-import-dir", default=r"C:\Users\nomisum\Downloads\Shashpul_FieldMasks_Import", help="Destination folder for all 31 ready-to-import 8129x8129 PNGs")
    parser.add_argument(
        "--target-mode",
        choices=["default_and_base_dirt", "default_only"],
        default="default_and_base_dirt",
        help="Treat only default(0) or default(0) + untouched base-dirt blocks as unpainted target (DDS mode only)",
    )
    args = parser.parse_args()
    if args.wb_export_dir:
        run_wb_export_pipeline(args)
    else:
        run_pipeline(args)


if __name__ == "__main__":
    main()
