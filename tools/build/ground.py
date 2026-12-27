"""Ground mesh: a 3 m lidar grid cut exactly along kerbs, sidewalks and project edges. Output site/data/ground.bin + work/layers.pkl"""
import numpy as np, json, pickle, os, sys
from multiprocessing import Pool
from scipy import ndimage as ndi
import shapely, mapbox_earcut as earcut, cv2
from shapely.geometry import Polygon, LineString, MultiPolygon, box, shape
from shapely.ops import unary_union, linemerge
from shapely.strtree import STRtree
from geo import *; import project
G = 3.0; NX, NZ = int(2*HX/G), int(2*HZ/G); BB = box(-HX, -HZ, HX, HZ)
def poly(f):
    g = f['geometry']; o = []
    if not g: return Polygon()
    for p in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']):
        r = [np.c_[ll2xz(np.array(q)[:,0], np.array(q)[:,1])] for q in p]; o.append(Polygon(r[0], r[1:]).buffer(0))
    return unary_union(o)
def clean(a, m):
    """fill masked cells smoothly from around them"""
    i = ndi.distance_transform_edt(m, return_distances=False, return_indices=True); f = a[tuple(i)]
    for s in (6, 3, 1.5): f = np.where(m, ndi.gaussian_filter(f, s), a)
    return f
def heights():
    d = np.load('work/dtm.npy')
    m = np.zeros(d.shape, 'u1')
    for p in LAY['bld']:
        for q in getattr(p, 'geoms', [p]): cv2.fillPoly(m, [np.round((np.array(q.exterior.coords)+[HX, HZ])).astype(np.int32)], 1)
    x = np.arange(d.shape[1])-HX; z = np.arange(d.shape[0])-HZ
    m = ndi.binary_dilation(m, iterations=1)
    m |= np.abs(d-ndi.median_filter(d, 21)) > 1.6 if False else m
    # spikes left by towers under construction / building cores in the bare-earth model
    X, Z = np.meshgrid(x, z); allen = (X > -75) & (X < 90)
    m |= ndi.binary_dilation((np.abs(d-ndi.median_filter(d[::1], 25)) > 1.5) & ~allen, iterations=3)
    d = clean(d, m); 
    s = ndi.gaussian_filter(d, .8); return s
def sm(h, x, z):
    c = np.clip(np.asarray(x)+HX, 0, h.shape[1]-1.001); r = np.clip(np.asarray(z)+HZ, 0, h.shape[0]-1.001); i = r.astype(int); j = c.astype(int); f = r-i; g = c-j
    return h[i,j]*(1-f)*(1-g)+h[i+1,j]*f*(1-g)+h[i,j+1]*(1-f)*g+h[i+1,j+1]*f*g
CL = dict(ground=0, road=1, walk=2, track=3, trail=4, bed=5, curb=6, platform=7, crossride=8)
OFF = {0:.05, 1:-.09, 2:.055, 3:.05, 4:.05, 5:.10, 6:.06, 7:.075, 8:.03}
def tri(p):
    o = []
    for q in getattr(p, 'geoms', [p]):
        if q.geom_type != 'Polygon' or q.area < 1e-4: continue
        rs = [np.array(q.exterior.coords)[:-1]]+[np.array(r.coords)[:-1] for r in q.interiors]
        v = np.vstack(rs); t = earcut.triangulate_float64(v, np.cumsum([len(r) for r in rs]).astype('u4')).reshape(-1, 3); o.append((v, t))
    return o
def cutcells(args):
    cells, parts = args; V, T, C = [], [], []; n = 0       # parts: list of (class, polygon), first match wins
    trees = [(c, STRtree(list(getattr(p, 'geoms', [p]))), list(getattr(p, 'geoms', [p]))) for c, p in parts if not p.is_empty]
    for x, z in cells:
        cell = box(x, z, x+G, z+G)
        for c, t, gs in trees:
            for k in t.query(cell):
                g = gs[k]
                if not g.intersects(cell): continue
                hit = cell if g.contains(cell) else cell.intersection(g)
                if hit.area < 1e-4: continue
                for v, tr in tri(hit): V.append(v); T.append(tr+n); C.append(np.full(len(v), c)); n += len(v)
                cell = cell.difference(g)
                if cell.is_empty: break
            if cell.is_empty: break
        if not cell.is_empty and cell.area > 1e-4:
            for v, tr in tri(cell): V.append(v); T.append(tr+n); C.append(np.full(len(v), 0)); n += len(v)
    return (np.vstack(V), np.vstack(T), np.concatenate(C)) if V else None
def curbs(roadp, h, cut, clip, low=()):
    """kerb: 15 cm top + face down to the road, dropped at driveways"""
    V, T = [], []; n = 0; ct = STRtree(cut)
    for g in getattr(roadp.boundary, 'geoms', [roadp.boundary]):
        for l in getattr(g.simplify(.03), 'geoms', [g.simplify(.03)]):
            c = np.array(l.segmentize(2.0).coords)
            if len(c) < 3: continue
            d = np.gradient(c, axis=0); d /= np.hypot(*d.T)[:, None]+1e-9; nn = np.c_[-d[:,1], d[:,0]]
            m = c[len(c)//2]+nn[len(c)//2]*.1
            if roadp.contains(shapely.Point(m)): nn = -nn      # point away from road
            o = c+nn*.16; pts = shapely.points(c); near = np.zeros(len(c), bool); q = ct.query(pts, predicate='dwithin', distance=.6) if len(cut) else np.zeros((2, 0), int); near[q[0]] = True
            top = np.where(near, -.055, .07); y = sm(h, *c.T); ins = shapely.contains(clip, pts) if clip is not None else np.ones(len(c), bool)
            P = np.stack([np.c_[c[:,0], y-.10, c[:,1]], np.c_[c[:,0], y+top, c[:,1]], np.c_[o[:,0], y+top, o[:,1]], np.c_[o[:,0], y-.02, o[:,1]]], 1)
            for i in range(len(c)-1):
                if not (ins[i] and ins[i+1]): continue
                a, b = P[i], P[i+1]; V.append(np.vstack([a, b]))
                for k in range(3): T += [[n+k, n+k+4, n+k+1], [n+k+1, n+k+4, n+k+5]]
                n += 8
    return (np.vstack(V), np.array(T)) if V else (np.zeros((0, 3)), np.zeros((0, 3), int))
def main():
    global LAY; from lay import layers; LAY = layers(poly); pickle.dump(LAY, open('work/layers.pkl', 'wb'))
    h = heights(); np.save('work/h.npy', h)
    P = LAY['project']; road, walk = unary_union([LAY['road'], LAY['busway']]), LAY['walk']; zone = P['zone']; shapely.prepare(zone)
    gx = -HX+G*np.arange(NX); gz = -HZ+G*np.arange(NZ); XX, ZZ = np.meshgrid(gx, gz); cells = np.c_[XX.ravel(), ZZ.ravel()]
    bx = shapely.box(cells[:,0], cells[:,1], cells[:,0]+G, cells[:,1]+G); inz = shapely.intersects(zone, bx)
    now = [(1, road), (2, unary_union([walk, LAY['median'], LAY['foot']])), (4, LAY['trail'])]
    keep = P['zone']; walk2 = unary_union([unary_union([walk, LAY['foot']]).difference(unary_union([P['track'], P['buffer'], P['trail'], P['rbuffer'], P['ramp'], P['platform'], P['greenway']])), P['walk']]).difference(P['mouths'])
    nxt = [(8, P['crossride']), (5, P['beds'].intersection(keep)), (7, P['platform']), (3, P['track'].difference(P['mouths'])), (4, unary_union([P['trail'], P['ramp'], P['greenway'], LAY['trail']])), (6, unary_union([P['buffer'], P['rbuffer']]).difference(P['mouths'])), (1, P['road']), (2, walk2)]
    jobs = []; tag = []
    TS = 98; tile = lambda c: (np.floor((c[:,0]+HX+.1)/TS)*100+np.floor((c[:,1]+HZ+.1)/TS)).astype(int)
    for name, sel, parts in (('base', ~inz, now), ('now', inz, now), ('next', inz, nxt)):
        cs = cells[sel]; t = tile(cs)
        for k in np.unique(t):
            c = cs[t == k]; w = box(*c.min(0), *(c.max(0)+G)); jobs.append((c, [(cl, p.intersection(w)) for cl, p in parts])); tag.append((name, int(k)))
    with Pool(10) as p: R = p.map(cutcells, jobs, chunksize=1)
    blob = []; meta = []; off = 0
    def put(kind, V3, C, T):
        nonlocal off
        # weld
        q = np.c_[np.round((V3[:,0]+HX+4)*50), np.round((V3[:,1]+20)*1000), np.round((V3[:,2]+HZ+4)*50), C].astype('u4'); u, i, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); T = inv.ravel()[T]; T = T[(T[:,0] != T[:,1]) & (T[:,1] != T[:,2]) & (T[:,0] != T[:,2])]
        a = u.astype('u2').tobytes(); b = T.astype('u4' if len(u) > 65535 else 'u2').tobytes(); b += b'\0'*(-len(b) % 4)
        blob.append(a+b); meta.append(dict(k=kind, v=len(u), i=int(T.size), o=off, w=4 if len(u) > 65535 else 2)); off += len(a)+len(b)
    offs = np.array([OFF[i] for i in range(9)])
    for (name, k), r in zip(tag, R):
        if r is None: continue
        v, t, c = r; a = v[t]; s = (a[:,1,0]-a[:,0,0])*(a[:,2,1]-a[:,0,1])-(a[:,1,1]-a[:,0,1])*(a[:,2,0]-a[:,0,0]); t[s > 0] = t[s > 0][:, ::-1]
        put(name, np.c_[v[:,0], sm(h, *v.T)+offs[c], v[:,1]], c, t)
    out = BB.difference(zone)
    for name, rp, clip in (('base', road, out), ('now', road, zone), ('next', P['road'], zone)):
        V, T = curbs(rp, h, LAY['cut'], clip.buffer(.01).intersection(BB.buffer(-.5)))
        for k in np.unique(tile(V[:, [0, 2]][::8])):
            seg = tile(V[:, [0, 2]][::8]) == k; vi = np.repeat(seg, 8); re = np.cumsum(vi)-1; ti = np.repeat(seg, 6); put(name, V[vi], np.full(vi.sum(), 6), re[T[ti]])
    os.makedirs('site', exist_ok=True); open('site/ground.bin', 'wb').write(b''.join(blob)); json.dump(meta, open('site/ground.json', 'w'))
    print('ground', off/1e6, 'MB; tris', {k: sum(m['i'] for m in meta if m['k'] == k)//3 for k in ('base', 'now', 'next')})
    X, Z = np.meshgrid(-HX+2*np.arange(int(HX)+1), -HZ+2*np.arange(int(HZ)+1)); np.round((sm(h, X, Z)+20)*1000).astype('u2').tofile('site/height.bin'); print(X.shape)
if __name__ == '__main__': main()
