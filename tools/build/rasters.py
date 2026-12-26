"""Resample lidar (1 m) and the 2025 orthophoto into the model frame. Output: work/*.npy"""
import numpy as np, rasterio, math, os
from rasterio.warp import transform as tr
from PIL import Image
from geo import *
Image.MAX_IMAGE_PIXELS = None
os.makedirs('work', exist_ok=True)
def bil(a, r, c):
    r = np.clip(r, 0, a.shape[0]-1.001); c = np.clip(c, 0, a.shape[1]-1.001); i = r.astype(int); j = c.astype(int); f = r-i; g = c-j
    if a.ndim == 3: f = f[..., None]; g = g[..., None]
    return (a[i,j]*(1-f)*(1-g)+a[i+1,j]*f*(1-g)+a[i,j+1]*(1-f)*g+a[i+1,j+1]*f*g).astype('f4')
def grid(step):
    x = np.arange(-HX, HX+step/2, step); z = np.arange(-HZ, HZ+step/2, step); return np.meshgrid(x, z)
X, Z = grid(1.0); lo, la = xz2ll(X, Z)
for k in ('dtm', 'dsm'):
    with rasterio.open(f'{RAW}/{k}.tif') as s:
        a = s.read(1); px, py = tr('EPSG:4326', s.crs, lo.ravel(), la.ravel()); T = ~s.transform
        c = T.a*np.array(px)+T.c-.5; r = T.e*np.array(py)+T.f-.5
    np.save(f'work/{k}.npy', bil(a, r, c).reshape(X.shape) - Y0)
z0, x0, y0 = map(int, open(f'{RAW}/ortho.txt').read().split()); o = np.asarray(Image.open(f'{RAW}/ortho.jpg'))
X, Z = grid(0.25); out = np.zeros(X.shape+(3,), 'u1')
for i in range(0, X.shape[0], 200):
    lo, la = xz2ll(X[i:i+200], Z[i:i+200]); n = 2**z0*256; r = np.radians(la)
    out[i:i+200] = bil(o, (1-np.arcsinh(np.tan(r))/math.pi)/2*n-y0*256-.5, (lo+180)/360*n-x0*256-.5)
np.save('work/ortho.npy', out); print(out.shape)
