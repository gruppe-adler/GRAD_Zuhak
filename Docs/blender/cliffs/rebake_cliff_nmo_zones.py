"""Rebake ONLY the 4K <Cliff>_NMO.tif of every single-UV cliff with the fine bedding notches limited to height zones.

Why: the fine horizontal hairlines (notches ~0.5 m / laminations ~20 cm) were baked into the GlobalNMOMap at every
height (cliff_h=None in wire_hp_fracture_bump_and_ao). With a flat NMO they vanish, so the NMO is the line source.

What it touches: <Cliff>_NMO.tif ONLY. It never writes .fbx, .xob, .et, .emat, *.meta or the <Cliff>_MASK.tif
(the real MASK is snapshotted and restored after the bake).

Groups:
  meshy  (16 cliffs in imc.SPECS)   HP->LP rebake from the Meshy source mesh (same geometry recipe as the import,
                                     incl. the per-spec amp_scale), terrain-border fade, NMO only.
  older  (all other Cliff_* with a report + NMO, not Cliff_Sandstone_*)
                                     D3 recipe from the backed-up ORIGINAL NMO (ued.upgrade_single_uv_nmo zones=True).
  Cliff_Sandstone_* (procedural, no GlobalNMOMap) are skipped.

Run inside Blender 5.2 (--factory-startup):
  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/rebake_cliff_nmo_zones.py -- --list
  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/rebake_cliff_nmo_zones.py -- --all
  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/rebake_cliff_nmo_zones.py -- --only Cliff_RedRockCliff04,Cliff_DesertFortress

Resumable: finished cliffs are recorded in STATE_FILE; use --force to redo.
"""
import argparse
import json
import os
import shutil
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLIFFS_DIR = os.path.join(ADDON, "Prefabs", "Rocks", "Cliffs")
sys.path.insert(0, HERE)
import integrate_meshy_cliffs as imc
import upgrade_existing_cliffs_d3 as ued

SCRATCH = r"C:\Users\nomisum\.gemini\antigravity\brain\fd129480-ef92-42c0-9507-aab2ba2b6533\scratch"
NMO_BACKUP_DIR = os.path.join(SCRATCH, "nmo_prezones_backup")  # NMO as it was right before THIS tool touched it
TMP_DIR = os.path.join(SCRATCH, "nmo_zones_tmp")
STATE_FILE = os.path.join(SCRATCH, "nmo_zones_state.json")

SPEC_BY_ASSET = {s["asset"]: s for s in imc.SPECS}


def log(msg: str):
    print(f"[NMO_ZONES] {msg}", flush=True)


def all_targets():
    meshy = [s["asset"] for s in imc.SPECS if os.path.isdir(os.path.join(CLIFFS_DIR, s["asset"]))]
    older = []
    for d in sorted(os.listdir(CLIFFS_DIR)):
        if not d.startswith("Cliff_") or d in SPEC_BY_ASSET or d.startswith("Cliff_Sandstone_"):
            continue
        if os.path.exists(os.path.join(CLIFFS_DIR, d, f"{d}_NMO.tif")) and os.path.exists(os.path.join(CLIFFS_DIR, d, f"{d}_report.json")):
            older.append(d)
    return meshy, older


def load_state():
    try:
        return json.load(open(STATE_FILE, encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    json.dump(st, open(STATE_FILE, "w", encoding="utf-8"), indent=1)


def backup_nmo_once(cliff: str):
    os.makedirs(NMO_BACKUP_DIR, exist_ok=True)
    src = os.path.join(CLIFFS_DIR, cliff, f"{cliff}_NMO.tif")
    dst = os.path.join(NMO_BACKUP_DIR, f"{cliff}_NMO.tif")
    if not os.path.exists(dst):
        shutil.copy2(src, dst)
        log(f"  backed up current NMO -> {dst}")


def rebake_meshy(spec):
    asset = spec["asset"]
    folder = os.path.join(CLIFFS_DIR, asset)
    fbx_path = os.path.join(folder, f"{asset}.fbx")
    mask_real = os.path.join(folder, f"{asset}_MASK.tif")
    rep = json.load(open(os.path.join(folder, f"{asset}_report.json"), encoding="utf-8"))
    has_terrain = bool(rep.get("has_terrain_slot"))
    os.makedirs(TMP_DIR, exist_ok=True)
    mask_keep = os.path.join(TMP_DIR, f"{asset}_MASK_keep.tif")
    shutil.copy2(mask_real, mask_keep)

    imc.clear_scene()
    hp, dims_m = imc.prepare_hp_mesh(spec)
    bpy.ops.import_scene.fbx(filepath=fbx_path)
    ob_lod0 = bpy.data.objects[f"{asset}_LOD0"]
    try:
        mask_tif, nmo_tif, ao_npy, _ = imc.bake_nmo_and_mask(hp, ob_lod0, dims_m, folder, asset, spec["kind"], res=4096)
        if has_terrain:
            # fade runs on scratch copies of the freshly baked MASK so the real MASK is never modified
            mask_scratch = os.path.join(TMP_DIR, f"{asset}_MASK_scratch.tif")
            shutil.copy2(mask_tif, mask_scratch)
            imc.fade_wall_to_base_native(fbx_path, mask_scratch, nmo_tif, width=1.5)
    finally:
        shutil.copy2(mask_keep, mask_real)  # restore the MASK exactly as it was
    log(f"  {asset}: NMO rebaked (HP->LP, zones, cliff_h={dims_m[2]:.1f} m), MASK restored")


def rebake_older(cliff: str):
    ued.upgrade_single_uv_nmo(cliff, zones=True)
    log(f"  {cliff}: NMO rebaked from the backed-up original (D3 recipe, zones)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--group", choices=("meshy", "older", "both"), default="both")
    ap.add_argument("--force", action="store_true", help="redo cliffs already marked done")
    args = ap.parse_args(argv)

    meshy, older = all_targets()
    if args.list:
        log(f"meshy ({len(meshy)}): {', '.join(meshy)}")
        log(f"older ({len(older)}): {', '.join(older)}")
        st = load_state()
        log(f"already done: {len(st)}")
        return

    only = {s.strip() for s in args.only.split(",") if s.strip()}
    todo = []
    if args.group in ("meshy", "both"):
        todo += [("meshy", c) for c in meshy if (args.all or c in only)]
    if args.group in ("older", "both"):
        todo += [("older", c) for c in older if (args.all or c in only)]
    if not todo:
        raise SystemExit("Pass --all or --only <Cliff1,Cliff2>")

    st = load_state()
    log(f"{len(todo)} cliff(s) queued")
    for grp, cliff in todo:
        if st.get(cliff) and not args.force:
            log(f"=== {cliff}: already done, skipping")
            continue
        t0 = time.time()
        log(f"=== {cliff} ({grp}) ===")
        backup_nmo_once(cliff)
        if grp == "meshy":
            rebake_meshy(SPEC_BY_ASSET[cliff])
        else:
            rebake_older(cliff)
        st[cliff] = {"group": grp, "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        save_state(st)
        log(f"=== DONE {cliff} in {time.time()-t0:.1f}s ===")
    log("NMO_ZONES_DONE")


if __name__ == "__main__":
    main()
