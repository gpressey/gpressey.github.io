"""Bike routes for both versions of the street, design tables for the page, then gzip everything into model/data."""
import json, gzip, os, sys, numpy as np, pickle
from shapely.geometry import LineString, Point, box
from shapely.ops import linemerge, unary_union, substring
from geo import *; from ground import sm; from lay import osm; import project
H = np.load('work/h.npy'); N, P, W, _ = osm(); net = json.load(open('site/net.json')); BB = box(-HX+1, -HZ+1, HX-1, HZ-1)
BR = net['bridges']
def Y(p):
    y = sm(H, p[:,0], p[:,1])
    for b in BR:
        ax = np.array(b['ax']); q = p-b['ct']; s = q@ax; t = np.abs(q@[-ax[1], ax[0]]); on = (s > b['s'][0]-2) & (s < b['s'][1]+2) & (t < 9); y = np.where(on, np.interp(s, np.linspace(*b['s'], 9), b['y']), y)
    return y
def line(name):
    g = unary_union([LineString([P[n] for n in w['nodes']]) for w in W if w['tags'].get('name') == name and w['tags'].get('highway')]); g = g if g.geom_type == 'LineString' else linemerge(g); g = max(getattr(g, 'geoms', [g]), key=lambda l: l.intersection(BB).length).intersection(BB); g = max(getattr(g, 'geoms', [g]), key=lambda l: l.length); c = np.array(g.coords); return c if c[0,0] < c[-1,0] else c[::-1]
york, kay = line('West Belt Line Trail'), line('Kay Gardiner Beltline Trail'); print('york', york[[0,-1]].round(), 'kay', kay[[0,-1]].round())
z = np.arange(318, -137, -4.); tk = lambda z: np.c_[(project.mx(z, 2)+project.mx(z, 3))/2, z]; x = np.arange(-268, -47, 4.); tr = np.c_[x, (project.rz(x, 3)+project.BUF+project.rz(x, 4))/2]
gw = np.array(net['greenway']); gw = gw if gw[0,1] < gw[-1,1] else gw[::-1]; br = np.array([[-42,-156.4],[-34,-157.1],[0,-159.6],[36,-162.3],[44,-162.6],[48.6,-160.5]])
yz = float(york[-1,1]); join = np.array([[-298.6, yz]]); cx = np.array([[-299.4,-141.0],[-297.5,-143.0],[-285.5,-143.3],[-280,-145.2],[-274,-147.6]])
R = {}
def put(k, *a, off=0.62):
    p = np.vstack(a); l = LineString(p).simplify(.05); 
    if k.startswith('n'): l = LineString(l.segmentize(3).coords)
    p = np.array(l.coords)
    for _ in range(2): p[1:-1] = p[1:-1]*.5+(p[:-2]+p[2:])*.25
    d = np.gradient(p, axis=0); d /= np.hypot(*d.T)[:, None]+1e-9; r = np.c_[-d[:,1], d[:,0]]*off     # keep right
    for s, q in ((1, p+r), (-1, (p-r)[::-1])): R[k+('a' if s > 0 else 'b')] = np.round(np.c_[q[:,0], Y(q)+.06, q[:,1]], 2).ravel().tolist()
egl = np.array([[-280.8, 337.0], [-280.8, 322]])
i = int(np.argmin(np.abs(gw[:,1]+111))); g1 = gw[:i+1]; 
put('n_eg_kay', egl, tk(z), cx, tr, br, g1, kay[kay[:,0] > 56]); put('n_york_kay', york[york[:,0] < -304], tk(z[z < yz-3]), cx, tr, br, g1, kay[kay[:,0] > 56]); put('n_eg_wem', egl, tk(z), cx, tr, br, gw); put('n_york_eg', york[york[:,0] < -304], tk(z[z > yz+3][::-1]), egl[::-1])
# today: on the carriageway with the cars
E = [e for e in net['edges']]; m = np.vstack([np.array(e['p']).reshape(-1, 3)[:, [0, 2]] for e in E if e['n'] == 'Marlee Avenue' and not e['o']]); m = m[np.argsort(-m[:,1])]; m = m[np.r_[True, -np.diff(m[:,1]) > 1.5]]; ro = np.vstack([np.array(e['p']).reshape(-1, 3)[:, [0, 2]] for e in E if e['n'] in ('Roselawn Avenue', 'Elm Ridge Drive')]); ro = ro[np.argsort(ro[:,0])]; ro = ro[np.r_[True, np.diff(ro[:,0]) > .5]]
mk = lambda a, b: np.array([p for p in m if b < p[1] < a]); rr = ro[(ro[:,0] > -284) & (ro[:,0] < 44)]
put('t_eg_kay', mk(320, -138), rr, off=3.4); put('t_york_kay', mk(yz, -138), rr, off=3.4); put('t_marlee', m, off=3.4); put('t_beltw', york[york[:,0] < -304], off=.6); put('t_belte', kay, off=.6); put('n_beltw', york[york[:,0] < -304], off=.6); put('n_belte', kay, off=.6); put('n_marlee_n', m[m[:,1] < -166], off=5.2)
net['bikes'] = R; net['york'] = yz
net['M'] = project.M.tolist(); net['R'] = project.R.tolist(); net['plat'] = project.PLAT; net['side'] = project.SIDE
json.dump(net, open('site/net.json', 'w'), separators=(',', ':'))
# compact number formats, then gzip
b = json.load(open('site/buildings.json')); raw = open('site/buildings.bin', 'rb').read(); nw, nr, nt = b['n']; w = np.frombuffer(raw[:nw*40], 'f4').reshape(nw, 10); 
out = sys.argv[1]; os.makedirs(out, exist_ok=True); tot = 0
for f in ('ground.bin', 'ground.json', 'height.bin', 'buildings.bin', 'buildings.json', 'trees.bin', 'net.json', 'mark_base.bin', 'mark_now.bin', 'mark_next.bin'):
    z_ = gzip.compress(open('site/'+f, 'rb').read(), 9, mtime=0); open(f'{out}/{f}.gz', 'wb').write(z_); tot += len(z_)
import shutil; shutil.copy('site/cover.webp', out); print('total MB', (tot+os.path.getsize('site/cover.webp'))/1e6)
