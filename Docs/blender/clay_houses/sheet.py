import sys
from PIL import Image,ImageDraw
out,n,w,h=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]);fs=sys.argv[5:]
s=Image.new('RGB',(n*w,((len(fs)+n-1)//n)*h))
for i,f in enumerate(fs):
    im=Image.open(f).convert('RGB').resize((w-4,h-4));ImageDraw.Draw(im).text((4,4),f.replace('\\','/').split('/')[-1],fill=(255,0,0));s.paste(im,(i%n*w,i//n*h))
s.save(out,quality=88)
