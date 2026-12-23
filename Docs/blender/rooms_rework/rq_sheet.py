"""Contact sheet: rq_sheet.py <out.jpg> <cell width> <columns> <title=png> ...   (plain Python, Pillow)"""
import sys
from PIL import Image, ImageDraw, ImageFont
out, w, cols = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cells = []
for a in sys.argv[4:]:
    t, p = a.split('=', 1)
    im = Image.open(p).convert('RGB')
    im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype('arial.ttf', max(12, w // 40))
    b = d.textbbox((8, 6), t, font=f)
    d.rectangle((0, 0, b[2] + 8, b[3] + 6), fill=(0, 0, 0))
    d.text((8, 6), t, font=f, fill=(255, 255, 255))
    cells.append(im)
h = max(c.height for c in cells)
rows = (len(cells) + cols - 1) // cols
sh = Image.new('RGB', (cols * w + (cols - 1) * 4, rows * h + (rows - 1) * 4), (40, 40, 40))
for i, c in enumerate(cells):
    sh.paste(c, ((i % cols) * (w + 4), (i // cols) * (h + 4)))
sh.save(out, quality=88)
print(out, sh.size)
