"""Puts the pictures of th_concept.py on labelled sheets: python th_sheet.py <dir>"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
O = sys.argv[1]; F = lambda s, b=False: ImageFont.truetype('C:/Windows/Fonts/%s.ttf' % ('segoeuib' if b else 'segoeui'), s); I = lambda n: Image.open(os.path.join(O, n + '.png')).convert('RGB'); BG, FG, AC = (244, 240, 232), (40, 34, 28), (150, 92, 48)
H = {'A': ('A  Stable house, 10 m', 'big stable below; living room with bench, kitchen'), 'B': ('B  Veranda house, 12 m', 'posts and railing, two rooms behind it, winter room'), 'C': ('C  Skylight house, 8 m', 'one tall room, five posts, stepped timber skylight'), 'D': ('D  Timber house, 10 m', 'stone and timber courses, own terrace, shade roof')}
W = Image.new('RGB', (2400, 2520), BG); d = ImageDraw.Draw(W); d.text((40, 24), 'Terrace houses: four houses, one grid', font=F(52, True), fill=FG)
for i, k in enumerate('ABCD'):
    x = 40 + (i % 2) * 1180; y = 110 + (i // 2) * 1200; W.paste(I('house_' + k).resize((1140, 912)).crop((0, 60, 1140, 812)), (x, y)); d.text((x + 14, y + 8), H[k][0], font=F(36, True), fill=FG); d.text((x + 14, y + 52), H[k][1], font=F(25), fill=FG)
    for j, n in enumerate(('living', 'stable')): W.paste(I('plan_%s_%s' % (k, n)).resize((562, 315)), (x + j * 578, y + 768)); d.text((x + j * 578 + 10, y + 1086), ('living floor (front is at the bottom)', 'stable floor, dug into the slope')[j], font=F(24), fill=FG)
W.save(os.path.join(O, 'terrace_houses_concept.jpg'), quality=90)
S = Image.new('RGB', (1600, 2210), BG); d = ImageDraw.Draw(S); S.paste(I('village_1'), (0, 0)); S.paste(I('section'), (0, 1060)); d.text((30, 1012), 'Cut through three rows', font=F(32, True), fill=FG)
px = lambda y, z: (800 - (y - 9.6) * 1600 / 23, 1060 + 575 - (z - 3.4) * 1600 / 23)
def dim(a, b, t, off): (x0, y0), (x1, y1) = px(*a), px(*b); d.line((x0, y0, x1, y1), fill=AC, width=4); [d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=AC) for x, y in ((x0, y0), (x1, y1))]; d.text(((x0 + x1) / 2 + off[0], (y0 + y1) / 2 + off[1]), t, font=F(28, True), fill=AC)
dim((-.6, 0), (-.6, 3.4), '3.4 m', (12, -16)); dim((0, -4.2), (6.4, -4.2), '6.4 m', (-40, 8)); dim((-.2, -4.0), (19.0, 6.2), '', (0, 0)); t = px(13.2, 0.4); d.text((t[0] - 60, t[1] + 60), 'slope 28°', font=F(28, True), fill=AC)
S.save(os.path.join(O, 'terrace_village_concept.jpg'), quality=90)
