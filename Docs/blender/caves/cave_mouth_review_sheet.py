"""Contact sheets for the cave mouth review renders made by cave_mouth_review.py (PIL only; run with python -I).
  python -I cave_mouth_review_sheet.py <render folder> <json folder>
Writes into the render folder:
  <name>_s20_SHEET.png        per mouth: plan, side section, cross section, exterior, front, 3 eye views, 2 close-ups, with overlays (route, mouth line, joint line, stance box)
  COMPARE_plans_fronts.png    the five plans at the same scale and the five front views, with a caption table
  <name>_SLOPES.png           plans at slope 0 / 20 / 35 for one mouth"""
import os, sys, json
from PIL import Image, ImageDraw, ImageFont

R, J = sys.argv[1], sys.argv[2]
NAMES = ['TT_Cave_Mouth_01_Fissure', 'TT_Cave_Mouth_02_Chute', 'TT_Cave_Mouth_03_TwinLobe', 'TT_Cave_Mouth_04_Terraces', 'TT_Cave_Mouth_05_Blister',
         'TT_Cave_Mouth_06_OverhangArch', 'TT_Cave_Mouth_07_DoglegSqueeze', 'TT_Cave_Mouth_08_BoulderChoke', 'TT_Cave_Mouth_09_RiftClimb', 'TT_Cave_Mouth_10_UnderCutCrawl']
CLASSN = {'S': 'S walk 1.65', 'C': 'C crouch 1.2', 'P': 'P prone 0.5'}
F = lambda n, s=20: ImageFont.truetype('arial.ttf', n)
FM = ImageFont.truetype('consola.ttf', 19)
BG = (24, 24, 26)


def rep(n, sl=20):
    return json.load(open(os.path.join(J, '%s_s%d.json' % (n, sl))))


def img(n, tag, sl=20):
    return Image.open(os.path.join(R, '%s_s%d_%s.png' % (n, sl, tag))).convert('RGB')


def meta(n, tag, sl=20):
    return json.load(open(os.path.join(R, '%s_s%d_%s.json' % (n, sl, tag))))


def dashed(d, a, b, col, w=3, dash=14):
    import math
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    k = int(L // dash)
    for i in range(0, k, 2):
        t0, t1 = i * dash / L, min((i + 1) * dash / L, 1)
        d.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0), (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], fill=col, width=w)


def plan_overlay(n, sl=20):
    im = img(n, 'plan', sl)
    m = meta(n, 'plan', sl)
    r = rep(n, sl)
    d = ImageDraw.Draw(im)
    W = im.width
    sc_ = W / m['scale']
    P = lambda x, y: (W / 2 + (x - m['center'][0]) * sc_, W / 2 - (y - m['center'][1]) * sc_)
    dashed(d, P(-9.2, 0), P(9.2, 0), (200, 40, 40), 3)
    dashed(d, P(-9.2, r['L']), P(9.2, r['L']), (40, 70, 220), 3)
    d.text(P(-9.1, 0.0), 'mouth y=0', fill=(200, 40, 40), font=F(22))
    d.text(P(-9.1, r['L']), 'joint y=%.1f' % r['L'], fill=(40, 70, 220), font=F(22))
    pts = [P(p[0], p[1]) for p in r['route_xy']]
    d.line(pts, fill=(250, 220, 0), width=5)
    for q in pts:
        d.ellipse([q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6], fill=(250, 220, 0), outline=(0, 0, 0))
    # 5 m scale bar
    x0, y0 = W - 40 - 5 * sc_, W - 36
    d.rectangle([x0, y0, x0 + 5 * sc_, y0 + 9], fill=(20, 20, 20))
    d.text((x0, y0 - 26), '5 m', fill=(20, 20, 20), font=F(22))
    return im


def side_overlay(n):
    im = img(n, 'side')
    m = meta(n, 'side')
    r = rep(n)
    d = ImageDraw.Draw(im)
    W, H = im.size
    sc_ = W / m['scale']
    P = lambda y, z: (W / 2 + (y - m['center'][0]) * sc_, H / 2 - (z - m['center'][1]) * sc_)
    a, b = P(0, m['center'][1] - 6), P(0, m['center'][1] + 6)
    dashed(d, a, b, (200, 40, 40), 3)
    dashed(d, P(r['L'], m['center'][1] - 6), P(r['L'], m['center'][1] + 6), (40, 70, 220), 3)
    d.text((a[0] + 6, 8), 'mouth y=0', fill=(200, 40, 40), font=F(24))
    d.text((P(r['L'], 0)[0] + 6, 8), 'joint y=%.1f' % r['L'], fill=(40, 70, 220), font=F(24))
    pts = [P(p[1], p[2]) for p in r['route_xy']]
    d.line(pts, fill=(250, 220, 0), width=5)
    for q in pts:
        d.ellipse([q[0] - 6, q[1] - 6, q[0] + 6, q[1] + 6], fill=(250, 220, 0), outline=(0, 0, 0))
    # stance box standing at the joint end of the route
    hw, h = r['stance']['half_width'], r['stance']['height']
    p = r['route_xy'][-1]
    q0, q1 = P(p[1] - hw, p[2]), P(p[1] + hw, p[2] + h)
    d.rectangle([q0[0], q1[1], q1[0], q0[1]], outline=(220, 30, 200), width=3)
    d.rectangle([q0[0] - 250, q1[1] - 4, q0[0] - 6, q1[1] + 26], fill=(255, 255, 255))
    d.text((q0[0] - 246, q1[1]), 'stance %.1f x %.2f m' % (2 * hw, h), fill=(220, 30, 200), font=F(22))
    d.rectangle([0, H - 40, 760, H], fill=(255, 255, 255))
    d.text((10, H - 34), 'cut at x = %.2f (mean route x), looking -x; yellow = walked route' % m['cutx'], fill=(20, 20, 20), font=F(22))
    return im


def cross_overlay(n):
    im = img(n, 'cross')
    m = meta(n, 'cross')
    r = rep(n)
    d = ImageDraw.Draw(im)
    W, H = im.size
    sc_ = W / m['scale']
    P = lambda x, z: (W / 2 + (x - m['center'][0]) * sc_, H / 2 - (z - m['center'][1]) * sc_)
    hw, h = r['stance']['half_width'], r['stance']['height']
    fz = m['center'][1] - 2.2
    q0, q1 = P(m['center'][0] - hw, fz), P(m['center'][0] + hw, fz + h)
    d.rectangle([q0[0], q1[1], q1[0], q0[1]], outline=(220, 30, 200), width=3)
    d.rectangle([0, H - 40, 900, H], fill=(255, 255, 255))
    d.text((10, H - 34), 'section across at y = %.1f looking +y; magenta = stance box %.1f x %.2f m' % (m['cy'], 2 * hw, h), fill=(20, 20, 20), font=F(22))
    return im


def text_lines(n):
    r = rep(n)
    t = r['tris'][n + '_LOD0']['total']
    return ['class %s (%s)   L %.1f m   joint floor z %.2f   slope 20 deg' % (r['cls'], CLASSN[r['cls']], r['L'], r['FL']),
            'mouth width at lip: any %.2f m / passable %.2f m   rock width at lip %.1f m   rock height above joint floor %.1f m' % (r['mouth_width_any_m'], r['mouth_width_passable_m'], r['rock_width_at_lip_m'], r['rock_height_above_floor_m']),
            'route %.1f m   max floor slope %.1f deg   max step %.2f m   min roof clearance %.2f m   tris LOD0 %d' % (r['route_length_m'], r['max_floor_slope_deg'], r['max_step_m'], r['min_roof_clearance_m'], t)]


def fit(im, w, h):
    s = min(w / im.width, h / im.height)
    return im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)


def put(sheet, im, x, y, w, h, label=None):
    a = fit(im, w, h)
    sheet.paste(a, (x + (w - a.width) // 2, y + (h - a.height) // 2))
    if label:
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 4, y + 4, x + 8 + len(label) * 11, y + 30], fill=(15, 15, 15))
        d.text((x + 8, y + 5), label, fill=(240, 240, 240), font=F(20))


def mouth_sheet(n):
    W = 1800
    caps = text_lines(n)
    head_h = 56 + 28 * len(caps)
    rows = [660, 340, 340, 340]
    sheet = Image.new('RGB', (W, head_h + sum(rows) + 10), BG)
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), n.replace('TT_Cave_', '').replace('_', ' ') + '  (slope 20)', fill=(255, 255, 255), font=F(34))
    for i, c in enumerate(caps):
        d.text((12, 52 + 28 * i), c, fill=(215, 215, 220), font=F(21))
    y = head_h
    put(sheet, plan_overlay(n), 0, y, 660, 660, '1 plan, roof+hill cut 2.5 m above route floor')
    put(sheet, side_overlay(n), 665, y, 1135, 660, '2 section along the passage')
    y += rows[0]
    put(sheet, cross_overlay(n), 0, y, 600, 340, '3 section across')
    put(sheet, img(n, 'ext'), 600, y, 600, 340, '4 exterior from above')
    put(sheet, img(n, 'front'), 1200, y, 600, 340, '5 front view from outside, eye 1.65')
    y += rows[1]
    for i, (t, lb) in enumerate((('eye1', '6a eye height, outside'), ('eye2', '6b eye height, midway'), ('eye3', '6c eye height, near joint'))):
        put(sheet, img(n, t), i * 600, y, 600, 340, lb)
    y += rows[2]
    put(sheet, img(n, 'close_wall'), 0, y, 600, 340, '7a close-up wall 45 cm')
    put(sheet, img(n, 'close_floor'), 600, y, 600, 340, '7b close-up floor 45 cm')
    d = ImageDraw.Draw(sheet)
    leg = ['LEGEND', 'sand = up-facing passage floor', 'brown-grey = up-facing outer skin above ground', 'cool dark = down-facing (roof)', 'grey = walls   green = terrain slab',
           'terrain slab / base plane green; hill cut away in plan', 'red dashed = mouth y=0, blue dashed = open end', 'yellow = walked route (json)', 'dark backdrop behind open end (no portal ring)',
           'untextured geometry: judges shape only']
    for i, t in enumerate(leg):
        d.text((1215, y + 12 + 29 * i), t, fill=(230, 230, 235) if i else (255, 220, 80), font=F(21))
    out = os.path.join(R, '%s_s20_SHEET.png' % n)
    sheet.save(out)
    print('wrote', out, sheet.size)


def compare():
    cw = 570
    W = cw * 5 + 30
    # table
    hdr = ['piece', 'cls', 'lip w any/pass', 'route', 'max slope', 'max step', 'tris LOD0']
    rows = []
    for n in NAMES:
        r = rep(n)
        rows.append([n.replace('TT_Cave_Mouth_', ''), r['cls'], '%.1f/%.1f m' % (r['mouth_width_any_m'], r['mouth_width_passable_m']), '%.1f m' % r['route_length_m'],
                     '%.1f deg' % r['max_floor_slope_deg'], '%.2f m' % r['max_step_m'], '%d' % r['tris'][n + '_LOD0']['total']])
    colw = [16, 4, 15, 8, 10, 9, 10]
    line = lambda c: ''.join(str(v).ljust(w + 2) for v, w in zip(c, colw))
    th = 70 + 30 * (len(rows) + 1)
    sheet = Image.new('RGB', (W, th + cw + 14 + 330 + 40), BG)
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), 'Cave mouths 06-10, slope 20: plans at the same scale (18.5 m window, 5 m bar) and front views', fill=(255, 255, 255), font=F(32))
    d.text((12, 46), 'plan: roof cut 2.5 m above route floor; red dashed mouth, blue dashed joint, yellow route', fill=(200, 200, 205), font=F(20))
    d.text((12, 74), line(hdr), fill=(255, 220, 80), font=FM)
    for i, rw in enumerate(rows):
        d.text((12, 74 + 30 * (i + 1)), line(rw), fill=(230, 230, 235), font=FM)
    y = th
    for i, n in enumerate(NAMES):
        put(sheet, plan_overlay(n), 5 + i * (cw + 5), y, cw, cw, n.replace('TT_Cave_Mouth_', ''))
    y += cw + 14
    for i, n in enumerate(NAMES):
        put(sheet, img(n, 'front'), 5 + i * (cw + 5), y, cw, 330, n.replace('TT_Cave_Mouth_', ''))
    out = os.path.join(R, 'COMPARE_plans_fronts.png')
    sheet.save(out)
    print('wrote', out, sheet.size)


def slopes(n):
    cw = 700
    sheet = Image.new('RGB', (cw * 3 + 20, cw + 90), BG)
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), n.replace('TT_Cave_', '').replace('_', ' ') + ': plans at hillside slope 0 / 20 / 35 deg (same scale, cut 2.5 m above the route floor)', fill=(255, 255, 255), font=F(30))
    for i, sl in enumerate((0, 20, 35)):
        r = rep(n, sl)
        put(sheet, plan_overlay(n, sl), 5 + i * (cw + 5), 84, cw, cw)
        d.text((12 + i * (cw + 5), 48), 'slope %d: route %.1f m, max slope %.1f deg, max step %.2f m, tris %d' % (sl, r['route_length_m'], r['max_floor_slope_deg'], r['max_step_m'], r['tris'][n + '_LOD0']['total']), fill=(215, 215, 220), font=F(21))
    out = os.path.join(R, '%s_SLOPES.png' % n)
    sheet.save(out)
    print('wrote', out, sheet.size)


for n in NAMES:
    mouth_sheet(n)
    if all(os.path.exists(os.path.join(R, '%s_s%d_plan.png' % (n, sl))) for sl in (0, 20, 35)):
        slopes(n)
compare()
