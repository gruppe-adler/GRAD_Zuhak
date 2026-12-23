"""The clay of the 14 TT rooms (rooms quality pass, 2026-12-23): one style per room, the broad shape and the baked detail.
exec'd by rq_build.py (needs rq_noise's functions). Heights in metres, + into the room's air, - into the earth.
No loose stones or grit anywhere: relief is only what a tool, water, weight or a hand does to the clay itself.

Style keys (all differ from room to room)
  seed      heading (rad, chart directions)   tris (LOD0 budget)   round_min / round_max (m, edge rounding wanders between them)
  swell     amplitude (m) of the 2.6 m / 1.2 m / 0.55 m lumps of the broad shape; lean: walls lean, bellies: number of single
            bulges / hollows, belly: their size (m)
  tool      adze | pick | mattock | mixed : the marks; mark_deg direction, mark_mix how much it changes from one work patch to the next
  marks     strength 0..1.5; bed: bedding ledges; spall: fallen flakes; crack; gouge; smear: hand-smoothed areas; drip: washed runs"""

BASE = dict(seed=1, heading=0.0, tris=20000, round_min=0.045, round_max=0.13, swell=(0.09, 0.05, 0.022), lean=0.05, bellies=12, belly=0.13,
            tool='adze', mark_deg=60, mark_mix=0.8, marks=1.0, bed=0.5, spall=0.6, crack=0.5, gouge=0.5, smear=0.3, drip=0.2, chart_min=110)

STYLES = {
    # the hub: oldest digging, big adze faces, bedding showing through, heavy wear
    'TT_Room': dict(seed=131, tris=27000, tool='adze', mark_deg=70, marks=1.0, bed=0.9, spall=0.7, crack=0.6, gouge=0.4, smear=0.25, swell=(0.12, 0.06, 0.024), bellies=18),
    # aid post: walls smeared with mud by hand, damp runs
    'TT_Room_Aid': dict(seed=237, tris=25000, tool='mixed', mark_deg=35, marks=0.6, bed=0.3, spall=0.35, crack=0.75, gouge=0.25, smear=0.85, drip=0.8, swell=(0.08, 0.055, 0.025)),
    # ambush: hasty pick work, deep gouges, blast-loosened flakes
    'TT_Room_Ambush': dict(seed=341, tris=26500, tool='pick', mark_deg=80, mark_mix=1.2, marks=1.25, bed=0.35, spall=1.0, crack=0.8, gouge=1.1, smear=0.0, swell=(0.10, 0.06, 0.03)),
    # armory: broad mattock cuts, squared off once, corners knocked by crates
    'TT_Room_Armory': dict(seed=443, tris=15400, tool='mattock', mark_deg=88, mark_mix=0.4, marks=0.95, bed=0.55, spall=0.7, crack=0.4, gouge=0.8, smear=0.2, swell=(0.08, 0.05, 0.02), bellies=9),
    # barracks: layered loess, the beds stand out, smoothed by leaning backs
    'TT_Room_Barracks': dict(seed=547, tris=25500, tool='adze', mark_deg=20, marks=0.75, bed=1.3, spall=0.5, crack=0.35, gouge=0.3, smear=0.5, swell=(0.11, 0.055, 0.02), bellies=16),
    # cache: squeezed, never finished, crude picks
    'TT_Room_Cache': dict(seed=653, tris=27000, tool='pick', mark_deg=45, mark_mix=1.5, marks=1.35, bed=0.2, spall=0.8, crack=0.5, gouge=0.9, smear=0.0, swell=(0.09, 0.065, 0.034)),
    # cells: steep raking adze strokes, scratched walls, cracks
    'TT_Room_Cells': dict(seed=759, tris=23500, tool='adze', mark_deg=62, mark_mix=1.0, marks=1.1, bed=0.45, spall=0.85, crack=0.9, gouge=1.0, smear=0.1, swell=(0.10, 0.06, 0.026), bellies=20),
    # commander: carefully dressed and smeared, few scars
    'TT_Room_Commander': dict(seed=861, tris=24000, tool='adze', mark_deg=10, mark_mix=0.5, marks=0.55, bed=0.45, spall=0.4, crack=0.55, gouge=0.2, smear=0.9, swell=(0.085, 0.045, 0.02)),
    # crossroads: mixed gangs, every side another tool, rubbed pillar
    'TT_Room_Crossroads': dict(seed=967, tris=31000, tool='mixed', mark_deg=50, mark_mix=1.8, marks=1.05, bed=0.6, spall=0.75, crack=0.5, gouge=0.6, smear=0.3, swell=(0.11, 0.06, 0.026), bellies=18),
    # guardpost: short nervous pick marks, soot, a spalled baffle
    'TT_Room_Guardpost': dict(seed=1023, tris=20500, tool='pick', mark_deg=65, marks=1.0, bed=0.7, spall=0.95, crack=0.65, gouge=0.6, smear=0.15, swell=(0.10, 0.055, 0.028), bellies=14),
    # kitchen: greasy smoothed clay round the fires, cracked by heat
    'TT_Room_Kitchen': dict(seed=1111, tris=19500, tool='mattock', mark_deg=40, marks=0.8, bed=0.3, spall=0.55, crack=1.1, gouge=0.35, smear=0.6, drip=0.3, swell=(0.09, 0.055, 0.024)),
    # prayer: hand-finished, long gentle sweeps, still crooked
    'TT_Room_Prayer': dict(seed=1271, tris=20300, tool='adze', mark_deg=5, mark_mix=0.35, marks=0.45, bed=0.35, spall=0.3, crack=0.6, gouge=0.1, smear=1.0, swell=(0.10, 0.05, 0.018), bellies=10),
    # shura: broad adze over strong beds
    'TT_Room_Shura': dict(seed=1373, tris=27500, tool='mattock', mark_deg=75, mark_mix=0.9, marks=0.9, bed=1.0, spall=0.6, crack=0.55, gouge=0.4, smear=0.4, swell=(0.12, 0.06, 0.022), bellies=18),
    # sleeping: low, soot-soft, bellied walls
    'TT_Room_Sleeping': dict(seed=1479, tris=19500, tool='mixed', mark_deg=30, marks=0.8, bed=0.7, spall=0.6, crack=0.45, gouge=0.35, smear=0.45, swell=(0.11, 0.06, 0.024), bellies=15),
}


def clay_style(room):
    s = dict(BASE); s.update(STYLES[room])
    return s


def broad_shape(P, N, S):
    """lumps, sags and hollows of the walls and ceiling (goes into the mesh)"""
    sd, (a, b, c) = S['seed'], S['swell']
    Q = P * np.array([1, 1, 1.25], np.float32)
    h = a * 1.9 * gn(Q, 0.42, sd + 1) + b * 1.8 * gn(Q, 0.9, sd + 2) + c * 1.8 * gn(Q, 1.9, sd + 3)
    # one-sided: hollows wider and deeper than bulges (earth is taken away, not put on)
    h = np.where(h > 0, h * 0.7, h * 1.15)
    # walls lean: the upper half in or out, another way every few metres
    up = ss(0.9, 2.6, P[:, 2]) * (1 - ss(0.5, 0.9, np.abs(N[:, 2])))
    h += S['lean'] * 2.2 * up * gn(P * np.array([1, 1, 0.05], np.float32), 0.35, sd + 4)
    # single bellies and hollows at random spots of the walls and the ceiling
    rs = np.random.RandomState(sd)
    cand = np.flatnonzero((P[:, 2] > 0.5))
    for _ in range(S['bellies']):
        q = P[cand[rs.randint(len(cand))]]
        r = rs.uniform(0.45, 1.15)
        amp = S['belly'] * (rs.uniform(0.25, 0.65) if rs.rand() < 0.38 else -rs.uniform(0.45, 1.1))
        d2 = (((P - q) / np.array([r, r, r * rs.uniform(0.55, 1.0)])) ** 2).sum(1)
        h += amp * np.where(d2 < 1, (1 - d2) ** 2, 0)
    return np.clip(h * 1.3, -0.27, 0.09)


def clay_detail(P, N, A, S):
    """(n,) metres and (n, 3) mask: R fresh pale earth, G trodden / washed dust, B soot"""
    sd = S['seed']
    fl = ss(0.6, 0.88, N[:, 2])
    ce = ss(0.6, 0.88, -N[:, 2])
    wa = np.clip(1 - fl - ce, 0, 1)
    pl, slump, worn, rub = A['plaster'], A['slump'], A['worn'] * fl, A['rub']
    # hand-smeared areas: patches chosen by noise, more with S['smear']; the recipe's plaster always
    sm = np.maximum(pl, ss(0.32, 0.55, 0.5 + 0.75 * gn(P, 0.55, sd + 11) + 0.22 * gn(P, 2.3, sd + 12) + 0.55 * (S['smear'] - 0.62)) * (1 - fl) * min(1, S['smear'] * 1.6))
    sm = np.maximum(sm, 0.75 * rub)
    sm = sm * (1 - 0.8 * slump)
    raw = 1 - sm
    # lumps of every size, never the same strength twice in a row
    wob = 0.6 + 0.8 * ss(-0.4, 0.5, gn(P, 0.7, sd + 13))
    h = 0.024 * fbm(P, 2.6, sd + 21, 3) * wob * (1 - 0.55 * fl)
    h += 0.0095 * fbm(P, 8.0, sd + 22, 3) * (0.5 + 0.7 * raw) * (1 - 0.45 * worn)
    h += 0.0022 * fbm(P, 30.0, sd + 23, 2) * (0.4 + 0.8 * raw)
    # work patches: whoever dug here stood differently a metre further on
    W = P + 0.35 * np.stack([gn(P, 0.9, sd + 31), gn(P, 0.9, sd + 32), gn(P, 0.9, sd + 33)], 1)
    _, _, pid = cells(W, 0.75, sd + 34)
    base = np.radians(S['mark_deg'])
    ang = base + S['mark_mix'] * (u01(pid, 2) * 2 - 1) * 1.1 + 0.35 * gn(P, 0.8, sd + 35)
    ang = np.where(u01(pid, 3) < 0.3, np.pi - ang, ang).astype(np.float32)        # left-handed neighbours
    force = 0.45 + 0.85 * u01(pid, 4)
    kind = {'adze': 0.0, 'mattock': 1.0, 'pick': 2.0}.get(S['tool'])
    kinds = np.full(len(P), kind, np.float32) if kind is not None else np.floor(u01(pid, 5) * 2.999)
    work = (wa + 0.85 * ce + 0.10 * fl) * S['marks'] * force
    mk = np.zeros(len(P), np.float32)
    for k, par in ((0.0, dict(f=8.0, chance=0.9, L=0.085, W=0.038, depth=0.024, end=0.10, jit=0.30)),
                   (1.0, dict(f=5.6, chance=0.9, L=0.125, W=0.064, depth=0.030, end=0.14, jit=0.25)),
                   (2.0, dict(f=9.5, chance=0.75, L=0.085, W=0.018, depth=0.026, end=0.25, jit=0.55))):
        m = kinds == k
        if m.any():
            mk[m] = adze(P[m], N[m], ang[m], par['f'], sd + 40 + int(k), par['chance'], par['L'], par['W'], par['depth'], par['end'], par['jit'])
    # some faces were gone over once more or crumbled: marks fade in and out
    surv = 0.25 + 0.75 * ss(-0.30, 0.18, gn(P, 1.5, sd + 47) + 0.4 * gn(P, 5.0, sd + 48))
    h += mk * work * surv * (0.12 + 0.88 * raw) * (1 - 0.7 * slump)
    # long scrapes and gouges, few
    if S['gouge']:
        gz = adze(P, N, (ang * 0.4 + 0.2).astype(np.float32), 1.7, sd + 51, 0.30, 0.34, 0.020, 0.030, 0.2, 0.9)
        h += gz * S['gouge'] * (wa + 0.6 * ce) * (0.3 + 0.7 * raw)
    # bedding: harder and softer layers, a hand's breadth to a foot apart, dipping and breaking off
    if S['bed']:
        zz = P[:, 2] + 0.05 * P[:, 0] * np.sin(sd) + 0.05 * P[:, 1] * np.cos(sd) + 0.10 * gn(P, 0.6, sd + 61) + 0.02 * gn(P, 3.0, sd + 62)
        lay = np.stack([np.zeros_like(zz), np.zeros_like(zz), zz], 1).astype(np.float32)
        ly = gn(lay + np.float32(0.37), 4.2, sd + 63) + 0.6 * gn(lay + np.float32(0.11), 10.5, sd + 64)
        reg = ss(-0.22, 0.25, gn(P, 0.55, sd + 65) + 0.15 * gn(P, 3.5, sd + 66))
        h += S['bed'] * 0.018 * (ss(-0.12, 0.12, ly) - 0.5) * reg * wa * (0.25 + 0.75 * raw)
    # flakes: angular plates fell off, a flat tilted bed and a crisp broken rim; fresh earth shows
    fresh = np.zeros(len(P), np.float32)
    if S['spall']:
        for f, seed, ch, dp in ((1.15, sd + 71, 0.34, 0.030), (2.7, sd + 72, 0.24, 0.017)):
            Q = P + 0.16 / f * np.stack([gn(P, 3.2 * f, seed + 5), gn(P, 3.2 * f, seed + 6), gn(P, 3.2 * f, seed + 7)], 1)
            f1, f2, cid = cells(Q, f, seed)
            on = (u01(cid, 1) < ch * S['spall'] * (0.55 + 1.2 * slump + 0.7 * ss(-0.2, 0.3, gn(P, 0.5, sd + 73))))
            edge = ss(0.03, 0.13, f2 - f1)
            tilt = 0.65 + 0.6 * gn(P, 1.6 * f, seed + 9) + 0.12 * gn(P, 14, seed + 11)
            v = on * edge * (wa + 0.7 * ce) * (0.15 + 0.85 * raw)
            h -= v * dp * np.clip(tilt, 0.25, 1.4)
            fresh = np.maximum(fresh, v * (0.35 + 0.5 * u01(cid, 6)))
    # cracks: a few long ones that run and die, a finer net where smeared mud dried
    if S['crack']:
        c1, id1 = cracks(P, 0.95, sd + 81, 0.011)
        go = ss(0.02, 0.28, gn(P, 0.75, sd + 82) + 0.35 * slump + 0.12 * (S['crack'] - 0.6))
        h -= 0.014 * c1 * go * (1 - 0.5 * fl)
        c2, _ = cracks(P, 4.2, sd + 83, 0.0065, 0.3)
        go2 = np.maximum(sm * ss(-0.05, 0.25, gn(P, 1.1, sd + 84)), 0.7 * fl * (1 - worn) * ss(0.05, 0.3, gn(P, 0.8, sd + 85)))
        h -= 0.0045 * S['crack'] * c2 * go2
        fresh = np.maximum(fresh, 0.35 * c1 * go)
    # smeared mud: palm-wide sweeps, a lip where the coat ends
    if sm.max() > 0.02:
        a2 = 0.5 * gn(P, 0.7, sd + 91) * 3.0
        t = np.stack([-N[:, 1], N[:, 0], np.zeros(len(P), np.float32)], 1)
        t /= np.maximum(np.linalg.norm(t, axis=1), 1e-3)[:, None]
        t = np.where((np.abs(N[:, 2]) > 0.9)[:, None], np.array([1, 0, 0], np.float32), t)
        b = np.cross(N, t)
        d = t * np.cos(a2)[:, None] + b * np.sin(a2)[:, None]
        s_, q_ = (P * d).sum(1), (P * np.cross(N, d)).sum(1)
        sw = gn(np.stack([s_ * 1.6, q_ * 13.0, P[:, 2] * 0.3 + s_ * 0], 1).astype(np.float32), 1.0, sd + 92)
        h += sm * (0.0045 * sw + 0.006 + 0.005 * gn(P, 5.0, sd + 93)) * (1 - 0.5 * fl)
    fresh = np.maximum(fresh, 0.62 * np.clip(sm - 0.5 * rub, 0, 1) * (1 - fl) * (0.55 + 0.6 * ss(-0.3, 0.3, gn(P, 1.9, sd + 94))))     # the smeared coat is fine clay
    # washed runs below damp spots
    dust = np.zeros(len(P), np.float32)
    if S['drip']:
        th = np.stack([P[:, 0] * 9, P[:, 1] * 9, P[:, 2] * 0.7], 1).astype(np.float32)
        r_ = ss(0.12, 0.4, gn(th, 1.0, sd + 95)) * ss(0.1, 0.35, gn(P, 0.6, sd + 96)) * wa
        h -= 0.006 * S['drip'] * r_
        dust = np.maximum(dust, 0.4 * S['drip'] * r_)
    # the slump: broken, torn earth, coarse and soft at once
    if slump.max() > 0.02:
        r2 = 1 - np.abs(gn(P, 3.2, sd + 101)) * 2.2
        h += slump * (0.030 * (r2 - 0.5) + 0.016 * gn(P, 7.5, sd + 102)) * (1 - 0.5 * fl)
        fresh = np.maximum(fresh, slump * (0.45 + 0.5 * ss(-0.2, 0.3, gn(P, 2.2, sd + 103))))
    # floor: trodden plates and hollows, scuffs along the paths
    h += fl * (0.012 * gn(P, 1.7, sd + 111) + 0.007 * gn(P, 4.6, sd + 112)) * (1 - 0.4 * worn)
    sc = adze(P, N, (gn(P, 0.6, sd + 113) * 4).astype(np.float32), 3.2, sd + 114, 0.35, 0.16, 0.045, 0.010, 0.4, 1.0)
    h += fl * sc * (0.4 + 0.6 * worn)
    # mask
    hol = ss(0.0, 0.010, A['curv'])
    fresh = np.clip(fresh + 0.30 * ss(0.12, 0.45, gn(P, 0.8, sd + 121) + 0.35 * gn(P, 3.1, sd + 122)) * wa * raw, 0, 1) * 0.8
    foot = (1 - ss(0.0, 0.30 + 0.25 * gn(P, 1.3, sd + 123), P[:, 2])) * wa
    dust = np.clip(np.maximum(dust, fl * (0.35 + 0.4 * ss(-0.35, 0.4, gn(P, 1.2, sd + 124) + 0.4 * gn(P, 4.4, sd + 125))) * (1 - 0.5 * slump) + 0.25 * worn)
                   + 0.35 * foot + 0.2 * hol * fl, 0, 1) * 0.75
    soot = np.clip(A['soot'] * (0.55 + 0.6 * ss(-0.35, 0.4, gn(P, 1.7, sd + 126) + 0.4 * gn(P, 6.0, sd + 127))), 0, 1) * (1 - 0.6 * np.clip(fresh * 1.2, 0, 1))
    return h.astype(np.float32), np.stack([fresh, dust, soot], 1)
