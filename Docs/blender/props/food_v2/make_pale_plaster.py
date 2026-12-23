"""Recolour the clay_plaster scan to the pale loess of the dirt walls: python make_pale_plaster.py <out.tif>   (run from the addon root)"""
import sys, numpy as np
from PIL import Image
a = np.asarray(Image.open("Assets/Props/Bamiyan/Textures/Bamiyan_ClayPlaster_BCR.tif"), float)/255; l = np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4)[..., :3]
target = np.array([.365, .258, .160]); g = l/l.mean((0, 1)); g = np.clip(g.mean(2, keepdims=True)*.75+g*.25, 0, 4)**1.35; l = np.clip(g/g.mean((0, 1))*target, 0, 1)   # keep the scan's own variation, a little stronger
c = np.where(l <= .0031308, l*12.92, 1.055*l**(1/2.4)-.055); Image.fromarray((np.dstack([c, a[..., 3]])*255+.5).astype(np.uint8), "RGBA").save(sys.argv[1], compression="tiff_lzw")
