import math,sys,urllib.request,concurrent.futures as cf,io
from PIL import Image
z=20;B=(-79.4475,43.6938,-79.4270,43.7105)
def t(lo,la): n=2**z;r=math.radians(la);return (lo+180)/360*n,(1-math.asinh(math.tan(r))/math.pi)/2*n
x0,y1=map(int,t(B[0],B[1]));x1,y0=map(int,t(B[2],B[3]))
print(x0,x1,y0,y1,(x1-x0+1)*(y1-y0+1))
im=Image.new('RGB',((x1-x0+1)*256,(y1-y0+1)*256))
def g(a):
    x,y=a
    for k in range(4):
        try: return a,urllib.request.urlopen(urllib.request.Request(f'https://gis.toronto.ca/arcgis/rest/services/basemap/cot_ortho_2025_color_8cm/MapServer/tile/{z}/{y}/{x}',headers={'User-Agent':'map-builder/1.0'}),timeout=40).read()
        except Exception as e: pass
    return a,None
bad=0
with cf.ThreadPoolExecutor(16) as p:
    for (x,y),b in p.map(g,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]):
        if b: im.paste(Image.open(io.BytesIO(b)).convert('RGB'),((x-x0)*256,(y-y0)*256))
        else: bad+=1
im.save('ortho.png' if 0 else 'ortho.jpg',quality=92);print('bad',bad,im.size)
open('ortho.txt','w').write(f'{z} {x0} {y0}')
