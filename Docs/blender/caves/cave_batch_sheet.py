"""Review sheet for one piece: plan, two sections, eye views and close-ups on one PNG with a caption.
  python -I cave_batch_sheet.py <render folder> <id> <title> <caption line> [<caption line> ...]
Reads <id>_plan.png, <id>_section.png, <id>_section_x.png, <id>_in1..3.png, <id>_close_wall.png, <id>_close_island.png (whatever exists) and writes <id>_sheet.png.
Layout: top row plan + two sections (the overview you asked for), second row up to three eye views, third row the close-ups."""
import os, sys
from PIL import Image, ImageDraw, ImageFont

folder, pid, title = sys.argv[1:4]
caps = sys.argv[4:]
W = 1300
rows = [['plan', 'section', 'section_x'], ['in1', 'in2', 'in3'], ['close_wall', 'close_island']]
try:
    f1, f2 = ImageFont.truetype('arial.ttf', 30), ImageFont.truetype('arial.ttf', 19)
except Exception:
    f1 = f2 = ImageFont.load_default()
parts = []
for r in rows:
    ims = [Image.open(os.path.join(folder, '%s_%s.png' % (pid, k))).convert('RGB') for k in r if os.path.exists(os.path.join(folder, '%s_%s.png' % (pid, k)))]
    labels = [k for k in r if os.path.exists(os.path.join(folder, '%s_%s.png' % (pid, k)))]
    if not ims:
        continue
    h = 420 if r[0] == 'plan' else 330
    tw = W // 3
    row = Image.new('RGB', (W, h + 22), (24, 24, 26))
    d = ImageDraw.Draw(row)
    for i, (im, lb) in enumerate(zip(ims, labels)):
        s = min(tw / im.width, h / im.height)
        im2 = im.resize((int(im.width * s), int(im.height * s)))
        row.paste(im2, (i * tw + (tw - im2.width) // 2, 22))
        d.text((i * tw + 6, 2), lb, fill=(200, 200, 205), font=f2)
    parts.append(row)
head = Image.new('RGB', (W, 44 + 26 * len(caps)), (24, 24, 26))
d = ImageDraw.Draw(head)
d.text((8, 4), title, fill=(255, 255, 255), font=f1)
for i, c in enumerate(caps):
    d.text((8, 44 + 26 * i), c, fill=(210, 210, 214), font=f2)
sheet = Image.new('RGB', (W, head.height + sum(p.height for p in parts)), (24, 24, 26))
sheet.paste(head, (0, 0))
y = head.height
for p in parts:
    sheet.paste(p, (0, y))
    y += p.height
sheet.save(os.path.join(folder, '%s_sheet.png' % pid))
print('wrote', os.path.join(folder, '%s_sheet.png' % pid), sheet.size)
