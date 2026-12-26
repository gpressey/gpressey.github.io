"""Buildings. Footprints: City of Toronto. Roof form and heights: fitted to the 1 m lidar surface. Roof colour: measured from
the 2025 orthophoto. Wall material: OpenStreetMap where tagged, otherwise a seeded guess in the local palette (flag g=1)."""
import numpy as np, json, pickle, sys, struct
from multiprocessing import Pool
import shapely, mapbox_earcut as earcut
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.strtree import STRtree
from shapely.ops import unary_union
from geo import *; from ground import poly, sm, tri
from lay import osm
BB = box(-HX+1, -HZ+1, HX-1, HZ-1)
STN = box(-20, 85, 60, 310)   # Cedarvale station: modelled by hand in js/station.js
def init():
    global H, DSM, ORT, ROADS, RT, OTHERS, OT, RD
    H = np.load('work/h.npy'); DSM = np.load('work/dsm.npy'); ORT = np.load('work/ortho.npy', mmap_mode='r')
    L = pickle.load(open('work/layers.pkl', 'rb')); RD = L['road'].difference(L['highway'].buffer(.5)); ROADS = [g for g in RD.geoms]; RT = STRtree(ROADS); OTHERS = L['bld']; OT = STRtree(OTHERS)
def rect_of(p):
    r = p.minimum_rotated_rectangle; c = np.array(r.exterior.coords)[:4]; a, b = c[1]-c[0], c[2]-c[1]
    if np.hypot(*a) < np.hypot(*b): a, b = b, -a
    L, W = np.hypot(*a), np.hypot(*b); return c.mean(0), a/L, np.array([-a[1], a[0]])/L, L/2, W/2
def shapes(q, l, w):
    u, v = np.abs(q[:,0]), np.abs(q[:,1])
    return {'flat': np.zeros(len(q)), 'gable': np.clip(1-v/w, 0, 1), 'gableX': np.clip(1-u/l, 0, 1), 'hip': np.clip(np.minimum(w-v, l-u)/w, 0, 1)}
def one(job):
    i, p, props, tags = job; rng = np.random.default_rng(int(props['OBJECTID'])); sub = props['SUBTYPE_DESC']; p = p.simplify(.12)
    if p.geom_type != 'Polygon': p = max(p.geoms, key=lambda g: g.area)
    p = shapely.orient_polygons(p) if hasattr(shapely, 'orient_polygons') else p
    A = p.area
    if A < 9 or STN.contains(p.centroid): return None
    c, ax, ay, l, w = rect_of(p); R = np.array([ax, ay]); er = p.buffer(-.7); b = p.bounds
    X, Z = np.meshgrid(np.arange(np.floor(b[0]), b[2]+1), np.arange(np.floor(b[1]), b[3]+1)); pts = np.c_[X.ravel(), Z.ravel()]
    ins = pts[shapely.contains_xy(er if not er.is_empty else p, *pts.T)]
    ring = np.array(p.exterior.coords); base = float(np.min(sm(H, *ring.T))); mid = float(np.median(sm(H, *ring.T)))
    dh = props.get('DERIVED_HEIGHT') or 0; kind = 'flat'; eave = max(2.4, dh or 3); rise = 0
    if len(ins) >= 6:
        z = sm(DSM, *ins.T)-mid; hi = np.percentile(z, 50); ok = z > 1.5
        if ok.sum() >= 5:
            q = (ins-c)@R.T; best = None
            for k, s in shapes(q, l, w).items():
                m = ok.copy(); e, r = np.median(z[ok]), 0
                for _ in range(6):                          # trimmed fit: overhanging trees and chimneys drop out
                    M = np.c_[np.ones(m.sum()), s[m]]
                    if k == 'flat': e, r = np.median(z[m]), 0
                    else:
                        (e, r), *_ = np.linalg.lstsq(M, z[m], rcond=None); run = l if k == 'gableX' else w; r = np.clip(r, .22*run, 1.15*run); e = np.median(z[m]-r*s[m])
                    d = np.abs(z-e-r*s); m = ok & (d < max(.45, np.percentile(d[ok], 70)))
                err = np.sort(d[ok])[:max(5, int(.75*ok.sum()))].mean()+{'flat': .0, 'hip': .04, 'gable': .05, 'gableX': .09}[k]
                if best is None or err < best[0]: best = (err, k, e, r)
            err, kind, eave, rise = best
            if dh and err > 1.2: eave = max(2.4, dh-rise*.5)
    lev = tags.get('building:levels'); lev = int(float(lev)) if lev and lev.replace('.', '').isdigit() else None
    ot = tags.get('building', '')
    if sub == 'Garage' or A < 42: typ = 'garage'; eave = float(np.clip(eave, 2.2, 3.2)); rise = min(rise, 1.6)
    elif eave > 12.5 or (ot == 'apartments'): typ = 'apt'
    elif ot in ('retail', 'commercial') or tags.get('shop'): typ = 'shop'
    elif ot in ('industrial', 'service'): typ = 'ind'
    elif ot in ('school', 'synagogue', 'church', 'sports_centre', 'public', 'train_station', 'office') or tags.get('amenity') in ('school', 'place_of_worship'): typ = 'inst'
    elif ot in ('terrace',): typ = 'house'
    elif A > 330: typ = 'inst' if eave > 4 else 'shop'
    else: typ = 'house'
    if typ == 'house':
        eave = float(np.clip(eave, 2.7, 9.5))
        if kind == 'flat' and A < 260 and not tags.get('roof:shape') == 'flat' and rng.random() < .55: kind = 'hip'; rise = w*.5; eave = max(2.8, eave-rise*.45)
    if typ in ('apt', 'shop', 'ind') and (A > 260 or eave > 9): kind = 'flat'; rise = 0
    if typ == 'apt': eave = max(eave, 6)
    if kind != 'flat' and w < 1.5: kind = 'flat'
    # roof colour from the aerial
    ii = np.clip(((ins[:,1]+HZ)*4).astype(int), 0, ORT.shape[0]-1); jj = np.clip(((ins[:,0]+HX)*4).astype(int), 0, ORT.shape[1]-1)
    if len(ins) > 3:
        col = ORT[ii, jj].astype(float); g = col[:,1]-(col[:,0]+col[:,2])/2; lum = col.mean(1); m = (g < 9) & (lum > np.percentile(lum, 35)); rc = np.median(col[m], 0) if m.sum() > 2 else np.array([105, 98, 92.])
    else: rc = np.array([105, 98, 92.])
    rc = np.clip(((rc/255)**1.25*255*.92), 22, 225)
    # front: the wall that faces, and is nearest, a street
    E = np.c_[ring[:-1], ring[1:]]; mid2 = (E[:, :2]+E[:, 2:])/2; d = E[:, 2:]-E[:, :2]; ln = np.hypot(*d.T); nn = np.c_[d[:,1], -d[:,0]]/ln[:, None]
    if p.contains(Point(mid2[np.argmax(ln)]+nn[np.argmax(ln)]*.05)): nn = -nn
    front = -1; fd = 1e9; sc = []
    for k in range(len(E)):
        if ln[k] < 1.2: sc.append(99); continue
        j = RT.nearest(Point(mid2[k])); g = ROADS[j]; s = shapely.shortest_line(Point(mid2[k]), g); v = np.array(s.coords[1])-mid2[k]; D = np.hypot(*v)
        cosv = v@nn[k]/(D+1e-6); sc.append(D+(1-cosv)*14-min(ln[k], 9)*.55+(0 if cosv > .5 else 25))
    sc = np.array(sc); front = int(np.argmin(sc)); fn = nn[front]; facing = (nn@fn > .8) & (sc < sc[front]+7)
    dist = float(shapely.distance(Point(mid2[front]), RD))
    if typ == 'apt' or typ == 'inst': facing = np.ones(len(E), bool)
    if typ == 'shop': facing = facing | (sc < sc[front]+6)
    party = np.zeros(len(E), bool)
    for k in range(len(E)):
        o = Point(mid2[k]+nn[k]*.7)
        for j in OT.query(o):
            if j != i and OTHERS[j].contains(o): party[k] = True
    oh = 0 if kind == 'flat' else (.25 if typ == 'garage' else .42)
    slope = rise/(l if kind == 'gableX' else w) if rise else 0
    def hf(q):
        q = (np.atleast_2d(q)-c)@R.T; return shapes(q, l, w)[kind]*rise
    # roof faces
    o = p.buffer(oh, join_style=2) if oh else p; F = []
    big = 60
    def loc(*q): return Polygon([c+np.array(k)@R for k in q])
    L2, W2 = l+big, w+big
    if kind == 'flat': faces = [o]
    elif kind == 'gable': faces = [loc((-L2,0),(L2,0),(L2,W2),(-L2,W2)), loc((-L2,-W2),(L2,-W2),(L2,0),(-L2,0))]
    elif kind == 'gableX': faces = [loc((0,-W2),(L2,-W2),(L2,W2),(0,W2)), loc((-L2,-W2),(0,-W2),(0,W2),(-L2,W2))]
    else:
        t = l-w; faces = [loc((-t,0),(t,0),(t+W2,W2),(-t-W2,W2)), loc((-t,0),(-t-W2,-W2),(t+W2,-W2),(t,0)), loc((t,0),(t+W2,-W2),(t+W2,W2)), loc((-t,0),(-t-W2,W2),(-t-W2,-W2))]
    def rh(v):                                             # like hf but runs on below the eave for the overhang
        q = (v-c)@R.T; u, vv = np.abs(q[:,0]), np.abs(q[:,1]); s = {'gable': 1-vv/w, 'gableX': 1-u/l, 'hip': np.minimum(w-vv, l-u)/w}[kind]; return np.minimum(s, 1)*rise
    top = mid+eave
    for f in faces:
        g = o.intersection(f) if kind != 'flat' else f
        for v, t in tri(g):
            y = np.full(len(v), top) if kind == 'flat' else top+rh(v); F.append((np.c_[v[:,0], y, v[:,1]], t))
    # walls, split where the roof line bends
    W_ = []
    for k in range(len(E)):
        a, b_ = E[k,:2], E[k,2:]; ts = [0, 1]
        if kind in ('gable', 'gableX'):
            qa, qb = (a-c)@R.T, (b_-c)@R.T
            for x0, x1 in ((qa[0], qb[0]), (qa[1], qb[1])):
                if x0*x1 < 0: ts.append(x0/(x0-x1))
        ts = np.unique(np.round(ts, 4)); P = a+(b_-a)*ts[:, None]; hh = hf(P)
        if kind == 'hip': hh = hh*0
        for s in range(len(ts)-1):
            W_.append((P[s][0], P[s][1], P[s+1][0], P[s+1][1], hh[s], hh[s+1], ts[s]*ln[k], ln[k], (1 if facing[k] else 0)|(2 if party[k] else 0)|(4 if k == front else 0)))
    mat = tags.get('building:material'); guess = mat is None
    f = dict(id=i, t=typ, k=kind, e=round(eave, 2), r=round(rise, 2), b=round(base, 2), m=round(mid, 2), rc=[int(v) for v in rc], mat=mat, col=tags.get('building:colour'), lev=lev, name=tags.get('name'), A=round(A, 1),
             c=[round(float(v), 2) for v in c], ax=[round(float(v), 4) for v in ax], l=round(l, 2), w=round(w, 2), f=[round(float(v), 2) for v in (*E[front], *nn[front])], fd=round(dist, 1), s=int(rng.integers(0, 65536)), g=int(guess), shop=tags.get('shop_n'))
    return f, W_, F
def main():
    N, P, W, _ = osm(); O = [];
    for w in W:
        if 'building' in w['tags'] and len(w['nodes']) > 3:
            q = Polygon([P[n] for n in w['nodes']]).buffer(0)
            if q.area > 1: O.append((q, w['tags']))
    T = STRtree([o[0] for o in O]); L = pickle.load(open('work/layers.pkl', 'rb')); BL = L['bld']
    shops = [(P[i], t.get('name'), t.get('shop') or t.get('amenity')) for i, (_, _, t) in N.items() if t.get('name') and (t.get('shop') or t.get('amenity') in ('cafe', 'restaurant', 'fast_food', 'bank', 'bar', 'pub', 'pharmacy', 'dentist', 'doctors', 'ice_cream', 'post_office', 'money_transfer', 'veterinary', 'clinic'))]
    ST = STRtree([Point(s[0]) for s in shops])
    feats = [f for f in load('building')]; polys = [poly(f) for f in feats]; full = box(-HX, -HZ, HX, HZ); sel = [(f, q) for f, q in zip(feats, polys) if q.intersects(full)]
    jobs = []
    for i, (f, q) in enumerate(sel):
        if not BB.contains(q): continue
        t = {}; ba = 0
        for j in T.query(q):
            a = q.intersection(O[j][0]).area
            if a > ba and a > .3*q.area: ba = a; t = dict(O[j][1])
        n = [shops[j][1] for j in ST.query(q.buffer(2.5)) if q.distance(Point(shops[j][0])) < 2.5]
        if n: t['shop'] = 'yes'; t['shop_n'] = n[:4]
        if n and t.get('building') in ('apartments',): t.pop('shop')
        jobs.append((i, q, f['properties'], t))
    with Pool(10, initializer=init) as p: R = [r for r in p.map(one, jobs, chunksize=20) if r]
    # binary: walls (f32 x8 + building index), roofs (pos)
    info = []; WB = []; RV = []; RT_ = []; RB = []; n = 0
    for bi, (f, w_, F) in enumerate(R):
        info.append(f); WB += [(*w, bi) for w in w_]
        for v, t in F: RV.append(v); RT_.append(t+n); RB.append(np.full(len(v), bi)); n += len(v)
    wb = np.array(WB, 'f4'); rv = np.vstack(RV).astype('f4'); rt = np.vstack(RT_).astype('u4'); rb = np.concatenate(RB).astype('u2')
    a = rv[rt]; ny = (a[:,1,2]-a[:,0,2])*(a[:,2,0]-a[:,0,0])-(a[:,1,0]-a[:,0,0])*(a[:,2,2]-a[:,0,2]); rt[ny < 0] = rt[ny < 0][:, ::-1]
    open('site/buildings.bin', 'wb').write(b''.join(x.tobytes()+b'\0'*(-len(x.tobytes()) % 4) for x in (wb, rv, rt, rb)))
    json.dump(dict(n=[len(wb), len(rv), len(rt)*3], b=info), open('site/buildings.json', 'w'), separators=(',', ':'))
    from collections import Counter
    print(len(info), 'buildings', Counter(f['t'] for f in info), Counter(f['k'] for f in info), 'walls', len(wb), 'roof tris', len(rt), 'tagged material', sum(1-f['g'] for f in info))
    print('tallest', sorted([(f['e'], f['name'], f['c']) for f in info], key=lambda t: -t[0])[:18])
if __name__ == '__main__': main()
