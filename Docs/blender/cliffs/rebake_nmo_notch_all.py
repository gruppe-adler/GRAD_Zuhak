"""Rebake the NMO of every single-UV cliff with weaker fine notches (CLIFF_NOTCH_SCALE), into a STAGING folder
outside the addon. Nothing inside Prefabs/ is touched, so Workbench can stay open.

  set CLIFF_NOTCH_SCALE=0.3
  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/rebake_nmo_notch_all.py -- <stage_dir> [--skip A,B]

Same recipes as rebake_cliff_nmo_zones.py (meshy: HP->LP bake from the Meshy source mesh, older: D3 recipe from the
backed-up original NMO), only the output location differs. Resumable: cliffs whose <stage>/<Cliff>_NMO.tif exists are skipped.
"""
import os
import shutil
import sys
import time

import bpy  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import integrate_meshy_cliffs as imc  # noqa: E402
import rebake_cliff_nmo_zones as r  # noqa: E402
import upgrade_existing_cliffs_d3 as ued  # noqa: E402


def log(m):
    print(f"[NOTCH_ALL] {m}", flush=True)


def bake_meshy(spec, stage):
    import json
    asset = spec["asset"]
    folder = os.path.join(r.CLIFFS_DIR, asset)
    fbx_path = os.path.join(folder, f"{asset}.fbx")
    rep = json.load(open(os.path.join(folder, f"{asset}_report.json"), encoding="utf-8"))
    has_terrain = bool(rep.get("has_terrain_slot"))
    imc.clear_scene()
    hp, dims_m = imc.prepare_hp_mesh(spec)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    ob_lod0 = bpy.data.objects[f"{asset}_LOD0"]
    mask_tif, nmo_tif, ao_npy, _ = imc.bake_nmo_and_mask(hp, ob_lod0, dims_m, stage, asset, spec["kind"], res=4096)
    if has_terrain:
        mask_scratch = os.path.join(stage, f"{asset}_MASK_scratch.tif")
        shutil.copy2(mask_tif, mask_scratch)
        imc.fade_wall_to_base_native(fbx_path, mask_scratch, nmo_tif, width=1.5)
        os.remove(mask_scratch)
    # the MASK written by the bake is not wanted
    try:
        os.remove(mask_tif)
    except OSError:
        pass


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    stage = argv[0]
    skip = set()
    if "--skip" in argv:
        skip = {s for s in argv[argv.index("--skip") + 1].split(",") if s}
    os.makedirs(stage, exist_ok=True)
    log(f"CLIFF_NOTCH_SCALE={imc.NOTCH_SCALE}  stage={stage}")
    meshy, older = r.all_targets()
    for asset in meshy + older:
        out = os.path.join(stage, f"{asset}_NMO.tif")
        if asset in skip or os.path.exists(out):
            log(f"skip {asset}")
            continue
        t0 = time.time()
        log(f"=== {asset} ===")
        if asset in r.SPEC_BY_ASSET:
            bake_meshy(r.SPEC_BY_ASSET[asset], stage)
        else:
            ued.upgrade_single_uv_nmo(asset, out_path=out, zones=True)
        log(f"=== DONE {asset} in {time.time() - t0:.0f}s ===")
    log("NOTCH_ALL_DONE")


main()
