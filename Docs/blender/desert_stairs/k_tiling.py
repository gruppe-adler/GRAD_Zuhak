import re, sys, json
d = sys.argv[1]
mpu = json.load(open(d + '/Stairs_DesertStone_01_report.json'))['m_per_uv_unit']
p = d + '/Data/Stairs_DesertStone_01.emat'; s = open(p).read()
for i, r in ((1, 2.0), (2, 2.7), (3, 1.6), (4, 1.6)):
    t = round(mpu / r, 2)
    s = re.sub(r'(UVTransform_%d MatUVTransform \{\n  TilingU )[\d.]+(\n  TilingV )[\d.]+' % i, lambda m: m.group(1) + str(t) + m.group(2) + str(t), s)
open(p, 'w', newline='\n').write(s); print("tiling updated for m/uv", mpu)
