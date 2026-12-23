"""cave_kit_port_check.py - Python port of GZ_CavePlace / the placement of GZ_CaveBuildTool (line by line), run against the catalog and the layout of engine test 1.
The chain A -[Porch (by B)]- B -[Skylight (by B)]- C and the five plugs must give the coordinates and angleY of the children of Prefabs/Tunnels/Test/CaveTest1.et."""
import json, math, os, re, sys

CAT = os.path.join(os.path.expanduser('~'), 'Documents', 'My Games', 'ArmaReforgerWorkbench', 'profile', 'GZ_CaveCatalog.txt')
ADDON = r'c:\Users\nomisum\Documents\my games\ArmaReforgerWorkbench\addons\Shashpul'
ET = os.path.join(ADDON, 'Prefabs', 'Tunnels', 'TT', 'TT_CaveTest1.et')


def Rot(v, yaw):
    r = math.radians(yaw); c, s = math.cos(r), math.sin(r)
    return (v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c)


def YawOf(d):
    return math.degrees(math.atan2(d[0], d[2]))


def Wrap(a):
    return a - 360 * round(a / 360)


def FromBlender(x, y, z):
    return (x, z, y)


def Heading(az):
    r = math.radians(az)
    return (math.cos(r), 0.0, math.sin(r))


def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def AttachSocket(point, heading, sockPos, sockInto):
    yaw = Wrap(YawOf(heading) - YawOf(sockInto))
    return sub(point, Rot(sockPos, yaw)), yaw


def AttachRoom(point, heading, outlet, step, freeYaw=False):
    ideal = Wrap(YawOf(heading) - YawOf(outlet['out']))
    if freeYaw:
        yaw, res = ideal, 0.0
    else:
        yaw = Wrap(90 * step)
        res = Wrap(YawOf(outlet['out']) + yaw - YawOf(heading))
    return sub(point, Rot(outlet['floor'], yaw)), yaw, res


def load():
    pieces, cur = {}, None
    for line in open(CAT, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        f = line.split(';')
        if f[0] == 'ROOM':
            cur = dict(kind='room', name=f[1], outlets=[]); pieces[f[1]] = cur
        elif f[0] == 'OUTLET':
            cur['outlets'].append(dict(index=int(f[1]), floor=FromBlender(*map(float, f[2:5])), out=Heading(float(f[5]))))
        elif f[0] == 'LINK':
            cur = dict(kind='link', name=f[1], socks={}); pieces[f[1]] = cur
        elif f[0] == 'PLUG':
            cur = dict(kind='plug', name=f[1], socks={}); pieces[f[1]] = cur
        elif f[0] == 'SOCK':
            cur['socks'][f[1]] = dict(pos=FromBlender(*map(float, f[2:5])), into=FromBlender(*map(float, f[5:8])))
    return pieces


P = load()
bub = P['TT_Cave_Shell_Bubble']
porch = P['TT_Cave_Link_07_Porch']
sky = P['TT_Cave_Link_09_Skylight']


def outlet(room, idx):
    return next(o for o in room['outlets'] if o['index'] == idx)


def world_outlet(pos, yaw, o):
    return add(pos, Rot(o['floor'], yaw)), Rot(o['out'], yaw)


def world_sock(pos, yaw, s):
    return add(pos, Rot(s['pos'], yaw)), Rot(s['into'], yaw)


placed = {}
# room A: origin, yaw 0
placed['room_A'] = ((0.0, 0.0, 0.0), 0.0)
# link 1: Porch by its B socket on A outlet 3
pt, hd = world_outlet(*placed['room_A'], outlet(bub, 3))
pos, yaw = AttachSocket(pt, hd, porch['socks']['B']['pos'], porch['socks']['B']['into'])
placed['link_1_A_B'] = (pos, yaw)
# room B on the link's A socket, outlet 1, best of the four steps
pt, hd = world_sock(pos, yaw, porch['socks']['A'])
best = min((AttachRoom(pt, hd, outlet(bub, 1), k) for k in range(4)), key=lambda r: abs(r[2]))
placed['room_B'] = (best[0], best[1]); resB = best[2]
# link 2: Skylight by its B socket on B outlet 3
pt, hd = world_outlet(*placed['room_B'], outlet(bub, 3))
pos2, yaw2 = AttachSocket(pt, hd, sky['socks']['B']['pos'], sky['socks']['B']['into'])
placed['link_2_B_C'] = (pos2, yaw2)
pt, hd = world_sock(pos2, yaw2, sky['socks']['A'])
best = min((AttachRoom(pt, hd, outlet(bub, 1), k) for k in range(4)), key=lambda r: abs(r[2]))
placed['room_C'] = (best[0], best[1]); resC = best[2]
# plugs (origin on the outlet floor point, +y out of the room = the socket's into (0,1,0))
for room, idx, model in (('A', 1, 'TT_Cave_Plug_Apron'), ('A', 2, 'TT_Cave_Plug_Blister'), ('B', 2, 'TT_Cave_Plug_Apron'), ('C', 2, 'TT_Cave_Plug_Blister'), ('C', 3, 'TT_Cave_Plug_Apron')):
    pt, hd = world_outlet(*placed['room_' + room], outlet(bub, idx))
    s = P[model]['socks']['A']
    pos, yaw = AttachSocket(pt, hd, s['pos'], s['into'])
    placed['plug_%s_o%d' % (room, idx)] = (pos, yaw)

# the test prefab's children (Blender frame in placements.json -> coords (x, z, y), angleY = -yaw)
pl = json.load(open(r'C:\Users\nomisum\Documents\Shashpul_cave_grid\engine_test1\placements.json'))['children']
worst_p, worst_y = 0.0, 0.0
print('%-14s %-28s %-28s %8s %8s' % ('child', 'tool: x y z   angleY', 'prefab: x y z  angleY', 'dpos m', 'dyaw'))
for k in pl:
    want = ((k['x'], k['z'], k['y']), Wrap(-k['yaw']))
    got = placed[k['name']]
    dp = math.dist(want[0], got[0]); dy = abs(Wrap(want[1] - got[1]))
    worst_p, worst_y = max(worst_p, dp), max(worst_y, dy)
    print('%-14s %7.3f %7.3f %7.3f %7.2f   %7.3f %7.3f %7.3f %7.2f  %8.4f %6.3f' % (k['name'], *got[0], got[1], *want[0], want[1], dp, dy))
print('max position difference %.4f m, max yaw difference %.3f deg' % (worst_p, worst_y))
print('residuals B / C (deg): %.2f %.2f   (prefab says 11.95 / 11.95)' % (resB, resC))

# the same numbers read straight from the .et text
txt = open(ET, encoding='utf-8').read()
kids = re.findall(r'GenericEntity : "\{[0-9A-F]+\}Prefabs/Tunnels/TT/(\w+)\.et" \{.*?coords ([-\d.]+) ([-\d.]+) ([-\d.]+)\s+angleY ([-\d.]+)', txt, re.S)
print('children in TT_CaveTest1.et:', len(kids))
order = ['room_A', 'room_B', 'room_C', 'link_1_A_B', 'link_2_B_C', 'plug_A_o1', 'plug_A_o2', 'plug_B_o2', 'plug_C_o2', 'plug_C_o3']
worst_p2, worst_y2 = 0.0, 0.0
for (model, x, y, z, a), name in zip(kids, order):
    got = placed[name]
    dp = math.dist((float(x), float(y), float(z)), got[0]); dy = abs(Wrap(float(a) - got[1]))
    worst_p2, worst_y2 = max(worst_p2, dp), max(worst_y2, dy)
print('against the .et file (3-decimal coords, 2-decimal angle): max position %.4f m, max yaw %.3f deg' % (worst_p2, worst_y2))
