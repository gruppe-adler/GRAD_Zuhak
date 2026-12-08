"""Integrate 16 Meshy desert rock chunks (2-10 m) into Prefabs/Rocks/Debris/ and 3 color generators.

Run inside Blender 5.2 (--factory-startup):
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup -P Docs/blender/rocks/integrate_desert_chunks.py -- [--only Rock_DesertChunk_01,...] [--generators]
"""
import argparse
import glob
import hashlib
import json
import math
import os
import sys
import time
from collections import deque

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEBRIS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Debris")
GEN_DIR = os.path.join(ADDON, "Prefabs", "WEGenerators", "Stones")

SOURCE_ROOT = r"C:\Users\nomisum\Downloads\desert_rock_chunks"
CONFIGS = ("PC", "XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS", "Xbox")

LAYERS = {
    "Rock05_BCR": "{CCC786391D0CC456}Prefabs/Rocks/Debris/_Layers/RockLayer_Rock05_BCR.edds",
    "Rock05_NMO": "{AC43ABAC3A456CC0}Prefabs/Rocks/Debris/_Layers/RockLayer_Rock05_NMO.edds",
    "Rock05Cream_BCR": "{D2773BEE220BDDEB}Prefabs/Rocks/Debris/_Layers/RockLayer_Rock05Cream_BCR.edds",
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

CHUNK_NUMS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 18, 19, 20]
SPECS = [
    dict(num=n, src_dir=f"desert_rock_chunk_{n}", asset=f"Rock_DesertChunk_{n:02d}")
    for n in CHUNK_NUMS
]

REPEATS = (1.1, 1.45, 1.85, 2.35)  # At 5.0m authored size -> 3724 px/m (>=1743 px/m at 10m max scale)
LOD_TRIS = (32000, 16000, 8000, 4000, 1500)
UTM_TRIS = 2500
BASE_SIZE_M = 5.0


def guid(key: str) -> str:
    return hashlib.md5(("GZ_RCHUNK26_" + key).encode("utf-8")).hexdigest()[:16].upper()


def log(msg: str):
    print(msg, flush=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_cycles_gpu(samples: int = 16):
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


def check_inward_faces(ob) -> float:
    """Estimate inward-facing face share (double-skinned hollow test) via outward offset ray parity."""
    me = ob.data
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(ob, dg)
    nf = len(me.polygons)
    sample_step = max(1, nf // 1500)
    inward = 0
    tested = 0
    for i in range(0, nf, sample_step):
        p = me.polygons[i]
        c = p.center
        n = p.normal
        # Count hits along +normal starting slightly outside face
        hits = 0
        orig = c + n * 1e-3
        for _ in range(16):
            loc, _, _, _ = bvh.ray_cast(orig, n)
            if loc is None:
                break
            hits += 1
            orig = loc + n * 1e-3
        if hits % 2 == 1:
            inward += 1
        tested += 1
    return inward / max(tested, 1)


def decimate_mesh(ob, target_tris: int, delimit_uv: bool = False):
    cur = len(ob.data.polygons)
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


def prepare_hp_mesh(spec):
    dp = os.path.join(SOURCE_ROOT, spec["src_dir"])
    fbxs = glob.glob(os.path.join(dp, "**", "*.fbx"), recursive=True)
    assert fbxs, f"No FBX found in {dp}"
    fbx_path = fbxs[0]
    fdir = os.path.dirname(fbx_path)
    stem = os.path.splitext(os.path.basename(fbx_path))[0]

    bpy.ops.import_scene.fbx(filepath=fbx_path)
    hp = next(o for o in bpy.data.objects if o.type == "MESH")
    hp.name = "HP_Source"
    hp.data.name = "HP_Source"

    bm = bmesh.new()
    bm.from_mesh(hp.data)
    bm.transform(hp.matrix_world)
    hp.matrix_world.identity()

    co = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    lo, hi = co.min(axis=0), co.max(axis=0)
    dims = hi - lo
    scale = BASE_SIZE_M / float(max(dims[0], dims[1], dims[2]))
    cx, cy, cz = (lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, lo[2]
    for v in bm.verts:
        v.co.x = (v.co.x - cx) * scale
        v.co.y = (v.co.y - cy) * scale
        v.co.z = (v.co.z - cz) * scale
    bm.to_mesh(hp.data)
    bm.free()
    hp.data.update()

    nv = len(hp.data.vertices)
    wco = np.empty(nv * 3, dtype=np.float32)
    hp.data.vertices.foreach_get("co", wco)
    wco = wco.reshape(-1, 3)
    dims_m = wco.max(axis=0) - wco.min(axis=0)
    st = mesh_stats(hp.data)
    log(f"  HP scaled ({BASE_SIZE_M}m): dims=({dims_m[0]:.3f},{dims_m[1]:.3f},{dims_m[2]:.3f})m tris={st['tris']} bnd={st['boundary_edges']} nm={st['nonmanifold_edges']}")

    png_col = os.path.join(fdir, stem + ".png")
    png_nrm = os.path.join(fdir, stem + "_normal.png")
    png_rgh = os.path.join(fdir, stem + "_roughness.png")
    for p in (png_col, png_nrm, png_rgh):
        assert os.path.exists(p), f"Missing PNG: {p}"

    hp.data.materials.clear()
    mat = bpy.data.materials.new("HP_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.image = bpy.data.images.load(png_col)
    tex_c.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])

    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.image = bpy.data.images.load(png_rgh)
    tex_r.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(png_nrm)
    tex_n.image.colorspace_settings.name = "Non-Color"
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.space = "TANGENT"
    nrm_node.inputs["Strength"].default_value = 2.0
    nt.links.new(tex_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    hp.data.materials.append(mat)
    return hp, dims_m, (png_col, png_nrm, png_rgh), stem, scale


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

    t1_len = np.maximum(np.linalg.norm(e1, axis=1), 1e-12)
    t1 = e1 / t1_len[:, None]
    nrm = np.cross(e1, e2)
    nrm_len = np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)
    t2 = np.cross(nrm / nrm_len[:, None], t1)

    x1 = t1_len
    x2 = (e2 * t1).sum(axis=1)
    y2 = (e2 * t2).sum(axis=1)
    uv_area = 0.5 * np.abs(u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0])
    det_u = u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]
    valid = (np.abs(det_u) > 1e-14) & (fa > 1e-10)

    j00 = np.where(valid, u1[:, 0] / x1, 1.0)
    j10 = np.where(valid, u1[:, 1] / x1, 0.0)
    safe_y2 = np.where(np.abs(y2) > 1e-12, y2, 1.0)
    j01 = np.where(valid, (u2[:, 0] - j00 * x2) / safe_y2, 0.0)
    j11 = np.where(valid, (u2[:, 1] - j10 * x2) / safe_y2, 1.0)

    a = j00 * j00 + j10 * j10
    b = j00 * j01 + j10 * j11
    c = j01 * j01 + j11 * j11
    tr = a + c
    disc = np.sqrt(np.maximum((a - c) ** 2 + 4.0 * b * b, 0.0))
    lmax = np.maximum(0.5 * (tr + disc), 1e-18)
    lmin = np.maximum(0.5 * (tr - disc), 1e-18)
    aniso = np.sqrt(lmax / lmin)
    texel_scale = np.sqrt(np.maximum(uv_area, 1e-18) / np.maximum(fa, 1e-12))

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

    return {
        "surface_m2": round(surf_m2, 2),
        "coverage": round(tot_uv, 3),
        "m_per_uv_unit": round(m_per_uv, 3),
        "mask2048_px_per_m": round(2048.0 / m_per_uv, 1),
        "nmo2048_px_per_m": round(2048.0 / m_per_uv, 1),
        "anisotropy_area_pct": wpct(aniso[valid], fa[valid], [1, 5, 50, 95, 99]),
        "texel_scale_vs_median_area_pct": wpct(rel_scale[valid], fa[valid], [1, 5, 50, 95, 99]),
        "per_face_aniso": aniso,
        "per_face_scale": texel_scale,
    }


def unwrap_lod0_fold_conformal(ob):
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

    # 6 Laplacian smoothing iterations on area-weighted vertex normals
    vn = np.zeros((nv, 3), dtype=np.float64)
    for k in range(3):
        np.add.at(vn, fv[:, k], fn * fa[:, None])
    e = np.unique(np.sort(np.concatenate([fv[:, [0, 1]], fv[:, [1, 2]], fv[:, [2, 0]]]), axis=1), axis=0)
    deg = np.bincount(e.ravel(), minlength=nv).astype(np.float64)
    for _ in range(6):
        s = np.zeros_like(vn)
        np.add.at(s, e[:, 0], vn[e[:, 1]])
        np.add.at(s, e[:, 1], vn[e[:, 0]])
        vn = (vn + s) / (1.0 + deg[:, None])
    sfn = vn[fv].mean(axis=1)
    sfn /= np.maximum(np.linalg.norm(sfn, axis=1, keepdims=True), 1e-9)

    dirs = np.array([[1,0,0], [-1,0,0], [0,1,0], [0,-1,0], [0,0,1], [0,0,-1]], dtype=np.float64)
    f_dir = np.argmax(sfn @ dirs.T, axis=1)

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

    counts = np.bincount(chart, minlength=cid)
    for c_small in np.flatnonzero(counts < 20):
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
    _, chart = np.unique(chart, return_inverse=True)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            edge.seam = bool(chart[edge.link_faces[0].index] != chart[edge.link_faces[1].index])
        else:
            edge.seam = True
    bm.to_mesh(me)
    bm.free()

    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="CONFORMAL", margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")

    split_rounds = []
    for rnd in range(6):
        metrics = compute_uv_metrics(me)
        aniso = metrics["per_face_aniso"]
        tscale = metrics["per_face_scale"]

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
            # Check disk topology (Euler characteristic V - E_internal + F == 1)
            isl_set = set(isl)
            vs = {v.index for fi in isl for v in bm.faces[fi].verts}
            es = {e_bm.index for fi in isl for e_bm in bm.faces[fi].edges}
            chi = len(vs) - len(es) + len(isl)
            idx_arr = np.array(isl, dtype=np.int64)
            p95_a = float(np.percentile(aniso[idx_arr], 95))
            p95_s = float(np.percentile(tscale[idx_arr], 95))
            p05_s = float(np.percentile(tscale[idx_arr], 5))
            need_split = (chi != 1) or (p05_s < 1e-6) or (len(isl) >= 30 and (p95_a > 1.45 or (p95_s / max(p05_s, 1e-9)) > 2.4))
            if need_split:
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
                                new_seams.append(e_bm.index)
                                added = True
                if added:
                    bad_splits += 1

        if new_seams:
            for ei in new_seams:
                bm.edges[ei].seam = True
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

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")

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
    final_m["charts"] = int(chart.max() + 1)
    final_m["islands"] = islands
    final_m["split_rounds"] = split_rounds
    final_m["seam_edge_share"] = round(seam_share, 4)
    ob.select_set(False)
    log(f"  UVMap: islands={islands} cov={final_m['coverage']} m/uv={final_m['m_per_uv_unit']} px/m={final_m['nmo2048_px_per_m']} aniso_p95={final_m['anisotropy_area_pct']['95']}")
    return final_m


def build_collider(ob_lod0, asset: str):
    me_col = ob_lod0.data.copy()
    me_col.name = "UTM_" + asset
    ob_col = bpy.data.objects.new("UTM_" + asset, me_col)
    bpy.context.scene.collection.objects.link(ob_col)
    decimate_mesh(ob_col, UTM_TRIS, delimit_uv=False)

    bm = bmesh.new()
    bm.from_mesh(ob_col.data)
    keep_largest_component(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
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

    bvh = BVHTree.FromObject(ob_lod0, bpy.context.evaluated_depsgraph_get())
    dists = []
    for v in ob_col.data.vertices:
        _, _, _, d = bvh.find_nearest(v.co)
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
            "mean": round(float(d_arr.mean()), 4),
            "p95": round(float(np.percentile(d_arr, 95)), 4),
            "max": round(float(d_arr.max()), 4),
        },
    }
    log(f"  Collider: tris={st['tris']} dev_mean={rep['deviation_from_LOD0_m']['mean']}m p95={rep['deviation_from_LOD0_m']['p95']}m")
    return ob_col, rep


def build_occluder(ob_lod0, asset: str, voxel_m: float = 0.25):
    """Build up to 1 pure 6-quad inscribed occluder box if volume >= 6.0 m3 and 2nd side >= 1.5 m."""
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
    z_top = float(hi[2]) + 1.0
    z_bot = float(lo[2]) - 1.0
    zs = lo[2] + (np.arange(nz) + 0.5) * voxel_m

    for ix in range(nx):
        px = float(lo[0] + (ix + 0.5) * voxel_m)
        for iy in range(ny):
            py = float(lo[1] + (iy + 0.5) * voxel_m)
            hits_z = []
            cur_z = z_top
            for _ in range(24):
                loc, _, _, _ = bvh.ray_cast(Vector((px, py, cur_z)), Vector((0.0, 0.0, -1.0)))
                if loc is None:
                    break
                hits_z.append(loc.z)
                cur_z = loc.z - 0.01
                if cur_z < z_bot:
                    break
            if len(hits_z) >= 2:
                hits_z.sort(reverse=True)
                for k in range(0, len(hits_z) - 1, 2):
                    hi_z, lo_z = hits_z[k], hits_z[k + 1]
                    grid[ix, iy, (zs < hi_z) & (zs > lo_z)] = True

    eroded = grid.copy()
    eroded[0, :, :] = False; eroded[-1, :, :] = False
    eroded[:, 0, :] = False; eroded[:, -1, :] = False
    eroded[:, :, 0] = False; eroded[:, :, -1] = False
    eroded[1:-1, 1:-1, 1:-1] &= (
        grid[:-2, 1:-1, 1:-1] & grid[2:, 1:-1, 1:-1] &
        grid[1:-1, :-2, 1:-1] & grid[1:-1, 2:, 1:-1] &
        grid[1:-1, 1:-1, :-2] & grid[1:-1, 1:-1, 2:]
    )

    best = (0, 0, 0, 0, 0, 0, 0)
    for z0 in range(nz):
        if not eroded[:, :, z0].any():
            continue
        plane = eroded[:, :, z0].copy()
        for z1 in range(z0 + 1, nz + 1):
            if z1 > z0 + 1:
                plane &= eroded[:, :, z1 - 1]
            if not plane.any():
                break
            heights = np.zeros(ny, dtype=np.int32)
            for ix in range(nx):
                heights = np.where(plane[ix], heights + 1, 0)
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

    vol_vox, x0, x1, y0, y1, z0, z1 = best
    vol_m3 = vol_vox * (voxel_m ** 3)
    sx, sy, sz = (x1 - x0) * voxel_m, (y1 - y0) * voxel_m, (z1 - z0) * voxel_m
    if vol_m3 < 6.0 or sorted([sx, sy, sz])[1] < 1.5:
        log(f"  Occluder: skipped (max vol={vol_m3:.2f}m3, box=({sx:.2f},{sy:.2f},{sz:.2f})m)")
        return [], []

    bx0, bx1 = lo[0] + x0 * voxel_m, lo[0] + x1 * voxel_m
    by0, by1 = lo[1] + y0 * voxel_m, lo[1] + y1 * voxel_m
    bz0, bz1 = lo[2] + z0 * voxel_m, lo[2] + z1 * voxel_m
    name_occ = f"OCC_{asset}_01"
    bm = bmesh.new()
    vs = [
        bm.verts.new((bx0, by0, bz0)), bm.verts.new((bx1, by0, bz0)),
        bm.verts.new((bx1, by1, bz0)), bm.verts.new((bx0, by1, bz0)),
        bm.verts.new((bx0, by0, bz1)), bm.verts.new((bx1, by0, bz1)),
        bm.verts.new((bx1, by1, bz1)), bm.verts.new((bx0, by1, bz1)),
    ]
    for q in [
        (vs[0], vs[3], vs[2], vs[1]),
        (vs[4], vs[5], vs[6], vs[7]),
        (vs[0], vs[1], vs[5], vs[4]),
        (vs[1], vs[2], vs[6], vs[5]),
        (vs[2], vs[3], vs[7], vs[6]),
        (vs[3], vs[0], vs[4], vs[7]),
    ]:
        bm.faces.new(q)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    m_occ = bpy.data.meshes.new(name_occ)
    bm.to_mesh(m_occ)
    bm.free()
    o_occ = bpy.data.objects.new(name_occ, m_occ)
    bpy.context.scene.collection.objects.link(o_occ)
    rep = [{"name": name_occ, "faces": 6, "verts_per_face": [4], "size_m": [round(sx, 2), round(sy, 2), round(sz, 2)]}]
    log(f"  Occluder: {name_occ} size=({sx:.2f},{sy:.2f},{sz:.2f})m vol={vol_m3:.1f}m3")
    return [o_occ], rep


def build_lods(ob_lod0, asset: str):
    lods = [ob_lod0]
    lod_reports = {f"{asset}_LOD0": {"tris": len(ob_lod0.data.polygons), "material": asset, "uv_sets": ["UVMap"]}}
    prev = ob_lod0
    for i, tgt in enumerate(LOD_TRIS[1:], 1):
        me_i = prev.data.copy()
        name_i = f"{asset}_LOD{i}"
        me_i.name = name_i
        ob_i = bpy.data.objects.new(name_i, me_i)
        bpy.context.scene.collection.objects.link(ob_i)
        decimate_mesh(ob_i, tgt, delimit_uv=True)
        for p in ob_i.data.polygons:
            p.use_smooth = True
        lods.append(ob_i)
        lod_reports[name_i] = {"tris": len(ob_i.data.polygons), "material": asset, "uv_sets": ["UVMap"]}
        prev = ob_i
    log("  LODs: " + "/".join(str(len(o.data.polygons)) for o in lods))
    return lods, lod_reports


def make_bake_image(name: str, res: int = 2048):
    img = bpy.data.images.new(name, width=res, height=res, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def img_to_np(img, res: int = 2048):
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
    t = np.clip((x - edge0) / max(float(edge1 - edge0), 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def dilate(arr: np.ndarray, valid: np.ndarray, passes: int = 16):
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


def bake_nmo_and_mask(hp, ob_lod0, pngs, folder: str, asset: str, res: int = 2048):
    png_col, _, png_rgh = pngs
    scene = configure_cycles_gpu(samples=1)
    cage = 0.10
    max_dist = 0.35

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

    # 1. Tangent-space Normal (DirectX G = NEG_Y)
    img_nrm = make_bake_image("_bake_nrm", res)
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
        max_ray_distance=max_dist,
        margin=16,
    )
    nrm_arr = img_to_np(img_nrm, res)
    bpy.data.images.remove(img_nrm)

    # 2. Multi-scale AO via Emission AO node on HP
    hp_mat = hp.data.materials[0]
    hp_nt = hp_mat.node_tree
    hp_out = next(n for n in hp_nt.nodes if n.type == "OUTPUT_MATERIAL")
    hp_bsdf = next(n for n in hp_nt.nodes if n.type == "BSDF_PRINCIPLED")

    def bake_hp_emit(node_output, name, samples=1):
        img = make_bake_image(name, res)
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
            max_ray_distance=max_dist,
            margin=16,
        )
        arr = img_to_np(img, res)
        bpy.data.images.remove(img)
        hp_nt.nodes.remove(em)
        hp_nt.links.new(hp_bsdf.outputs["BSDF"], hp_out.inputs["Surface"])
        return arr

    ao_mac_n = hp_nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_mac_n.samples = 8
    ao_mac_n.only_local = True
    ao_mac_n.inputs["Distance"].default_value = 1.2
    ao_mac = bake_hp_emit(ao_mac_n.outputs["AO"], "_bake_ao_mac", samples=16)[..., 0]
    hp_nt.nodes.remove(ao_mac_n)

    ao_mic_n = hp_nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_mic_n.samples = 8
    ao_mic_n.only_local = True
    ao_mic_n.inputs["Distance"].default_value = 0.25
    ao_mic = bake_hp_emit(ao_mic_n.outputs["AO"], "_bake_ao_mic", samples=16)[..., 0]
    hp_nt.nodes.remove(ao_mic_n)

    ao_comb = np.clip(0.65 * ao_mac + 0.35 * ao_mic, 0.0, 1.0) ** 1.15

    # 3. Bake Meshy Albedo & Roughness
    hp_col_tex = next(n for n in hp_nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.filepath == png_col)
    hp_rgh_tex = next(n for n in hp_nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.filepath == png_rgh)
    meshy_alb = bake_hp_emit(hp_col_tex.outputs["Color"], "_bake_alb", samples=1)
    meshy_rgh = bake_hp_emit(hp_rgh_tex.outputs["Color"], "_bake_rgh", samples=1)[..., 0]

    # 4. Bake LP world normal.z + valid UV mask
    geom_node = nt.nodes.new("ShaderNodeNewGeometry")
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb_g = nt.nodes.new("ShaderNodeCombineColor")
    em_lp = nt.nodes.new("ShaderNodeEmission")
    out_lp = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    map_nz = nt.nodes.new("ShaderNodeMath")
    map_nz.operation = "MULTIPLY_ADD"
    map_nz.inputs[1].default_value = 0.5
    map_nz.inputs[2].default_value = 0.5
    nt.links.new(geom_node.outputs["Normal"], sep_n.inputs["Vector"])
    nt.links.new(sep_n.outputs["Z"], map_nz.inputs[0])
    nt.links.new(map_nz.outputs["Value"], comb_g.inputs["Red"])
    comb_g.inputs["Blue"].default_value = 1.0
    nt.links.new(comb_g.outputs["Color"], em_lp.inputs["Color"])
    nt.links.new(em_lp.outputs["Emission"], out_lp.inputs["Surface"])

    img_geo = make_bake_image("_bake_geo", res)
    tex_target.image = img_geo
    bpy.ops.object.select_all(action="DESELECT")
    ob_lod0.select_set(True)
    bpy.context.view_layer.objects.active = ob_lod0
    scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=False, margin=0)
    geo_arr = img_to_np(img_geo, res)
    bpy.data.images.remove(img_geo)

    for n_rm in (geom_node, sep_n, comb_g, em_lp, map_nz):
        nt.nodes.remove(n_rm)
    nt.links.new(bsdf.outputs["BSDF"], out_lp.inputs["Surface"])

    valid = geo_arr[..., 2] > 0.5
    nz = geo_arr[..., 0] * 2.0 - 1.0

    # Meshy-inspired MASK synthesis (RockLayer_Rock05 dominant ~52-65%)
    lum = 0.2126 * meshy_alb[..., 0] + 0.7152 * meshy_alb[..., 1] + 0.0722 * meshy_alb[..., 2]
    v_lum = lum[valid]
    p06, p24, p38, p65, p72, p75, p88, p92 = np.quantile(v_lum, [0.06, 0.24, 0.38, 0.65, 0.72, 0.75, 0.88, 0.92])
    lum_spread = float(p88 - p24)

    if lum_spread > 0.035:
        w_pale = smoothstep(p65, p88, lum) * smoothstep(0.22, 0.50, ao_mac) * 0.92
        w_dark = smoothstep(p24, p06, lum) * 0.70
    else:
        w_pale = 0.45 * smoothstep(p72, p92, lum) * smoothstep(0.35, 0.70, ao_mac)
        w_dark = smoothstep(p24, p06, lum) * 0.35

    w_crev = smoothstep(0.55, 0.20, ao_mac) * 0.88
    w_scree = np.clip(np.maximum(w_crev, w_dark), 0.0, 1.0)
    w_sand = smoothstep(0.55, 0.88, nz) * (0.45 + 0.55 * smoothstep(p38, p75, lum)) * (1.0 - 0.5 * w_scree)

    for arr_w, max_m, tgt_m in ((w_sand, 0.22, 0.18), (w_scree, 0.20, 0.16), (w_pale, 0.26, 0.22)):
        m_val = float(arr_w[valid].mean())
        if m_val > max_m:
            arr_w *= (tgt_m / m_val)

    w_sum = w_sand + w_scree + w_pale
    over = w_sum > 0.92
    if over.any():
        sc = 0.92 / np.maximum(w_sum, 1e-6)
        w_sand[over] *= sc[over]
        w_scree[over] *= sc[over]
        w_pale[over] *= sc[over]

    mask_rgb = np.stack([w_sand, w_scree, w_pale], axis=-1).astype(np.float32)
    mask_rgb[~valid] = 0.0
    mask_rgb = dilate(mask_rgb, valid, passes=16)

    nmo_rgba = np.stack([nrm_arr[..., 0], nrm_arr[..., 1], np.zeros_like(ao_comb), ao_comb], axis=-1).astype(np.float32)
    nmo_rgba[~valid, 0] = 0.5
    nmo_rgba[~valid, 1] = 0.5
    nmo_rgba[~valid, 3] = 1.0
    nmo_rgba = dilate(nmo_rgba, valid, passes=16)

    mask_tif = os.path.join(folder, f"{asset}_MASK.tif")
    nmo_tif = os.path.join(folder, f"{asset}_NMO.tif")
    save_tiff_8bit(mask_rgb, mask_tif, has_alpha=False)
    save_tiff_8bit(nmo_rgba, nmo_tif, has_alpha=True)

    mean_rgb = [round(float(mask_rgb[valid, c].mean()), 3) for c in range(3)]
    log(f"  Baked 2K NMO (ao_mean={ao_comb[valid].mean():.3f}) & MASK (spread={lum_spread:.4f}, mean_rgb={mean_rgb}, base~={round(1.0 - sum(mean_rgb), 3)})")
    return mean_rgb


def meta_simple(guid_str: str, res_path: str, cls_name: str) -> str:
    lines = ["MetaFileClass {", f' Name "{{{guid_str}}}{res_path}"', " Configurations {"]
    for c in CONFIGS:
        lines.append(f"  {cls_name} {c} {{" if c == "PC" else f"  {cls_name} {c} : PC {{")
        lines.append("  }")
    lines += [" }", "}", ""]
    return "\n".join(lines)


def tex_meta_text(guid_str: str, res_path: str, conf_type: str) -> str:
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


def xob_meta_text(asset: str, red_emat_ref: str) -> str:
    xob_g = guid(f"{asset}.xob")
    rel = f"Prefabs/Rocks/Debris/{asset}/{asset}.xob"
    txo_confs = {
        "PC": "0877E7C4BB2B2C9A", "XBOX_ONE": "9D5B6207F7628CE2", "XBOX_SERIES": "DD9F02115C764647",
        "PS4": "53EC476BC921D99A", "PS5": "F62AA8E7B8EA9D26", "HEADLESS": "3A5B3356978039E8",
    }
    return f"""MetaFileClass {{
 Name "{{{xob_g}}}{rel}"
 Configurations {{
  FBXResourceClass PC {{
   MaterialAssigns {{
    MaterialAssignClass "{{{guid(asset + ".xob.ma1")}}}" {{
     SourceMaterial "{asset}"
     AssignedMaterial "{red_emat_ref}"
    }}
   }}
   MeshParams {{
    MeshParam {asset} {{
    }}
   }}
   GeometryParams {{
    GeometryParam UTM_{asset} {{
     LayerPreset "RockFireView"
     SurfaceProperties {{
      "{{D745FD8FC67DB26A}}Common/Materials/Game/stone.gamemat"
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


def write_enfusion_assets(spec, uv_m, mask_mean_rgb, dims_m, lod_reports, col_report, occ_reports, src_stem, scale_from_meshy):
    asset = spec["asset"]
    folder = os.path.join(DEBRIS_DIR, asset)
    data_dir = os.path.join(folder, "Data")
    os.makedirs(data_dir, exist_ok=True)
    rel_dir = f"Prefabs/Rocks/Debris/{asset}"

    mask_ref = f"{{{guid(asset + '_MASK')}}}{rel_dir}/{asset}_MASK.edds"
    nmo_ref = f"{{{guid(asset + '_NMO')}}}{rel_dir}/{asset}_NMO.edds"

    with open(os.path.join(folder, f"{asset}_MASK.edds.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(tex_meta_text(guid(asset + "_MASK"), f"{rel_dir}/{asset}_MASK.edds", "TextureMask.conf"))
    with open(os.path.join(folder, f"{asset}_NMO.edds.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(tex_meta_text(guid(asset + "_NMO"), f"{rel_dir}/{asset}_NMO.edds", "TextureNType.conf"))

    m_per_uv = uv_m["m_per_uv_unit"]
    tilings = [round(m_per_uv / r, 2) for r in REPEATS]
    t1, t2, t3, t4 = tilings

    red_emat = f"""MatPBRMulti {{
 SurfaceProperties "{{D745FD8FC67DB26A}}Common/Materials/Game/stone.gamemat"
 MaskMap "{mask_ref}"
 GlobalNMOMap "{nmo_ref}"
 NormalPower 1.2
 GlobalLayerGlobalAO 1.4
 CavityFromAO 0.35
 Color_1 0.72 0.58 0.60 1
 BCR_1 "{LAYERS['Rock05_BCR']}"
 NMO_1 "{LAYERS['Rock05_NMO']}"
 DetNormal_1 1.2
 UVTransform_1 MatUVTransform {{
  TilingU {t1}
  TilingV {t1}
 }}
 Enabled_2 1
 Color_2 0.90 0.80 0.70 1
 BCR_2 "{LAYERS['Sand_BCR']}"
 NMO_2 "{LAYERS['Sand_NMO']}"
 Mask_2 "{LAYERS['Sand_DETAIL']}"
 MaskSharpness_2 1.2
 DetNormal_2 1.1
 UVTransform_2 MatUVTransform {{
  TilingU {t2}
  TilingV {t2}
 }}
 Enabled_3 1
 Color_3 0.38 0.30 0.31 1
 BCR_3 "{LAYERS['Scree_BCR']}"
 NMO_3 "{LAYERS['Scree_NMO']}"
 Mask_3 "{LAYERS['Scree_DETAIL']}"
 MaskSharpness_3 1.2
 DetNormal_3 1.2
 UVTransform_3 MatUVTransform {{
  TilingU {t3}
  TilingV {t3}
 }}
 Enabled_4 1
 Color_4 0.86 0.82 0.76 1
 BCR_4 "{LAYERS['SandstonePale_BCR']}"
 NMO_4 "{LAYERS['SandstonePale_NMO']}"
 Mask_4 "{LAYERS['SandstonePale_DETAIL']}"
 MaskSharpness_4 1.15
 DetNormal_4 1.15
 UVTransform_4 MatUVTransform {{
  TilingU {t4}
  TilingV {t4}
  Rotation 90
 }}
}}
"""
    sand_emat = f"""MatPBRMulti {{
 Color 0.397 0.352 0.279 1
 SurfaceProperties "{{D745FD8FC67DB26A}}Common/Materials/Game/stone.gamemat"
 MaskMap "{mask_ref}"
 GlobalNMOMap "{nmo_ref}"
 NormalPower 1.2
 GlobalLayerGlobalAO 1.4
 CavityFromAO 0.35
 BCR_1 "{LAYERS['Rock05Cream_BCR']}"
 NMO_1 "{LAYERS['Rock05_NMO']}"
 DetNormal_1 1.2
 UVTransform_1 MatUVTransform {{
  TilingU {t1}
  TilingV {t1}
 }}
 Enabled_2 1
 BCR_2 "{LAYERS['SandCream_BCR']}"
 NMO_2 "{LAYERS['Sand_NMO']}"
 Mask_2 "{LAYERS['Sand_DETAIL']}"
 MaskSharpness_2 1.2
 DetNormal_2 1.1
 UVTransform_2 MatUVTransform {{
  TilingU {t2}
  TilingV {t2}
 }}
 Enabled_3 1
 BCR_3 "{LAYERS['ScreeCream_BCR']}"
 NMO_3 "{LAYERS['Scree_NMO']}"
 Mask_3 "{LAYERS['Scree_DETAIL']}"
 MaskSharpness_3 1.2
 DetNormal_3 1.2
 UVTransform_3 MatUVTransform {{
  TilingU {t3}
  TilingV {t3}
 }}
 Enabled_4 1
 BCR_4 "{LAYERS['SandstonePaleCream_BCR']}"
 NMO_4 "{LAYERS['SandstonePale_NMO']}"
 Mask_4 "{LAYERS['SandstonePale_DETAIL']}"
 MaskSharpness_4 1.15
 DetNormal_4 1.15
 UVTransform_4 MatUVTransform {{
  TilingU {t4}
  TilingV {t4}
  Rotation 90
 }}
}}
"""
    red_ref = f"{{{guid(asset + '.emat')}}}{rel_dir}/Data/{asset}.emat"
    sand_ref = f"{{{guid(asset + '_Sandstone.emat')}}}{rel_dir}/Data/{asset}_Sandstone.emat"
    grey_ref = f"{{{guid(asset + '_SandstoneGrey.emat')}}}{rel_dir}/Data/{asset}_SandstoneGrey.emat"
    grey_emat = f'MatPBRMulti : "{sand_ref}" {{\n Color 0.202 0.193 0.168 1\n}}\n'

    for fname, g, txt in (
        (f"{asset}.emat", guid(asset + ".emat"), red_emat),
        (f"{asset}_Sandstone.emat", guid(asset + "_Sandstone.emat"), sand_emat),
        (f"{asset}_SandstoneGrey.emat", guid(asset + "_SandstoneGrey.emat"), grey_emat),
    ):
        with open(os.path.join(data_dir, fname), "w", newline="\n", encoding="utf-8") as f:
            f.write(txt)
        with open(os.path.join(data_dir, fname + ".meta"), "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_simple(g, f"{rel_dir}/Data/{fname}", "EMATResourceClass"))

    with open(os.path.join(folder, f"{asset}.xob.meta"), "w", newline="\n", encoding="utf-8") as f:
        f.write(xob_meta_text(asset, red_ref))

    xob_ref = f"{{{guid(asset + '.xob')}}}{rel_dir}/{asset}.xob"
    mesh_comp_g = guid(asset + ".et.mesh")
    rb_comp_g = guid(asset + ".et.rb")

    red_et = f"""GenericEntity {{
 ID "{guid(asset + '.ent')}"
 components {{
  MeshObject "{{{mesh_comp_g}}}" {{
   Object "{xob_ref}"
   Materials {{
    MaterialAssignClass "{{{guid(asset + '.et.ma')}}}" {{
     SourceMaterial "{asset}"
     AssignedMaterial "{red_ref}"
    }}
   }}
   LODFactors {{
    5 4 3 2 1
   }}
   PixelSizeScale 1.5
   ObjectHeightmapBias 1
  }}
  RigidBody "{{{rb_comp_g}}}" {{
   LayerPreset "BuildingFireView"
   SimState Collision
   ModelGeometry 1
  }}
 }}
}}
"""
    red_et_ref = f"{{{guid(asset + '.et')}}}Prefabs/Rocks/Debris/{asset}.et"
    sand_et = f"""GenericEntity : "{red_et_ref}" {{
 ID "{guid(asset + '_Sandstone.ent')}"
 components {{
  MeshObject "{{{mesh_comp_g}}}" {{
   Materials {{
    MaterialAssignClass "{{{guid(asset + '_Sandstone.et.ma')}}}" {{
     SourceMaterial "{asset}"
     AssignedMaterial "{sand_ref}"
    }}
   }}
  }}
 }}
}}
"""
    grey_et = f"""GenericEntity : "{red_et_ref}" {{
 ID "{guid(asset + '_SandstoneGrey.ent')}"
 components {{
  MeshObject "{{{mesh_comp_g}}}" {{
   Materials {{
    MaterialAssignClass "{{{guid(asset + '_SandstoneGrey.et.ma')}}}" {{
     SourceMaterial "{asset}"
     AssignedMaterial "{grey_ref}"
    }}
   }}
  }}
 }}
}}
"""
    for et_name, txt in (
        (f"{asset}.et", red_et),
        (f"{asset}_Sandstone.et", sand_et),
        (f"{asset}_SandstoneGrey.et", grey_et),
    ):
        with open(os.path.join(DEBRIS_DIR, et_name), "w", newline="\n", encoding="utf-8") as f:
            f.write(txt)
        with open(os.path.join(DEBRIS_DIR, et_name + ".meta"), "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_simple(guid(et_name), f"Prefabs/Rocks/Debris/{et_name}", "EntityTemplateResourceClass"))

    layer_names = ("RockLayer_Rock05", "CliffLayer_Sand", "CliffLayer_Scree", "CliffLayer_SandstonePale")
    emat_rep = [
        {
            "slot": idx,
            "layer": lname,
            "repeat_m": rep_m,
            "TilingU": til,
            "TilingV": til,
            "Rotation": 90 if idx == 4 else 0,
            "texel_px_per_m_4k": round(4096.0 / rep_m, 1),
        }
        for idx, (lname, rep_m, til) in enumerate(zip(layer_names, REPEATS, tilings), 1)
    ]
    report = {
        "asset": asset,
        "source": f"{spec['src_dir']}/{src_stem}.fbx",
        "size_m": BASE_SIZE_M,
        "scale_from_meshy": round(scale_from_meshy, 5),
        "dimensions_m": [round(float(x), 3) for x in dims_m],
        "uv": uv_m,
        "textures": {
            "MASK": {"file": f"{asset}_MASK.tif", "size": 2048},
            "NMO": {"file": f"{asset}_NMO.tif", "size": 2048},
        },
        "mask_mean_rgb": mask_mean_rgb,
        "surface_m2": uv_m["surface_m2"],
        "m_per_uv_unit": m_per_uv,
        "mask_px_per_m": uv_m["mask2048_px_per_m"],
        "nmo_px_per_m": uv_m["nmo2048_px_per_m"],
        "emat": emat_rep,
        "lods": lod_reports,
        "collider": col_report,
        "occluders": occ_reports,
        "fbx": f"{asset}.fbx",
    }
    with open(os.path.join(folder, f"{asset}_report.json"), "w", newline="\n", encoding="utf-8") as f:
        json.dump(report, f, indent=2)


def process_spec(spec):
    t0 = time.time()
    asset = spec["asset"]
    log(f"=== START {asset} ===")
    clear_scene()

    hp, dims_m, pngs, src_stem, scale_from_meshy = prepare_hp_mesh(spec)

    me_lod0 = hp.data.copy()
    me_lod0.name = f"{asset}_LOD0"
    ob_lod0 = bpy.data.objects.new(f"{asset}_LOD0", me_lod0)
    bpy.context.scene.collection.objects.link(ob_lod0)
    decimate_mesh(ob_lod0, LOD_TRIS[0], delimit_uv=False)

    bm = bmesh.new()
    bm.from_mesh(ob_lod0.data)
    keep_largest_component(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(ob_lod0.data)
    bm.free()
    for p in ob_lod0.data.polygons:
        p.use_smooth = True
    ob_lod0.data.update()

    inward = check_inward_faces(ob_lod0)
    log(f"  LOD0 inward_share={inward:.4f}")
    assert inward <= 0.015, f"{asset} hollow/double-skinned inward_share={inward:.4f} > 0.015"

    uv_m = unwrap_lod0_fold_conformal(ob_lod0)
    ob_col, col_report = build_collider(ob_lod0, asset)
    occ_objs, occ_reports = build_occluder(ob_lod0, asset, voxel_m=0.25)
    lods, lod_reports = build_lods(ob_lod0, asset)

    folder = os.path.join(DEBRIS_DIR, asset)
    os.makedirs(folder, exist_ok=True)
    mask_mean_rgb = bake_nmo_and_mask(hp, ob_lod0, pngs, folder, asset, res=2048)

    bpy.data.objects.remove(hp, do_unlink=True)
    mat = ob_lod0.data.materials[0]
    for o in lods:
        o.data.materials.clear()
        o.data.materials.append(mat)

    fbx_path = os.path.join(folder, f"{asset}.fbx")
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

    write_enfusion_assets(spec, uv_m, mask_mean_rgb, dims_m, lod_reports, col_report, occ_reports, src_stem, scale_from_meshy)
    log(f"=== DONE {asset} in {time.time()-t0:.1f}s ===")


def write_generators():
    os.makedirs(GEN_DIR, exist_ok=True)
    accum_nums = [1, 3, 5, 7, 9, 11, 18, 19]
    variants = [
        ("GZ_RockChunkGenerator_Red.et", "", 1075),
        ("GZ_RockChunkGenerator_Tan.et", "_Sandstone", 1076),
        ("GZ_RockChunkGenerator_SandStoneGrey.et", "_SandstoneGrey", 1077),
    ]

    def obj_block(name: str, prefab_ref: str, min_s: float, max_s: float, bot_d: float,
                  pitch_roll: float, v_off: float, max_slope: int, min_c: int, max_c: int,
                  min_r: float, max_r: float) -> str:
        return f"""    SmallForestGeneratorClusterObject {name} {{
     m_fMinScale {min_s}
     m_fMaxScale {max_s}
     m_Prefab "{prefab_ref}"
     m_fBotDistance {bot_d}
     m_fRandomPitchAngle {pitch_roll}
     m_fRandomRollAngle {pitch_roll}
     m_fVerticalOffset {v_off}
     m_fMaxTerrainSlope {max_slope}
     m_iMinCount {min_c}
     m_iMaxCount {max_c}
     m_fMinRadius {min_r}
     m_fMaxRadius {max_r}
    }}"""

    for fname, suffix, seed in variants:
        def pref_ref(n: int) -> str:
            et = f"Rock_DesertChunk_{n:02d}{suffix}.et"
            return f"{{{guid(et)}}}Prefabs/Rocks/Debris/{et}"

        large_objs = "\n".join(
            obj_block(f"Rock_DesertChunk_{n:02d}{suffix}", pref_ref(n), 1.2, 2.1, 1.6, 10, -0.35, 35, 0, 1, 4.0, 24.0)
            for n in CHUNK_NUMS
        )
        med_objs = "\n".join(
            obj_block(f"Rock_DesertChunk_{n:02d}{suffix}", pref_ref(n), 0.6, 1.3, 1.1, 15, -0.20, 35, 0, 1, 2.0, 16.0)
            for n in CHUNK_NUMS
        )
        small_objs = "\n".join(
            obj_block(f"Rock_DesertChunk_{n:02d}{suffix}", pref_ref(n), 0.4, 0.8, 0.7, 20, -0.10, 38, 0, 2, 1.0, 12.0)
            for n in CHUNK_NUMS
        )
        acc_objs = "\n".join(
            obj_block(f"Rock_DesertChunk_{n:02d}{suffix}", pref_ref(n), 0.4, 2.0, 0.9, 16, -0.22, 35, 0, 2, 2.0, 18.0)
            for n in accum_nums
        )

        txt = f"""GZ_RockDebrisGeneratorEntity {{
 ID "{guid(fname + '.ent')}"
 Flags 0x100003 0
 coords 0 0 0
 m_fRockAmount 1
 m_fDebrisAmount 0
 m_fTerrainNormalFactor 0.6
 m_fSinkFactor 1.5
 m_fErosionFactor 1
 m_iSeed {seed}
 m_bEntitiesFollowTerrainOnShapeMove 0
 m_bRandomiseSeedOnUse 1
 m_bAvoidObjects 1
 m_bAvoidRoads 1
 m_bAvoidRivers 1
 m_bAvoidPowerLines 1
 m_bAvoidTracks 1
 m_bAvoidLakes 1
 m_aLevels {{
  ForestGeneratorBottomLevel intermediate {{
  }}
 }}
 m_aClusters {{
  ForestGeneratorCircleCluster Boulders_Large {{
   m_aObjects {{
{large_objs}
   }}
   m_fMinCDENSHA 12
   m_fMaxCDENSHA 20
  }}
  ForestGeneratorCircleCluster Boulders_Medium {{
   m_aObjects {{
{med_objs}
   }}
   m_fMinCDENSHA 10
   m_fMaxCDENSHA 18
  }}
  ForestGeneratorCircleCluster Boulders_Small {{
   m_aObjects {{
{small_objs}
   }}
   m_fMinCDENSHA 10
   m_fMaxCDENSHA 18
  }}
  ForestGeneratorCircleCluster Boulder_Accumulations {{
   m_aObjects {{
{acc_objs}
   }}
   m_fMinCDENSHA 6
   m_fMaxCDENSHA 12
  }}
 }}
}}
"""
        with open(os.path.join(GEN_DIR, fname), "w", newline="\n", encoding="utf-8") as f:
            f.write(txt)
        with open(os.path.join(GEN_DIR, fname + ".meta"), "w", newline="\n", encoding="utf-8") as f:
            f.write(meta_simple(guid(fname), f"Prefabs/WEGenerators/Stones/{fname}", "EntityTemplateResourceClass"))
        log(f"WROTE generator {fname}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="Comma-separated asset names (or 'none' to skip meshes)")
    ap.add_argument("--generators", action="store_true", help="Write the 3 rock chunk generators")
    args = ap.parse_args(argv)

    if args.only.lower() != "none":
        only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
        todo = [s for s in SPECS if only_set is None or s["asset"] in only_set]
        if not todo:
            raise SystemExit(f"No specs matched --only {args.only}")
        for s in todo:
            process_spec(s)

    if args.generators:
        write_generators()

    log("ALL_CHUNKS_DONE")


if __name__ == "__main__":
    main()
