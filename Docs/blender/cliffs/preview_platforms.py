"""Cycles preview of installed cliffs using their REAL .emat settings (no MCR colour bake, tuned tilings/DetNormal).

  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 \
      -P Docs/blender/cliffs/preview_platforms.py -- --assets Cliff_RedRockPlatformA --variants Red,SandstoneGrey --out <dir>

Renders overview, mid (10 m) and a first-person close-up (default 0.40 m) of a wall face per variant.
Material slots (also the split _pN / _terrain ones) all get the rock material of the variant (the terrain slot is only
approximated in this preview). Output: <out>/<asset>_<view>_<variant>.png
"""
import argparse
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import apply_cliffs_option_d2 as d2  # noqa: E402  (module-level code is import-safe, main is guarded)

CLIFFS_DIR = d2.CLIFFS_DIR
STAGE = os.environ.get("CLIFF_STAGE_DIR") or ""
if STAGE:
    # preview straight from the staging folder: platform files come from there, shared layers from the addon
    CLIFFS_DIR = STAGE
    _orig_e2t = d2._edds_to_tif

    def _stage_e2t(ref):
        p = _orig_e2t(ref)
        if "_Layers" not in p and os.sep + "Cliffs" + os.sep in p and ("Cliff_RedRockPlatform" in p or not os.path.exists(p)):
            rest = p.split(os.sep + "Cliffs" + os.sep, 1)[1]
            return os.path.join(STAGE, rest)
        return p
    d2._edds_to_tif = _stage_e2t


def build_mat(asset, variant, uv_name):
    dd = os.path.join(CLIFFS_DIR, asset, "Data")
    ep = os.path.join(dd, {"Red": f"{asset}.emat", "Sandstone": f"{asset}_Sandstone.emat",
                           "SandstoneGrey": f"{asset}_SandstoneGrey.emat"}[variant])
    cfg = d2._parse_emat(ep)
    mask_path = d2._edds_to_tif(cfg["MaskMap"])
    gnmo_path = d2._edds_to_tif(cfg["GlobalNMOMap"])
    mat = bpy.data.materials.new(f"{asset}_{variant}_REAL")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = uv_name
    tmask = nt.nodes.new("ShaderNodeTexImage"); tmask.image = d2._load_img(mask_path, "Non-Color")
    nt.links.new(uv.outputs["UV"], tmask.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(tmask.outputs["Color"], sep.inputs["Color"])
    glob = cfg["Color"]
    cols, rghs, nrms = [], [], []
    for i in range(1, 5):
        mp = nt.nodes.new("ShaderNodeMapping")
        t = cfg[f"Tiling_{i}"]
        mp.inputs["Scale"].default_value = (t, t, 1.0)
        if cfg.get(f"Rot_{i}", 0.0):
            mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(cfg[f"Rot_{i}"]))
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        tb = nt.nodes.new("ShaderNodeTexImage"); tb.image = d2._load_img(cfg[f"BCR_{i}"], "sRGB")
        nt.links.new(mp.outputs["Vector"], tb.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        ci = cfg[f"Color_{i}"]
        mul.inputs[7].default_value = tuple(ci[k] * glob[k] for k in range(3)) + (1.0,)
        nt.links.new(tb.outputs["Color"], mul.inputs[6])
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = d2._load_img(cfg[f"NMO_{i}"], "Non-Color")
        nt.links.new(mp.outputs["Vector"], tn.inputs["Vector"])
        cols.append(mul.outputs[2]); rghs.append(tb.outputs["Alpha"]); nrms.append(tn.outputs["Color"])

    def blend(socks, is_col):
        cur = socks[0]
        for idx, ch in enumerate(("Red", "Green", "Blue"), 1):
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA" if is_col else "FLOAT"
            nt.links.new(sep.outputs[ch], mx.inputs["Factor"])
            if is_col:
                nt.links.new(cur, mx.inputs[6]); nt.links.new(socks[idx], mx.inputs[7]); cur = mx.outputs[2]
            else:
                nt.links.new(cur, mx.inputs[2]); nt.links.new(socks[idx], mx.inputs[3]); cur = mx.outputs[0]
        return cur

    col_mix, rgh_mix, nrm_det = blend(cols, True), blend(rghs, False), blend(nrms, True)

    def dx_to_gl(sock, strength):
        s = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(sock, s.inputs["Color"])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(s.outputs["Green"], inv.inputs[1])
        cmb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(s.outputs["Red"], cmb.inputs["Red"]); nt.links.new(inv.outputs["Value"], cmb.inputs["Green"])
        cmb.inputs["Blue"].default_value = 1.0
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.space = "TANGENT"; nm.inputs["Strength"].default_value = strength
        nt.links.new(cmb.outputs["Color"], nm.inputs["Color"])
        return nm.outputs["Normal"]

    n_det = dx_to_gl(nrm_det, 0.8)
    tg = nt.nodes.new("ShaderNodeTexImage"); tg.image = d2._load_img(gnmo_path, "Non-Color")
    nt.links.new(uv.outputs["UV"], tg.inputs["Vector"])
    ao_pow = nt.nodes.new("ShaderNodeMath"); ao_pow.operation = "POWER"
    ao_pow.inputs[1].default_value = cfg.get("GlobalLayerGlobalAO", 1.2)
    nt.links.new(tg.outputs["Alpha"], ao_pow.inputs[0])
    ao_t = nt.nodes.new("ShaderNodeMix"); ao_t.data_type = "RGBA"; ao_t.blend_type = "MULTIPLY"
    ao_t.inputs["Factor"].default_value = 0.65
    nt.links.new(col_mix, ao_t.inputs[6]); nt.links.new(ao_pow.outputs["Value"], ao_t.inputs[7])
    nt.links.new(ao_t.outputs[2], bsdf.inputs["Base Color"])
    n_glob = dx_to_gl(tg.outputs["Color"], cfg.get("NormalPower", 1.0))
    vadd = nt.nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"
    nt.links.new(n_glob, vadd.inputs[0]); nt.links.new(n_det, vadd.inputs[1])
    vn = nt.nodes.new("ShaderNodeVectorMath"); vn.operation = "NORMALIZE"
    nt.links.new(vadd.outputs["Vector"], vn.inputs[0])
    nt.links.new(vn.outputs["Vector"], bsdf.inputs["Normal"])
    nt.links.new(rgh_mix, bsdf.inputs["Roughness"])
    return mat


def run(assets, variants, out_dir, close_dist, views):
    os.makedirs(out_dir, exist_ok=True)
    for asset in assets:
        d2.imc.clear_scene()
        scene, cam = d2._setup_cycles(1152, 720, 24)
        bpy.ops.import_scene.fbx(filepath=os.path.join(CLIFFS_DIR, asset, f"{asset}.fbx"))
        lod0 = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_LOD0"))
        for o in list(bpy.data.objects):
            if o.type == "MESH" and o is not lod0:
                bpy.data.objects.remove(o, do_unlink=True)
        me = lod0.data
        nv = len(me.vertices)
        co = np.empty(nv * 3, dtype=np.float32); me.vertices.foreach_get("co", co)
        M = np.array(lod0.matrix_world, dtype=np.float32)
        w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        lo, hi = w.min(axis=0), w.max(axis=0); dims = hi - lo
        center = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))
        print(f"[PREVIEW] {asset}: dims {dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} m, tris {len(me.polygons)}, "
              f"materials {[m.name for m in me.materials]}", flush=True)
        # a front-facing (-Y) wall face at about 45 % height, near the middle of the front edge
        Mw, Rw = lod0.matrix_world, lod0.matrix_world.to_3x3()
        tz = lo[2] + dims[2] * 0.45
        best, bs = None, 1e18
        for p in me.polygons:
            wn = (Rw @ p.normal).normalized()
            if wn.y < -0.6 and -0.08 < wn.z < 0.4:   # steep front wall that is not an underside overhang (those stay black)
                wc = Mw @ p.center
                sc = abs(wc.x - center.x) * 0.5 + abs(wc.z - tz) * 1.5 + (wc.y - lo[1]) * 1.0
                if sc < bs:
                    bs, best = sc, (wc, wn)
        hit, hn = best if best else (center, Vector((0, -1, 0)))
        print(f"[PREVIEW] wall hit at {tuple(round(c, 2) for c in hit)} normal {tuple(round(c, 2) for c in hn)}", flush=True)
        span = max(dims[0], dims[1])
        cameras = {
            "overview": (Vector((center.x + span * 0.35, lo[1] - span * 0.95, lo[2] + dims[2] + span * 0.35)), center, 35.0),
            "mid": (hit + Vector((hn.x, hn.y, 0.15)).normalized() * 9.0 + Vector((0, 0, 1.0)), hit, 35.0),
            "closeup": (hit + hn * close_dist, hit, 28.0),
        }
        uv_name = me.uv_layers[0].name
        for var in variants:
            mat = build_mat(asset, var, uv_name)
            for i in range(len(me.materials)):
                me.materials[i] = mat
            for ck, (eye, look, lens) in cameras.items():
                if views and ck not in views:
                    continue
                cam.location = eye
                cam.rotation_euler = (look - eye).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = lens
                scene.render.filepath = os.path.join(out_dir, f"{asset}_{ck}_{var}.png")
                bpy.ops.render.render(write_still=True)
    print("PREVIEW_PLATFORMS_DONE", flush=True)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", required=True)
    ap.add_argument("--variants", default="Red,SandstoneGrey")
    ap.add_argument("--out", required=True)
    ap.add_argument("--close", type=float, default=0.40)
    ap.add_argument("--views", default="")
    a = ap.parse_args(argv)
    run([s for s in a.assets.split(",") if s], [s for s in a.variants.split(",") if s], a.out, a.close,
        tuple(v for v in a.views.split(",") if v))
