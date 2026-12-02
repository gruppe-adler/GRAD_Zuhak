"""Where are the barrels the user placed as markers? World -> castle plan space.

    python markers.py          (plain Python; prints one block per marker)

Reads worlds/gradzuhak_Layers/castle.layer and volumes.json.
"""
import json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PIVOT_Z = 2.2

plan = {}
exec(open(os.path.join(HERE, "tunnel_plan.py")).read(), plan)
NODES, EDGES = plan["NODES"], plan["EDGES"]

layer = open(os.path.join(ADDON, "worlds", "gradzuhak_Layers", "castle.layer")).read()
head = layer[:layer.index("$grp")]
ox, oy, oz = map(float, re.search(r"coords (\S+) (\S+) (\S+)", head).groups())
yaw = math.radians(float(re.search(r"angles \S+ (\S+)", head).group(1)))


def local(w):
    """World position -> plan coordinates (x along the castle, y front/rear, z up)."""
    dx, dz = w[0] - ox, w[2] - oz
    x = dx * math.cos(yaw) - dz * math.sin(yaw)
    y = dx * math.sin(yaw) + dz * math.cos(yaw)
    return (x, y, w[1] - oy + PIVOT_Z)


MARKERS = {name: local(tuple(map(float, c.split())))
           for name, c in re.findall(r"(\w+) \{\s+coords ([^\n]+)\n", layer[layer.index("$grp"):])}


def segment_distance(p, a, b):
    ab = [b[i] - a[i] for i in range(3)]
    t = max(0.0, min(1.0, sum((p[i] - a[i]) * ab[i] for i in range(3)) / sum(v * v for v in ab)))
    q = [a[i] + ab[i] * t for i in range(3)]
    return math.dist(p, q), t


def main():
    data = json.load(open(os.path.join(HERE, "volumes.json")))["sections"]
    boxes = []
    for letter, section in data.items():
        for i, b in enumerate(section["boxes"], 1):
            c = (b["center"][0], b["center"][1], b["center"][2] + PIVOT_Z)
            boxes.append((letter, i, c, b["axes"], [s / 2 for s in b["size"]], b["lerp"]))
    for name, p in MARKERS.items():
        floor = (p[0], p[1], p[2])
        near = sorted((segment_distance((floor[0], floor[1], floor[2] + 0.2), NODES[a][0], NODES[b][0]) + (a, b)
                       for a, b, *_ in EDGES))[:2]
        print("%-26s plan (%6.1f %6.1f %5.1f)" % (name, *p))
        for d, t, a, b in near:
            print("      passage %s - %s: %.1f m off, %.0f %% along" % (a, b, d, t * 100))
        inside, close = [], []
        eye = (p[0], p[1], p[2] + 1.0)
        for letter, i, c, axes, half, lerp in boxes:
            loc = [sum((eye[k] - c[k]) * axes[r][k] for k in range(3)) for r in range(3)]
            depth = min(half[r] - abs(loc[r]) for r in range(3))
            if depth > 0:
                inside.append("%s%02d lerp %d depth %.1f" % (letter, i, lerp, depth))
            elif depth > -2.5:
                close.append((-depth, "%s%02d lerp %d %.1f away" % (letter, i, lerp, -depth)))
        print("      in volumes:", inside or "NONE", "| nearby:", [s for _, s in sorted(close)[:3]])


if __name__ == "__main__":
    main()
