"""Trees: crown tops found in the lidar canopy model; City street-tree records supply species and trunk size where they match."""
import numpy as np, json, pickle
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import cv2, shapely
from geo import *; from ground import sm
SP = ['maple', 'redmaple', 'crimson', 'oak', 'locust', 'linden', 'elm', 'birch', 'ginkgo', 'blossom', 'white', 'spruce', 'pine', 'cedar', 'plane']
def species(n):
    n = n.lower()
    for k, v in (('crimson', 'crimson'), ('schwedler', 'crimson'), ('freeman', 'redmaple'), ('maple, red', 'redmaple'), ('maple, japanese', 'crimson'), ('maple', 'maple'), ('oak', 'oak'), ('beech', 'oak'), ('locust', 'locust'), ('coffee', 'locust'), ('linden', 'linden'), ('basswood', 'linden'), ('katsura', 'ginkgo'),
                 ('elm', 'elm'), ('hackberry', 'elm'), ('zelkova', 'elm'), ('ash', 'elm'), ('birch', 'birch'), ('ginkgo', 'ginkgo'), ('tulip', 'ginkgo'), ('magnolia', 'blossom'), ('cherry', 'blossom'), ('apple', 'blossom'), ('redbud', 'blossom'), ('plum', 'blossom'), ('serviceberry', 'white'), ('pear', 'white'), ('lilac', 'white'), ('dogwood', 'white'), ('hawthorn', 'white'),
                 ('spruce', 'spruce'), ('fir', 'spruce'), ('hemlock', 'spruce'), ('pine', 'pine'), ('cedar', 'cedar'), ('juniper', 'cedar'), ('yew', 'cedar'), ('plane', 'plane'), ('catalpa', 'linden')):
        if k in n: return v
    return 'maple'
def main():
    h, dsm, o = np.load('work/h.npy'), np.load('work/dsm.npy'), np.load('work/ortho.npy', mmap_mode='r')
    L = pickle.load(open('work/layers.pkl', 'rb')); c = dsm-h; m = np.zeros(c.shape, 'u1')
    for p in L['bld']+[L['bridge']]:
        for q in getattr(p, 'geoms', [p]): cv2.fillPoly(m, [np.round(np.array(q.exterior.coords)+[HX, HZ]).astype(np.int32)], 1)
    m[int(85+HZ):int(310+HZ), int(-25+HX):int(50+HX)] = 1
    bm = m.copy(); m = ndi.binary_dilation(m, iterations=1)
    g = o[2::4, 2::4].astype('f4')[:c.shape[0], :c.shape[1]]; g = np.pad(g, ((0, c.shape[0]-g.shape[0]), (0, c.shape[1]-g.shape[1]), (0, 0)), 'edge'); gs = ndi.gaussian_filter(g, (1, 1, 0)); green = gs[..., 1]-(gs[..., 0]+gs[..., 2])/2
    c = np.where(bm > 0, 0, np.clip(c, 0, 32)); wire = ndi.grey_opening(c, 3); s = ndi.gaussian_filter(wire, 1.0)
    big = ndi.maximum_filter(s, footprint=cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)).astype(bool)); small = ndi.maximum_filter(s, 5)
    pk = ((s == big) | ((s == small) & (s < 8))) & (s > 2.6) & (green > 1.5) & (bm == 0); r, q = np.nonzero(pk); x, z, ht = q-HX, r-HZ, c[r, q]
    ht = np.maximum(ht, s[r, q]); 
    # crown radius: walk out until the canopy falls below 45 %
    rad = np.full(len(x), 1.0)
    for k in range(1, 9):
        a = np.linspace(0, 2*np.pi, 12, endpoint=False); v = np.mean([np.minimum(s[np.clip(r+np.round(k*np.sin(t)).astype(int), 0, c.shape[0]-1), np.clip(q+np.round(k*np.cos(t)).astype(int), 0, c.shape[1]-1)], ht) for t in a], 0)
        rad = np.where((v > .45*ht) & (rad >= k-.01), k+1.0, rad)
    rad = np.clip(rad*.92, 1.2, .52*ht+1.2); T = [[*t] for t in zip(x, z, ht, rad)]; sp = [None]*len(T); src = [0]*len(T); kd = cKDTree(np.c_[x, z])
    N = 0; add = 0
    for f in load('uftree'):
        X, Z = ll2xz(*f['geometry']['coordinates'][:2]); 
        if abs(X) > HX-2 or abs(Z) > HZ-2: continue
        name = f['properties']['SPECIES_COMMON_NAME'] or 'maple'; k = species(name); d = f['properties']['TREE_SIZE_DBH'] or 5; dd, j = kd.query([X, Z]); N += 1
        if dd < 4.5 and sp[j] is None: sp[j] = k; T[j][0], T[j][1] = float(X)*.7+T[j][0]*.3, float(Z)*.7+T[j][1]*.3; src[j] = 1
        elif bm[min(int(Z+HZ), bm.shape[0]-1), min(int(X+HX), bm.shape[1]-1)] == 0: hh = float(np.clip(2.6+d*.27, 2.8, 16)); T.append([float(X), float(Z), hh, float(np.clip(.7+d*.09, .8, 6))]); sp.append(k); src.append(1); add += 1
    rng = np.random.default_rng(4); road = L['road']; import shapely
    for i, t in enumerate(T):
        if sp[i]: continue
        xx, zz = t[0], t[1]; a = min(int((zz+HZ)*4), o.shape[0]-1); b = min(int((xx+HX)*4), o.shape[1]-1); w = np.asarray(o[max(a-5, 0):a+6, max(b-5, 0):b+6]).reshape(-1, 3).astype(float); cc = np.percentile(w, 60, axis=0); lum = cc.mean(); slim = t[3]/t[2]
        if cc[0] > cc[1]+4: sp[i] = 'crimson'
        elif lum < 62 and slim < .3 and t[2] > 5: sp[i] = rng.choice(['spruce', 'pine', 'cedar'], p=[.55, .2, .25])
        elif t[2] < 5: sp[i] = rng.choice(['cedar', 'white', 'blossom', 'maple', 'linden'], p=[.3, .2, .2, .15, .15])
        elif -80 < xx < 85: sp[i] = rng.choice(['maple', 'elm', 'locust', 'linden'], p=[.45, .3, .1, .15])
        else: sp[i] = rng.choice(['maple', 'oak', 'elm', 'linden', 'locust', 'redmaple', 'birch', 'ginkgo'], p=[.42, .13, .14, .1, .07, .07, .04, .03])
    P = np.array([t[:2] for t in T]); bad = shapely.contains_xy(road.buffer(-.4), P[:,0], P[:,1]) | shapely.contains_xy(L['bridge'], P[:,0], P[:,1]) | (np.abs(P[:,0]) > HX-1.5) | (np.abs(P[:,1]) > HZ-1.5)
    for i in np.nonzero(bad)[0]:                             # crown apex can sit over the road; the trunk does not
        q = shapely.shortest_line(shapely.Point(P[i]), road.boundary)
        if q.length < 4: v = np.array(q.coords[1])-P[i]; T[i][0] += v[0]*(1+1.0/(q.length+.1)); T[i][1] += v[1]*(1+1.0/(q.length+.1)); bad[i] = False
    out = np.array([[t[0], float(sm(h, t[0], t[1])), t[1], t[2], t[3], SP.index(sp[i]), src[i]] for i, t in enumerate(T) if not bad[i]], 'f4'); out.tofile('site/trees.bin'); np.save('work/trees.npy', out)
    print(len(out), 'trees; city records in area', N, 'matched', sum(src)-add, 'added young', add, 'median h', np.median(out[:,3]), 'max', out[:,3].max(), {SP[k]: int((out[:,5] == k).sum()) for k in range(len(SP))})
if __name__ == '__main__': main()
