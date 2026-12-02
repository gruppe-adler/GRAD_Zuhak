"""Does the terrain poke into the tunnels where the castle is placed?

    python check_terrain.py

Reads the placement from worlds/gradzuhak_Layers/castle.layer, samples the terrain
along every passage through the running Workbench and compares it with the floor.
"""
import json, math, os, re, socket, struct

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PIVOT_Z = 2.2

plan = {}
exec(open(os.path.join(HERE, "tunnel_plan.py")).read(), plan)
NODES, EDGES = plan["NODES"], plan["EDGES"]

layer = open(os.path.join(ADDON, "worlds", "gradzuhak_Layers", "castle.layer")).read()
ox, oy, oz = map(float, re.search(r"coords (\S+) (\S+) (\S+)", layer).groups())
yaw = math.radians(float(re.search(r"angles \S+ (\S+)", layer).group(1)))


def pascal(text):
    data = text.encode()
    return struct.pack("<i", len(data)) + data


def call(func, **params):
    request = (struct.pack("<i", 1) + pascal("EnfusionMCP") + pascal("JsonRPC")
               + pascal(json.dumps({**params, "APIFunc": func})))
    with socket.create_connection(("127.0.0.1", 5775), timeout=30) as s:
        s.sendall(request)
        s.shutdown(socket.SHUT_WR)
        reply = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            reply += chunk
    n = struct.unpack_from("<i", reply)[0]
    assert reply[4:4 + n] == b"Ok", reply[:200]
    m = struct.unpack_from("<i", reply, 4 + n)[0]
    return json.loads(reply[8 + n:8 + n + m])


def world(p):
    """Plan coordinates -> world position of that floor point."""
    x, up, z = p[0], p[2] - PIVOT_Z, p[1]            # engine local axes: x, up, z
    return (ox + x * math.cos(yaw) + z * math.sin(yaw), oy + up, oz - x * math.sin(yaw) + z * math.cos(yaw))


def terrain(x, z):
    result = call("EMCP_WB_Terrain", action="getHeight", x="%.3f" % x, z="%.3f" % z)
    for key in ("height", "y", "terrainHeight", "value"):
        if key in result:
            return float(result[key])
    raise RuntimeError(result)


rows = []
for a, b, kind, width, height in EDGES:
    pa, pb = NODES[a][0], NODES[b][0]
    n = int(math.dist(pa, pb) / 1.0) + 1
    worst = (-99, None)
    for i in range(n + 1):
        t = i / n
        p = [pa[k] + (pb[k] - pa[k]) * t for k in range(3)]
        x, y, z = world(p)
        above = terrain(x, z) - y                    # terrain height over the tunnel floor
        if above > worst[0]:
            worst = (above, t)
    rows.append((worst[0], a, b, worst[1], height))

rows.sort(reverse=True)
inside = [r for r in rows if r[0] > 0.1]
print("passages with terrain above their floor: %d of %d" % (len(inside), len(rows)))
for above, a, b, t, height in inside:
    print("  %-10s - %-10s terrain %.1f m above the floor%s (at %.0f %% along)"
          % (a, b, above, " , ABOVE the ceiling" if above > height else "", t * 100))
