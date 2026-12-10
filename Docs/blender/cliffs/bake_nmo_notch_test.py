"""Rebake ONE older cliff's NMO with weaker fine notches, into a folder OUTSIDE the addon (no Workbench import race).

  set CLIFF_NOTCH_SCALE=0.35
  blender -b --factory-startup --python-exit-code 1 -P Docs/blender/cliffs/bake_nmo_notch_test.py -- Cliff_ErodedSandstoneWall <out_dir>

Writes <out_dir>/<Cliff>_NMO.tif (same recipe as rebake_cliff_nmo_zones.py 'older' group, zones=True).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import upgrade_existing_cliffs_d3 as ued  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
cliff, out_dir = argv[0], argv[1]
os.makedirs(out_dir, exist_ok=True)
out = os.path.join(out_dir, f"{cliff}_NMO.tif")
ued.upgrade_single_uv_nmo(cliff, out_path=out, zones=True)
print(f"[NOTCH_TEST] wrote {out} (CLIFF_NOTCH_SCALE={os.environ.get('CLIFF_NOTCH_SCALE', '1.0')})", flush=True)
