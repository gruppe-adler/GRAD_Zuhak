"""Sets LODFactors on every cliff prefab that has its own.  python Docs/blender/cliffs/set_lod_factors.py "24 21 18 15 12 9 1"

Higher = switches to the next LOD sooner (the engine multiplies the LOD's triangle count by it; BI wiki, Level Of Detail). Switch
distance goes roughly with 1 / sqrt(factor). Cliffs with a tunnel in them (KEEP) hold their detail longer: at LOD 2 and up the rock pulls
away from the gallery and a gap opens. Triangles x factor must fall from LOD to LOD, which is checked. The _Sandstone and
_SandstoneGrey prefabs without factors inherit them. Run it with the world closed, or restart Workbench afterwards.
"""
import glob, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Docs"))
from xob_tris import tris

KEEP, NEAR = ("Cliff_Karez", "Cliff_Dwelling", "Cliff_Tunnel"), "3 2.5 2 1.8 1.5 1.2 1"
cache = {}; done = 0
for p in sorted(glob.glob(os.path.join(ROOT, "Prefabs/Rocks/Cliffs/*.et"))):
    t = open(p, encoding="utf8", newline="").read()
    m = re.search(r"(LODFactors \{\s+)([\d. ]+?)(\s+\})", t)
    if not m:
        continue
    new = (NEAR if os.path.basename(p).startswith(KEEP) else sys.argv[1]).split(); f = [float(v) for v in new]
    x = re.search(r'Object "\{\w+\}([^"]+\.xob)"', t)
    if x:
        k = os.path.join(ROOT, x.group(1))
        n = cache.setdefault(k, [a[1] for a in tris(k)] if os.path.exists(k) else [])
        w = [a * b for a, b in zip(n, f)]
        if len(n) != len(f) or any(b >= a for a, b in zip(w, w[1:])):
            print("CHECK", os.path.basename(p), "LODs", len(n), [round(v / 1000) for v in w])
    if m.group(2).split() != new:
        open(p, "w", encoding="utf8", newline="").write(t[:m.start(2)] + " ".join(new) + t[m.end(2):]); done += 1
print("changed", done)
