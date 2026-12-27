"""Run after pack, from the folder that holds work/. Adds buildings the City footprint layer lacks (newer than the layer, or on an outline
cut by the edge of the model) and corrects fronts guessed wrong, from street photos. Usage: python building_fix.py path/to/model/data (once)"""
import sys, gzip, json, numpy as np, cv2, shapely
from shapely.geometry import Polygon, box
import buildings as Bd
from geo import *; from ground import sm, tri
from lay import osm
D = sys.argv[1]; J = json.loads(gzip.open(f'{D}/buildings.json.gz').read()); raw = gzip.open(f'{D}/buildings.bin.gz').read(); nw, nr, nt = J['n']; o = 0; B = J['b']
assert not any(b.get('x') for b in B), 'already done'
W = np.frombuffer(raw, 'f4', nw*10, o).reshape(-1, 10).copy(); o += nw*40; RP = np.frombuffer(raw, 'f4', nr*3, o).reshape(-1, 3); o += nr*12; RI = np.frombuffer(raw, 'u4', nt, o); o += nt*4; RB = np.frombuffer(raw, 'u2', nr, o)
WB, RV, RT, RN = [W], [RP], [RI], [RB]; n = nr
# 1. the corner of Livingstone: beige, and the door is on Livingstone, not Marlee (street photo)
i = next(k for k, b in enumerate(B) if abs(b['c'][0]+293.32)+abs(b['c'][1]-222.71) < .1); w = np.nonzero(W[:, 9] == i)[0]
k = max((q for q in w if W[q, 1] > 228 and W[q, 3] > 228), key=lambda q: (W[q, 0]+W[q, 2])/2); W[w, 8] = 0; W[k, 8] = 5; B[i].update(f=[round(float(v), 2) for v in (*W[k, :4], 0, 1)], mat='plaster', col='beige')
def put(f, w_, F):
    global n
    bi = len(B); f['id'] = 5000+bi; f['x'] = 1; B.append(f); WB.append(np.array([(*q, bi) for q in w_], 'f4'))
    for v, t in F: RV.append(np.asarray(v, 'f4')); RT.append((np.asarray(t)+n).astype('u4').ravel()); RN.append(np.full(len(v), bi, 'u2')); n += len(v)
# 2. outlines from OpenStreetMap where the model has nothing
m = np.zeros((int(2*HZ)+1, int(2*HX)+1), 'u1')
for a in W: cv2.line(m, (round(a[0]+HX), round(a[1]+HZ)), (round(a[2]+HX), round(a[3]+HZ)), 1, 1)
boxes = [(b['c'], b['ax'], b['l'], b['w']) for b in B]
def taken(q):
    p = np.array([[x, z] for x in np.arange(*q.bounds[::2], 1.5) for z in np.arange(*q.bounds[1::2], 1.5) if q.contains(shapely.Point(x, z))]); hit = np.zeros(len(p), bool)
    for c, a, l, w_ in boxes: d = p-c; hit |= (abs(d@a) < l) & (abs(d@[-a[1], a[0]]) < w_)
    return hit.mean() if len(p) else 1
Bd.init(); N, P, Ws, _ = osm(); STATIONS = [(-68, 298), (-5, 347), (113, 289)]; TOWN = box(-232, 285, -192, 321); added = 0
for w_ in Ws:
    if 'building' not in w_['tags'] or len(w_['nodes']) < 4: continue
    q = Polygon([P[a] for a in w_['nodes']]).buffer(0)
    if q.geom_type != 'Polygon' or q.area < 60 or not Bd.BB.contains(q) or Bd.STN.contains(q.centroid) or q.intersects(TOWN) and q.centroid.within(TOWN) or any(q.distance(shapely.Point(s)) < 6 for s in STATIONS) or taken(q) > .35: continue
    t = dict(w_['tags']); c = q.centroid; t.update(building='apartments') if t['building'] == 'residential' else None; h = 4 if np.hypot(c.x+103, c.y+268) < 6 else 0            # that one is newer than the lidar: height is a guess
    r = Bd.one((-1, q, {'OBJECTID': int(abs(c.x*7)+abs(c.y*13))+1, 'SUBTYPE_DESC': 'Building Outline', 'DERIVED_HEIGHT': h}, t))
    if r and t['building'] == 'garage': r[0]['t'] = 'garage'
    if r: put(*r); added += 1; print('added', round(c.x), round(c.y), r[0]['t'], r[0]['e'])
# 3. two rows of stacked townhouses at Eglinton and Fairleigh: outline and height from the lidar, look from a photo. Stone-coloured below, dark mansard above
def vol(p, base, e, typ, front, party=(), **kw):
    p = shapely.orient_polygons(p); r = np.array(p.exterior.coords); c, ax, ay, l, w = Bd.rect_of(p); q = []; fr = None
    for a, b in zip(r[:-1], r[1:]):
        L = np.hypot(*(b-a)); mid = (a+b)/2; nn = np.array([b[1]-a[1], a[0]-b[0]])/L
        if p.contains(shapely.Point(mid+nn*.05)): nn = -nn
        s = nn[1]*front > .8 and L > 3; pt = any(abs(mid[0]-x) < .05 and abs(nn[0]) > .9 for x in party)
        if s and (fr is None or L > fr[0]): fr = (L, a, b, nn)
        q.append([*a, *b, 0, 0, 0, L, (5 if s else 0) | (2 if pt else 0)])
    v, t = tri(p)[0]; F = [(np.c_[v[:, 0], np.full(len(v), base+e), v[:, 1]], t)]
    a = F[0][0][F[0][1]]; ny = (a[:, 1, 2]-a[:, 0, 2])*(a[:, 2, 0]-a[:, 0, 0])-(a[:, 1, 0]-a[:, 0, 0])*(a[:, 2, 2]-a[:, 0, 2]); T = F[0][1].copy(); T[ny < 0] = T[ny < 0][:, ::-1]; F = [(F[0][0], T)]
    put(dict(id=0, t=typ, k='flat', e=e, r=0, b=round(base, 2), m=round(base, 2), rc=[168, 142, 118], lev=kw.get('lev'), name=None, A=round(p.area, 1), c=[round(float(x), 2) for x in c], ax=[round(float(x), 4) for x in ax], l=round(l, 2), w=round(w, 2),
             f=[round(float(x), 2) for x in (*fr[1], *fr[2], *fr[3])], fd=2, s=int(abs(c[0]*31+c[1]*17)) % 65536, g=1, shop=None, mat=kw['mat'], col=kw['col']), q, F)
for x0, x1, z0, z1, xe, ze, side in ((-228.6, -195.8, 307.7, 317.6, -205.6, 305.6, 'n'), (-229.4, -196, 290.4, 299.4, -206.2, 301.2, 's')):
    y = float(min(sm(Bd.H, np.array([x0, x1, x0, x1]), np.array([z0, z0, z1, z1])))); full = box(x0, z0, x1, z1).union(box(xe, ze, x1, z1) if side == 'n' else box(xe, z0, x1, ze)); cut = [x0+(xe-x0)*k/4 for k in range(5)]+[(xe+x1)/2, x1]
    for a, b in zip(cut, cut[1:]): vol(max(shapely.get_parts(full.intersection(box(a, 0, b, 400))), key=lambda g: g.area), y, 8.7, 'house', 1, cut[1:-1], mat='brick', col='sand', lev=3)
    vol(full.buffer(-.4, join_style=2), y+8.7, 3.2, 'apt', 1, mat='metal', col='slate')
for g in WB[1:]:
    if B[int(g[0, 9])]['col'] == 'slate': g[:, 8] = 0
wb, rv, rt, rb = np.vstack(WB), np.vstack(RV), np.concatenate(RT), np.concatenate(RN); J['n'] = [len(wb), len(rv), len(rt)]
pad = lambda b: b+b'\0'*(-len(b) % 4); js = json.dumps(J, separators=(',', ':'), ensure_ascii=False, default=float)
open(f'{D}/buildings.bin.gz', 'wb').write(gzip.compress(b''.join(pad(x.tobytes()) for x in (wb.astype('f4'), rv.astype('f4'), rt.astype('u4'), rb.astype('u2'))), 9, mtime=0)); open(f'{D}/buildings.json.gz', 'wb').write(gzip.compress(js.encode(), 9, mtime=0))
n_ = json.loads(gzip.open(f'{D}/net.json.gz').read()); k0 = len(n_['poles']); gone = [i for i, p in enumerate(n_['poles']) if np.hypot(p[0]+210, p[2]-305) < 1]          # a pole in what is now the townhouses' lane
new = {}; [new.setdefault(i, len(new)) for i in range(k0) if i not in gone]; n_['poles'] = [p for i, p in enumerate(n_['poles']) if i not in gone]; n_['wires'] = [[new[a], new[b]] for a, b in n_['wires'] if a in new and b in new]      # wires name poles by position in the list
open(f'{D}/net.json.gz', 'wb').write(gzip.compress(json.dumps(n_, separators=(',', ':'), ensure_ascii=False).encode(), 9, mtime=0)); print(added, 'from OSM; total', len(B), 'poles', k0, '->', len(n_['poles']))
