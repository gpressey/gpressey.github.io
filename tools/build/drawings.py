"""Georeference the City's preliminary design PDFs (1:500 vector) by ICP of their building outlines onto the
City building layer. Writes work/design.json: polylines in model metres with colour and width."""
import numpy as np, json, pymupdf, math, os
from scipy.spatial import cKDTree
from geo import *
K = 0.0254/72*500  # metres per point at 1:500
B = []
for f in load('building'):
    for r in f['geometry']['coordinates'][:1]:
        r = np.array(r if isinstance(r[0][0], float) else r[0])[:, :2]; B.append(np.c_[ll2xz(r[:,0], r[:,1])])
def dens(p, s=.5):
    o = []
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, int(np.hypot(*(b-a))/s)); o.append(a+(b-a)*np.linspace(0, 1, n, endpoint=False)[:, None])
    return np.vstack(o) if o else p
city = np.vstack([dens(b) for b in B]); tree = cKDTree(city)
# seeds: page-units (as displayed) of a known crossing, its model position, and page rotation
ME = np.array(ll2xz(-79.4393, 43.69801)); 
def node(a, b, d=json.load(open(f'{RAW}/osm.json'))['elements']):
    W = {}; N = {}
    for e in d:
        if e['type'] == 'way' and e.get('tags', {}).get('highway'): W.setdefault(e['tags'].get('name'), set()).update(e['nodes'])
        if e['type'] == 'node': N[e['id']] = (e['lon'], e['lat'])
    return np.mean([ll2xz(*N[i]) for i in W[a] & W[b]], 0)
S = {'marlee': ('96de', (258, 420), node('Marlee Avenue', 'Eglinton Avenue West'), (3003, 463), node('Marlee Avenue', 'Roselawn Avenue')),
     'roselawn': ('971b', (565, 645), node('Marlee Avenue', 'Roselawn Avenue'), (2570, 690), node('Elm Ridge Drive', 'Newgate Road'))}
out = {}
import glob
for name, (pre, p0, w0, p1, w1) in S.items():
    pg = pymupdf.open(glob.glob(f'{RAW}/city/{pre}*.pdf')[0])[0]; M = pg.rotation_matrix
    L = []
    for d in pg.get_drawings():
        for it in d['items']:
            if it[0] == 'l': q = [it[1], it[2]]
            elif it[0] == 'c':
                a, b, c, e = [np.array(p) for p in it[1:5]]; q = [pymupdf.Point(*((1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*e)) for t in np.linspace(0, 1, 7)]
            elif it[0] == 're': r = it[1]; q = [r.tl, r.tr, r.br, r.bl, r.tl]
            elif it[0] == 'qu': r = it[1]; q = [r.ul, r.ur, r.lr, r.ll, r.ul]
            else: continue
            L.append((np.array([tuple(p*M) for p in q]), d.get('color'), d.get('fill'), d.get('width'), d.get('type')))
    P0, P1 = map(lambda p: np.array(p, float), (p0, p1)); v = (P1-P0); w = w1-w0
    th = math.atan2(w[1], w[0])-math.atan2(v[1], v[0]); R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])*K; t = (w0+w1)/2-R@((P0+P1)/2)
    print(name, len(L), 'seed scale', np.hypot(*w)/np.hypot(*v)/K)
    g = [l for l in L if l[1] and all(abs(c-.59) < .02 for c in l[1]) and len(l[0]) == 2 and np.hypot(*(l[0][1]-l[0][0]))*K > 3]
    P = np.vstack([dens(l[0], 3) for l in g])
    for it in range(80):
        Q = P@R.T+t; d, i = tree.query(Q); m = d < max(.35, 6*.92**it)
        A, Bx = P[m], city[i[m]]; ca, cb = A.mean(0), Bx.mean(0); U, s, Vt = np.linalg.svd((A-ca).T@(Bx-cb)); r = Vt.T@np.diag([1, np.sign(np.linalg.det(Vt.T@U.T))])@U.T
        k = np.trace(np.diag(s)@np.eye(2))/((A-ca)**2).sum() if it > 40 else K; R = r*k; t = cb-R@ca
    print('  inliers <.35m', m.mean().round(2), 'median err', np.median(d[m]).round(3), 'scale', k/K)
    out[name] = [dict(p=(l[0]@R.T+t).round(2).tolist(), c=l[1], f=l[2], w=l[3], t=l[4]) for l in L]
json.dump(out, open('work/design.json', 'w'))
