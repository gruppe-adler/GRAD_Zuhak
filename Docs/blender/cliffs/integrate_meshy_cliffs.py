"""Integrate 11 Meshy cliff models into Prefabs/Rocks/Cliffs/ in Red, Sandstone, and SandstoneGrey.

Run inside Blender 5.2 (--factory-startup):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup -P Docs/blender/cliffs/integrate_meshy_cliffs.py -- [--only Asset1,Asset2]
"""
import argparse
import glob
import hashlib
import heapq
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import deque

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIFFS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs")
# CLIFF_STAGE_DIR: write all outputs (FBX, tif, metas, emats, prefabs) into this folder instead of the addon, so an open
# Workbench never sees half-finished files; copy them into Prefabs/Rocks/Cliffs afterwards (metas first).
CLIFFS_DIR = os.environ.get("CLIFF_STAGE_DIR") or CLIFFS_DIR
TOOLS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs", "_Tools")
SCRATCH_DIR = os.path.join(tempfile.gettempdir(), "shashpul_meshy_tmp")
BLENDER_EXE = bpy.app.binary_path

SOURCE_ROOT = r"C:\Users\nomisum\Downloads\Meshy_models_20261207_111503"
# Tripo ridge cliffs (2026-12-13), run prep_tripo_ridges.py on the unzipped models first (adds rock to the bare sides)
SOURCE_ROOT_4 = r"C:\Users\nomisum\Downloads\Tripo_ridge_cliffs_20261214\prepped"
NMO_ZONES = True  # bake the fine bedding notches into the 4K GlobalNMOMap only inside height zones
SOURCE_ROOT_2 =r"C:\Users\nomisum\Downloads\Meshy_models_20261208_205722"
SOURCE_ROOT_3 = r"C:\Users\nomisum\Downloads\Meshy_models_20261209_193950"
SLOT_TRI_LIMIT = 60000  # XOB section limit is 65535 tris: keep every material slot (per LOD) below it by splitting into extra slots
TONE_TILING = (0.238, 0.481, 1.0, 0.912)  # user-tuned layer tiling factors (Cliff_DesertMonolith) applied to the default tilings

CONFIGS = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")

# Shared _Layers GUIDs (verified from existing .edds.meta files)
LAYERS = {
    "RockPorous_BCR": "{456F9AC41EC2E1CA}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_BCR.edds",
    "RockPorous_NMO": "{7DB72156C7B5B354}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorous_NMO.edds",
    "RockPorousCream_BCR": "{2EE5E5D67EC32C05}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_RockPorousCream_BCR.edds",
    "CliffBlocks_BCR": "{49532B080CE6C6FD}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_CliffBlocks_BCR.edds",
    "CliffBlocksCream_BCR": "{0BA2EF8E42163077}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_CliffBlocksCream_BCR.edds",
    "CliffBlocks_NMO": "{EBE739B7BC72B910}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_CliffBlocks_NMO.edds",
    "Sand_BCR": "{400909965D675648}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_BCR.edds",
    "Sand_NMO": "{78D1B204841004D6}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_NMO.edds",
    "Sand_DETAIL": "{C86931F550255ED3}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Sand_DETAIL_MASK.edds",
    "SandCream_BCR": "{C3D92DD62386816E}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandCream_BCR.edds",
    "Scree_BCR": "{6278EAA54D460434}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_BCR.edds",
    "Scree_NMO": "{5AA05137943156AA}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_NMO.edds",
    "Scree_DETAIL": "{47E8C0172511A55C}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_Scree_DETAIL_MASK.edds",
    "ScreeCream_BCR": "{CD36E21BA524C7F7}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_ScreeCream_BCR.edds",
    "SandstonePale_BCR": "{0A95F13AD8712A95}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandstonePale_BCR.edds",
    "SandstonePale_NMO": "{324D4AA80106780B}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandstonePale_NMO.edds",
    "SandstonePale_DETAIL": "{51538F4DA55EE7EA}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandstonePale_DETAIL_MASK.edds",
    "SandstonePaleCream_BCR": "{9598FAFD0CDD8E8F}Prefabs/Rocks/Cliffs/_Layers/CliffLayer_SandstonePaleCream_BCR.edds",
}

REPEATS = (1.5, 2.5, 2.8, 3.5)  # D1 isotropic rock_face_03 scale (2,731 px/m base; 1,170-1,638 px/m layers 2-4)

SPECS = [
    dict(folder="Meshy_AI_Desert_Cliff_Solid_2_20261207_image-to-3d-texture_96b842d6",
         asset="Cliff_DesertCliffSolid02", prefab_base="Cliff_Base_DesertCliffSolid02",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Desert_Cliff_Solid_3_20261207_image-to-3d-texture_9b09de45",
         asset="Cliff_DesertCliffSolid03", prefab_base="Cliff_Base_DesertCliffSolid03",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Desert_Cliff_Solid_4_20261207_image-to-3d-texture_75b8d36a",
         asset="Cliff_DesertCliffSolid04", prefab_base="Cliff_Base_DesertCliffSolid04",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=(1.2, 1.3, 40.0, 75)),
    dict(folder="Meshy_AI_Desert_Cliff_Solid_5_20261207_image-to-3d-texture_1a5cbb56",
         asset="Cliff_DesertCliffSolid05", prefab_base="Cliff_Base_DesertCliffSolid05",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Desert_Cliff_Solid_6_20261207_image-to-3d-texture_76475a57",
         asset="Cliff_DesertCliffSolid06", prefab_base="Cliff_Base_DesertCliffSolid06",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Desert_Rock_Cliff_S_Curve_1_20261207_image-to-3d-texture_89595c5f",
         asset="Cliff_DesertSCurve01", prefab_base="Cliff_Base_DesertSCurve01",
         kind="wide", target_m=50.0, lod0_tris=220000, utm_tris=20000, trim_bottom=0.22,
         pebble_cfg=(1.6, 2.0, 40.0, 120)),
    dict(folder="Meshy_AI_Desert_Rock_Spire_1_20261207_image-to-3d-texture_ab310f26",
         asset="Cliff_DesertRockSpire01", prefab_base="Cliff_Base_DesertRockSpire01",
         kind="spire", target_m=25.0, lod0_tris=125000, utm_tris=16000, trim_bottom=0.06,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Desert_Rock_Spire_2_20261207_image-to-3d-texture_dc2a0f7d",
         asset="Cliff_DesertRockSpire02", prefab_base="Cliff_Base_DesertRockSpire02",
         kind="spire", target_m=25.0, lod0_tris=125000, utm_tris=16000, trim_bottom=0.05,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Desert_Rock_Spire_3_20261207_image-to-3d-texture_70c9846e",
         asset="Cliff_DesertRockSpire03", prefab_base="Cliff_Base_DesertRockSpire03",
         kind="spire", target_m=25.0, lod0_tris=125000, utm_tris=16000, trim_bottom=0.0,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Desert_Rock_Spire_4_20261207_image-to-3d-texture_781cf9df",
         asset="Cliff_DesertRockSpire04", prefab_base="Cliff_Base_DesertRockSpire04",
         kind="spire", target_m=25.0, lod0_tris=125000, utm_tris=16000, trim_bottom=0.16,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Desert_Rock_Spire_5_20261207_image-to-3d-texture_02899d5a",
         asset="Cliff_DesertRockSpire05", prefab_base="Cliff_Base_DesertRockSpire05",
         kind="spire", target_m=25.0, lod0_tris=125000, utm_tris=16000, trim_bottom=0.0,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Red_Rock_Cliff_20261208_image-to-3d-texture_c47f47e8", root=SOURCE_ROOT_2,
         asset="Cliff_RedRockCliff01", prefab_base="Cliff_Base_RedRockCliff01",
         kind="spire", target_m=30.0, lod0_tris=150000, utm_tris=18000, trim_bottom=0.04,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Red_Rock_Cliff_2_20261208_image-to-3d-texture_d9317106", root=SOURCE_ROOT_2,
         asset="Cliff_RedRockCliff02", prefab_base="Cliff_Base_RedRockCliff02",
         kind="spire", target_m=30.0, lod0_tris=150000, utm_tris=18000, trim_bottom=0.04,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Red_Rock_Cliff_3_20261208_image-to-3d-texture_5c6c8406", root=SOURCE_ROOT_2,
         asset="Cliff_RedRockCliff03", prefab_base="Cliff_Base_RedRockCliff03",
         kind="spire", target_m=30.0, lod0_tris=150000, utm_tris=18000, trim_bottom=0.04,
         pebble_cfg=None),
    dict(folder="Meshy_AI_Red_Rock_Cliff_4_20261208_image-to-3d-texture_a2ce0b30", root=SOURCE_ROOT_2,
         asset="Cliff_RedRockCliff04", prefab_base="Cliff_Base_RedRockCliff04",
         kind="spire", target_m=30.0, lod0_tris=150000, utm_tris=18000, trim_bottom=0.04,
         pebble_cfg=None, amp_scale=0.55),
    dict(folder="Meshy_AI_Red_Rock_Cliff_5_20261208_image-to-3d-texture_18398251", root=SOURCE_ROOT_2,
         asset="Cliff_RedRockCliff05", prefab_base="Cliff_Base_RedRockCliff05",
         kind="spire", target_m=30.0, lod0_tris=150000, utm_tris=18000, trim_bottom=0.04,
         pebble_cfg=None, amp_scale=0.55),
    # Red Rock Platforms A-H (2026-12-09): flat slabs 1.9 x 1.2..1.9 x 0.12..0.42 (Meshy units) -> "wide", 50 m on the long edge.
    # lod_factors like the RedRockCliff siblings; slots are split to < SLOT_TRI_LIMIT tris by split_oversize_slots().
    dict(folder="Meshy_AI_Red_Rock_Platform_A_20261209_generate_a520aa92", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformA", prefab_base="Cliff_Base_RedRockPlatformA",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_B_20261209_generate_dea1bb77", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformB", prefab_base="Cliff_Base_RedRockPlatformB",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_C_20261209_generate_1b3bba08", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformC", prefab_base="Cliff_Base_RedRockPlatformC",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_D_20261209_generate_89d256c6", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformD", prefab_base="Cliff_Base_RedRockPlatformD",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_E_20261209_generate_5d50d363", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformE", prefab_base="Cliff_Base_RedRockPlatformE",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_F_20261209_generate_a5ab29a9", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformF", prefab_base="Cliff_Base_RedRockPlatformF",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_G_20261209_generate_5a6355d1", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformG", prefab_base="Cliff_Base_RedRockPlatformG",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
    dict(folder="Meshy_AI_Red_Rock_Platform_H_20261209_generate_f020e4a2", root=SOURCE_ROOT_3,
         asset="Cliff_RedRockPlatformH", prefab_base="Cliff_Base_RedRockPlatformH",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1"),
]
SPECS += [
    dict(folder=f"{i:02d}", root=SOURCE_ROOT_4, asset=f"Cliff_RidgeCliff{i:02d}", prefab_base=f"Cliff_Base_RidgeCliff{i:02d}",
         kind="wide", target_m=50.0, lod0_tris=200000, utm_tris=20000, trim_bottom=0.0,
         pebble_cfg=None, lod_factors="24 21 18 15 12 9 1",
         # remeshed rock splits into ~2000 tiny islands with the defaults (16% of the tile used); this gives ~800 and ~38%
         uv_cfg=dict(min_chart=200, margin=0.0006, normal_smooth=30, max_aniso=2.0, min_split=600))
    for i in range(1, 11)
]

# Cliffs that hide a tunnel mouth: prep_entry_cliffs.py carves them and writes them to $ENTRY_CLIFF_SRC
ENTRY_ROOT = os.environ.get("ENTRY_CLIFF_SRC", "")
for _v, _tris in (("Walk", 180000), ("Crouch", 140000), ("Prone", 110000)):
    _info = os.path.join(ENTRY_ROOT, _v + ".json")
    if ENTRY_ROOT and os.path.exists(_info):
        SPECS.append(dict(folder=_v, root=ENTRY_ROOT, asset=f"Cliff_Tunnel{_v}", prefab_base=f"Cliff_Tunnel{_v}",
                          kind="wide", target_m=json.load(open(_info))["target_m"], lod0_tris=_tris, utm_tris=16000,
                          trim_bottom=0.0, pebble_cfg=None, lod_factors="3 2.5 2 1.8 1.5 1.2 1", amp_scale=0.6, protect=json.load(open(_info)).get("protect"),
                          uv_cfg=dict(min_chart=200, margin=0.0006, normal_smooth=30, max_aniso=2.0, min_split=600)))

# The cliff round the dwelling (2026-12-22): prep_dwelling_cliff.py carves it and writes it to $DWELL_CLIFF_SRC
DWELL_ROOT = os.environ.get("DWELL_CLIFF_SRC", "")
if DWELL_ROOT and os.path.exists(os.path.join(DWELL_ROOT, "Dwelling.json")):
    _d = json.load(open(os.path.join(DWELL_ROOT, "Dwelling.json")))
    SPECS.append(dict(folder="Dwelling", root=DWELL_ROOT, asset="Cliff_Dwelling", prefab_base="Cliff_Dwelling",
                      kind="wide", target_m=_d["target_m"], lod0_tris=180000, utm_tris=18000, trim_bottom=0.0, pebble_cfg=None,
                      lod_factors="3 2.5 2 1.8 1.5 1.2 1", amp_scale=0.6, protect=_d["protect"],
                      uv_cfg=dict(min_chart=200, margin=0.0006, normal_smooth=30, max_aniso=2.0, min_split=600)))

# The cliff of the karez outlet (2026-12-23): prep_karez_cliff.py carves it and writes it to $KAREZ_CLIFF_SRC
KAREZ_ROOT = os.environ.get("KAREZ_CLIFF_SRC", "")
if KAREZ_ROOT and os.path.exists(os.path.join(KAREZ_ROOT, "Karez.json")):
    _d = json.load(open(os.path.join(KAREZ_ROOT, "Karez.json")))
    SPECS.append(dict(folder="Karez", root=KAREZ_ROOT, asset="Cliff_Karez", prefab_base="Cliff_Karez",
                      kind="wide", target_m=_d["target_m"], lod0_tris=180000, utm_tris=26000, trim_bottom=0.0, pebble_cfg=None,
                      lod_factors="3 2.5 2 1.8 1.5 1.2 1", amp_scale=0.6, protect=_d["protect"],
                      uv_cfg=dict(min_chart=200, margin=0.0006, normal_smooth=30, max_aniso=2.0, min_split=600)))

# Ridges with a rock skirt below ground level (add_skirt.py writes them to $SKIRT_SRC); the pivot stays at the old base
SKIRT_ROOT = os.environ.get("SKIRT_SRC", "")
for _i in range(1, 11):
    _info = os.path.join(SKIRT_ROOT, f"{_i:02d}.json")
    if SKIRT_ROOT and os.path.exists(_info):
        _d = json.load(open(_info))
        SPECS.append(dict(folder=f"{_i:02d}", root=SKIRT_ROOT, asset=f"Cliff_RidgeCliff{_i:02d}Skirt",
                          prefab_base=f"Cliff_Base_RidgeCliff{_i:02d}Skirt", kind="wide", target_m=_d["target_m"],
                          pivot_z=_d["pivot_z"], lod0_tris=220000, utm_tris=20000, trim_bottom=0.0, pebble_cfg=None,
                          lod_factors="24 21 18 15 12 9 1",
                          uv_cfg=dict(min_chart=200, margin=0.0006, normal_smooth=30, max_aniso=2.0, min_split=600)))


def guid(key: str) -> str:
    return hashlib.md5(("GZ_CLIFF26_" + key).encode("utf-8")).hexdigest()[:16].upper()


def log(msg: str):
    print(msg, flush=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_cycles_gpu(samples: int = 32):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("HIP", "OPTIX", "CUDA", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpu_devs = [d for d in prefs.devices if d.type != "CPU"]
            if gpu_devs:
                for d in prefs.devices:
                    d.use = (d.type != "CPU")
                scene.cycles.device = "GPU"
                break
        except Exception:
            continue
    else:
        scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    return scene


def keep_largest_component(bm):
    seen = set()
    comps = []
    for f in bm.faces:
        if f in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        comps.append(comp)
    if len(comps) <= 1:
        return 0
    comps.sort(key=len, reverse=True)
    drop = [f for c in comps[1:] for f in c]
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    orphan = [v for v in bm.verts if not v.link_faces]
    if orphan:
        bmesh.ops.delete(bm, geom=orphan, context="VERTS")
    return len(drop)


def mesh_stats(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    # Count connected components
    seen = set()
    pieces = 0
    for f in bm.faces:
        if f in seen:
            continue
        pieces += 1
        st = [f]
        seen.add(f)
        while st:
            g = st.pop()
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        st.append(h)
    bm.free()
    return dict(tris=len(me.polygons), boundary_edges=bnd, nonmanifold_edges=nm, pieces=pieces)


def decimate_mesh(ob, target_tris: int, delimit_uv: bool = False):
    cur = sum(p.loop_total - 2 for p in ob.data.polygons)  # triangles: a quad mesh counted as polygons ends at twice the target
    if cur <= target_tris:
        return
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = max(target_tris / max(cur, 1), 1e-4)
    m.use_collapse_triangulate = True
    if delimit_uv:
        m.delimit = {"UV"}
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me2
    bpy.data.meshes.remove(old)


def _morph_1d(arr: np.ndarray, val: np.ndarray, axis: int, radius: int, mode: str):
    k = 2 * radius + 1
    fill_val = 1e9 if mode == "min" else -1e9
    pad_spec = ((0, 0), (radius, radius)) if axis == 1 else ((radius, radius), (0, 0))
    pa = np.pad(np.where(val, arr, fill_val), pad_spec, mode="constant", constant_values=fill_val)
    pv = np.pad(val, pad_spec, mode="constant", constant_values=False)
    wa = np.lib.stride_tricks.sliding_window_view(pa, k, axis=axis)
    wv = np.lib.stride_tricks.sliding_window_view(pv, k, axis=axis)
    out = wa.min(axis=-1) if mode == "min" else wa.max(axis=-1)
    out_v = wv.any(axis=-1)
    return out.astype(np.float32), out_v


def count_self_intersections(me) -> int:
    """Count non-adjacent self-intersecting face pairs on a mesh via BVHTree."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    ov = bvh.overlap(bvh)
    nonadj = 0
    for i, j in ov:
        if i < j and not (set(bm.faces[i].verts) & set(bm.faces[j].verts)):
            nonadj += 1
    bm.free()
    return nonadj


def relax_self_intersections(me, limit: int = 25, rounds: int = 40) -> int:
    """Smooth only the vertices around crossing faces until at most `limit` non-adjacent pairs cross. Returns the count."""
    bm = bmesh.new()
    bm.from_mesh(me)
    n = 0
    for _ in range(rounds):
        bm.faces.ensure_lookup_table()
        ov = BVHTree.FromBMesh(bm).overlap(BVHTree.FromBMesh(bm))
        bad = [(i, j) for i, j in ov if i < j and not (set(bm.faces[i].verts) & set(bm.faces[j].verts))]
        n = len(bad)
        if n <= limit // 2:
            break
        verts = {v for pair in bad for f in pair for v in bm.faces[f].verts}
        verts |= {e.other_vert(v) for v in list(verts) for e in v.link_edges}
        moved = [(v, v.co.lerp(sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges), 0.5))
                 for v in verts]
        for v, co in moved:
            v.co = co
        bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    return n


def smooth_sculpted_pebbles(hp, radius_m: float, max_boulder_h: float, max_slope_deg: float, iters: int):
    """Smooth sculpted slope pebbles/cobbles via topology-safe 3D 1-ring edge-Laplacian smoothing (zero -Z pushing)."""
    me = hp.data
    me.update()
    nv = len(me.vertices)
    nf = len(me.polygons)
    co = np.empty(nv * 3, dtype=np.float64)
    vn = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", vn)
    co = co.reshape(-1, 3)
    vn = vn.reshape(-1, 3)

    # Build read-only morphological opening heightfield strictly to detect pebble regions on gentle slopes
    up = (co[:, 2] > 0.05) & (vn[:, 2] > -0.15)
    if not up.any():
        return 0

    cell = 0.20
    r_cells = max(2, int(round(radius_m / cell)))
    pad_m = (r_cells + 3) * cell
    xmin = float(co[:, 0].min()) - pad_m
    xmax = float(co[:, 0].max()) + pad_m
    ymin = float(co[:, 1].min()) - pad_m
    ymax = float(co[:, 1].max()) + pad_m
    nx = int(math.ceil((xmax - xmin) / cell)) + 1
    ny = int(math.ceil((ymax - ymin) / cell)) + 1

    ix = np.clip(np.rint((co[up, 0] - xmin) / cell).astype(np.int32), 0, nx - 1)
    iy = np.clip(np.rint((co[up, 1] - ymin) / cell).astype(np.int32), 0, ny - 1)

    z_grid = np.full((ny, nx), -1e9, dtype=np.float32)
    np.maximum.at(z_grid, (iy, ix), co[up, 2].astype(np.float32))
    valid = z_grid > -1e8

    for _ in range(2):
        pv = np.pad(valid, 1, mode="constant", constant_values=False)
        pz = np.pad(np.where(valid, z_grid, -1e9), 1, mode="constant", constant_values=-1e9)
        cnt = np.lib.stride_tricks.sliding_window_view(pv, (3, 3)).sum(axis=(2, 3))
        zmax3 = np.lib.stride_tricks.sliding_window_view(pz, (3, 3)).max(axis=(2, 3))
        fill = (~valid) & (cnt >= 3)
        z_grid[fill] = zmax3[fill]
        valid |= fill

    e1, ev1 = _morph_1d(z_grid, valid, axis=1, radius=r_cells, mode="min")
    eroded, ev = _morph_1d(e1, ev1, axis=0, radius=r_cells, mode="min")
    ev &= valid

    d1, dv1 = _morph_1d(eroded, ev, axis=1, radius=r_cells, mode="max")
    opened, ov = _morph_1d(d1, dv1, axis=0, radius=r_cells, mode="max")
    ov &= valid

    for _ in range(2):
        p_n = np.pad(np.where(ov, opened, 0.0), 1, mode="constant", constant_values=0.0)
        p_d = np.pad(ov.astype(np.float32), 1, mode="constant", constant_values=0.0)
        s_n = np.lib.stride_tricks.sliding_window_view(p_n, (3, 3)).sum(axis=(2, 3))
        s_d = np.lib.stride_tricks.sliding_window_view(p_d, (3, 3)).sum(axis=(2, 3))
        opened = np.where(ov & (s_d > 0.5), s_n / np.maximum(s_d, 1.0), opened)

    o_safe = np.where(ov, opened, 0.0)
    for _ in range(2):
        ov_p = np.pad(ov, 1, mode="constant", constant_values=False)
        op_v = np.pad(np.where(ov, o_safe, -1e9), 1, mode="constant", constant_values=-1e9)
        cnt = np.lib.stride_tricks.sliding_window_view(ov_p, (3, 3)).sum(axis=(2, 3))
        zmx = np.lib.stride_tricks.sliding_window_view(op_v, (3, 3)).max(axis=(2, 3))
        ext = (~ov) & (cnt >= 1)
        if not ext.any():
            break
        o_safe = np.where(ext, zmx, o_safe)
    o_pad = np.pad(o_safe, 1, mode="edge")
    dz_dx = (o_pad[1:-1, 2:] - o_pad[1:-1, :-2]) / (2.0 * cell)
    dz_dy = (o_pad[2:, 1:-1] - o_pad[:-2, 1:-1]) / (2.0 * cell)
    slope_tan = np.hypot(dz_dx, dz_dy)

    steep = ov & (slope_tan > math.tan(math.radians(max_slope_deg + 8.0)))
    steep_dil = np.lib.stride_tricks.sliding_window_view(
        np.pad(steep, 1, mode="constant", constant_values=False), (3, 3)
    ).any(axis=(2, 3))
    gentle = ov & (slope_tan < math.tan(math.radians(max_slope_deg))) & (~steep_dil)
    gentle_w = smooth_valid_2d(gentle.astype(np.float32), ov, radius=1)
    gentle_w = np.where(ov, np.clip(gentle_w, 0.0, 1.0), 0.0)

    gx = (co[:, 0] - xmin) / cell
    gy = (co[:, 1] - ymin) / cell
    x0 = np.clip(np.floor(gx).astype(np.int32), 0, nx - 2)
    y0 = np.clip(np.floor(gy).astype(np.int32), 0, ny - 2)
    fx = np.clip(gx - x0, 0.0, 1.0)
    fy = np.clip(gy - y0, 0.0, 1.0)

    w00 = ((1.0 - fx) * (1.0 - fy)) * ov[y0, x0]
    w10 = (fx * (1.0 - fy)) * ov[y0, x0 + 1]
    w01 = ((1.0 - fx) * fy) * ov[y0 + 1, x0]
    w11 = (fx * fy) * ov[y0 + 1, x0 + 1]
    wsum = w00 + w10 + w01 + w11
    has_c = wsum > 1e-5
    wsum_safe = np.maximum(wsum, 1e-5)

    z_base = (
        opened[y0, x0] * w00
        + opened[y0, x0 + 1] * w10
        + opened[y0 + 1, x0] * w01
        + opened[y0 + 1, x0 + 1] * w11
    ) / wsum_safe
    gw = (
        gentle_w[y0, x0] * w00
        + gentle_w[y0, x0 + 1] * w10
        + gentle_w[y0 + 1, x0] * w01
        + gentle_w[y0 + 1, x0 + 1] * w11
    ) / wsum_safe

    excess = co[:, 2] - z_base
    hit = has_c & (co[:, 2] > 0.12) & (vn[:, 2] > 0.0) & (gw > 0.05) & (excess > 0.03) & (excess < max_boulder_h)
    w = np.where(
        hit,
        gw * smoothstep(0.03, 0.14, excess) * smoothstep(max_boulder_h, max_boulder_h * 0.65, excess),
        0.0,
    ).astype(np.float32)

    if (w > 0.05).sum() == 0:
        return 0

    # Build unique undirected 1-ring mesh edges from triangulated faces (safe against n-gon bottom caps)
    me.calc_loop_triangles()
    nlt = len(me.loop_triangles)
    fv = np.empty(nlt * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", fv)
    fv = fv.reshape(-1, 3)
    all_e = np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]], axis=0)
    all_e.sort(axis=1)
    edges = np.unique(all_e, axis=0)
    e0 = edges[:, 0]
    e1 = edges[:, 1]
    deg = np.bincount(edges.ravel(), minlength=nv).astype(np.float32)
    deg_safe = np.maximum(deg, 1.0)

    # Diffuse weight smoothly outward over 6 1-ring passes so pebble collars blend cleanly
    for _ in range(6):
        w_acc = np.zeros(nv, dtype=np.float32)
        np.add.at(w_acc, e0, w[e1])
        np.add.at(w_acc, e1, w[e0])
        nbr_avg_w = w_acc / deg_safe
        w = np.maximum(w, 0.85 * nbr_avg_w)
    w[co[:, 2] <= 0.10] = 0.0

    # Restrict smoothing strictly to edges touching active vertices for speed
    active_mask = w > 0.005
    act_idx = np.flatnonzero(active_mask)
    if len(act_idx) == 0:
        return 0

    edge_keep = active_mask[e0] | active_mask[e1]
    ae0 = e0[edge_keep]
    ae1 = e1[edge_keep]
    lam = (0.55 * w).astype(np.float64)

    # Vectorized 3D 1-ring edge-Laplacian smoothing (strict convex combination of neighbors)
    for _ in range(iters):
        pos_acc = np.zeros((nv, 3), dtype=np.float64)
        np.add.at(pos_acc, ae0, co[ae1])
        np.add.at(pos_acc, ae1, co[ae0])
        nbr_avg = pos_acc[act_idx] / deg_safe[act_idx, None]
        co[act_idx] += lam[act_idx, None] * (nbr_avg - co[act_idx])

    me.vertices.foreach_set("co", co.ravel())
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    return int((w > 0.05).sum())


def apply_clean_macro_spikey_geometry(hp, amp_scale: float = 1.0, protect=None):
    """Cleaner meso/macro angular fracture displacement on HP (micro-facets go into 4K GlobalNMO)."""
    t0 = time.time()
    me = hp.data
    me.update()
    nv = len(me.vertices)
    co = np.empty(nv * 3, dtype=np.float64)
    vn = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", vn)
    co = co.reshape(-1, 3)
    vn = vn.reshape(-1, 3)

    me.calc_loop_triangles()
    fv = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", fv)
    fv = fv.reshape(-1, 3)
    all_e = np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]], axis=0)
    all_e.sort(axis=1)
    edges = np.unique(all_e, axis=0)
    e0, e1 = edges[:, 0], edges[:, 1]
    deg = np.maximum(np.bincount(edges.ravel(), minlength=nv).astype(np.float64), 1.0)

    sn = vn.copy()
    for _ in range(28):
        acc = np.zeros_like(sn)
        np.add.at(acc, e0, sn[e1])
        np.add.at(acc, e1, sn[e0])
        sn = 0.35 * sn + 0.65 * (acc / deg[:, None])
        sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-9)

    top_fade = smoothstep(0.74, 0.42, sn[:, 2])
    bot_fade = smoothstep(0.45, 1.40, co[:, 2])
    ovh_fade = smoothstep(-0.45, -0.05, sn[:, 2])
    crev_damp = smoothstep(0.68, 0.92, np.sum(vn * sn, axis=1))
    mask = (top_fade * bot_fade * ovh_fade * crev_damp * float(amp_scale)).astype(np.float32)
    # protected zones (2026-12-22, the cliff round the dwelling): segments a-b with radius r where the displacement fades out
    # over 0.8 m, so a carved opening keeps its exact size (the room's mouth rim, the cut behind the room)
    for z_ in (protect or []):
        a_, b_ = np.array(z_["a"]), np.array(z_["b"])
        ab = b_ - a_
        t_ = np.clip(((co - a_) @ ab) / max(ab @ ab, 1e-9), 0.0, 1.0)
        dist = np.linalg.norm(co - (a_ + t_[:, None] * ab), axis=1)
        mask *= smoothstep(z_["r"], z_["r"] + 0.8, dist).astype(np.float32)
        log(f"  protected zone r={z_['r']}: {(dist < z_['r']).sum()} verts held")

    if "sm_nrm" in me.attributes:
        me.attributes.remove(me.attributes["sm_nrm"])
    if "frac_mask" in me.attributes:
        me.attributes.remove(me.attributes["frac_mask"])
    attr_n = me.attributes.new("sm_nrm", "FLOAT_VECTOR", "POINT")
    attr_n.data.foreach_set("vector", sn.astype(np.float32).ravel())
    attr_m = me.attributes.new("frac_mask", "FLOAT", "POINT")
    attr_m.data.foreach_set("value", mask)

    mod = hp.modifiers.new("MacroSpikey", "NODES")
    ng = bpy.data.node_groups.new("MacroSpikeyGN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    mod.node_group = ng

    nodes, links = ng.nodes, ng.links
    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")
    n_pos = nodes.new("GeometryNodeInputPosition")
    n_set = nodes.new("GeometryNodeSetPosition")

    n_an = nodes.new("GeometryNodeInputNamedAttribute")
    n_an.data_type = "FLOAT_VECTOR"
    n_an.inputs["Name"].default_value = "sm_nrm"
    n_am = nodes.new("GeometryNodeInputNamedAttribute")
    n_am.data_type = "FLOAT"
    n_am.inputs["Name"].default_value = "frac_mask"

    n_warp = nodes.new("ShaderNodeTexNoise")
    n_warp.inputs["Scale"].default_value = 0.22
    n_warp.inputs["Detail"].default_value = 2.0
    links.new(n_pos.outputs["Position"], n_warp.inputs["Vector"])
    n_wsub = nodes.new("ShaderNodeVectorMath")
    n_wsub.operation = "SUBTRACT"
    n_wsub.inputs[1].default_value = (0.5, 0.5, 0.5)
    links.new(n_warp.outputs["Color"], n_wsub.inputs[0])
    n_wadd = nodes.new("ShaderNodeVectorMath")
    n_wadd.operation = "MULTIPLY_ADD"
    n_wadd.inputs[1].default_value = (0.65, 0.65, 0.65)
    links.new(n_wsub.outputs["Vector"], n_wadd.inputs[0])
    links.new(n_pos.outputs["Position"], n_wadd.inputs[2])

    n_aniso = nodes.new("ShaderNodeVectorMath")
    n_aniso.operation = "MULTIPLY"
    n_aniso.inputs[1].default_value = (0.70, 0.70, 1.35)
    links.new(n_wadd.outputs["Vector"], n_aniso.inputs[0])

    n_v1 = nodes.new("ShaderNodeTexVoronoi")
    n_v1.feature = "DISTANCE_TO_EDGE"
    n_v1.inputs["Scale"].default_value = 0.75
    n_v1.inputs["Randomness"].default_value = 0.90
    links.new(n_aniso.outputs["Vector"], n_v1.inputs["Vector"])

    n_v1_map = nodes.new("ShaderNodeMapRange")
    n_v1_map.interpolation_type = "SMOOTHSTEP"
    n_v1_map.clamp = True
    n_v1_map.inputs["From Min"].default_value = 0.02
    n_v1_map.inputs["From Max"].default_value = 0.42
    n_v1_map.inputs["To Min"].default_value = -0.065
    n_v1_map.inputs["To Max"].default_value = 0.055
    links.new(n_v1.outputs["Distance"], n_v1_map.inputs["Value"])

    n_rn = nodes.new("ShaderNodeTexNoise")
    n_rn.inputs["Scale"].default_value = 1.35
    n_rn.inputs["Detail"].default_value = 3.0
    n_rn.inputs["Roughness"].default_value = 0.55
    links.new(n_wadd.outputs["Vector"], n_rn.inputs["Vector"])

    n_r1 = nodes.new("ShaderNodeMath"); n_r1.operation = "MULTIPLY_ADD"; n_r1.inputs[1].default_value = 2.0; n_r1.inputs[2].default_value = -1.0
    links.new(n_rn.outputs["Fac"], n_r1.inputs[0])
    n_r2 = nodes.new("ShaderNodeMath"); n_r2.operation = "ABSOLUTE"
    links.new(n_r1.outputs["Value"], n_r2.inputs[0])
    n_r3 = nodes.new("ShaderNodeMath"); n_r3.operation = "SUBTRACT"; n_r3.inputs[0].default_value = 1.0
    links.new(n_r2.outputs["Value"], n_r3.inputs[1])
    n_r4 = nodes.new("ShaderNodeMath"); n_r4.operation = "POWER"; n_r4.inputs[1].default_value = 1.8
    links.new(n_r3.outputs["Value"], n_r4.inputs[0])
    n_r5 = nodes.new("ShaderNodeMapRange")
    n_r5.inputs["From Min"].default_value = 0.0; n_r5.inputs["From Max"].default_value = 1.0
    n_r5.inputs["To Min"].default_value = -0.02; n_r5.inputs["To Max"].default_value = 0.045
    links.new(n_r4.outputs["Value"], n_r5.inputs["Value"])

    n_sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(n_wadd.outputs["Vector"], n_sep.inputs["Vector"])
    n_tilt = nodes.new("ShaderNodeMath"); n_tilt.operation = "MULTIPLY_ADD"; n_tilt.inputs[1].default_value = 0.20
    links.new(n_sep.outputs["X"], n_tilt.inputs[0]); links.new(n_sep.outputs["Z"], n_tilt.inputs[2])
    n_freq = nodes.new("ShaderNodeMath"); n_freq.operation = "MULTIPLY"; n_freq.inputs[1].default_value = 0.65
    links.new(n_tilt.outputs["Value"], n_freq.inputs[0])
    n_saw = nodes.new("ShaderNodeMath"); n_saw.operation = "PINGPONG"; n_saw.inputs[1].default_value = 1.0
    links.new(n_freq.outputs["Value"], n_saw.inputs[0])
    n_spow = nodes.new("ShaderNodeMath"); n_spow.operation = "POWER"; n_spow.inputs[1].default_value = 1.7
    links.new(n_saw.outputs["Value"], n_spow.inputs[0])
    n_smap = nodes.new("ShaderNodeMapRange")
    n_smap.inputs["From Min"].default_value = 0.0; n_smap.inputs["From Max"].default_value = 1.0
    n_smap.inputs["To Min"].default_value = -0.024; n_smap.inputs["To Max"].default_value = 0.04
    links.new(n_spow.outputs["Value"], n_smap.inputs["Value"])

    n_a1 = nodes.new("ShaderNodeMath"); n_a1.operation = "ADD"
    links.new(n_v1_map.outputs["Result"], n_a1.inputs[0]); links.new(n_r5.outputs["Result"], n_a1.inputs[1])
    n_a2 = nodes.new("ShaderNodeMath"); n_a2.operation = "ADD"
    links.new(n_a1.outputs["Value"], n_a2.inputs[0]); links.new(n_smap.outputs["Result"], n_a2.inputs[1])
    n_mk = nodes.new("ShaderNodeMath"); n_mk.operation = "MULTIPLY"
    links.new(n_a2.outputs["Value"], n_mk.inputs[0]); links.new(n_am.outputs["Attribute"], n_mk.inputs[1])
    n_off = nodes.new("ShaderNodeVectorMath"); n_off.operation = "SCALE"
    links.new(n_an.outputs["Attribute"], n_off.inputs[0]); links.new(n_mk.outputs["Value"], n_off.inputs["Scale"])

    links.new(n_in.outputs["Geometry"], n_set.inputs["Geometry"])
    links.new(n_off.outputs["Vector"], n_set.inputs["Offset"])
    links.new(n_set.outputs["Geometry"], n_out.inputs["Geometry"])

    dg = bpy.context.evaluated_depsgraph_get()
    me_eval = bpy.data.meshes.new_from_object(hp.evaluated_get(dg))
    hp.modifiers.clear()
    old = hp.data; hp.data = me_eval; bpy.data.meshes.remove(old)
    bpy.data.node_groups.remove(ng)

    bm = bmesh.new(); bm.from_mesh(hp.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(hp.data); bm.free(); hp.data.update()
    log(f"  apply_clean_macro_spikey_geometry(amp={amp_scale:.2f}): {len(hp.data.polygons)} tris in {time.time()-t0:.1f}s")


def ensure_outward(ob) -> bool:
    """bmesh.recalc_face_normals orients an OPEN mesh arbitrarily, so a cliff can come out inside-out. The base sits at z=0, so
    the signed volume (divergence theorem) is a reliable inside/outside test: flip the faces when it is negative.
    An inside-out high-poly bakes an empty NMO (tangent normal blue ~ 0 = '99.8% ray miss', flat normals, white AO) because
    the low-poly normals oppose it. Found on Cliff_RidgeCliff06 (dot with LOD0 -0.97 vs +0.98 on 05)."""
    me = ob.data
    mw = np.array(ob.matrix_world, dtype=np.float64)
    co = np.empty(len(me.vertices) * 3, np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("vertices", tri)
    p = co[tri.reshape(-1, 3)]
    vol = float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6.0)
    if vol >= 0.0:
        log(f"  {ob.name}: faces point outward (signed volume {vol:.0f} m3)")
        return False
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    log(f"  {ob.name}: was inside-out (signed volume {vol:.0f} m3) -> faces reversed")
    return True


def prepare_hp_mesh(spec, amp_scale: float = None):
    dp = os.path.join(spec.get("root", SOURCE_ROOT), spec["folder"])
    fbx_path = glob.glob(os.path.join(dp, "*.fbx"))[0]
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    hp = next(o for o in bpy.data.objects if o.type == "MESH")
    hp.name = "HP_Source"
    hp.data.name = "HP_Source"

    bm = bmesh.new()
    bm.from_mesh(hp.data)
    bm.transform(hp.matrix_world)
    hp.matrix_world.identity()

    if spec["trim_bottom"] > 0.0:
        zs = [v.co.z for v in bm.verts]
        zmin, zmax = min(zs), max(zs)
        z_cut = zmin + spec["trim_bottom"] * (zmax - zmin)
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(
            bm, geom=geom, plane_co=(0.0, 0.0, z_cut), plane_no=(0.0, 0.0, 1.0),
            clear_inner=True, clear_outer=False, dist=1e-5
        )
        dropped = keep_largest_component(bm)
        bnd_edges = [e for e in bm.edges if e.is_boundary]
        if bnd_edges:
            bmesh.ops.holes_fill(bm, edges=bnd_edges, sides=0)
            bnd_rem = [e for e in bm.edges if e.is_boundary]
            if bnd_rem:
                bmesh.ops.triangle_fill(bm, use_beauty=False, use_dissolve=False, edges=bnd_rem)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        log(f"  trimmed bottom {spec['trim_bottom']*100:.1f}% at z={z_cut:.4f}, dropped_faces={dropped}")

    co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    lo, hi = co.min(axis=0), co.max(axis=0)
    dims = hi - lo
    if spec["kind"] == "wide":
        scale = spec["target_m"] / max(dims[0], dims[1])
    else:
        scale = spec["target_m"] / dims[2]
    cx, cy, cz = (lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, lo[2]
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale
        v.co.y = (v.co.y - cy) * scale
        v.co.z = (v.co.z - cz) * scale - spec.get("pivot_z", 0.0)

    bm.to_mesh(hp.data)
    bm.free()
    hp.data.update()

    # Smooth sculpted pebbles / boulders on slopes/aprons ONLY when configured (zero -Z pushing)
    pebble_cfg = spec.get("pebble_cfg")
    if pebble_cfg is not None:
        rad_m, max_bh, max_slp, sm_iters = pebble_cfg
        n_smoothed = smooth_sculpted_pebbles(hp, rad_m, max_bh, max_slp, sm_iters)
        log(f"  smooth_sculpted_pebbles(r={rad_m}m, max_h={max_bh}m, slope<{max_slp}deg, iters={sm_iters}): smoothed={n_smoothed} verts")
    else:
        log("  pebble smoothing skipped (clean mesh)")

    # Macro-spikey angular rock fracture displacement (fine high-freq fractures baked in 4K GlobalNMO)
    eff_amp = amp_scale if amp_scale is not None else spec.get("amp_scale", (1.0 if spec["kind"] == "wide" else 0.78))
    apply_clean_macro_spikey_geometry(hp, amp_scale=eff_amp, protect=spec.get("protect"))

    # Check watertightness
    st = mesh_stats(hp.data)
    if st["boundary_edges"] != 0 or st["nonmanifold_edges"] != 0:
        raise RuntimeError(f"{spec['asset']} HP not watertight after cleanup: {st}")
    nv = len(hp.data.vertices)
    wco = np.empty(nv * 3, dtype=np.float32)
    hp.data.vertices.foreach_get("co", wco)
    wco = wco.reshape(-1, 3)
    dims_m = wco.max(axis=0) - wco.min(axis=0)
    log(f"  HP scaled: dims=({dims_m[0]:.2f}, {dims_m[1]:.2f}, {dims_m[2]:.2f})m | tris={st['tris']} | bnd={st['boundary_edges']} nm={st['nonmanifold_edges']}")

    # Clean plain Principled BSDF (pure 2M-3M tri geometric normal + AO only; NO Meshy normal/albedo textures!)
    hp.data.materials.clear()
    mat = bpy.data.materials.new("HP_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    hp.data.materials.append(mat)
    ensure_outward(hp)
    return hp, dims_m


def compute_uv_metrics(me):
    nf = len(me.polygons)
    nv = len(me.vertices)
    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    fv = np.empty(nf * 3, dtype=np.int64)
    me.polygons.foreach_get("vertices", fv)
    fv = fv.reshape(-1, 3)

    fa = np.empty(nf, dtype=np.float64)
    me.polygons.foreach_get("area", fa)

    uv_layer = me.uv_layers["UVMap"].data
    uv = np.empty(nf * 3 * 2, dtype=np.float64)
    uv_layer.foreach_get("uv", uv)
    uv = uv.reshape(nf, 3, 2)

    p0, p1, p2 = co[fv[:, 0]], co[fv[:, 1]], co[fv[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]

    # Per-triangle 2x2 Jacobian in local orthonormal tangent frame
    t1_len = np.maximum(np.linalg.norm(e1, axis=1), 1e-12)
    t1 = e1 / t1_len[:, None]
    nrm = np.cross(e1, e2)
    nrm_len = np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)
    nrm_u = nrm / nrm_len[:, None]
    t2 = np.cross(nrm_u, t1)

    x1 = t1_len
    x2 = (e2 * t1).sum(axis=1)
    y2 = (e2 * t2).sum(axis=1)
    det_x = np.maximum(np.abs(x1 * y2), 1e-12)
    uv_area = 0.5 * np.abs(u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0])

    # Map UV triangle to 3D local triangle: M_uv->3d = [e1_2d, e2_2d] * [u1, u2]^-1
    det_u = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]
    valid = (np.abs(det_u) > 1e-14) & (fa > 1e-10)
    # 3D->UV Jacobian J: u1 = J @ [x1, 0], u2 = J @ [x2, y2]
    j00 = np.where(valid, u1[:, 0] / x1, 1.0)
    j10 = np.where(valid, u1[:, 1] / x1, 0.0)
    j01 = np.where(valid, (u2[:, 0] - j00 * x2) / np.where(np.abs(y2) > 1e-12, y2, 1.0), 0.0)
    j11 = np.where(valid, (u2[:, 1] - j10 * x2) / np.where(np.abs(y2) > 1e-12, y2, 1.0), 1.0)

    # Singular values of J via J^T J
    a = j00 * j00 + j10 * j10
    b = j00 * j01 + j10 * j11
    c = j01 * j01 + j11 * j11
    tr = a + c
    disc = np.sqrt(np.maximum((a - c) ** 2 + 4.0 * b * b, 0.0))
    lmax = np.maximum(0.5 * (tr + disc), 1e-18)
    lmin = np.maximum(0.5 * (tr - disc), 1e-18)
    aniso = np.sqrt(lmax / lmin)
    texel_scale = np.sqrt(np.maximum(uv_area, 1e-18) / np.maximum(fa, 1e-12))

    # Weighted percentiles by 3D area
    def wpct(vals, w, qs):
        idx = np.argsort(vals)
        sv, sw = vals[idx], w[idx]
        cw = np.cumsum(sw) / max(sw.sum(), 1e-12)
        return {str(q): round(float(np.interp(q / 100.0, cw, sv)), 2) for q in qs}

    med = wpct(texel_scale[valid], fa[valid], [50])["50"]
    rel_scale = texel_scale / max(med, 1e-12)

    surf_m2 = float(fa.sum())
    tot_uv = float(uv_area.sum())
    m_per_uv = math.sqrt(surf_m2 / max(tot_uv, 1e-9))

    # Signed UV area to catch any flipped / un-solved island faces
    sa = 0.5 * (u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0])

    return {
        "surface_m2": round(surf_m2, 1),
        "coverage": round(tot_uv, 3),
        "m_per_uv_unit": round(m_per_uv, 2),
        "mask4096_px_per_m": round(4096.0 / m_per_uv, 1),
        "anisotropy_area_pct": wpct(aniso[valid], fa[valid], [1, 5, 50, 95, 99]),
        "texel_scale_vs_median_area_pct": wpct(rel_scale[valid], fa[valid], [1, 5, 50, 95, 99]),
        "per_face_aniso": aniso,
        "per_face_scale": texel_scale,
        "per_face_signed_uv": sa,
    }


def unwrap_lod0_fold_conformal(ob, min_chart=30, margin=0.003, normal_smooth=8, max_aniso=1.38, min_split=40):
    """Segment LOD0 into fold-aligned contiguous charts, unwrap conformally, split high-stretch islands, pack."""
    me = ob.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    uv_layer = me.uv_layers.new(name="UVMap")
    me.uv_layers.active = uv_layer

    nf = len(me.polygons)
    nv = len(me.vertices)
    fv = np.empty(nf * 3, dtype=np.int64)
    me.polygons.foreach_get("vertices", fv)
    fv = fv.reshape(-1, 3)
    fn = np.empty(nf * 3, dtype=np.float64)
    me.polygons.foreach_get("normal", fn)
    fn = fn.reshape(-1, 3)
    fa = np.empty(nf, dtype=np.float64)
    me.polygons.foreach_get("area", fa)
    fc = np.empty(nf * 3, dtype=np.float64)
    me.polygons.foreach_get("center", fc)
    fc = fc.reshape(-1, 3)

    # Smooth normals over 8 Laplacian iterations so charts follow large folds, not micro bumps
    vn = np.zeros((nv, 3), dtype=np.float64)
    for k in range(3):
        np.add.at(vn, fv[:, k], fn * fa[:, None])
    e = np.unique(np.sort(np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]]), axis=1), axis=0)
    deg = np.bincount(e.ravel(), minlength=nv).astype(np.float64)
    for _ in range(normal_smooth):
        s = np.zeros_like(vn)
        np.add.at(s, e[:, 0], vn[e[:, 1]])
        np.add.at(s, e[:, 1], vn[e[:, 0]])
        vn = (vn + s) / (1.0 + deg[:, None])
    sfn = vn[fv].mean(axis=1)
    sfn /= np.maximum(np.linalg.norm(sfn, axis=1, keepdims=True), 1e-9)

    # 6 cardinal directions: +X, -X, +Y, -Y, +Z, -Z
    dirs = np.array([[1,0,0], [-1,0,0], [0,1,0], [0,-1,0], [0,0,1], [0,0,-1]], dtype=np.float64)
    f_dir = np.argmax(sfn @ dirs.T, axis=1)

    # Build face adjacency
    ed = {}
    nb = [[] for _ in range(nf)]
    for i, t in enumerate(fv):
        for a, b in ((int(t[0]), int(t[1])), (int(t[1]), int(t[2])), (int(t[2]), int(t[0]))):
            k = (a, b) if a < b else (b, a)
            j = ed.get(k)
            if j is None:
                ed[k] = i
            else:
                nb[i].append(j)
                nb[j].append(i)

    # Connected components per cardinal label
    chart = np.full(nf, -1, dtype=np.int32)
    cid = 0
    for i in range(nf):
        if chart[i] >= 0:
            continue
        lbl = f_dir[i]
        q = deque([i])
        chart[i] = cid
        while q:
            u = q.popleft()
            for v in nb[u]:
                if chart[v] < 0 and f_dir[v] == lbl:
                    chart[v] = cid
                    q.append(v)
        cid += 1

    # Merge tiny charts (< min_chart faces) into largest adjacent chart
    counts = np.bincount(chart, minlength=cid)
    for c_small in np.flatnonzero(counts < min_chart):
        faces_c = np.flatnonzero(chart == c_small)
        if len(faces_c) == 0:
            continue
        nbr_counts = {}
        for f in faces_c:
            for g in nb[f]:
                cg = int(chart[g])
                if cg != c_small:
                    nbr_counts[cg] = nbr_counts.get(cg, 0) + 1
        if nbr_counts:
            best = max(nbr_counts, key=nbr_counts.get)
            chart[faces_c] = best

    # Renumber charts 0..K-1
    _, chart = np.unique(chart, return_inverse=True)

    # Apply seams on chart boundaries
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            edge.seam = bool(chart[edge.link_faces[0].index] != chart[edge.link_faces[1].index])
        else:
            edge.seam = True

    # Ensure every UV island is a topological disk (Euler chi = V - E + F == 1) before CONFORMAL unwrap
    for _pre in range(6):
        bm.faces.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        seen_pre = np.zeros(nf, dtype=bool)
        pre_seams = []
        for f in bm.faces:
            if seen_pre[f.index]:
                continue
            st = [f]
            seen_pre[f.index] = True
            isl_f = []
            while st:
                g = st.pop()
                isl_f.append(g)
                for e_bm in g.edges:
                    if e_bm.seam:
                        continue
                    for h in e_bm.link_faces:
                        if not seen_pre[h.index]:
                            seen_pre[h.index] = True
                            st.append(h)
            if len(isl_f) < 4:
                continue
            v_set = {v.index for gf in isl_f for v in gf.verts}
            e_set = {ge.index for gf in isl_f for ge in gf.edges}
            chi = len(v_set) - len(e_set) + len(isl_f)
            if chi != 1:
                idx_arr = np.array([gf.index for gf in isl_f], dtype=np.int64)
                pts = fc[idx_arr]
                ctr = pts.mean(axis=0)
                cov = np.cov((pts - ctr).T)
                vals, vecs = np.linalg.eigh(cov)
                axis = vecs[:, np.argmax(vals)]
                side = ((pts - ctr) @ axis) >= 0.0
                side_map = dict(zip(idx_arr.tolist(), side))
                for gf in isl_f:
                    fi = gf.index
                    for e_bm in gf.edges:
                        if not e_bm.seam and len(e_bm.link_faces) == 2:
                            o_idx = e_bm.link_faces[0].index if e_bm.link_faces[1].index == fi else e_bm.link_faces[1].index
                            if o_idx in side_map and side_map[o_idx] != side_map[fi]:
                                pre_seams.append(e_bm)
        if not pre_seams:
            break
        for e_bm in pre_seams:
            e_bm.seam = True

    bm.to_mesh(me)
    bm.free()

    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Split high-anisotropy / high-scale-drift / flipped-UV charts up to 6 rounds
    split_rounds = []
    for rnd in range(6):
        metrics = compute_uv_metrics(me)
        aniso = metrics["per_face_aniso"]
        tscale = metrics["per_face_scale"]
        sa = metrics["per_face_signed_uv"]

        # Re-discover UV islands via seam edges
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        seen = np.zeros(nf, dtype=bool)
        bad_splits = 0
        new_seams = []
        for f in bm.faces:
            if seen[f.index]:
                continue
            st = [f]
            seen[f.index] = True
            isl = []
            while st:
                g = st.pop()
                isl.append(g.index)
                for e_bm in g.edges:
                    if e_bm.seam:
                        continue
                    for h in e_bm.link_faces:
                        if not seen[h.index]:
                            seen[h.index] = True
                            st.append(h)
            if len(isl) < 4:
                continue
            idx_arr = np.array(isl, dtype=np.int64)
            has_flip = bool((sa[idx_arr] <= 0.0).any())
            if len(isl) < min_split and not has_flip:
                continue
            p95_a = float(np.percentile(aniso[idx_arr], 95))
            p95_s = float(np.percentile(tscale[idx_arr], 95))
            p05_s = max(float(np.percentile(tscale[idx_arr], 5)), 1e-9)
            med_all = max(float(np.median(tscale)), 1e-9)
            has_degenerate = float(np.min(tscale[idx_arr])) < 0.05 * med_all or float(np.max(tscale[idx_arr])) > 8.0 * med_all
            if has_flip or p95_a > max_aniso or (p95_s / p05_s) > 2.2 or has_degenerate:
                pts = fc[idx_arr]
                ctr = pts.mean(axis=0)
                cov = np.cov((pts - ctr).T)
                vals, vecs = np.linalg.eigh(cov)
                axis = vecs[:, np.argmax(vals)]
                side = ((fc[idx_arr] - ctr) @ axis) >= 0.0
                side_map = dict(zip(isl, side))
                added = False
                for fi in isl:
                    f_bm = bm.faces[fi]
                    for e_bm in f_bm.edges:
                        if not e_bm.seam and len(e_bm.link_faces) == 2:
                            o_idx = e_bm.link_faces[0].index if e_bm.link_faces[1].index == fi else e_bm.link_faces[1].index
                            if o_idx in side_map and side_map[o_idx] != side_map[fi]:
                                new_seams.append(e_bm)
                                added = True
                if added:
                    bad_splits += 1

        if new_seams:
            for e_bm in new_seams:
                e_bm.seam = True
            bm.to_mesh(me)
            bm.free()
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.002)
            bpy.ops.object.mode_set(mode="OBJECT")
            split_rounds.append(bad_splits)
        else:
            bm.free()
            break

    # Average island scale & pack
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Packer sometimes leaves the whole layout in a small corner of 0..1 (seen on 50 m platforms with one huge flat island:
    # all UVs inside 0..0.16 -> 8 px/m). A uniform scale keeps every island's texel density and shape, so fill the tile.
    uv_all = np.empty(len(me.loops) * 2, dtype=np.float64)
    me.uv_layers["UVMap"].data.foreach_get("uv", uv_all)
    uv_all = uv_all.reshape(-1, 2)
    uv_lo, uv_hi = uv_all.min(axis=0), uv_all.max(axis=0)
    span = float((uv_hi - uv_lo).max())
    if 1e-6 < span < 0.95:
        pad = 0.002
        uv_all = (uv_all - uv_lo) * ((1.0 - 2.0 * pad) / span) + pad
        me.uv_layers["UVMap"].data.foreach_set("uv", uv_all.ravel())
        me.update()
        log(f"  UV layout renormalised to fill 0..1 (was {span:.3f} wide, x{(1.0 - 2.0 * pad) / span:.2f})")

    # Count final UV islands & seam share
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    seen = set()
    islands = 0
    for f in bm.faces:
        if f.index in seen:
            continue
        islands += 1
        st = [f]
        seen.add(f.index)
        while st:
            g = st.pop()
            for e_bm in g.edges:
                if e_bm.seam:
                    continue
                for h in e_bm.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        st.append(h)
    seam_share = sum(1 for e_bm in bm.edges if e_bm.seam) / max(len(bm.edges), 1)
    bm.free()

    final_m = compute_uv_metrics(me)
    final_m.pop("per_face_aniso", None)
    final_m.pop("per_face_scale", None)
    final_m.pop("per_face_signed_uv", None)
    final_m["charts"] = int(chart.max() + 1)
    final_m["islands"] = islands
    final_m["split_rounds"] = split_rounds
    final_m["seam_edge_share"] = round(seam_share, 4)
    ob.select_set(False)
    log(f"  UVMap: islands={islands} cov={final_m['coverage']} m/uv={final_m['m_per_uv_unit']} px/m={final_m['mask4096_px_per_m']} aniso_p95={final_m['anisotropy_area_pct']['95']}")
    return final_m


def build_collider(ob_lod0, asset: str, utm_tris: int):
    me_col = ob_lod0.data.copy()
    me_col.name = "UTM_" + asset
    ob_col = bpy.data.objects.new("UTM_" + asset, me_col)
    bpy.context.scene.collection.objects.link(ob_col)
    decimate_mesh(ob_col, utm_tris, delimit_uv=False)

    bm = bmesh.new()
    bm.from_mesh(ob_col.data)
    keep_largest_component(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Fill any tiny boundary holes if decimation created them
    bnd_edges = [e for e in bm.edges if e.is_boundary]
    if bnd_edges:
        bmesh.ops.holes_fill(bm, edges=bnd_edges, sides=16)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bm.to_mesh(ob_col.data)
    bm.free()

    while ob_col.data.uv_layers:
        ob_col.data.uv_layers.remove(ob_col.data.uv_layers[0])
    ob_col.data.materials.clear()
    ob_col["usage"] = "RockFireView"

    # Measure deviation from LOD0
    bvh = BVHTree.FromObject(ob_lod0, bpy.context.evaluated_depsgraph_get())
    dists = []
    step = max(1, len(ob_col.data.vertices) // 2500)
    for i in range(0, len(ob_col.data.vertices), step):
        _, _, _, d = bvh.find_nearest(ob_col.data.vertices[i].co)
        dists.append(d)
    d_arr = np.array(dists, dtype=np.float64)
    st = mesh_stats(ob_col.data)
    assert st["boundary_edges"] == 0 and st["nonmanifold_edges"] == 0, f"Collider not watertight: {st}"
    rep = {
        "name": "UTM_" + asset,
        "path": "decimate",
        "tris": st["tris"],
        "boundary_edges": st["boundary_edges"],
        "duplicate_faces": 0,
        "pieces": st["pieces"],
        "nonmanifold_edges": st["nonmanifold_edges"],
        "usage": "RockFireView",
        "deviation_from_LOD0_m": {
            "mean": round(float(d_arr.mean()), 3),
            "p95": round(float(np.percentile(d_arr, 95)), 3),
            "max": round(float(d_arr.max()), 3),
        },
    }
    log(f"  Collider: tris={st['tris']} dev_mean={rep['deviation_from_LOD0_m']['mean']}m p95={rep['deviation_from_LOD0_m']['p95']}m")
    return ob_col, rep


def build_occluders(ob_lod0, asset: str, voxel_m: float = 0.5):
    """Build 1..3 pure 6-quad inscribed occluder boxes via Z-parity voxelization of closed LOD0."""
    me = ob_lod0.data
    nv = len(me.vertices)
    co = np.empty(nv * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lo, hi = co.min(axis=0), co.max(axis=0)
    nx = max(3, int(math.ceil((hi[0] - lo[0]) / voxel_m)))
    ny = max(3, int(math.ceil((hi[1] - lo[1]) / voxel_m)))
    nz = max(3, int(math.ceil((hi[2] - lo[2]) / voxel_m)))

    bvh = BVHTree.FromObject(ob_lod0, bpy.context.evaluated_depsgraph_get())
    grid = np.zeros((nx, ny, nz), dtype=bool)
    z_top = float(hi[2]) + 2.0
    z_bot = float(lo[2]) - 2.0
    zs = lo[2] + (np.arange(nz) + 0.5) * voxel_m

    for ix in range(nx):
        px = float(lo[0] + (ix + 0.5) * voxel_m)
        for iy in range(ny):
            py = float(lo[1] + (iy + 0.5) * voxel_m)
            # Collect all Z intersections along vertical ray from z_top downward
            hits_z = []
            cur_z = z_top
            for _ in range(32):
                loc, _, _, _ = bvh.ray_cast(Vector((px, py, cur_z)), Vector((0.0, 0.0, -1.0)))
                if loc is None:
                    break
                hits_z.append(loc.z)
                cur_z = loc.z - 0.015
                if cur_z < z_bot:
                    break
            if len(hits_z) >= 2:
                hits_z.sort(reverse=True)
                # Parity: odd number of hits above voxel -> inside
                for k in range(0, len(hits_z) - 1, 2):
                    hi_z, lo_z = hits_z[k], hits_z[k + 1]
                    grid[ix, iy, (zs < hi_z) & (zs > lo_z)] = True

    inside_count = int(grid.sum())
    # Erode by 1 voxel in all 6 directions so occluder boxes stay strictly inside mesh
    eroded = grid.copy()
    eroded[0, :, :] = False; eroded[-1, :, :] = False
    eroded[:, 0, :] = False; eroded[:, -1, :] = False
    eroded[:, :, 0] = False; eroded[:, :, -1] = False
    eroded[1:-1, 1:-1, 1:-1] &= (
        grid[:-2, 1:-1, 1:-1] & grid[2:, 1:-1, 1:-1] &
        grid[1:-1, :-2, 1:-1] & grid[1:-1, 2:, 1:-1] &
        grid[1:-1, 1:-1, :-2] & grid[1:-1, 1:-1, 2:]
    )

    occ_objs = []
    occ_reports = []
    avail = eroded.copy()

    def largest_box(mask):
        # 2D max-rectangle histogram extended over Z slabs [z0, z1]
        best = (0, 0, 0, 0, 0, 0, 0)  # vol, x0, x1, y0, y1, z0, z1
        for z0 in range(nz):
            if not mask[:, :, z0].any():
                continue
            plane = mask[:, :, z0].copy()
            for z1 in range(z0 + 1, nz + 1):
                if z1 > z0 + 1:
                    plane &= mask[:, :, z1 - 1]
                if not plane.any():
                    break
                # Max rectangle in 2D boolean `plane`
                heights = np.zeros(ny, dtype=np.int32)
                for ix in range(nx):
                    heights = np.where(plane[ix], heights + 1, 0)
                    # Histogram stack
                    stack = []
                    for iy in range(ny + 1):
                        h = int(heights[iy]) if iy < ny else 0
                        start = iy
                        while stack and stack[-1][1] > h:
                            s_y, s_h = stack.pop()
                            w_y = iy - s_y
                            if s_h >= 1 and w_y >= 1:
                                vol = s_h * w_y * (z1 - z0)
                                if vol > best[0]:
                                    best = (vol, ix - s_h + 1, ix + 1, s_y, iy, z0, z1)
                            start = s_y
                        if not stack or stack[-1][1] < h:
                            stack.append((start, h))
        return best

    for idx in range(1, 4):
        vol_vox, x0, x1, y0, y1, z0, z1 = largest_box(avail)
        vol_m3 = vol_vox * (voxel_m ** 3)
        if vol_m3 < 40.0:
            break
        sx, sy, sz = (x1 - x0) * voxel_m, (y1 - y0) * voxel_m, (z1 - z0) * voxel_m
        if sorted([sx, sy, sz])[1] < 1.0:
            break
        avail[x0:x1, y0:y1, z0:z1] = False

        bx0, bx1 = lo[0] + x0 * voxel_m, lo[0] + x1 * voxel_m
        by0, by1 = lo[1] + y0 * voxel_m, lo[1] + y1 * voxel_m
        bz0, bz1 = lo[2] + z0 * voxel_m, lo[2] + z1 * voxel_m

        name_occ = f"OCC_{asset}_{idx:02d}"
        bm = bmesh.new()
        vs = [
            bm.verts.new((bx0, by0, bz0)), bm.verts.new((bx1, by0, bz0)),
            bm.verts.new((bx1, by1, bz0)), bm.verts.new((bx0, by1, bz0)),
            bm.verts.new((bx0, by0, bz1)), bm.verts.new((bx1, by0, bz1)),
            bm.verts.new((bx1, by1, bz1)), bm.verts.new((bx0, by1, bz1)),
        ]
        quads = [
            (vs[0], vs[3], vs[2], vs[1]),
            (vs[4], vs[5], vs[6], vs[7]),
            (vs[0], vs[1], vs[5], vs[4]),
            (vs[1], vs[2], vs[6], vs[5]),
            (vs[2], vs[3], vs[7], vs[6]),
            (vs[3], vs[0], vs[4], vs[7]),
        ]
        for q in quads:
            bm.faces.new(q)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        m_occ = bpy.data.meshes.new(name_occ)
        bm.to_mesh(m_occ)
        bm.free()
        o_occ = bpy.data.objects.new(name_occ, m_occ)
        bpy.context.scene.collection.objects.link(o_occ)
        occ_objs.append(o_occ)
        occ_reports.append({
            "name": name_occ,
            "faces": 6,
            "verts_per_face": [4],
            "size_m": [round(sx, 2), round(sy, 2), round(sz, 2)],
        })

    log(f"  Occluders: {len(occ_objs)} boxes (inside_voxels={inside_count})")
    return occ_objs, occ_reports, {"voxel_m": voxel_m, "shape": [nx, ny, nz], "inside_voxels": inside_count}


def build_lods(ob_lod0, asset: str):
    lods = [ob_lod0]
    lod0_tris = len(ob_lod0.data.polygons)
    lod_reports = {
        f"{asset}_LOD0": {"tris": lod0_tris, "material": asset, "uv_sets": ["UVMap"]}
    }
    prev = ob_lod0
    for i in range(1, 7):
        me_i = prev.data.copy()
        name_i = f"{asset}_LOD{i}"
        me_i.name = name_i
        ob_i = bpy.data.objects.new(name_i, me_i)
        bpy.context.scene.collection.objects.link(ob_i)
        decimate_mesh(ob_i, max(500, len(prev.data.polygons) // 2), delimit_uv=True)
        for p in ob_i.data.polygons:
            p.use_smooth = True
        lods.append(ob_i)
        lod_reports[name_i] = {"tris": len(ob_i.data.polygons), "material": asset, "uv_sets": ["UVMap"]}
        prev = ob_i
    log(f"  LODs: " + "/".join(str(len(o.data.polygons)) for o in lods))
    return lods, lod_reports


def make_bake_image(name: str, res: int = 4096, is_float: bool = True):
    img = bpy.data.images.new(name, width=res, height=res, alpha=True, float_buffer=is_float)
    img.colorspace_settings.name = "Non-Color"
    return img


def img_to_np(img, res: int = 4096):
    px = np.empty(res * res * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    return px.reshape(res, res, 4)


def save_tiff_8bit(arr: np.ndarray, path: str, has_alpha: bool):
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    h, w = arr.shape[:2]
    q = np.round(np.clip(arr, 0.0, 1.0) * 255.0) / 255.0
    if arr.shape[2] == 3:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[..., :3] = q
    else:
        rgba = q.astype(np.float32)
    img = bpy.data.images.new("_save_tmp", width=w, height=h, alpha=has_alpha, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    if has_alpha:
        img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(rgba.ravel())
    ims = scene.render.image_settings
    ims.file_format = "TIFF"
    ims.color_mode = "RGBA" if has_alpha else "RGB"
    ims.color_depth = "8"
    ims.tiff_codec = "LZW"
    img.save_render(path, scene=scene)
    bpy.data.images.remove(img)


def smoothstep(edge0, edge1, x):
    span = float(edge1 - edge0)
    if abs(span) < 1e-6:
        return np.zeros_like(x, dtype=np.float32)
    t = np.clip((x - edge0) / span, 0.0, 1.0)
    return (t * t * (3.0 - 2.0 * t)).astype(np.float32)


def smooth_valid_2d(arr: np.ndarray, valid: np.ndarray, radius: int = 3):
    """2-pass separable box blur normalized by valid UV texels to suppress 1px grain."""
    num = np.where(valid, arr, 0.0).astype(np.float32)
    den = valid.astype(np.float32)
    k = 2 * radius + 1
    out = arr.astype(np.float32)
    for _ in range(2):
        p_n = np.pad(num, ((0, 0), (radius, radius)), mode="edge")
        p_d = np.pad(den, ((0, 0), (radius, radius)), mode="constant", constant_values=0.0)
        c_n = np.cumsum(np.pad(p_n, ((0, 0), (1, 0))), axis=1)
        c_d = np.cumsum(np.pad(p_d, ((0, 0), (1, 0))), axis=1)
        num = c_n[:, k:] - c_n[:, :-k]
        den = c_d[:, k:] - c_d[:, :-k]

        p_n = np.pad(num, ((radius, radius), (0, 0)), mode="edge")
        p_d = np.pad(den, ((radius, radius), (0, 0)), mode="constant", constant_values=0.0)
        c_n = np.cumsum(np.pad(p_n, ((1, 0), (0, 0))), axis=0)
        c_d = np.cumsum(np.pad(p_d, ((1, 0), (0, 0))), axis=0)
        num = c_n[k:, :] - c_n[:-k, :]
        den = c_d[k:, :] - c_d[:-k, :]

        out = np.where(den > 1e-6, num / np.maximum(den, 1e-6), out)
        num = np.where(valid, out, 0.0)
        den = valid.astype(np.float32)
    return out


def shape_gamma_max(arr: np.ndarray, valid: np.ndarray, max_mean: float, tgt_mean: float):
    """Apply smooth power curve arr**gamma if mean exceeds max_mean, preserving peak 0.8-0.9 values."""
    m = float(arr[valid].mean())
    if m <= max_mean:
        return arr
    lo_g, hi_g = 1.0, 5.0
    for _ in range(18):
        mid = 0.5 * (lo_g + hi_g)
        if float((arr[valid] ** mid).mean()) > tgt_mean:
            lo_g = mid
        else:
            hi_g = mid
    return (arr ** hi_g).astype(np.float32)


def dilate_rgb_or_rgba(arr: np.ndarray, valid: np.ndarray, passes: int = 16):
    out = arr.copy()
    hit = valid.copy()
    h, w = hit.shape
    for _ in range(passes):
        empty = ~hit
        if not empty.any():
            break
        padded = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        pad_hit = np.pad(hit, ((1, 1), (1, 1)), mode="constant", constant_values=False)
        acc = np.zeros_like(out)
        nh = np.zeros((h, w), dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                sh = pad_hit[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx]
                acc[sh] += padded[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx][sh]
                nh[sh] += 1.0
        fill = empty & (nh > 0)
        out[fill] = acc[fill] / nh[fill, None]
        hit |= fill
    return out


def _hash3_01(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray, seed: int) -> np.ndarray:
    h = (
        ix * np.int64(374761393)
        + iy * np.int64(668265263)
        + iz * np.int64(2147483647)
        + np.int64(seed) * np.int64(1597334677)
    ) & np.int64(0xFFFFFFFF)
    h = ((h ^ (h >> 13)) * np.int64(1274126177)) & np.int64(0xFFFFFFFF)
    h = h ^ (h >> 16)
    return (h & np.int64(0xFFFFFF)).astype(np.float32) / np.float32(0x1000000)


def value_noise3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, seed: int = 0) -> np.ndarray:
    n = len(x)
    out = np.empty(n, dtype=np.float32)
    chunk = 500_000
    for start in range(0, n, chunk):
        end = min(start + chunk, n)
        xs = x[start:end]
        ys = y[start:end]
        zs = z[start:end]
        ix = np.floor(xs).astype(np.int64)
        iy = np.floor(ys).astype(np.int64)
        iz = np.floor(zs).astype(np.int64)
        fx = (xs - ix).astype(np.float32)
        fy = (ys - iy).astype(np.float32)
        fz = (zs - iz).astype(np.float32)
        ux = fx * fx * (3.0 - 2.0 * fx)
        uy = fy * fy * (3.0 - 2.0 * fy)
        uz = fz * fz * (3.0 - 2.0 * fz)

        c000 = _hash3_01(ix, iy, iz, seed)
        c100 = _hash3_01(ix + 1, iy, iz, seed)
        c010 = _hash3_01(ix, iy + 1, iz, seed)
        c110 = _hash3_01(ix + 1, iy + 1, iz, seed)
        c001 = _hash3_01(ix, iy, iz + 1, seed)
        c101 = _hash3_01(ix + 1, iy, iz + 1, seed)
        c011 = _hash3_01(ix, iy + 1, iz + 1, seed)
        c111 = _hash3_01(ix + 1, iy + 1, iz + 1, seed)

        x00 = c000 + (c100 - c000) * ux
        x10 = c010 + (c110 - c010) * ux
        x01 = c001 + (c101 - c001) * ux
        x11 = c011 + (c111 - c011) * ux
        y0 = x00 + (x10 - x00) * uy
        y1 = x01 + (x11 - x01) * uy
        out[start:end] = y0 + (y1 - y0) * uz
    return out


def fbm3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, octaves: int = 3, seed: int = 0) -> np.ndarray:
    acc = np.zeros(len(x), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    freq = 1.0
    for i in range(octaves):
        acc += amp * value_noise3d(x * freq, y * freq, z * freq, seed=seed + i * 97)
        norm += amp
        amp *= 0.5
        freq *= 2.07
    return acc / max(norm, 1e-6)


def mesh_height_m(ob) -> float:
    """World-space Z extent of a mesh object (m)."""
    nv = len(ob.data.vertices)
    co = np.empty(nv * 3, dtype=np.float32)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    M = np.array(ob.matrix_world, dtype=np.float32)
    z = co @ M[2, :3] + M[2, 3]
    return float(z.max() - z.min())


NOTCH_SCALE = float(os.environ.get("CLIFF_NOTCH_SCALE", "1.0"))  # <1 weakens the fine horizontal notches / laminations (h2, h3, joint AO)


def wire_hp_fracture_bump_and_ao(hp_mat, cliff_h: float = None, bare_floor: float = 0.08):
    """Build seamless 3D strictly-horizontal World-Z sedimentary strata bump & joint-AO graph.

    cliff_h (m): when given, the fine bedding notches (h2 ~0.5 m, h3 ~20 cm) and their joint AO only exist
    inside HEIGHT ZONES (same zone noise as apply_cliffs_option_d2 'd2b'); between the zones they are damped to
    `bare_floor`, so the face is not covered by lines at every height. Macro benches (h1) stay untouched.
    """
    nt = hp_mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    g = nt.nodes.new("ShaderNodeNewGeometry")

    # Wall/cliff mask: fade off flat top plateau (nz > 0.72) and bottom rim (z < 0.25)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Normal"], sep_n.inputs["Vector"])
    m_top = nt.nodes.new("ShaderNodeMapRange")
    m_top.clamp = True; m_top.inputs["From Min"].default_value = 0.72; m_top.inputs["From Max"].default_value = 0.38
    m_top.inputs["To Min"].default_value = 0.0; m_top.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_n.outputs["Z"], m_top.inputs["Value"])

    sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Position"], sep_p.inputs["Vector"])
    m_bot = nt.nodes.new("ShaderNodeMapRange")
    m_bot.clamp = True; m_bot.inputs["From Min"].default_value = 0.25; m_bot.inputs["From Max"].default_value = 1.20
    m_bot.inputs["To Min"].default_value = 0.0; m_bot.inputs["To Max"].default_value = 1.0
    nt.links.new(sep_p.outputs["Z"], m_bot.inputs["Value"])

    wall_mask = nt.nodes.new("ShaderNodeMath"); wall_mask.operation = "MULTIPLY"
    nt.links.new(m_top.outputs["Result"], wall_mask.inputs[0]); nt.links.new(m_bot.outputs["Result"], wall_mask.inputs[1])

    # Gentle strictly-horizontal geological undulation (no X/Y linear tilt)
    n_und = nt.nodes.new("ShaderNodeTexNoise")
    n_und.inputs["Scale"].default_value = 0.07; n_und.inputs["Detail"].default_value = 2.0; n_und.inputs["Roughness"].default_value = 0.4
    nt.links.new(g.outputs["Position"], n_und.inputs["Vector"])
    u_sub = nt.nodes.new("ShaderNodeMath"); u_sub.operation = "SUBTRACT"; u_sub.inputs[1].default_value = 0.5
    nt.links.new(n_und.outputs["Fac"], u_sub.inputs[0])
    z_h = nt.nodes.new("ShaderNodeMath"); z_h.operation = "MULTIPLY_ADD"; z_h.inputs[1].default_value = 0.28
    nt.links.new(u_sub.outputs["Value"], z_h.inputs[0]); nt.links.new(sep_p.outputs["Z"], z_h.inputs[2])

    px_1 = nt.nodes.new("ShaderNodeMath"); px_1.operation = "MULTIPLY"; px_1.inputs[1].default_value = 0.035
    nt.links.new(sep_p.outputs["X"], px_1.inputs[0])
    py_1 = nt.nodes.new("ShaderNodeMath"); py_1.operation = "MULTIPLY"; py_1.inputs[1].default_value = 0.035
    nt.links.new(sep_p.outputs["Y"], py_1.inputs[0])
    pz_1 = nt.nodes.new("ShaderNodeMath"); pz_1.operation = "MULTIPLY"; pz_1.inputs[1].default_value = 0.55
    nt.links.new(z_h.outputs["Value"], pz_1.inputs[0])
    p_macro = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(px_1.outputs["Value"], p_macro.inputs["X"])
    nt.links.new(py_1.outputs["Value"], p_macro.inputs["Y"])
    nt.links.new(pz_1.outputs["Value"], p_macro.inputs["Z"])

    px_2 = nt.nodes.new("ShaderNodeMath"); px_2.operation = "MULTIPLY"; px_2.inputs[1].default_value = 0.055
    nt.links.new(sep_p.outputs["X"], px_2.inputs[0])
    py_2 = nt.nodes.new("ShaderNodeMath"); py_2.operation = "MULTIPLY"; py_2.inputs[1].default_value = 0.055
    nt.links.new(sep_p.outputs["Y"], py_2.inputs[0])
    pz_2 = nt.nodes.new("ShaderNodeMath"); pz_2.operation = "MULTIPLY"; pz_2.inputs[1].default_value = 1.85
    nt.links.new(z_h.outputs["Value"], pz_2.inputs[0])
    p_med = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(px_2.outputs["Value"], p_med.inputs["X"])
    nt.links.new(py_2.outputs["Value"], p_med.inputs["Y"])
    nt.links.new(pz_2.outputs["Value"], p_med.inputs["Z"])

    px_3 = nt.nodes.new("ShaderNodeMath"); px_3.operation = "MULTIPLY"; px_3.inputs[1].default_value = 0.08
    nt.links.new(sep_p.outputs["X"], px_3.inputs[0])
    py_3 = nt.nodes.new("ShaderNodeMath"); py_3.operation = "MULTIPLY"; py_3.inputs[1].default_value = 0.08
    nt.links.new(sep_p.outputs["Y"], py_3.inputs[0])
    pz_3 = nt.nodes.new("ShaderNodeMath"); pz_3.operation = "MULTIPLY"; pz_3.inputs[1].default_value = 4.8
    nt.links.new(z_h.outputs["Value"], pz_3.inputs[0])
    p_fine = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(px_3.outputs["Value"], p_fine.inputs["X"])
    nt.links.new(py_3.outputs["Value"], p_fine.inputs["Y"])
    nt.links.new(pz_3.outputs["Value"], p_fine.inputs["Z"])

    # Slow lateral presence modulation (beds fade naturally over 15-28 m)
    n_lat = nt.nodes.new("ShaderNodeTexNoise")
    n_lat.inputs["Scale"].default_value = 0.10; n_lat.inputs["Detail"].default_value = 2.0
    nt.links.new(g.outputs["Position"], n_lat.inputs["Vector"])
    m_lat = nt.nodes.new("ShaderNodeMapRange"); m_lat.clamp = True
    m_lat.inputs["From Min"].default_value = 0.32; m_lat.inputs["From Max"].default_value = 0.68
    m_lat.inputs["To Min"].default_value = 0.25; m_lat.inputs["To Max"].default_value = 1.0
    nt.links.new(n_lat.outputs["Fac"], m_lat.inputs["Value"])

    zone_gate_sock = None
    if cliff_h:
        zmul_a = float(np.clip(3.0 / max(cliff_h, 1.0), 0.08, 0.35))
        zmul_b = float(np.clip(4.5 / max(cliff_h, 1.0), 0.12, 0.50))

        def zone_noise(sxy, zmul, ox, oy, detail, rough):
            mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = sxy; mx.inputs[2].default_value = ox
            nt.links.new(sep_p.outputs["X"], mx.inputs[0])
            my = nt.nodes.new("ShaderNodeMath"); my.operation = "MULTIPLY_ADD"; my.inputs[1].default_value = sxy; my.inputs[2].default_value = oy
            nt.links.new(sep_p.outputs["Y"], my.inputs[0])
            mz = nt.nodes.new("ShaderNodeMath"); mz.operation = "MULTIPLY"; mz.inputs[1].default_value = zmul
            nt.links.new(z_h.outputs["Value"], mz.inputs[0])
            cv = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(mx.outputs["Value"], cv.inputs["X"]); nt.links.new(my.outputs["Value"], cv.inputs["Y"]); nt.links.new(mz.outputs["Value"], cv.inputs["Z"])
            tn = nt.nodes.new("ShaderNodeTexNoise")
            tn.inputs["Scale"].default_value = 1.0; tn.inputs["Detail"].default_value = detail; tn.inputs["Roughness"].default_value = rough
            nt.links.new(cv.outputs["Vector"], tn.inputs["Vector"])
            return tn.outputs["Fac"]

        def soft_gate(sock, lo, hi):
            mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = True; mr.interpolation_type = "SMOOTHSTEP"
            mr.inputs["From Min"].default_value = lo; mr.inputs["From Max"].default_value = hi
            mr.inputs["To Min"].default_value = 0.0; mr.inputs["To Max"].default_value = 1.0
            nt.links.new(sock, mr.inputs["Value"])
            return mr.outputs["Result"]

        g_a = soft_gate(zone_noise(0.012, zmul_a, 41.0, -7.7, 1.2, 0.35), 0.50, 0.57)        # primary zones (~1/3 of height)
        g_b = soft_gate(zone_noise(0.015, zmul_b, -33.1, 12.9, 1.2, 0.35), 0.54, 0.60)       # thin secondary zones
        gb_w = nt.nodes.new("ShaderNodeMath"); gb_w.operation = "MULTIPLY"; gb_w.inputs[1].default_value = 0.55
        nt.links.new(g_b, gb_w.inputs[0])
        g_max = nt.nodes.new("ShaderNodeMath"); g_max.operation = "MAXIMUM"
        nt.links.new(g_a, g_max.inputs[0]); nt.links.new(gb_w.outputs["Value"], g_max.inputs[1])
        g_fl = nt.nodes.new("ShaderNodeMapRange"); g_fl.clamp = True
        g_fl.inputs["From Min"].default_value = 0.0; g_fl.inputs["From Max"].default_value = 1.0
        g_fl.inputs["To Min"].default_value = float(bare_floor); g_fl.inputs["To Max"].default_value = 1.0
        nt.links.new(g_max.outputs["Value"], g_fl.inputs["Value"])
        zone_gate_sock = g_fl.outputs["Result"]
        # lateral presence is damped by the zone gate: notches/laminations only live inside the zones
        m_lat_z = nt.nodes.new("ShaderNodeMath"); m_lat_z.operation = "MULTIPLY"
        nt.links.new(m_lat.outputs["Result"], m_lat_z.inputs[0]); nt.links.new(zone_gate_sock, m_lat_z.inputs[1])
        m_lat_fine = m_lat_z.outputs["Value"]
    else:
        m_lat_fine = m_lat.outputs["Result"]

    # 1. Macro horizontal sandstone benches (~1.4-2.5 m)
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.0; n1.inputs["Detail"].default_value = 2.5; n1.inputs["Roughness"].default_value = 0.45
    nt.links.new(p_macro.outputs["Vector"], n1.inputs["Vector"])
    h1_r = nt.nodes.new("ShaderNodeMapRange"); h1_r.clamp = True; h1_r.interpolation_type = "SMOOTHSTEP"
    h1_r.inputs["From Min"].default_value = 0.36; h1_r.inputs["From Max"].default_value = 0.64
    h1_r.inputs["To Min"].default_value = 0.0; h1_r.inputs["To Max"].default_value = 1.0
    nt.links.new(n1.outputs["Fac"], h1_r.inputs["Value"])
    h1 = nt.nodes.new("ShaderNodeMath"); h1.operation = "MULTIPLY"; h1.inputs[1].default_value = 0.55
    nt.links.new(h1_r.outputs["Result"], h1.inputs[0])

    # 2. Medium horizontal bedding parting notches (~0.4-0.8 m)
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 1.0; n2.inputs["Detail"].default_value = 2.5; n2.inputs["Roughness"].default_value = 0.48
    nt.links.new(p_med.outputs["Vector"], n2.inputs["Vector"])
    s2 = nt.nodes.new("ShaderNodeMath"); s2.operation = "SUBTRACT"; s2.inputs[1].default_value = 0.5
    nt.links.new(n2.outputs["Fac"], s2.inputs[0])
    d2 = nt.nodes.new("ShaderNodeMath"); d2.operation = "ABSOLUTE"
    nt.links.new(s2.outputs["Value"], d2.inputs[0])
    notch2 = nt.nodes.new("ShaderNodeMapRange"); notch2.clamp = True
    notch2.inputs["From Min"].default_value = 0.0; notch2.inputs["From Max"].default_value = 0.085
    notch2.inputs["To Min"].default_value = 0.0; notch2.inputs["To Max"].default_value = 1.0
    nt.links.new(d2.outputs["Value"], notch2.inputs["Value"])
    h2_lat = nt.nodes.new("ShaderNodeMath"); h2_lat.operation = "MULTIPLY"
    nt.links.new(notch2.outputs["Result"], h2_lat.inputs[0]); nt.links.new(m_lat_fine, h2_lat.inputs[1])
    h2 = nt.nodes.new("ShaderNodeMath"); h2.operation = "MULTIPLY"; h2.inputs[1].default_value = 0.32 * NOTCH_SCALE
    nt.links.new(h2_lat.outputs["Value"], h2.inputs[0])

    # 3. Fine horizontal sedimentary laminations (~15-25 cm)
    n3 = nt.nodes.new("ShaderNodeTexNoise")
    n3.inputs["Scale"].default_value = 1.0; n3.inputs["Detail"].default_value = 2.0; n3.inputs["Roughness"].default_value = 0.45
    nt.links.new(p_fine.outputs["Vector"], n3.inputs["Vector"])
    h3_lat = nt.nodes.new("ShaderNodeMath"); h3_lat.operation = "MULTIPLY"
    nt.links.new(n3.outputs["Fac"], h3_lat.inputs[0]); nt.links.new(m_lat_fine, h3_lat.inputs[1])
    h3 = nt.nodes.new("ShaderNodeMath"); h3.operation = "MULTIPLY"; h3.inputs[1].default_value = 0.13 * NOTCH_SCALE
    nt.links.new(h3_lat.outputs["Value"], h3.inputs[0])

    a12 = nt.nodes.new("ShaderNodeMath"); a12.operation = "ADD"
    nt.links.new(h1.outputs["Value"], a12.inputs[0]); nt.links.new(h2.outputs["Value"], a12.inputs[1])
    a123 = nt.nodes.new("ShaderNodeMath"); a123.operation = "ADD"
    nt.links.new(a12.outputs["Value"], a123.inputs[0]); nt.links.new(h3.outputs["Value"], a123.inputs[1])

    masked_h = nt.nodes.new("ShaderNodeMath"); masked_h.operation = "MULTIPLY"
    nt.links.new(a123.outputs["Value"], masked_h.inputs[0]); nt.links.new(wall_mask.outputs["Value"], masked_h.inputs[1])

    bmp = nt.nodes.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = 0.85
    bmp.inputs["Distance"].default_value = 0.22
    nt.links.new(masked_h.outputs["Value"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    # Subtle horizontal bedding-joint AO only (floor >= 0.74 before NMO clamp)
    ao_med = nt.nodes.new("ShaderNodeMapRange"); ao_med.clamp = True
    ao_med.inputs["From Min"].default_value = 0.0; ao_med.inputs["From Max"].default_value = 0.055
    ao_med.inputs["To Min"].default_value = 1.0 - 0.22 * NOTCH_SCALE; ao_med.inputs["To Max"].default_value = 1.0
    nt.links.new(d2.outputs["Value"], ao_med.inputs["Value"])
    ao_med_sock = ao_med.outputs["Result"]
    if zone_gate_sock is not None:
        # joint AO of the fine notches also only inside the zones: ao = 1 - (1 - ao_med) * gate
        inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
        nt.links.new(ao_med.outputs["Result"], inv_ao.inputs[1])
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "MULTIPLY"
        nt.links.new(inv_ao.outputs["Value"], inv_g.inputs[0]); nt.links.new(zone_gate_sock, inv_g.inputs[1])
        ao_med_z = nt.nodes.new("ShaderNodeMath"); ao_med_z.operation = "SUBTRACT"; ao_med_z.inputs[0].default_value = 1.0
        nt.links.new(inv_g.outputs["Value"], ao_med_z.inputs[1])
        ao_med_sock = ao_med_z.outputs["Value"]

    s1 =nt.nodes.new("ShaderNodeMath"); s1.operation = "SUBTRACT"; s1.inputs[1].default_value = 0.5
    nt.links.new(n1.outputs["Fac"], s1.inputs[0])
    d1 = nt.nodes.new("ShaderNodeMath"); d1.operation = "ABSOLUTE"
    nt.links.new(s1.outputs["Value"], d1.inputs[0])
    ao_mac = nt.nodes.new("ShaderNodeMapRange"); ao_mac.clamp = True
    ao_mac.inputs["From Min"].default_value = 0.0; ao_mac.inputs["From Max"].default_value = 0.06
    ao_mac.inputs["To Min"].default_value = 0.84; ao_mac.inputs["To Max"].default_value = 1.0
    nt.links.new(d1.outputs["Value"], ao_mac.inputs["Value"])

    ao_raw = nt.nodes.new("ShaderNodeMath"); ao_raw.operation = "MULTIPLY"
    nt.links.new(ao_med_sock, ao_raw.inputs[0]); nt.links.new(ao_mac.outputs["Result"], ao_raw.inputs[1])

    ao_fac = nt.nodes.new("ShaderNodeMath"); ao_fac.operation = "MULTIPLY"
    nt.links.new(wall_mask.outputs["Value"], ao_fac.inputs[0]); nt.links.new(m_lat.outputs["Result"], ao_fac.inputs[1])

    ao_mix = nt.nodes.new("ShaderNodeMix")
    ao_mix.data_type = "FLOAT"
    ao_mix.inputs[2].default_value = 1.0
    nt.links.new(ao_fac.outputs["Value"], ao_mix.inputs["Factor"])
    nt.links.new(ao_raw.outputs["Value"], ao_mix.inputs[3])
    return ao_mix.outputs[0]


def bake_nmo_and_mask(hp, ob_lod0, dims_m, folder: str, asset: str, kind: str, res: int = 4096):
    scene = configure_cycles_gpu(samples=1)
    cage = 0.035 if kind == "wide" else 0.025
    max_ray = 0.12

    # Hide all non-bake meshes (collider, occluders, LOD1..6) so Cycles rays never hit them
    hidden_state = {}
    for o in bpy.data.objects:
        if o not in (hp, ob_lod0) and o.type == "MESH":
            hidden_state[o] = o.hide_render
            o.hide_render = True

    # Wire seamless 3D high-frequency fracture bump & crack-AO graph on HP_Mat before baking
    hp_mat = hp.data.materials[0]
    hp_nt = hp_mat.node_tree
    hp_out = next(n for n in hp_nt.nodes if n.type == "OUTPUT_MATERIAL")
    hp_bsdf = next(n for n in hp_nt.nodes if n.type == "BSDF_PRINCIPLED")
    # Fine bedding notches only inside height zones (see wire_hp_fracture_bump_and_ao); macro benches stay everywhere.
    crev_ao_sock = wire_hp_fracture_bump_and_ao(hp_mat, cliff_h=(float(dims_m[2]) if NMO_ZONES else None))

    # Prepare LP bake target material
    lp_mat = bpy.data.materials.new(asset)
    lp_mat.use_nodes = True
    nt = lp_mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex_target = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_target
    ob_lod0.data.materials.clear()
    ob_lod0.data.materials.append(lp_mat)

    def select_hp_to_lp():
        bpy.ops.object.select_all(action="DESELECT")
        hp.select_set(True)
        ob_lod0.select_set(True)
        bpy.context.view_layer.objects.active = ob_lod0

    # 1. Bake 4K GlobalNMO Normal (geo + 3D high-frequency rock fracture bump, DirectX G = NEG_Y)
    img_nrm = make_bake_image("_bake_nrm", res, is_float=True)
    tex_target.image = img_nrm
    scene.cycles.samples = 1
    select_hp_to_lp()
    bpy.ops.object.bake(
        type="NORMAL",
        normal_space="TANGENT",
        normal_r="POS_X",
        normal_g="NEG_Y",
        normal_b="POS_Z",
        use_selected_to_active=True,
        cage_extrusion=cage,
        max_ray_distance=max_ray,
        margin=16,
    )
    nrm_arr = img_to_np(img_nrm, res)
    bpy.data.images.remove(img_nrm)
    # Clamp tangent vector radius <= 0.78 to avoid grazing normal inversion / specular specks
    _nx = nrm_arr[..., 0] * 2.0 - 1.0
    _ny = nrm_arr[..., 1] * 2.0 - 1.0
    _rad = np.hypot(_nx, _ny)
    _sc = np.minimum(1.0, 0.78 / np.maximum(_rad, 1e-6))
    nrm_arr[..., 0] = 0.5 + 0.5 * (_nx * _sc)
    nrm_arr[..., 1] = 0.5 + 0.5 * (_ny * _sc)
    log("  baked GlobalNMO normal (geo + 3D high-freq fracture bump, tangent clamped <=0.78)")

    # 2. Bake Deep Multi-scale Geometric AO + Fracture Crevice AO
    def bake_hp_emit(node_output, name, samples=1):
        img = make_bake_image(name, res, is_float=True)
        tex_target.image = img
        em = hp_nt.nodes.new("ShaderNodeEmission")
        hp_nt.links.new(node_output, em.inputs["Color"])
        hp_nt.links.new(em.outputs["Emission"], hp_out.inputs["Surface"])
        scene.cycles.samples = samples
        select_hp_to_lp()
        bpy.ops.object.bake(
            type="EMIT",
            use_selected_to_active=True,
            cage_extrusion=cage,
            max_ray_distance=max_ray,
            margin=16,
        )
        arr = img_to_np(img, res)
        bpy.data.images.remove(img)
        hp_nt.nodes.remove(em)
        hp_nt.links.new(hp_bsdf.outputs["BSDF"], hp_out.inputs["Surface"])
        return arr

    ao_node_mac = hp_nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node_mac.samples = 8
    ao_node_mac.only_local = True
    ao_node_mac.inputs["Distance"].default_value = 3.5
    ao_mac = bake_hp_emit(ao_node_mac.outputs["AO"], "_bake_ao_mac", samples=16)[..., 0]
    hp_nt.nodes.remove(ao_node_mac)

    ao_node_mic = hp_nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_node_mic.samples = 8
    ao_node_mic.only_local = True
    ao_node_mic.inputs["Distance"].default_value = 0.6
    ao_mic = bake_hp_emit(ao_node_mic.outputs["AO"], "_bake_ao_mic", samples=16)[..., 0]
    hp_nt.nodes.remove(ao_node_mic)

    crev_ao = bake_hp_emit(crev_ao_sock, "_bake_crev_ao", samples=1)[..., 0]
    ao_comb = (np.clip(0.70 * ao_mac + 0.30 * ao_mic, 0.0, 1.0) ** 1.45) * np.clip(crev_ao, 0.65, 1.0)
    log(f"  baked AO * fracture crevice AO (crev mean={crev_ao.mean():.3f})")

    # 3. Bake LP Geometry attributes (world Position + Normal.Z + valid UV mask) directly on LOD0
    geom_node = nt.nodes.new("ShaderNodeNewGeometry")
    em_lp = nt.nodes.new("ShaderNodeEmission")
    out_lp = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")

    nt.links.new(geom_node.outputs["Position"], em_lp.inputs["Color"])
    nt.links.new(em_lp.outputs["Emission"], out_lp.inputs["Surface"])
    img_pos = make_bake_image("_bake_pos", res, is_float=True)
    tex_target.image = img_pos
    bpy.ops.object.select_all(action="DESELECT")
    ob_lod0.select_set(True)
    bpy.context.view_layer.objects.active = ob_lod0
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    pos_arr = img_to_np(img_pos, res)
    bpy.data.images.remove(img_pos)

    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb_g = nt.nodes.new("ShaderNodeCombineColor")
    map_nz = nt.nodes.new("ShaderNodeMath")
    map_nz.operation = "MULTIPLY_ADD"
    map_nz.inputs[1].default_value = 0.5
    map_nz.inputs[2].default_value = 0.5
    nt.links.new(geom_node.outputs["Normal"], sep_n.inputs["Vector"])
    nt.links.new(sep_n.outputs["Z"], map_nz.inputs[0])
    nt.links.new(map_nz.outputs["Value"], comb_g.inputs["Red"])
    comb_g.inputs["Green"].default_value = 0.0
    comb_g.inputs["Blue"].default_value = 1.0
    nt.links.new(comb_g.outputs["Color"], em_lp.inputs["Color"])
    nt.links.new(em_lp.outputs["Emission"], out_lp.inputs["Surface"])

    img_geo = make_bake_image("_bake_geo", res, is_float=True)
    tex_target.image = img_geo
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    geo_arr = img_to_np(img_geo, res)
    bpy.data.images.remove(img_geo)

    # Restore clean LP material
    for n_rm in (geom_node, sep_n, comb_g, em_lp, map_nz):
        nt.nodes.remove(n_rm)
    nt.links.new(bsdf.outputs["BSDF"], out_lp.inputs["Surface"])

    valid = geo_arr[..., 2] > 0.5
    # Catch rare selected-to-active ray misses (zero/flat tangent normal) so they never produce black AO=0 dots
    ray_miss = valid & (nrm_arr[..., 2] < 0.15)
    valid_hit = valid & (~ray_miss)
    if ray_miss.any():
        rm_cnt = int(ray_miss.sum())
        rm_pct = rm_cnt / max(int(valid.sum()), 1) * 100.0
        log(f"  ray_miss: {rm_cnt} texels ({rm_pct:.4f}%) -> inpainted from valid neighbors")

    nz = geo_arr[..., 0] * 2.0 - 1.0

    # 4. Build clean 3D-world-space procedural geological MASK (NO Meshy albedo copy!)
    seed_val = int(hashlib.md5(asset.encode("utf-8")).hexdigest()[:8], 16) % 100000
    px_v = pos_arr[valid_hit, 0]
    py_v = pos_arr[valid_hit, 1]
    pz_v = pos_arr[valid_hit, 2]
    nz_v = nz[valid_hit]
    ao_v = ao_mac[valid_hit]

    warp = fbm3d(px_v * 0.045, py_v * 0.045, pz_v * 0.045, octaves=3, seed=seed_val + 1)
    n_broad = fbm3d(px_v * 0.075, py_v * 0.075, pz_v * 0.075, octaves=3, seed=seed_val + 2)
    n_med = fbm3d(px_v * 0.24, py_v * 0.24, pz_v * 0.24, octaves=3, seed=seed_val + 3)
    strata = 0.5 + 0.5 * np.sin((pz_v + warp * 2.2) * 0.85 + n_med * 1.4)

    # Layer 2 (R): Up-facing sandy ledges & slopes + warm sandy cliff foot
    w_foot_v = smoothstep(2.2, 0.0, pz_v) * smoothstep(0.18, 0.65, nz_v) * (0.55 + 0.45 * n_med) * 0.55
    w_sand_v = np.clip(
        np.maximum(
            smoothstep(0.52, 0.88, nz_v)
            * (0.45 + 0.55 * smoothstep(0.28, 0.72, n_med))
            * (0.65 + 0.35 * smoothstep(0.25, 0.75, n_broad)),
            w_foot_v,
        ),
        0.0,
        1.0,
    )

    # Layer 3 (G): Scree strictly inside deep geometric crevices
    w_crev_v = smoothstep(0.52, 0.14, ao_v) * (0.50 + 0.50 * smoothstep(0.25, 0.75, n_med)) * 0.65
    w_scree_v = np.clip(w_crev_v, 0.0, 1.0)

    # Layer 4 (B): Pale sandstone broad weathering + subtle strata
    w_pale_v = (
        smoothstep(0.45, 0.78, n_broad * 0.62 + strata * 0.38)
        * smoothstep(0.35, 0.72, ao_v)
        * smoothstep(-0.15, 0.55, nz_v)
        * 0.62
    )

    w_sand = np.zeros((res, res), dtype=np.float32)
    w_scree = np.zeros((res, res), dtype=np.float32)
    w_pale = np.zeros((res, res), dtype=np.float32)
    w_sand[valid_hit] = w_sand_v
    w_scree[valid_hit] = w_scree_v
    w_pale[valid_hit] = w_pale_v

    # Calibrate to clean DesertFortress-like dominance (Layer 1 RockPorous ~76-85%)
    w_sand = shape_gamma_max(w_sand, valid_hit, 0.11, 0.075)
    w_scree = shape_gamma_max(w_scree, valid_hit, 0.065, 0.045)
    w_pale = shape_gamma_max(w_pale, valid_hit, 0.13, 0.095)

    w_sum = w_sand + w_scree + w_pale
    over = w_sum > 0.92
    if over.any():
        scale_down = 0.92 / np.maximum(w_sum, 1e-6)
        w_sand[over] *= scale_down[over]
        w_scree[over] *= scale_down[over]
        w_pale[over] *= scale_down[over]

    # Restore hide_render flags
    for o, was_hidden in hidden_state.items():
        o.hide_render = was_hidden

    mask_rgb = np.stack([w_sand, w_scree, w_pale], axis=-1).astype(np.float32)
    mask_rgb[~valid_hit] = 0.0
    mask_rgb = dilate_rgb_or_rgba(mask_rgb, valid_hit, passes=16)

    nmo_rgba = np.stack([nrm_arr[..., 0], nrm_arr[..., 1], np.zeros_like(ao_comb), ao_comb], axis=-1).astype(np.float32)
    nmo_rgba[~valid_hit, 0] = 0.5
    nmo_rgba[~valid_hit, 1] = 0.5
    nmo_rgba[~valid_hit, 3] = 1.0
    nmo_rgba = dilate_rgb_or_rgba(nmo_rgba, valid_hit, passes=16)
    # Restore neutral gutter on outer non-UV texels beyond valid surface if needed, after inpainting ray_miss
    if ray_miss.any():
        log(f"  post-inpaint AO min (valid): {nmo_rgba[valid, 3].min():.4f}")

    mask_tif = os.path.join(folder, f"{asset}_MASK.tif")
    nmo_tif = os.path.join(folder, f"{asset}_NMO.tif")
    save_tiff_8bit(mask_rgb, mask_tif, has_alpha=False)
    save_tiff_8bit(nmo_rgba, nmo_tif, has_alpha=True)

    os.makedirs(SCRATCH_DIR, exist_ok=True)
    ao_npy = os.path.join(SCRATCH_DIR, f"{asset}_ao.npy")
    np.save(ao_npy, np.rint(np.clip(nmo_rgba[..., 3], 0.0, 1.0) * 255.0).astype(np.uint8))

    mean_rgb = [round(float(mask_rgb[valid_hit, c].mean()), 3) for c in range(3)]
    log(f"  AO (valid): mean={nmo_rgba[valid_hit, 3].mean():.3f} std={nmo_rgba[valid_hit, 3].std():.3f} min={nmo_rgba[valid, 3].min():.4f} top_mean={nmo_rgba[valid_hit & (nz > 0.7), 3].mean() if (valid_hit & (nz > 0.7)).any() else 0.0:.3f}")
    log(f"  MASK mean RGB (valid): {mean_rgb} | base_share~={round(1.0 - sum(mean_rgb), 3)}")
    return mask_tif, nmo_tif, ao_npy, mean_rgb


def read_tif_np(path: str):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def fade_wall_to_base_native(fbx_path: str, mask_tif: str, nmo_tif: str, width: float = 1.5):
    """Equivalent to _Tools/fade_wall_to_base.py without requiring Pillow."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    obj = next(o for o in bpy.data.objects if o.name.endswith("LOD0"))
    me, M = obj.data, obj.matrix_world
    pos = [M @ v.co for v in me.vertices]
    key = [tuple(round(c, 3) for c in p) for p in pos]
    at = dict(zip(key, pos))
    edges, top, wall = {}, set(), set()
    me.calc_loop_triangles()
    is_top = [me.materials[t.material_index].name.endswith("_terrain") for t in me.loop_triangles]
    for tri, t in zip(me.loop_triangles, is_top):
        ks = [key[v] for v in tri.vertices]
        (top if t else wall).update(ks)
        if not t:
            for i in range(3):
                edges.setdefault(ks[i], set()).add(ks[i - 1])
                edges.setdefault(ks[i - 1], set()).add(ks[i])
    dist = {k: 0.0 for k in top & wall}
    queue = [(0.0, k) for k in dist]
    heapq.heapify(queue)
    while queue:
        d, k = heapq.heappop(queue)
        if d > dist[k] or d > width * 2:
            continue
        for other in edges.get(k, ()):
            nd = d + (at[k] - at[other]).length
            if nd < dist.get(other, 1e9):
                dist[other] = nd
                heapq.heappush(queue, (nd, other))
    eff = {k: d * (1.0 + 0.45 * noise.noise(at[k] / 1.2)) for k, d in dist.items()}
    uv = me.uv_layers[0].data
    U = np.array([[uv[l].uv[:] for l in t.loops] for t in me.loop_triangles])
    D = np.array([[0.0 if top_face else eff.get(key[v], width * 10) for v in t.vertices]
                  for t, top_face in zip(me.loop_triangles, is_top)])

    # Note: Blender image.pixels is bottom-up (row 0 = bottom, y = uv.y * H), whereas PIL is top-down!
    mask = read_tif_np(mask_tif)[..., :3]
    nmo = read_tif_np(nmo_tif)
    H, W = mask.shape[:2]
    weight = np.zeros((H, W), np.float32)
    used = np.zeros((H, W), bool)

    for tri, dv in zip(U, D):
        p = np.stack([tri[:, 0] * W - 0.5, tri[:, 1] * H - 0.5], axis=1)
        x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), (W - 1, H - 1))
        if x1 < x0 or y1 < y0:
            continue
        (ax, ay), (bx, by), (cx, cy) = p
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        l1 = ((xs - ax) * (cy - ay) - (cx - ax) * (ys - ay)) / area
        l2 = ((bx - ax) * (ys - ay) - (xs - ax) * (by - ay)) / area
        l0 = 1.0 - l1 - l2
        inside = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
        used[ys[inside], xs[inside]] = True
        if dv.min() < width:
            t = np.clip((l0 * dv[0] + l1 * dv[1] + l2 * dv[2]) / width, 0.0, 1.0)
            w = (1.0 - t * t * (3.0 - 2.0 * t)).astype(np.float32)
            weight[ys[inside], xs[inside]] = np.maximum(weight[ys[inside], xs[inside]], w[inside])

    for _ in range(8):
        grown, filled = weight.copy(), used.copy()
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near_used = np.roll(used, step, axis)
            take = ~used & near_used
            grown[take] = np.maximum(grown[take], np.roll(weight, step, axis)[take])
            filled |= near_used
        weight, used = grown, filled

    w = weight[..., None]
    mask_new = mask * (1.0 - w)
    nmo_new = nmo.copy()
    nmo_new[..., :2] = nmo[..., :2] * (1.0 - w) + 0.5 * w
    nmo_new[..., 3] = nmo[..., 3] * (1.0 - weight) + 1.0 * weight
    save_tiff_8bit(mask_new, mask_tif, has_alpha=False)
    save_tiff_8bit(nmo_new, nmo_tif, has_alpha=True)
    log(f"  fade_wall_to_base: {(weight > 0.02).mean()*100:.1f}% touched, {(weight > 0.98).mean()*100:.1f}% faded")


def split_oversize_slots(fbx_path: str, limit: int = SLOT_TRI_LIMIT):
    """Re-import the finished FBX and split every material slot (per LOD) with more than `limit` triangles into
    spatially compact chunks that get their own materials ('<mat>_p2', '<mat>_p3', ...; terrain: '<asset>_p2_terrain').
    Keeps every XOB section below the 65535 triangle counter. Returns (extras, slot_tris):
      extras    {base material name: [extra material names]} (names shared by all LODs)
      slot_tris {lod object name: {material name: tris}}
    Nothing is rewritten when no slot is too large."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=fbx_path, colors_type="LINEAR")
    extras = {}
    slot_tris = {}
    changed = False
    mats = {}

    def get_mat(name):
        m = bpy.data.materials.get(name)
        return m if m is not None else bpy.data.materials.new(name)

    lods = sorted((o for o in bpy.data.objects if o.type == "MESH" and "_LOD" in o.name), key=lambda o: o.name)
    for ob in lods:
        me = ob.data
        nf = len(me.polygons)
        mi = np.empty(nf, dtype=np.int32)
        me.polygons.foreach_get("material_index", mi)
        cen = np.empty(nf * 3, dtype=np.float64)
        me.polygons.foreach_get("center", cen)
        cen = cen.reshape(-1, 3)
        base_mats = list(me.materials)
        for slot, mat in enumerate(base_mats):
            idx = np.flatnonzero(mi == slot)
            if len(idx) <= limit:
                continue
            k = int(math.ceil(len(idx) / float(limit)))
            ext = np.ptp(cen[idx, :2], axis=0)
            ax = int(np.argmax(ext))
            order = idx[np.argsort(cen[idx, ax], kind="stable")]
            chunks = np.array_split(order, k)
            for j, chunk in enumerate(chunks[1:], 2):
                if mat.name.endswith("_terrain"):
                    new_name = f"{mat.name[:-len('_terrain')]}_p{j}_terrain"
                else:
                    new_name = f"{mat.name}_p{j}"
                nm = get_mat(new_name)
                if new_name not in [m.name for m in me.materials]:
                    me.materials.append(nm)
                mi[chunk] = [m.name for m in me.materials].index(new_name)
                lst = extras.setdefault(mat.name, [])
                if new_name not in lst:
                    lst.append(new_name)
            changed = True
        me.polygons.foreach_set("material_index", mi)
        me.update()
        cnt = {}
        for s, m in enumerate(me.materials):
            cnt[m.name] = int((mi == s).sum())
        slot_tris[ob.name] = cnt
    for base in extras:
        extras[base].sort(key=lambda n: int(re.search(r"_p(\d+)", n).group(1)))
    if changed:
        bpy.ops.export_scene.fbx(
            filepath=fbx_path, use_selection=False, object_types={"MESH"}, apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE", axis_forward="-Z", axis_up="Y", use_mesh_modifiers=False,
            mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False, path_mode="AUTO",
            use_custom_props=True, colors_type="LINEAR")
        log(f"  split_oversize_slots: extras={extras}")
    for n, c in slot_tris.items():
        log(f"  slot tris {n}: {c}")
    return extras, slot_tris


def meta_simple(guid_str: str, res_path: str, cls_name: str, extra_pc: str = "") -> str:
    lines = ["MetaFileClass {", f' Name "{{{guid_str}}}{res_path}"', " Configurations {"]
    for c in CONFIGS:
        if c == "PC":
            lines.append(f"  {cls_name} PC {{")
            if extra_pc:
                lines.append(extra_pc)
            lines.append("  }")
        else:
            lines.append(f"  {cls_name} {c} : PC {{")
            lines.append("  }")
    lines += [" }", "}", ""]
    return "\n".join(lines)


def tex_meta_text(guid_str: str, res_path: str, conf_type: str) -> str:
    # TextureMask.conf or TextureNType.conf across all 7 configs
    conf_guids = {
        "TextureMask.conf": {
            "PC": "2231C67ACC4BB0AC", "XBOX_ONE": "3B78A666261DD8B4", "XBOX_SERIES": "9A79E1F659B378E7",
            "PS4": "5CB64ED6EEBDE368", "PS5": "64796311C22F7B3C", "HEADLESS": "0B025DFAF55852CD",
        },
        "TextureNType.conf": {
            "PC": "A968DA7F9A1E3A3E", "XBOX_ONE": "7F6A4D372443A88D", "XBOX_SERIES": "065D289C7FF8B20D",
            "PS4": "29DF4A6CBBABE916", "PS5": "DED3C8CA8494EA99", "HEADLESS": "AFD658E4D0EB5FBC",
        },
    }[conf_type]
    lines = ["MetaFileClass {", f' Name "{{{guid_str}}}{res_path}"', " Configurations {"]
    for c in CONFIGS:
        if c == "Xbox":
            lines.append("  TIFFResourceClass Xbox : PC {")
        else:
            lines.append(f'  TIFFResourceClass {c} : "{{{conf_guids[c]}}}Configs/System/ResourceTypes/{c}/{conf_type}" {{')
        lines.append("  }")
    lines += [" }", "}", ""]
    return "\n".join(lines)


def slot_list(asset: str, has_terrain: bool, extras: dict = None):
    """[(source material name, 'rock'|'terr')] for the base slots plus the extra slots made by split_oversize_slots()."""
    extras = extras or {}
    out = [(asset, "rock")] + [(n, "rock") for n in extras.get(asset, [])]
    if has_terrain:
        out += [(asset + "_terrain", "terr")] + [(n, "terr") for n in extras.get(asset + "_terrain", [])]
    return out


def xob_meta_text(asset: str, has_terrain: bool, mat_refs: dict, extras: dict = None) -> str:
    xob_g = guid(f"{asset}.xob")
    rel = f"Prefabs/Rocks/Cliffs/{asset}/{asset}.xob"
    assigns = []
    for n, (src, kind_) in enumerate(slot_list(asset, has_terrain, extras), 1):
        assigns.append(
            f'    MaterialAssignClass "{{{guid(asset + ".xob.ma" + str(n))}}}" {{\n'
            f'     SourceMaterial "{src}"\n'
            f'     AssignedMaterial "{mat_refs["red"] if kind_ == "rock" else mat_refs["red_terr"]}"\n'
            f'    }}'
        )
    assign_block = "\n".join(assigns)
    txo_confs = {
        "PC": "0877E7C4BB2B2C9A", "XBOX_ONE": "9D5B6207F7628CE2", "XBOX_SERIES": "DD9F02115C764647",
        "PS4": "53EC476BC921D99A", "PS5": "F62AA8E7B8EA9D26", "HEADLESS": "3A5B3356978039E8",
    }
    return f"""MetaFileClass {{
 Name "{{{xob_g}}}{rel}"
 Configurations {{
  FBXResourceClass PC {{
   MaterialAssigns {{
{assign_block}
   }}
   MeshParams {{
    MeshParam {asset} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UTM_{asset} {{
     LayerPreset "RockFireView"
     SurfaceProperties {{
      "{{78A2340C9A594A54}}Prefabs/Rocks/_Shared/Rock_Hard.gamemat"
     }}
     Mass 0
     Margin 0
    }}
   }}
   Common TXOCommonClass "{{{guid(asset + ".txo.PC")}}}" : "{{{txo_confs['PC']}}}Configs/System/ResourceTypes/PC/MeshObjectCommon.conf" {{
   }}
   ApplicationVendor "Blender Foundation"
   ApplicationName "Blender (stable FBX IO)"
   ApplicationVersion "5.2.2 LTS"
  }}
  FBXResourceClass XBOX_ONE : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.XBOX_ONE")}}}" : "{{{txo_confs['XBOX_ONE']}}}Configs/System/ResourceTypes/XBOX_ONE/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass XBOX_SERIES : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.XBOX_SERIES")}}}" : "{{{txo_confs['XBOX_SERIES']}}}Configs/System/ResourceTypes/XBOX_SERIES/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS4 : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.PS4")}}}" : "{{{txo_confs['PS4']}}}Configs/System/ResourceTypes/PS4/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass PS5 : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.PS5")}}}" : "{{{txo_confs['PS5']}}}Configs/System/ResourceTypes/PS5/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass HEADLESS : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.HEADLESS")}}}" : "{{{txo_confs['HEADLESS']}}}Configs/System/ResourceTypes/HEADLESS/MeshObjectCommon.conf" {{
   }}
  }}
  FBXResourceClass Xbox : PC {{
   Common TXOCommonClass "{{{guid(asset + ".txo.Xbox")}}}" {{
   }}
  }}
 }}
}}
"""


def write_enfusion_assets(spec, uv_m, mask_mean_rgb, dims_m, lod_reports, col_report, occ_reports, occ_grid, has_terrain,
                          extras=None, slot_tris=None):
    asset = spec["asset"]
    prefab_base = spec["prefab_base"]
    folder = os.path.join(CLIFFS_DIR, asset)
    data_dir = os.path.join(folder, "Data")
    os.makedirs(data_dir, exist_ok=True)

    rel_dir = f"Prefabs/Rocks/Cliffs/{asset}"
    mask_ref = f"{{{guid(asset + '_MASK')}}}{rel_dir}/{asset}_MASK.edds"
    nmo_ref = f"{{{guid(asset + '_NMO')}}}{rel_dir}/{asset}_NMO.edds"

    # Write texture .edds.meta
    with open(os.path.join(folder, f"{asset}_MASK.edds.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(tex_meta_text(guid(asset + "_MASK"), f"{rel_dir}/{asset}_MASK.edds", "TextureMask.conf"))
    with open(os.path.join(folder, f"{asset}_NMO.edds.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(tex_meta_text(guid(asset + "_NMO"), f"{rel_dir}/{asset}_NMO.edds", "TextureNType.conf"))

    m_per_uv = uv_m["m_per_uv_unit"]
    default_tilings = [round(m_per_uv / r, 1) for r in REPEATS]
    # user-tuned look (Cliff_DesertMonolith): layer tilings = default x TONE_TILING
    tilings = [round(t * f, 1) for t, f in zip(default_tilings, TONE_TILING)]
    t1, t2, t3, t4 = tilings
    t_terr = round(m_per_uv / 1.5, 1)

    # Write 3 rock .emat + .emat.meta
    red_emat = f"""MatPBRMulti {{
 SurfaceProperties "{{78A2340C9A594A54}}Prefabs/Rocks/_Shared/Rock_Hard.gamemat"
 MaskMap "{mask_ref}"
 GlobalNMOMap "{nmo_ref}"
 GlobalLayerGlobalAO 0.6
 Color_1 0.72 0.58 0.60 1
 BCR_1 "{LAYERS['CliffBlocks_BCR']}"
 NMO_1 "{LAYERS['CliffBlocks_NMO']}"
 DetNormal_1 0.5
 UVTransform_1 MatUVTransform {{
  TilingU {t1}
  TilingV {t1}
 }}
 Enabled_2 1
 Color_2 0.90 0.80 0.70 1
 BCR_2 "{LAYERS['Sand_BCR']}"
 NMO_2 "{LAYERS['Sand_NMO']}"
 Mask_2 "{LAYERS['Sand_DETAIL']}"
 MaskSharpness_2 0.75
 DetNormal_2 1.15
 UVTransform_2 MatUVTransform {{
  TilingU {t2}
  TilingV {t2}
 }}
 Enabled_3 1
 Color_3 0.38 0.30 0.31 1
 BCR_3 "{LAYERS['Scree_BCR']}"
 NMO_3 "{LAYERS['Scree_NMO']}"
 Mask_3 "{LAYERS['Scree_DETAIL']}"
 MaskSharpness_3 0.75
 DetNormal_3 1.25
 UVTransform_3 MatUVTransform {{
  TilingU {t3}
  TilingV {t3}
 }}
 Enabled_4 1
 Color_4 0.86 0.82 0.76 1
 BCR_4 "{LAYERS['SandstonePale_BCR']}"
 NMO_4 "{LAYERS['SandstonePale_NMO']}"
 Mask_4 "{LAYERS['SandstonePale_DETAIL']}"
 MaskSharpness_4 0.65
 DetNormal_4 1.15
 UVTransform_4 MatUVTransform {{
  TilingU {t4}
  TilingV {t4}
  Rotation 90
 }}
}}
"""
    sand_emat = f"""MatPBRMulti {{
 Color 0.385 0.225 0.172 1
 SurfaceProperties "{{78A2340C9A594A54}}Prefabs/Rocks/_Shared/Rock_Hard.gamemat"
 MaskMap "{mask_ref}"
 GlobalNMOMap "{nmo_ref}"
 GlobalLayerGlobalAO 1.2
 BCR_1 "{LAYERS['CliffBlocksCream_BCR']}"
 NMO_1 "{LAYERS['CliffBlocks_NMO']}"
 DetNormal_1 0.5
 UVTransform_1 MatUVTransform {{
  TilingU {t1}
  TilingV {t1}
 }}
 Enabled_2 1
 BCR_2 "{LAYERS['SandCream_BCR']}"
 NMO_2 "{LAYERS['Sand_NMO']}"
 Mask_2 "{LAYERS['Sand_DETAIL']}"
 MaskSharpness_2 0.75
 DetNormal_2 1.15
 UVTransform_2 MatUVTransform {{
  TilingU {t2}
  TilingV {t2}
 }}
 Enabled_3 1
 BCR_3 "{LAYERS['ScreeCream_BCR']}"
 NMO_3 "{LAYERS['Scree_NMO']}"
 Mask_3 "{LAYERS['Scree_DETAIL']}"
 MaskSharpness_3 0.75
 DetNormal_3 1.25
 UVTransform_3 MatUVTransform {{
  TilingU {t3}
  TilingV {t3}
 }}
 Enabled_4 1
 BCR_4 "{LAYERS['SandstonePaleCream_BCR']}"
 NMO_4 "{LAYERS['SandstonePale_NMO']}"
 Mask_4 "{LAYERS['SandstonePale_DETAIL']}"
 MaskSharpness_4 0.65
 DetNormal_4 1.15
 UVTransform_4 MatUVTransform {{
  TilingU {t4}
  TilingV {t4}
  Rotation 90
 }}
}}
"""
    sand_ref = f"{{{guid(asset + '_Sandstone.emat')}}}{rel_dir}/Data/{asset}_Sandstone.emat"
    grey_emat = f'MatPBRMulti : "{sand_ref}" {{\n Color 0.205 0.138 0.115 1\n}}\n'

    mat_files = [
        (f"{asset}.emat", guid(asset + ".emat"), red_emat),
        (f"{asset}_Sandstone.emat", guid(asset + "_Sandstone.emat"), sand_emat),
        (f"{asset}_SandstoneGrey.emat", guid(asset + "_SandstoneGrey.emat"), grey_emat),
    ]

    mat_refs = {
        "red": f"{{{guid(asset + '.emat')}}}{rel_dir}/Data/{asset}.emat",
        "sand": sand_ref,
        "grey": f"{{{guid(asset + '_SandstoneGrey.emat')}}}{rel_dir}/Data/{asset}_SandstoneGrey.emat",
    }

    if has_terrain:
        terr_red = f"""MatTerrainObject : "{{003244BB00581E06}}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {{
 Color 0.72 0.58 0.60 1
 BCRMap "{LAYERS['RockPorous_BCR']}"
 NMOMap "{LAYERS['RockPorous_NMO']}"
 GlobalMapsUVTransform MatUVTransform {{
  TilingU {t_terr}
  TilingV {t_terr}
 }}
 ClutterThresholdAngle 20
 UseOnTerrainHeightmapShadows 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
}}
"""
        terr_sand = f"""MatTerrainObject : "{{003244BB00581E06}}Common/Materials/default_MatTerrainObj_TerrShadows.emat" {{
 Color 0.385 0.225 0.172 1
 BCRMap "{LAYERS['RockPorousCream_BCR']}"
 NMOMap "{LAYERS['RockPorous_NMO']}"
 GlobalMapsUVTransform MatUVTransform {{
  TilingU {t_terr}
  TilingV {t_terr}
 }}
 ClutterThresholdAngle 20
 UseOnTerrainHeightmapShadows 0
 MaterialBlendUseVertexColor R
 MaterialBlendUseTerrainDistance 0
}}
"""
        terr_sand_ref = f"{{{guid(asset + '_Sandstone_terrain.emat')}}}{rel_dir}/Data/{asset}_Sandstone_terrain.emat"
        terr_grey = f'MatTerrainObject : "{terr_sand_ref}" {{\n Color 0.205 0.138 0.115 1\n}}\n'
        mat_files += [
            (f"{asset}_terrain.emat", guid(asset + "_terrain.emat"), terr_red),
            (f"{asset}_Sandstone_terrain.emat", guid(asset + "_Sandstone_terrain.emat"), terr_sand),
            (f"{asset}_Sandstone_terrainGrey.emat", guid(asset + "_Sandstone_terrainGrey.emat"), terr_grey),
        ]
        mat_refs["red_terr"] = f"{{{guid(asset + '_terrain.emat')}}}{rel_dir}/Data/{asset}_terrain.emat"
        mat_refs["sand_terr"] = terr_sand_ref
        mat_refs["grey_terr"] = f"{{{guid(asset + '_Sandstone_terrainGrey.emat')}}}{rel_dir}/Data/{asset}_Sandstone_terrainGrey.emat"

    for fname, g, txt in mat_files:
        with open(os.path.join(data_dir, fname), "w", newline="\n", encoding="utf-8") as f:
            f.write(txt)
        with open(os.path.join(data_dir, fname + ".meta"), "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_simple(g, f"{rel_dir}/Data/{fname}", "EMATResourceClass"))

    # Write .xob.meta
    with open(os.path.join(folder, f"{asset}.xob.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(xob_meta_text(asset, has_terrain, mat_refs, extras))

    # Write .et prefabs + .et.meta
    xob_ref = f"{{{guid(asset + '.xob')}}}{rel_dir}/{asset}.xob"
    lod_factors = spec.get("lod_factors") or ("24 21 18 15 12 9 1" if spec["kind"] == "wide" else "24 21 18 15 12 9 1")
    mesh_comp_guid = guid(asset + ".et.mesh")
    rb_comp_guid = guid(asset + ".et.rb")

    def make_standalone_et(variant_key: str, mat_key: str, terr_key: str = None):
        mat_block = ""
        if variant_key not in ("", "red"):
            assigns = []
            for n, (src, kind_) in enumerate(slot_list(asset, has_terrain and bool(terr_key), extras), 1):
                assigns.append(
                    f'    MaterialAssignClass "{{{guid(asset + variant_key + ".ma" + str(n))}}}" {{\n'
                    f'     SourceMaterial "{src}"\n'
                    f'     AssignedMaterial "{mat_refs[mat_key if kind_ == "rock" else terr_key]}"\n'
                    f'    }}'
                )
            mat_block = "   Materials {\n" + "\n".join(assigns) + "\n   }\n"
        return (
            f'GenericEntity {{\n'
            f' ID "{guid(asset + variant_key + ".ent")}"\n'
            f' components {{\n'
            f'  MeshObject "{{{mesh_comp_guid}}}" {{\n'
            f'   Object "{xob_ref}"\n'
            f'{mat_block}'
            f'   LODFactors {{\n'
            f'    {lod_factors}\n'
            f'   }}\n'
            f'  }}\n'
            f'  RigidBody "{{{rb_comp_guid}}}" {{\n'
            f'   LayerPreset "BuildingFireView"\n'
            f'   SimState Collision\n'
            f'   ModelGeometry 1\n'
            f'  }}\n'
            f' }}\n'
            f'}}\n'
        )

    def make_child_et(parent_ref: str, variant_key: str, mat_key: str):
        assigns = "\n".join(
            f'    MaterialAssignClass "{{{guid(asset + variant_key + ".ma" + str(n))}}}" {{\n'
            f'     SourceMaterial "{src}"\n'
            f'     AssignedMaterial "{mat_refs[mat_key]}"\n'
            f'    }}'
            for n, (src, _k) in enumerate(slot_list(asset, False, extras), 1))
        return (
            f'GenericEntity : "{parent_ref}" {{\n'
            f' ID "{guid(asset + variant_key + ".ent")}"\n'
            f' components {{\n'
            f'  MeshObject "{{{mesh_comp_guid}}}" {{\n'
            f'   Materials {{\n'
            f'{assigns}\n'
            f'   }}\n'
            f'  }}\n'
            f' }}\n'
            f'}}\n'
        )

    red_et_name = f"{prefab_base}.et"
    sand_et_name = f"{prefab_base}_Sandstone.et"
    grey_et_name = f"{prefab_base}_SandstoneGrey.et"
    red_et_ref = f"{{{guid(red_et_name)}}}Prefabs/Rocks/Cliffs/{red_et_name}"

    with open(os.path.join(CLIFFS_DIR, red_et_name), "w", newline="\n", encoding="utf-8") as f:
        f.write(make_standalone_et("", "red"))
    if has_terrain:
        with open(os.path.join(CLIFFS_DIR, sand_et_name), "w", newline="\n", encoding="utf-8") as f:
            f.write(make_standalone_et("_Sandstone", "sand", "sand_terr"))
        with open(os.path.join(CLIFFS_DIR, grey_et_name), "w", newline="\n", encoding="utf-8") as f:
            f.write(make_standalone_et("_SandstoneGrey", "grey", "grey_terr"))
    else:
        with open(os.path.join(CLIFFS_DIR, sand_et_name), "w", newline="\n", encoding="utf-8") as f:
            f.write(make_child_et(red_et_ref, "_Sandstone", "sand"))
        with open(os.path.join(CLIFFS_DIR, grey_et_name), "w", newline="\n", encoding="utf-8") as f:
            f.write(make_child_et(red_et_ref, "_SandstoneGrey", "grey"))

    for et_name in (red_et_name, sand_et_name, grey_et_name):
        with open(os.path.join(CLIFFS_DIR, et_name + ".meta"), "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_simple(guid(et_name), f"Prefabs/Rocks/Cliffs/{et_name}", "EntityTemplateResourceClass"))

    # Write _report.json
    layer_names = ("CliffLayer_CliffBlocks", "CliffLayer_Sand", "CliffLayer_Scree", "CliffLayer_SandstonePale")
    emat_rep = []
    for slot, (lname, rep_m, til) in enumerate(zip(layer_names, REPEATS, tilings), 1):
        emat_rep.append({
            "slot": slot,
            "layer": lname,
            "repeat_m": rep_m,
            "TilingU": til,
            "TilingV": til,
            "Rotation": 90 if slot == 4 else 0,
            "texel_px_per_m_4k": round(4096.0 / rep_m, 1),
        })
    report = {
        "asset": asset,
        "size_m": spec["target_m"],
        "uv": uv_m,
        "textures": {
            "MASK": {"file": f"{asset}_MASK.tif", "size": 4096},
            "NMO": {"file": f"{asset}_NMO.tif", "size": 4096},
        },
        "mask_mean_rgb": mask_mean_rgb,
        "dimensions_m": [round(float(x), 2) for x in dims_m],
        "surface_m2": uv_m["surface_m2"],
        "m_per_uv_unit": m_per_uv,
        "mask_px_per_m": uv_m["mask4096_px_per_m"],
        "global_nmo": True,
        "has_terrain_slot": has_terrain,
        "emat": emat_rep,
        "emat_default_tilings": default_tilings,
        "emat_tone_factors": list(TONE_TILING),
        "extra_material_slots": extras or {},
        "slot_tris_per_lod": slot_tris or {},
        "lods": lod_reports,
        "collider": col_report,
        "occluder_grid": occ_grid,
        "occluders": occ_reports,
        "fbx": f"{asset}.fbx",
    }
    with open(os.path.join(folder, f"{asset}_report.json"), "w", newline="\n", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    log(f"  wrote Enfusion files ({'with terrain slot' if has_terrain else 'rock only'})")


def prune_top_stones_et(prefab_base: str, max_count: int = 45):
    """Keep only the max_count largest debris children identically across Red/Sandstone/SandstoneGrey."""
    suffixes = ("", "_Sandstone", "_SandstoneGrey")
    block_re = re.compile(
        r'  GenericEntity : "\{[0-9A-F]{16}\}Prefabs/Rocks/Debris/[^"]+" \{\n'
        r'   ID "[0-9A-F]{16}"\n'
        r'(?:   components \{\n(?:    [^\n]*\n)*?   \}\n)?'
        r'   coords ([^\n]+)\n'
        r'   angles [^\n]+\n'
        r'   scale ([0-9.]+)\n'
        r'  \}'
    )
    parsed = {}
    for suf in suffixes:
        p = os.path.join(CLIFFS_DIR, f"{prefab_base}{suf}.et")
        raw = open(p, "rb").read().decode("utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        norm = raw.replace("\r\n", "\n")
        start = norm.find("\n {\n")
        if start < 0:
            return
        header = norm[:start]
        child_sec = norm[start + len("\n {\n"):].rstrip()
        assert child_sec.endswith("\n }\n}"), f"{prefab_base}{suf}.et: unexpected tail"
        inner = child_sec[:-len("\n }\n}")]
        blocks = [(m.group(0), m.group(1), float(m.group(2))) for m in block_re.finditer(inner)]
        parsed[suf] = (p, nl, header, blocks)

    n = len(parsed[""][3])
    if n <= max_count:
        return
    ranked = sorted(range(n), key=lambda i: (-parsed[""][3][i][2], i))
    keep = sorted(ranked[:max_count])
    for suf in suffixes:
        p, nl, header, blocks = parsed[suf]
        selected = "\n".join(blocks[i][0] for i in keep)
        out_txt = f"{header}\n {{\n{selected}\n }}\n}}\n".replace("\n", nl).encode("utf-8")
        with open(p, "wb") as f:
            f.write(out_txt)
    log(f"  pruned top stones: {n} -> {len(keep)}")


def orient_like_hp(ob_lod0, hp, samples: int = 3000):
    """Make LOD0 face outward (absolute test, see ensure_outward) and confirm it agrees with the HP. Never flips on the HP
    comparison alone: the HP is oriented by the same test in prepare_hp_mesh, so a disagreement means a real problem."""
    ensure_outward(ob_lod0)
    me = ob_lod0.data
    if not me.polygons:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(hp, dg)
    rng = np.random.default_rng(7)
    idx = rng.choice(len(me.polygons), min(samples, len(me.polygons)), replace=False)
    mw = ob_lod0.matrix_world
    mw3 = mw.to_3x3()
    dots = []
    for i in idx:
        p = me.polygons[int(i)]
        hit = bvh.find_nearest(mw @ p.center)
        if hit[0] is None:
            continue
        dots.append((mw3 @ p.normal).normalized().dot(hit[1]))
    mean = float(np.mean(dots)) if dots else 1.0
    if mean < 0.5:
        raise RuntimeError(f"{ob_lod0.name}: LOD0 normals disagree with the HP (mean dot {mean:.3f}); the bake would be empty")
    log(f"  LOD0 orientation matches HP (mean dot {mean:.3f})")


def process_spec(spec, rebake_existing: bool = False):
    t0 = time.time()
    asset = spec["asset"]
    folder = os.path.join(CLIFFS_DIR, asset)
    os.makedirs(folder, exist_ok=True)
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    fbx_path = os.path.join(folder, f"{asset}.fbx")
    rep_path = os.path.join(folder, f"{asset}_report.json")
    hp_blend = os.path.join(SCRATCH_DIR, f"{asset}_hp_clean.blend")

    if rebake_existing and os.path.exists(fbx_path) and os.path.exists(rep_path):
        log(f"=== REBAKE {asset} ===")
        rep = json.load(open(rep_path, encoding="utf-8"))
        uv_m = rep["uv"]
        lod_reports = rep["lods"]
        col_report = rep["collider"]
        occ_reports = rep["occluders"]
        occ_grid = rep["occluder_grid"]
        clear_scene()
        hp, dims_m = prepare_hp_mesh(spec)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        ob_lod0 = bpy.data.objects[f"{asset}_LOD0"]
    else:
        log(f"=== START {asset} ===")
        clear_scene()

        hp, dims_m = prepare_hp_mesh(spec)
        bpy.data.libraries.write(hp_blend, {hp})

        # Duplicate HP -> LOD0 and decimate
        me_lod0 = hp.data.copy()
        me_lod0.name = f"{asset}_LOD0"
        ob_lod0 = bpy.data.objects.new(f"{asset}_LOD0", me_lod0)
        bpy.context.scene.collection.objects.link(ob_lod0)
        decimate_mesh(ob_lod0, spec["lod0_tris"], delimit_uv=False)

        bm = bmesh.new()
        bm.from_mesh(ob_lod0.data)
        keep_largest_component(bm)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(ob_lod0.data)
        bm.free()
        for p in ob_lod0.data.polygons:
            p.use_smooth = True
        ob_lod0.data.update()

        orient_like_hp(ob_lod0, hp)
        self_ix = count_self_intersections(ob_lod0.data)
        log(f"  LOD0 self_ix={self_ix}")
        if self_ix > 25:
            self_ix = relax_self_intersections(ob_lod0.data)
            log(f"  LOD0 self_ix after local relax={self_ix}")
        if self_ix > 25:
            log(f"  WARNING: {asset} LOD0 self_ix={self_ix} > 25, rebuilding with amp_scale=0.55")
            bpy.data.objects.remove(ob_lod0, do_unlink=True)
            bpy.data.objects.remove(hp, do_unlink=True)
            hp, dims_m = prepare_hp_mesh(spec, amp_scale=0.55)
            bpy.data.libraries.write(hp_blend, {hp})
            me_lod0 = hp.data.copy()
            me_lod0.name = f"{asset}_LOD0"
            ob_lod0 = bpy.data.objects.new(f"{asset}_LOD0", me_lod0)
            bpy.context.scene.collection.objects.link(ob_lod0)
            decimate_mesh(ob_lod0, spec["lod0_tris"], delimit_uv=False)
            bm = bmesh.new()
            bm.from_mesh(ob_lod0.data)
            keep_largest_component(bm)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            bm.to_mesh(ob_lod0.data)
            bm.free()
            for p in ob_lod0.data.polygons:
                p.use_smooth = True
            ob_lod0.data.update()
            orient_like_hp(ob_lod0, hp)
            self_ix = count_self_intersections(ob_lod0.data)
            log(f"  LOD0 fallback self_ix={self_ix}")
            if self_ix > 25:
                raise RuntimeError(f"{asset} LOD0 has {self_ix} self-intersections (> 25) even at amp_scale=0.55!")

        # Clean single fold-aligned conformal UVMap on LOD0
        uv_m = unwrap_lod0_fold_conformal(ob_lod0, **spec.get("uv_cfg", {}))

        # Build Collider & Occluders & LOD1..LOD6
        ob_col, col_report = build_collider(ob_lod0, asset, spec["utm_tris"])
        occ_objs, occ_reports, occ_grid = build_occluders(ob_lod0, asset, voxel_m=0.5)
        lods, lod_reports = build_lods(ob_lod0, asset)

        # Remove HP before FBX export and assign shared material <Asset> to all LODs
        bpy.data.objects.remove(hp, do_unlink=True)
        mat = bpy.data.materials.new(asset)
        for o in lods:
            o.data.materials.clear()
            o.data.materials.append(mat)

        # Export FBX BEFORE baking so tangent space & UV islands are cleanly serialized
        bpy.ops.object.select_all(action="DESELECT")
        for o in lods + [ob_col] + occ_objs:
            o.select_set(True)
        bpy.ops.export_scene.fbx(
            filepath=fbx_path,
            use_selection=True,
            object_types={"MESH"},
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Z",
            axis_up="Y",
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
            path_mode="AUTO",
            use_custom_props=True,
            colors_type="LINEAR",
        )

        # Re-import cached clean HP + clean exported FBX into fresh scene before 4K baking
        clear_scene()
        with bpy.data.libraries.load(hp_blend, link=False) as (data_from, data_to):
            data_to.objects = ["HP_Source"]
        hp = bpy.data.objects["HP_Source"]
        bpy.context.scene.collection.objects.link(hp)
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        ob_lod0 = bpy.data.objects[f"{asset}_LOD0"]

    # Bake 4K pure geometric NMO and 3D-world-space geological MASK on clean re-imported FBX
    mask_tif, nmo_tif, ao_npy, mask_mean_rgb = bake_nmo_and_mask(
        hp, ob_lod0, dims_m, folder, asset, spec["kind"], res=4096
    )
    if os.path.exists(hp_blend):
        try:
            os.remove(hp_blend)
        except OSError:
            pass

    # Try split_terrain_slot.py -> fix_terrain_fade.py -> fade_wall_to_base_native
    terr_fbx = os.path.join(SCRATCH_DIR, f"{asset}_terr.fbx")
    env = os.environ.copy()
    env["NMO"] = ao_npy
    res_split = subprocess.run(
        [BLENDER_EXE, "--factory-startup", "-b", "-P", os.path.join(TOOLS_DIR, "split_terrain_slot.py"), "--", fbx_path, terr_fbx],
        env=env, capture_output=True, text=True
    )
    has_terrain = (res_split.returncode == 0)
    if has_terrain:
        log(f"  split_terrain_slot: OK")
        subprocess.run(
            [BLENDER_EXE, "--factory-startup", "-b", "-P", os.path.join(TOOLS_DIR, "fix_terrain_fade.py"), "--", terr_fbx, fbx_path, "1.5"],
            check=True, capture_output=True, text=True
        )
        fade_wall_to_base_native(fbx_path, mask_tif, nmo_tif, width=1.5)
    elif res_split.returncode == 3:
        log(f"  split_terrain_slot: NOSEL (no flat top -> rock-only asset)")
    else:
        raise RuntimeError(f"split_terrain_slot failed ({res_split.returncode}):\n{res_split.stdout}\n{res_split.stderr}")

    extras, slot_tris = {}, {}
    if spec.get("split_slots", True):
        extras, slot_tris = split_oversize_slots(fbx_path, SLOT_TRI_LIMIT)

    write_enfusion_assets(spec, uv_m, mask_mean_rgb, dims_m, lod_reports, col_report, occ_reports, occ_grid, has_terrain,
                          extras=extras, slot_tris=slot_tris)

    if has_terrain:
        prefab_base = spec["prefab_base"]
        subprocess.run(
            [
                BLENDER_EXE, "-b", "--factory-startup", "-P", os.path.join(TOOLS_DIR, "scatter_top_stones.py"), "--",
                asset, "auto",
                f"{prefab_base}.et=",
                f"{prefab_base}_Sandstone.et=_Sandstone",
                f"{prefab_base}_SandstoneGrey.et=_SandstoneGrey",
            ],
            check=True, capture_output=True, text=True
        )
        prune_top_stones_et(prefab_base, max_count=45)
        log(f"  scatter_top_stones: OK")

    log(f"=== DONE {asset} in {time.time()-t0:.1f}s ===")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Comma-separated asset names to process")
    ap.add_argument("--rebake-existing", action="store_true", help="Rebake MASK/NMO onto existing FBX if present")
    args = ap.parse_args(argv)

    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
    todo = [s for s in SPECS if only_set is None or s["asset"] in only_set]
    if not todo:
        raise SystemExit(f"No specs matched --only {args.only}")

    for s in todo:
        process_spec(s, rebake_existing=args.rebake_existing)
    log("ALL_SPECS_DONE")


if __name__ == "__main__":
    main()
