"""Shared frame. x = 'map east', z = 'map south' (metres), origin = centre of the owner's screenshot.
The street grid here sits 14.2 deg off true north, so the model is turned to match the map people know."""
import os, json, math, numpy as np
from pyproj import Transformer
RAW = os.environ.get('MARLEE_RAW', 'raw')
ROT = math.radians(14.199); CX, CY = 309871.44, 4840178.57   # NAD83(CSRS) / MTM 10 (EPSG:2952)
HX, HZ = 588.0, 612.0                                        # half extents of the model
Y0 = 165.0                                                   # y = elevation - Y0
_t = Transformer.from_crs(4326, 2952, always_xy=True); _i = Transformer.from_crs(2952, 4326, always_xy=True)
C, S = math.cos(ROT), math.sin(ROT)
def mtm2xz(X, Y):
    dx, dy = np.asarray(X) - CX, np.asarray(Y) - CY
    return dx * C + dy * S, -(-dx * S + dy * C)
def xz2mtm(x, z):
    x, n = np.asarray(x, float), -np.asarray(z, float)
    return CX + x * C - n * S, CY + x * S + n * C
def ll2xz(lon, lat): return mtm2xz(*_t.transform(np.asarray(lon), np.asarray(lat)))
def xz2ll(x, z): return _i.transform(*xz2mtm(x, z))
def load(k): return json.load(open(f'{RAW}/gis/{k}.json'))['features']
