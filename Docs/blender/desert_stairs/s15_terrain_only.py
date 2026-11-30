"""Terrain only: gentle (about 35 deg) fronts, vertex red 0 everywhere; smaller stone scale. usage: python s15_terrain_only.py <s9_earth.py> <addon root>"""
import os
import re
import shutil
import sys

s9, root = sys.argv[1:]
backup = os.path.join(os.path.dirname(s9), "..", "backup_stones")
shutil.copy(s9, os.path.join(backup, "s9_earth_own_texture.py"))
s = open(s9).read()


def swap(old, new):
    global s
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)


# a calm, steady slope: little noise (local steep spots would streak), no undercut, no apron
swap("        return (0.022 * n + 0.01 * n2) * inner_fade(x) + 0.03 * smooth(0.0, 0.25, -z_rel) + lean - 0.07 * smooth(0.07, 0.17, -z_rel)\n",
     "        return (0.01 * n + 0.004 * n2) * inner_fade(x) + lean\n")
swap("lean = -(0.2 + 0.6 * smooth(0.0, 0.7, outward(x))) * min(-z_rel, 0.3)\n",
     "lean = -(1.43 + 0.4 * smooth(0.0, 0.7, outward(x))) * min(-z_rel, 0.3)    # 1.43 = 35 deg from level\n")
swap("                loop[col] = (1.0 - smooth(0.015, 0.11, p.y - corner(p.x)), 1.0, 1.0, 1.0)\n",
     "                loop[col] = (0.0, 1.0, 1.0, 1.0)      # R 0 = the painted terrain\n")
swap("                loop[col] = (1.0, 1.0, 1.0, 1.0)\n", "                loop[col] = (0.0, 1.0, 1.0, 1.0)\n")
swap("        pts.append((x, -0.05, z - 0.25))\n", "        pts.append((x, -0.35, z - 0.25))\n")
open(s9, "w").write(s)

p = os.path.join(root, "Scripts/Game/Generators/SP_StoneStairGeneratorEntity.c")
g = open(p, encoding="utf-8").read()


def gswap(old, new):
    global g
    assert g.count(old) == 1, old
    g = g.replace(old, new)


gswap("// set into the front edge of the tread, all tops of a row in one line", "// set into the slope just below the tread's edge")
gswap("position = position + direction * (STONE_DEPTHS[stone] * scale * 0.2);", "position = position - direction * 0.06;")
g, n = re.subn(r'(desc: "Stone scale", params: )"[^"]*"', r'\1"0.15 2 0.05"', g)
assert n == 1
open(p, "w", encoding="utf-8", newline="\n").write(g)

m = os.path.join(root, "Docs/StoneStairGenerator.md")
d = open(m, encoding="utf-8").read()
a = d.index("- Both slots are `MatTerrainObject`.")
b = d.index("- Build: `s9_earth.py`", a)
d = d[:a] + ("- Terrain only: both slots are `MatTerrainObject` with vertex colour R 0 everywhere, so the pieces show just the painted\n"
             "  ground. Fronts slope at about 35 deg because the terrain is projected from above (about 20% stretch there; 55 deg and\n"
             "  steeper smeared). Own front textures were tried and rejected: they never matched. `SP_StairEarth_Ground_*` are unused.\n") + d[b:]
open(m, "w", encoding="utf-8", newline="\n").write(d)
print("terrain only, 35 degree fronts")
