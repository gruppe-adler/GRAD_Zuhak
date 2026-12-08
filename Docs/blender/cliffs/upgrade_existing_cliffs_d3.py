"""Non-destructive D3 upgrade for the 27 existing cliffs in Prefabs/Rocks/Cliffs/.

Upgrades:
  - 23 existing single-UV cliffs:
      1. Backs up original <Cliff>_NMO.tif once to brain scratch (idempotent across re-runs).
      2. Self-bakes seamless 3D high-frequency rock fracture delta normal + crevice AO onto LOD0,
         attenuates along any 1.5 m *_terrain border, RNM-combines onto backup NMO, clamps tangent
         radius <= 0.78, dilates across UV seams, and writes updated 4K <Cliff>_NMO.tif.
      3. Updates standalone rock MatPBRMulti .emat files to CliffLayer_CliffBlocks (1.5 m repeat),
         detail masks, and D3 relief parameters (leaves *_terrain*.emat and inheriting *_SandstoneGrey
         .emat files, .fbx, .xob, .et, and _MASK.tif untouched).
  - 4 procedural Cliff_Sandstone_* cliffs (UV0=world-box 10m/UV, UV1=UVMask):
      Material-only D1 upgrade (adds UVSrcGlobalMaps "UV set 2", swaps Layer 1 to CliffBlocksCream,
      sets 1.5m/2.5m/2.8m/3.5m world-box tilings preserving MatUVTransform GUIDs, adds DetNormal &
      detail masks; leaves .fbx, _MASK.tif, .et untouched with no GlobalNMOMap).

Run inside Blender 5.2 (--factory-startup):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/upgrade_existing_cliffs_d3.py -- [--only Cliff_DesertFortress,Cliff_Sandstone_HoodooTowers]
"""
import argparse
import glob
import heapq
import json
import os
import re
import shutil
import sys
import time

import bpy
import numpy as np
from mathutils import noise

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIFFS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs")
sys.path.insert(0, HERE)
import integrate_meshy_cliffs as imc

BACKUP_DIR = r"C:\Users\nomisum\.gemini\antigravity\brain\fd129480-ef92-42c0-9507-aab2ba2b6533\scratch\old_cliffs_nmo_backup"

NEW_11 = {s["asset"] for s in imc.SPECS}
SANDSTONE_4 = {
    "Cliff_Sandstone_HoodooTowers",
    "Cliff_Sandstone_OverhangArch",
    "Cliff_Sandstone_SlottedFin",
    "Cliff_Sandstone_SteppedCanyonWall",
}

REF_BLOCKS_BCR = imc.LAYERS["CliffBlocks_BCR"]
REF_BLOCKS_CREAM_BCR = imc.LAYERS["CliffBlocksCream_BCR"]
REF_BLOCKS_NMO = imc.LAYERS["CliffBlocks_NMO"]


def log(msg: str):
    print(f"[UPGRADE_D3] {msg}", flush=True)


def compute_terrain_border_fade(lod0, H: int, W: int, width: float = 1.5) -> np.ndarray:
    """Compute UV-space 0..1 fade weight near *_terrain border (1.0 at/in terrain, 0.0 > width away)."""
    me, M = lod0.data, lod0.matrix_world
    me.calc_loop_triangles()
    is_top = [bool(me.materials[t.material_index] and me.materials[t.material_index].name.endswith("_terrain"))
              for t in me.loop_triangles]
    if not any(is_top):
        return np.zeros((H, W), dtype=np.float32)

    pos = [M @ v.co for v in me.vertices]
    key = [tuple(round(c, 3) for c in p) for p in pos]
    at = dict(zip(key, pos))
    edges, top, wall = {}, set(), set()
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
        if d > dist[k] or d > width * 2.0:
            continue
        for other in edges.get(k, ()):
            nd = d + (at[k] - at[other]).length
            if nd < dist.get(other, 1e9):
                dist[other] = nd
                heapq.heappush(queue, (nd, other))

    eff = {k: d * (1.0 + 0.45 * noise.noise(at[k] / 1.2)) for k, d in dist.items()}
    uv = me.uv_layers[0].data
    U = np.array([[uv[l].uv[:] for l in t.loops] for t in me.loop_triangles])
    D = np.array([[0.0 if top_face else eff.get(key[v], width * 10.0) for v in t.vertices]
                  for t, top_face in zip(me.loop_triangles, is_top)])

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
    return weight


def rnm_blend_dx(orig_dx: np.ndarray, delta_dx: np.ndarray, fade_w: np.ndarray):
    """Reoriented Normal Mapping in DirectX tangent space (R=+X, G=-Y, B=+Z) + <=0.78 radius clamp."""
    tx = orig_dx[..., 0] * 2.0 - 1.0
    ty = orig_dx[..., 1] * 2.0 - 1.0
    tz = np.sqrt(np.maximum(1.0 - tx * tx - ty * ty, 0.01))

    att = 1.0 - fade_w
    ux = (delta_dx[..., 0] * 2.0 - 1.0) * att
    uy = (delta_dx[..., 1] * 2.0 - 1.0) * att
    uz = np.sqrt(np.maximum(1.0 - ux * ux - uy * uy, 0.01))

    tz1 = tz + 1.0
    dot = (tx * (-ux) + ty * (-uy) + tz1 * uz) / np.maximum(tz1, 1e-4)
    rx = tx * dot + ux
    ry = ty * dot + uy
    rz = tz1 * dot - uz
    rlen = np.maximum(np.sqrt(rx * rx + ry * ry + rz * rz), 1e-6)
    rx /= rlen
    ry /= rlen

    # Clamp combined tangent radius <= 0.78 to prevent grazing normal inversion / specular specks
    rad = np.hypot(rx, ry)
    sc = np.minimum(1.0, 0.78 / np.maximum(rad, 1e-6))
    rx *= sc
    ry *= sc
    return 0.5 + 0.5 * rx, 0.5 + 0.5 * ry


def upgrade_single_uv_nmo(cliff: str, out_path: str = None, zones: bool = False):
    """Rebake the D3 NMO from the backed-up ORIGINAL NMO.

    out_path: write here instead of into the addon (pilot mode, addon untouched).
    zones:    fine bedding notches only inside height zones (see imc.wire_hp_fracture_bump_and_ao).
    """
    folder = os.path.join(CLIFFS_DIR, cliff)
    fbx_path = os.path.join(folder, f"{cliff}.fbx")
    nmo_tif = out_path or os.path.join(folder, f"{cliff}_NMO.tif")
    backup_tif = os.path.join(BACKUP_DIR, f"{cliff}_NMO.tif")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    if not os.path.exists(backup_tif):
        if out_path:
            raise RuntimeError(f"No NMO backup for {cliff}; refusing to derive a pilot from an already upgraded file")
        shutil.copy2(nmo_tif, backup_tif)
        log(f"  backed up original NMO -> {backup_tif}")

    orig_nmo = imc.read_tif_np(backup_tif)
    H, W = orig_nmo.shape[:2]
    assert H == W, f"Unexpected NMO aspect on {cliff}: {(H, W)}"
    res = H

    imc.clear_scene()
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    lod0 = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_LOD0")), None)
    if lod0 is None:
        lod0 = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    for o in list(bpy.data.objects):
        if o is not lod0 and o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    lod0.data.uv_layers.active_index = 0
    fade_w = compute_terrain_border_fade(lod0, res, res, width=1.5)

    # Read m_per_uv_unit from report or compute directly from LOD0 UVMap
    rep_path = os.path.join(folder, f"{cliff}_report.json")
    if os.path.exists(rep_path):
        m_per_uv = float(json.load(open(rep_path, encoding="utf-8"))["m_per_uv_unit"])
    else:
        m_per_uv = float(imc.compute_uv_metrics(lod0.data)["m_per_uv_unit"])

    # Prepare single clean bake material with 3D high-freq fracture bump & crevice AO
    scene = imc.configure_cycles_gpu(samples=1)
    mat = bpy.data.materials.new(f"{cliff}_FracBake")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    tex_target = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_target
    lod0.data.materials.clear()
    lod0.data.materials.append(mat)

    crev_ao_sock = imc.wire_hp_fracture_bump_and_ao(mat, cliff_h=(imc.mesh_height_m(lod0) if zones else None))

    bpy.ops.object.select_all(action="DESELECT")
    lod0.select_set(True)
    bpy.context.view_layer.objects.active = lod0

    # 1. Self-bake seamless 3D fracture delta normal in LOD0 tangent space
    img_dn = imc.make_bake_image("_bake_dn", res, is_float=True)
    tex_target.image = img_dn
    scene.cycles.samples = 1
    bpy.ops.object.bake(
        type="NORMAL", normal_space="TANGENT",
        normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z",
        use_selected_to_active=False, margin=0,
    )
    delta_nrm = imc.img_to_np(img_dn, res)
    bpy.data.images.remove(img_dn)

    # 2. Self-bake fracture crevice AO + valid UV coverage mask
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(crev_ao_sock, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    img_crev = imc.make_bake_image("_bake_crev", res, is_float=True)
    tex_target.image = img_crev
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    crev_ao = imc.img_to_np(img_crev, res)[..., 0]
    bpy.data.images.remove(img_crev)

    nt.links.remove(next(l for l in nt.links if l.to_node == em))
    em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    img_val = imc.make_bake_image("_bake_val", res, is_float=True)
    tex_target.image = img_val
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    valid = imc.img_to_np(img_val, res)[..., 0] > 0.5
    bpy.data.images.remove(img_val)

    # 3. RNM combine with backed-up original NMO, clamp <= 0.78, attenuate at terrain border, dilate seams
    rx_u, ry_u = rnm_blend_dx(orig_nmo[..., :2], delta_nrm[..., :2], fade_w)
    eff_crev = 1.0 - (1.0 - np.clip(crev_ao, 0.65, 1.0)) * (1.0 - fade_w)
    new_ao = np.clip(orig_nmo[..., 3] * eff_crev, 0.0, 1.0)

    out_nmo = np.stack([rx_u, ry_u, np.zeros_like(new_ao), new_ao], axis=-1).astype(np.float32)
    out_nmo[~valid, 0] = 0.5
    out_nmo[~valid, 1] = 0.5
    out_nmo[~valid, 2] = 0.0
    out_nmo[~valid, 3] = 1.0
    out_nmo = imc.dilate_rgb_or_rgba(out_nmo, valid, passes=16)

    imc.save_tiff_8bit(out_nmo, nmo_tif, has_alpha=True)
    rad_max = float(np.hypot(out_nmo[valid, 0] * 2 - 1, out_nmo[valid, 1] * 2 - 1).max())
    log(f"  {cliff}_NMO.tif ({res}x{res}): AO mean={out_nmo[valid,3].mean():.3f} std={out_nmo[valid,3].std():.3f} max_r={rad_max:.3f} terr_fade={(fade_w>0.02).mean()*100:.1f}%")
    return m_per_uv


def _upsert_prop(lines: list, key: str, val: str, after_key: str = None):
    pat = re.compile(rf'^ {re.escape(key)}\s+')
    for idx, ln in enumerate(lines):
        if pat.match(ln):
            lines[idx] = f" {key} {val}"
            return
    ins = len(lines) - 1
    if after_key:
        apat = re.compile(rf'^ {re.escape(after_key)}\s+')
        for idx, ln in enumerate(lines):
            if apat.match(ln):
                ins = idx + 1
                break
    lines.insert(ins, f" {key} {val}")


def _upsert_slot_prop(lines: list, slot: int, key: str, val: str):
    pat = re.compile(rf'^ {re.escape(key)}\s+')
    for idx, ln in enumerate(lines):
        if pat.match(ln):
            lines[idx] = f" {key} {val}"
            return
    # Insert right before UVTransform_<slot> or after NMO_<slot>
    uv_pat = re.compile(rf'^ UVTransform_{slot}\s+')
    nmo_pat = re.compile(rf'^ NMO_{slot}\s+')
    for idx, ln in enumerate(lines):
        if nmo_pat.match(ln):
            lines.insert(idx + 1, f" {key} {val}")
            return
    for idx, ln in enumerate(lines):
        if uv_pat.match(ln):
            lines.insert(idx, f" {key} {val}")
            return


def _update_uvtransform_block(text: str, slot: int, tiling: float) -> str:
    pat = re.compile(rf'(^ UVTransform_{slot} MatUVTransform[^\n]*\n)(.*?)(^\s*\}})', re.MULTILINE | re.DOTALL)
    def repl(m):
        head, body, tail = m.group(1), m.group(2), m.group(3)
        body = re.sub(r'TilingU [^\n]+', f'TilingU {tiling}', body)
        body = re.sub(r'TilingV [^\n]+', f'TilingV {tiling}', body)
        return head + body + tail
    return pat.sub(repl, text, count=1)


def update_single_uv_emats(cliff: str, m_per_uv: float):
    data_dir = os.path.join(CLIFFS_DIR, cliff, "Data")
    t1 = round(m_per_uv / 1.5, 1)
    updated = 0
    for p in sorted(glob.glob(os.path.join(data_dir, "*.emat"))):
        if "_terrain" in os.path.basename(p):
            continue
        raw = open(p, encoding="utf-8").read()
        nl = "\r\n" if "\r\n" in raw else "\n"
        txt = raw.replace("\r\n", "\n").rstrip()
        first_line = txt.splitlines()[0]
        # Skip inheriting child .emat (e.g. *_SandstoneGrey.emat : Sandstone)
        if re.match(r'^MatPBRMulti\s*:', first_line):
            continue
        if not first_line.startswith("MatPBRMulti"):
            continue

        # Swap Layer 1 RockPorous -> CliffBlocks (preserve Red vs Cream)
        txt = re.sub(r'BCR_1 "[^"]*CliffLayer_RockPorousCream_BCR\.edds"', f'BCR_1 "{REF_BLOCKS_CREAM_BCR}"', txt)
        txt = re.sub(r'BCR_1 "[^"]*CliffLayer_RockPorous_BCR\.edds"', f'BCR_1 "{REF_BLOCKS_BCR}"', txt)
        txt = re.sub(r'BCR_1 "[^"]*CliffLayer_CliffBlocksCream_BCR\.edds"', f'BCR_1 "{REF_BLOCKS_CREAM_BCR}"', txt)
        txt = re.sub(r'BCR_1 "[^"]*CliffLayer_CliffBlocks_BCR\.edds"', f'BCR_1 "{REF_BLOCKS_BCR}"', txt)
        txt = re.sub(r'NMO_1 "[^"]*CliffLayer_[^"]*\.edds"', f'NMO_1 "{REF_BLOCKS_NMO}"', txt)

        txt = _update_uvtransform_block(txt, 1, t1)

        lines = txt.splitlines()
        _upsert_prop(lines, "NormalPower", "1.25", after_key="GlobalNMOMap")
        _upsert_prop(lines, "GlobalLayerGlobalAO", "1.2", after_key="NormalPower")
        _upsert_prop(lines, "CavityFromAO", "0.2", after_key="GlobalLayerGlobalAO")

        _upsert_slot_prop(lines, 1, "DetNormal_1", "1.5")

        _upsert_slot_prop(lines, 2, "Mask_2", f'"{imc.LAYERS["Sand_DETAIL"]}"')
        _upsert_slot_prop(lines, 2, "MaskSharpness_2", "0.75")
        _upsert_slot_prop(lines, 2, "DetNormal_2", "1.15")

        _upsert_slot_prop(lines, 3, "Mask_3", f'"{imc.LAYERS["Scree_DETAIL"]}"')
        _upsert_slot_prop(lines, 3, "MaskSharpness_3", "0.75")
        _upsert_slot_prop(lines, 3, "DetNormal_3", "1.25")

        _upsert_slot_prop(lines, 4, "Mask_4", f'"{imc.LAYERS["SandstonePale_DETAIL"]}"')
        _upsert_slot_prop(lines, 4, "MaskSharpness_4", "0.65")
        _upsert_slot_prop(lines, 4, "DetNormal_4", "1.15")

        out_txt = ("\n".join(lines) + "\n").replace("\n", nl)
        with open(p, "w", newline="", encoding="utf-8") as f:
            f.write(out_txt)
        updated += 1
    log(f"  updated {updated} rock .emat file(s) (CliffBlocks @ 1.5m -> TilingU/V {t1})")


def upgrade_sandstone_4_mat_only(cliff: str):
    p = os.path.join(CLIFFS_DIR, cliff, "Data", f"{cliff}.emat")
    raw = open(p, encoding="utf-8").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    txt = raw.replace("\r\n", "\n").rstrip()

    txt = re.sub(r'BCR_1 "[^"]*CliffLayer_(?:RockPorousCream|CliffBlocksCream)_BCR\.edds"', f'BCR_1 "{REF_BLOCKS_CREAM_BCR}"', txt)
    txt = re.sub(r'NMO_1 "[^"]*CliffLayer_[^"]*\.edds"', f'NMO_1 "{REF_BLOCKS_NMO}"', txt)

    # World-box UVMap scale=0.10 (10.0 m per UV unit) -> repeats (1.5, 2.5, 2.8, 3.5) give 6.7, 4.0, 3.6, 2.9
    for slot, til in ((1, 6.7), (2, 4.0), (3, 3.6), (4, 2.9)):
        txt = _update_uvtransform_block(txt, slot, til)

    lines = txt.splitlines()
    _upsert_prop(lines, "UVSrcGlobalMaps", '"UV set 2"', after_key="SurfaceProperties")
    _upsert_slot_prop(lines, 1, "DetNormal_1", "1.5")

    _upsert_slot_prop(lines, 2, "Mask_2", f'"{imc.LAYERS["Sand_DETAIL"]}"')
    _upsert_slot_prop(lines, 2, "MaskSharpness_2", "0.75")
    _upsert_slot_prop(lines, 2, "DetNormal_2", "1.15")

    _upsert_slot_prop(lines, 3, "Mask_3", f'"{imc.LAYERS["Scree_DETAIL"]}"')
    _upsert_slot_prop(lines, 3, "MaskSharpness_3", "0.75")
    _upsert_slot_prop(lines, 3, "DetNormal_3", "1.25")

    _upsert_slot_prop(lines, 4, "Mask_4", f'"{imc.LAYERS["SandstonePale_DETAIL"]}"')
    _upsert_slot_prop(lines, 4, "MaskSharpness_4", "0.65")
    _upsert_slot_prop(lines, 4, "DetNormal_4", "1.15")

    out_txt = ("\n".join(lines) + "\n").replace("\n", nl)
    with open(p, "w", newline="", encoding="utf-8") as f:
        f.write(out_txt)
    log(f"  {cliff}: material-only D1 upgrade (UVSrcGlobalMaps UV set 2, CliffBlocksCream @ 1.5m -> Tiling 6.7)")


def rebake_new11_nmo_only(cliff: str):
    """Rebake 4K <Cliff>_NMO.tif on one of the 11 Meshy cliffs without touching .fbx, _MASK.tif, or .et."""
    folder = os.path.join(CLIFFS_DIR, cliff)
    fbx_path = os.path.join(folder, f"{cliff}.fbx")
    nmo_tif = os.path.join(folder, f"{cliff}_NMO.tif")
    res = 4096

    imc.clear_scene()
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    lod0 = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_LOD0")), None)
    if lod0 is None:
        lod0 = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    for o in list(bpy.data.objects):
        if o is not lod0 and o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)

    lod0.data.uv_layers.active_index = 0
    fade_w = compute_terrain_border_fade(lod0, res, res, width=1.5)
    rep_path = os.path.join(folder, f"{cliff}_report.json")
    m_per_uv = float(json.load(open(rep_path, encoding="utf-8"))["m_per_uv_unit"])

    scene = imc.configure_cycles_gpu(samples=1)
    mat = bpy.data.materials.new(f"{cliff}_StrataBake")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    tex_target = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_target
    lod0.data.materials.clear()
    lod0.data.materials.append(mat)

    crev_ao_sock = imc.wire_hp_fracture_bump_and_ao(mat)

    bpy.ops.object.select_all(action="DESELECT")
    lod0.select_set(True)
    bpy.context.view_layer.objects.active = lod0

    # 1. Self-bake strictly-horizontal strata tangent normals on LOD0
    img_dn = imc.make_bake_image("_bake_dn", res, is_float=True)
    tex_target.image = img_dn
    scene.cycles.samples = 1
    bpy.ops.object.bake(
        type="NORMAL", normal_space="TANGENT",
        normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z",
        use_selected_to_active=False, margin=0,
    )
    nrm_dx = imc.img_to_np(img_dn, res)
    bpy.data.images.remove(img_dn)

    # 2. Self-bake multi-scale raytraced geometric AO + strata joint AO + valid UV mask
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    def bake_emit(src_sock, name: str, samples: int):
        nt.links.new(src_sock, em.inputs["Color"])
        img = imc.make_bake_image(name, res, is_float=True)
        tex_target.image = img
        scene.cycles.samples = samples
        bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
        arr = imc.img_to_np(img, res)[..., 0]
        bpy.data.images.remove(img)
        return arr

    ao_mac_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_mac_node.samples = 8; ao_mac_node.only_local = True; ao_mac_node.inputs["Distance"].default_value = 3.5
    ao_mac = bake_emit(ao_mac_node.outputs["AO"], "_bake_ao_mac", samples=16)

    ao_mic_node = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_mic_node.samples = 8; ao_mic_node.only_local = True; ao_mic_node.inputs["Distance"].default_value = 0.6
    ao_mic = bake_emit(ao_mic_node.outputs["AO"], "_bake_ao_mic", samples=16)

    crev_ao = bake_emit(crev_ao_sock, "_bake_crev", samples=1)

    nt.links.remove(next(l for l in nt.links if l.to_node == em))
    em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    img_val = imc.make_bake_image("_bake_val", res, is_float=True)
    tex_target.image = img_val
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    valid = imc.img_to_np(img_val, res)[..., 0] > 0.5
    bpy.data.images.remove(img_val)

    # 3. Attenuate near terrain border, clamp tangent radius <= 0.78, combine AO, dilate 16 passes
    att = 1.0 - fade_w
    nx = (nrm_dx[..., 0] * 2.0 - 1.0) * att
    ny = (nrm_dx[..., 1] * 2.0 - 1.0) * att
    rad = np.hypot(nx, ny)
    sc = np.minimum(1.0, 0.78 / np.maximum(rad, 1e-6))
    rx_u = 0.5 + 0.5 * (nx * sc)
    ry_u = 0.5 + 0.5 * (ny * sc)

    eff_crev = 1.0 - (1.0 - np.clip(crev_ao, 0.65, 1.0)) * att
    new_ao = (np.clip(0.70 * ao_mac + 0.30 * ao_mic, 0.0, 1.0) ** 1.45) * eff_crev

    out_nmo = np.stack([rx_u, ry_u, np.zeros_like(new_ao), np.clip(new_ao, 0.0, 1.0)], axis=-1).astype(np.float32)
    out_nmo[~valid, 0] = 0.5
    out_nmo[~valid, 1] = 0.5
    out_nmo[~valid, 2] = 0.0
    out_nmo[~valid, 3] = 1.0
    out_nmo = imc.dilate_rgb_or_rgba(out_nmo, valid, passes=16)

    imc.save_tiff_8bit(out_nmo, nmo_tif, has_alpha=True)
    rad_max = float(np.hypot(out_nmo[valid, 0] * 2 - 1, out_nmo[valid, 1] * 2 - 1).max())
    log(f"  {cliff}_NMO.tif ({res}x{res}): AO mean={out_nmo[valid,3].mean():.3f} std={out_nmo[valid,3].std():.3f} max_r={rad_max:.3f} terr_fade={(fade_w>0.02).mean()*100:.1f}%")
    return m_per_uv


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Comma-separated cliff folder names")
    ap.add_argument("--include-new11", action="store_true", help="Also rebake 4K _NMO.tif on the 11 Meshy cliffs")
    args = ap.parse_args(argv)

    all_cliffs = sorted(
        d for d in os.listdir(CLIFFS_DIR)
        if d.startswith("Cliff_") and os.path.isdir(os.path.join(CLIFFS_DIR, d))
        and (args.include_new11 or d not in NEW_11)
    )
    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
    todo = [c for c in all_cliffs if only_set is None or c in only_set]
    if not todo:
        raise SystemExit(f"No cliffs matched --only {args.only}")

    log(f"Upgrading {len(todo)} cliff(s) with horizontal strata NMO + soft AO ...")
    for cliff in todo:
        t0 = time.time()
        log(f"=== {cliff} ===")
        if cliff in SANDSTONE_4:
            upgrade_sandstone_4_mat_only(cliff)
        elif cliff in NEW_11:
            m_per_uv = rebake_new11_nmo_only(cliff)
            update_single_uv_emats(cliff, m_per_uv)
        else:
            m_per_uv = upgrade_single_uv_nmo(cliff)
            update_single_uv_emats(cliff, m_per_uv)
        log(f"=== DONE {cliff} in {time.time()-t0:.1f}s ===")
    log("ALL_EXISTING_UPGRADES_DONE")


if __name__ == "__main__":
    main()
