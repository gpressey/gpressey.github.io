"""Networks (cars, people, bikes, trains), road markings, street furniture, parked cars, bridges, surface cover map."""
import numpy as np, json, pickle, cv2, shapely
from scipy import ndimage as ndi
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union, linemerge, nearest_points
from shapely.strtree import STRtree
from geo import *; from ground import sm, tri; from lay import osm
import project
H = np.load('work/h.npy'); DSM = np.load('work/dsm.npy'); L = pickle.load(open('work/layers.pkl', 'rb')); BB = box(-HX, -HZ, HX, HZ)
N, P, W, REL = osm(); OUT = {}; rng = np.random.default_rng(7); road = L['road']; allroad = unary_union([road, L['bridge']]).buffer(.05); shapely.prepare(allroad)
r2 = lambda a: np.round(np.asarray(a, float), 2).tolist()
# ---------------------------------------------------------------- road graph
KEEP = {'motorway': 0, 'motorway_link': 0, 'primary': 1, 'primary_link': 1, 'secondary': 1, 'tertiary': 2, 'residential': 3, 'unclassified': 3, 'living_street': 3}
drv = [w for w in W if w['tags'].get('highway') in KEEP]; cnt = {}
for w in drv:
    for i, n in enumerate(w['nodes']): cnt[n] = cnt.get(n, 0)+(1 if i in (0, len(w['nodes'])-1) else 2)
E = []; NODE = {}
for w in drv:
    t = w['tags']; ns = w['nodes']; cur = [ns[0]]
    for i, n in enumerate(ns[1:], 1):
        cur.append(n)
        if cnt[n] > 2 or i == len(ns)-1: E.append([cur, t]); cur = [n]
def recentre(c, oneway, cls):
    """shift the OSM line to the middle of the surveyed carriageway; return half widths"""
    l = LineString(c); n = max(2, int(l.length/6)+1); s = np.linspace(0, l.length, n); p = np.array([l.interpolate(x).coords[0] for x in s]); d = np.gradient(p, axis=0); d /= np.hypot(*d.T)[:, None]+1e-9; nn = np.c_[-d[:,1], d[:,0]]; hw = []; sh = []
    for q, m in zip(p, nn):
        g = LineString([q-m*14, q+m*14]).intersection(allroad); g = [x for x in getattr(g, 'geoms', [g]) if x.length > 2]
        g = min(g, key=lambda x: x.distance(Point(q))) if g else None
        if g is None or g.distance(Point(q)) > 3 or g.length > 24: hw.append(np.nan); sh.append(np.nan)
        else: a, b = [(np.array(z)-q)@m for z in g.coords]; hw.append(abs(b-a)/2); sh.append((a+b)/2)
    hw, sh = np.array(hw), np.array(sh); W0 = np.nanpercentile(hw, 35) if np.isfinite(hw).any() else 4.2
    bad = ~np.isfinite(sh) | (hw > W0*1.35); sh = np.where(bad, np.nan, sh); m0 = np.nanmedian(sh) if np.isfinite(sh).any() else 0; sh = np.where(np.isnan(sh), m0, sh); sh = ndi.gaussian_filter1d(sh, 1.5, mode='nearest') if len(sh) > 3 else sh
    return p+nn*sh[:, None], float(W0)
edges = []; ends = {}
for ns, t in E:
    c = np.array([P[n] for n in ns]); l = LineString(c)
    if not l.intersects(BB) or l.length < .5: continue
    cls = KEEP[t['highway']]; ow = t.get('oneway') in ('yes', '-1') or cls == 0
    if t.get('oneway') == '-1': ns = ns[::-1]; c = c[::-1]
    p, hw = recentre(c, ow, cls) if l.length > 14 else (c, 4.2); edges.append(dict(a=ns[0], b=ns[-1], p=p, w=hw, c=cls, o=int(ow), n=t.get('name', ''), br=int(t.get('bridge') == 'yes')))
for e in edges:
    for k, i in (('a', 0), ('b', -1)): ends.setdefault(e[k], []).append((e, i))
for n, es in ends.items():                               # meet at a common point
    q = np.mean([e['p'][i] for e, i in es], 0)
    for e, i in es: e['p'][i] = q
def ybr(p, br):                                          # bridge decks are read off the surface model
    y = sm(H, p[:,0], p[:,1]); on = shapely.contains_xy(L['bridge'].buffer(1.0), p[:,0], p[:,1])
    if on.any(): y = np.where(on, [min(BR(q), 40) for q in p], y)
    return y
BRS = []
for g in L['bridge'].geoms:
    c = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]; a, b = c[1]-c[0], c[2]-c[1]; a = a if np.hypot(*a) > np.hypot(*b) else b; ax = a/np.hypot(*a); ax = ax if ax[0] > 0 else -ax; ct = np.array(g.centroid.coords[0]); s = (np.array(g.exterior.coords)-ct)@ax; s0, s1 = s.min(), s.max(); q0, q1 = ct+ax*(s0-2.5), ct+ax*(s1+2.5); y0, y1 = float(sm(H, *q0)), float(sm(H, *q1)); dk = [float(np.median(sm(DSM, *(ct+ax*x+np.array([-ax[1], ax[0]])*np.linspace(-2, 2, 5)[:, None]).T))) for x in np.linspace(s0+3, s1-3, 9)]
    wk = L['walk_all'].intersection(g.buffer(4.0)).intersection(g.envelope.buffer(6)); full = unary_union([g, wk]).buffer(.3).buffer(-.3); full = full.intersection(LineString([ct+ax*s0, ct+ax*s1]).buffer(30, cap_style=2))
    if full.geom_type != 'Polygon': full = max(full.geoms, key=lambda x: x.area)
    BRS.append(dict(ct=ct, ax=ax, s0=s0, s1=s1, y0=y0, y1=y1, road=g, full=full, dk=dk)); print('bridge', ct.round(), 'len', round(s1-s0, 1), 'ends', round(y0, 2), round(y1, 2), 'deck', np.round(dk, 2))
def BR(q):
    b = min(BRS, key=lambda b: np.hypot(*(b['ct']-q))); s = np.clip((q-b['ct'])@b['ax'], b['s0'], b['s1']); t = (s-b['s0'])/(b['s1']-b['s0']); mid = np.median(b['dk']); return b['y0']*(1-t)+b['y1']*t+4*t*(1-t)*(mid-(b['y0']+b['y1'])/2)
sig = [np.array(ll2xz(*f['geometry']['coordinates'][:2])) for f in load('signal')]
nid = {n: i for i, n in enumerate(ends)}; nodes = []
for n, es in ends.items():
    q = es[0][0]['p'][es[0][1]]; dd = [np.hypot(*(s-q)) for s in sig]; j = int(np.argmin(dd)); nodes.append([*r2(q), j if dd[j] < 24 and len(es) > 1 else -1])
# South of Roselawn OSM draws Marlee as two one-way strands. Keep each in its own lane: southbound between the west curb and the median (or the drawn centre line),
# northbound in the curb lane, both easing into the ordinary two-way street by z = -106.
def strand(e, z, built):
    south = e['p'][-1][1] > e['p'][0][1]
    if not built: return np.interp(z, [-154, -141, -129, -120, -112, -106], [-297.0, -297.2, -296.8, -296.0, -294.4, -293.1] if south else [-288.6, -288.0, -287.8, -287.8, -288.2, -288.5])
    zz = np.maximum(z, -137.); c = project.mx(zz, 5); w = np.clip((-106-z)/14, 0, 1)
    if south: return np.where(z < -137, np.interp(z, [-154, -137], [-296.6, float(project.mx(-137, 4)+project.mx(-137, 5))/2]), (project.mx(zz, 4)+c)/2)
    return np.where(z < -137, np.interp(z, [-154, -137], [-289.4, -288.6]), (c+1.7)*(1-w)+(c+3.2+project.mx(zz, 6))/2*w)
is_strand = lambda e: e['n'] == 'Marlee Avenue' and e['o'] and -156 < e['p'][:,1].min() and e['p'][:,1].max() < -100
OUT['nodes'] = nodes; OUT['signals'] = r2(sig); OUT['edges'] = []
for e in edges:
    y = ybr(e['p'], e['br']); d = dict(a=nid[e['a']], b=nid[e['b']], c=e['c'], o=e['o'], w=round(e['w'], 2), n=e['n'], p=r2(np.c_[e['p'][:,0], y, e['p'][:,1]].ravel()), br=e['br'])
    x, z = e['p'].T                                      # 'built' alignment
    if e['n'] == 'Marlee Avenue' and ((z > -137) & (z < 322)).any() and np.hypot(*np.diff(e['p'], axis=0).T).sum() > 3: t = np.clip((322-z)/12, 0, 1)*np.clip((z+145)/12, 0, 1); X = x*(1-t)+project.mx(z, 5)*t; d['q'] = r2(np.c_[X, y, z].ravel())
    if is_strand(e): zs = np.linspace(z[0], z[-1], 17); ys = np.interp(zs, np.sort(z), y[np.argsort(z)]); d['p'] = r2(np.c_[strand(e, zs, 0), ys, zs].ravel()); d['q'] = r2(np.c_[strand(e, zs, 1), ys, zs].ravel())
    if e['n'] in ('Roselawn Avenue', 'Elm Ridge Drive') and ((x > -281) & (x < 52)).any(): t = np.clip((x+281)/10, 0, 1)*np.clip((52-x)/8, 0, 1); zc = np.where(x < -42, project.rz(x, 2), np.interp(x, [-42, 44], [-162.4, -168.3])); d['q'] = r2(np.c_[x, y, z*(1-t)+zc*t].ravel())
    OUT['edges'].append(d)
print('edges', len(edges), 'nodes', len(nodes), 'signals', len(sig))
# ---------------------------------------------------------------- walking network
F = []; fc = {}
fw = [w for w in W if w['tags'].get('highway') in ('footway', 'path', 'cycleway', 'pedestrian', 'steps') and w['tags'].get('indoor') != 'yes' and w['tags'].get('level', '0') == '0']
for w in fw:
    for i, n in enumerate(w['nodes']): fc[n] = fc.get(n, 0)+(1 if i in (0, len(w['nodes'])-1) else 2)
fn = {}; Fo = []; zeb = []
for w in fw:
    cur = [w['nodes'][0]]; t = w['tags']; cr = t.get('footway') == 'crossing'
    if cr: zeb.append((LineString([P[n] for n in w['nodes']]), t))
    for i, n in enumerate(w['nodes'][1:], 1):
        cur.append(n)
        if fc[n] > 2 or i == len(w['nodes'])-1:
            p = np.array([P[k] for k in cur]); l = LineString(p)
            if BB.buffer(-1).contains(l) and l.length > .3:
                p = np.array(l.segmentize(8).coords); y = ybr(p, 0)+(0.0 if cr else .06); a, b = fn.setdefault(cur[0], len(fn)), fn.setdefault(cur[-1], len(fn)); Fo.append([a, b, int(cr), r2(np.c_[p[:,0], y, p[:,1]].ravel())])
            cur = [n]
# keep people on the pavement: OpenStreetMap lines are moved to the middle of the surveyed sidewalk, and get a second course for the rebuilt street
WS = L['walk_all'].difference(road); core = WS.buffer(-.5); shapely.prepare(WS)
def node_now(p):
    q = Point(p)
    if core.contains(q) or q.distance(core) > 2.5: return np.array(p, float)
    return np.array(nearest_points(core, q)[0].coords[0])
def course(p):
    p = np.array(LineString(p).segmentize(4).coords); d = np.gradient(p, axis=0); d /= np.hypot(*d.T)[:, None]+1e-9; n = np.c_[-d[:,1], d[:,0]]; o = p.copy(); hw = []
    for i in range(1, len(p)-1):
        g = LineString([p[i]-n[i]*3.5, p[i]+n[i]*3.5]).intersection(WS); g = [x for x in getattr(g, 'geoms', [g]) if x.length > .7]; q = Point(p[i])
        if g:
            x = min(g, key=lambda x: x.distance(q))
            if x.distance(q) < 2.2 and x.length < 6: o[i] = x.interpolate(.5, normalized=True).coords[0]; hw.append(x.length/2)
    if len(o) > 4: o[2:-2] = o[2:-2]*.5+(o[1:-3]+o[3:-1])*.25
    o[0], o[-1] = node_now(p[0]), node_now(p[-1]); return o, float(np.clip((np.percentile(hw, 25) if hw else .8)-.4, .1, .7))
WC = lambda z: (project.mx(z, 1)+project.mx(z, 2))/2
def node_next(p):
    x, z = p
    if np.hypot(x+300.8, z+143.4) < 1.5 or -302.5 < x < -299 and -143 < z < -137: return np.array([-302.2, -140.3])
    if np.hypot(x+285.1, z+144.2) < 1.5: return np.array([-285.0, -140.3])
    if -137 <= z < 321 and project.mx(z, 1)-2.5 < x < project.mx(z, 4)+1.2: return np.array([WC(z), z])
    if -266 < x < -50 and project.rz(x, 3)-1 < z < project.rz(x, 4)+2.5: return np.array([x, project.rz(x, 4)-.4])
    return np.array(p, float)
for f in Fo:
    c = np.array(f[3]).reshape(-1, 3)[:, [0, 2]]
    if f[2]: p = c.copy(); p[0], p[-1] = node_now(c[0]), node_now(c[-1]); hw = .7
    else: p, hw = course(c)
    ends_ = [node_next(p[0]), node_next(p[-1])]; e_w = f[2] and np.ptp(p[:, 0]) > 8
    q = np.linspace(*ends_, max(2, len(p))) if e_w and any(np.hypot(*(a-b)) > .05 for a, b in zip(ends_, (p[0], p[-1]))) else p.copy() if e_w else np.array([node_next(a) for a in p]); y = lambda a: ybr(a, 0)+(0. if f[2] else .06)
    f[3] = r2(np.c_[p[:,0], y(p), p[:,1]].ravel()); f.append(round(hw, 2)); moved = np.abs(q-p).max() > .05; trail = -266 < q[:, 0].mean() < -50 and moved
    f += [r2(np.c_[q[:,0], y(q), q[:,1]].ravel()) if moved else 0, (.25 if trail else .55) if moved else round(hw, 2)]
OUT['walk'] = Fo; OUT['nwalk'] = len(fn); print('walk edges', len(Fo), 'crossings', len(zeb), {str((t.get('crossing'), t.get('crossing:markings'))) for _, t in zeb})
# ---------------------------------------------------------------- rail
def rail(name, tun=None):
    ls = []
    for w in W:
        if w['tags'].get('railway') in ('subway', 'light_rail') and w['tags'].get('name') == name:
            ls.append(LineString([P[n] for n in w['nodes']]))
    m = linemerge(unary_union(ls)) if name.startswith('Line 1') else None; return ls, m
l1, m1 = rail('Line 1 Yonge-University'); big = [g for g in getattr(m1, 'geoms', [m1]) if g.length > 1500]; T1 = []
for g in big:
    c = np.array(g.segmentize(8).coords); k = (np.abs(c[:,1]) < 900) & (np.abs(c[:,0]) < 700); c = c[k]; c = c[np.argsort(c[:,1])] if False else c
    if c[0,1] > c[-1,1]: c = c[::-1]
    zz = c[:,1]; ins = (np.abs(zz) < HZ-1) & (np.abs(c[:,0]) < HX-1); y = np.where(ins, sm(H, np.clip(c[:,0], -HX+1, HX-1), np.clip(zz, -HZ+1, HZ-1)), np.nan); s = zz < 85; y0 = np.interp(zz, zz[s & np.isfinite(y)], ndi.gaussian_filter1d(y[s & np.isfinite(y)], 6)); 
    yb = float(np.interp(70, zz, y0)); y = np.where(zz < 70, y0, yb+np.clip((zz-300)/300, 0, 1)*-5.5); T1.append(np.c_[c[:,0], y, zz])
OUT['line1'] = [r2(t.ravel()) for t in T1]; print('line1 tracks', len(T1), 'rail level at portal', round(yb, 2), 'Eglinton', round(float(sm(H, 12, 315)), 2))
OUT['street_y'] = round(float(sm(H, 12, 318)), 2)
# ---------------------------------------------------------------- furniture
def pts(k, keep=lambda p: True): return [(np.array(ll2xz(*f['geometry']['coordinates'][:2])), f['properties']) for f in load(k) if f['geometry'] and keep(f['properties'])]
inb = lambda p, m=2: abs(p[0]) < HX-m and abs(p[1]) < HZ-m
poles = []; KT = {'Street Light Pole': 1, 'Miscellaneous Pole': 0, 'Traffic Signal Pole': 2, 'Pedestrian Light Pole': 3, 'Street Light and Traffic Signal Pole': 4}
for p, q in pts('pole'):
    if not inb(p): continue
    a = nearest_points(Point(p), road)[1]; v = np.array(a.coords[0])-p; d = np.hypot(*v)
    if road.contains(Point(p)): v = np.array([0, 0.]); 
    ang = float(np.arctan2(v[0], v[1])) if d > .05 and d < 14 else 0.; poles.append([*r2([p[0], float(sm(H, *p)), p[1]]), KT[q['SUBTYPE_DESC']], round(ang, 3), round(min(d, 14), 1)])
OUT['poles'] = poles
# hydro line: wooden poles strung along each street (lidar shows the wires on these)
PP = np.array([[p[0], p[2]] for p in poles]); kd = STRtree([Point(p) for p in PP]); wires = set()
for i, p in enumerate(poles):
    if p[3] not in (0, 1, 4) or (-60 < p[0] < 75 and p[2] < 300): continue
    c = []
    for j in kd.query(Point(PP[i]).buffer(48)):
        if j == i or poles[j][3] not in (0, 1, 4): continue
        d = np.hypot(*(PP[j]-PP[i])); m = np.linspace(PP[i], PP[j], 12)[2:-2]; s = sm(DSM, *m.T)-sm(H, *m.T)
        if d > 14 and np.mean((s > 5.2) & (s < 14)) > .5: c.append((d, j))
    c.sort(); used = []
    for d, j in c:
        v = (PP[j]-PP[i])/d
        if all(v@u < .3 for u in used): used.append(v); wires.add((min(i, int(j)), max(i, int(j))))
        if len(used) == 2: break
OUT['wires'] = [list(w) for w in wires]; print('poles', len(poles), 'wire spans', len(wires))
def facing(p):
    a = nearest_points(Point(p), road)[1]; v = np.array(a.coords[0])-p; return round(float(np.arctan2(v[0], v[1])), 3)
OUT['shelters'] = [[*r2([p[0], sm(H, *p), p[1]]), facing(p)] for p, q in pts('shelter') if inb(p)]
OUT['benches'] = [[*r2([p[0], sm(H, *p), p[1]]), facing(p)] for p, q in pts('bench') if inb(p)]
OUT['rings'] = [[*r2([p[0], sm(H, *p), p[1]]), facing(p)] for p, q in pts('bikepark') if inb(p)]
OUT['stops'] = [[*r2([p[0], sm(H, *p), p[1]]), facing(p), q['STOP_NAME'], sorted({s.split(' - ')[-1].strip().split(' ')[0] for s in (q['TRIP_HEADSIGNS'] or '').split(',') if ' - ' in s})] for p, q in pts('stop') if inb(p) and 'Platform' not in q['STOP_NAME']]
OUT['bridges'] = [dict(ct=r2(b['ct']), ax=r2(b['ax']), s=[round(b['s0'], 2), round(b['s1'], 2)], full=r2(np.array(b['full'].exterior.coords)), road=r2(np.array(b['road'].exterior.coords)), y=r2([BR(b['ct']+b['ax']*s) for s in np.linspace(b['s0'], b['s1'], 9)])) for b in BRS if inb(b['ct'], 0)]
OUT['busway'] = r2(np.array([L['busline'].interpolate(s).coords[0] for s in np.arange(0, L['busline'].length, 3.)]))
OUT['greenway'] = r2(np.array(L['greenway'].coords))
# concrete noise walls along the Allen: mapped in OpenStreetMap on the east side and the west side south of Ridelle. North of there on the west
# they are hidden by trees in the aerial, so that piece is placed along the top of the slope (the owner confirms walls on both sides).
OUT['noise'] = [r2([P[i] for i in w['nodes']]) for w in W if w['tags'].get('barrier') == 'wall' and (w['tags'].get('wall') == 'noise_barrier' or w['tags'].get('note') == 'noise wall') and P[w['nodes'][0]][1] < 262] + [[[-37, -151], [-36.6, -108], [-36.8, -67]]]; print('noise walls', len(OUT['noise']))
OUT['trail'] = [r2(np.array(t.intersection(BB).coords)) for t in L['trail_lines'] if t.intersects(BB) and t.length > 20 and t.intersection(BB).geom_type == 'LineString']
# ---------------------------------------------------------------- markings  (white 0, yellow 1, green 2, blue-grey 3)
MK = {'base': [], 'now': [], 'next': []}; zone = L['project']['zone']; shapely.prepare(zone)
def quad(k, a, b, w, col, lift=0, y=None):
    a, b = np.array(a, float), np.array(b, float); d = b-a; l = np.hypot(*d); 
    if l < .05: return
    n = np.array([-d[1], d[0]])/l*w/2; MK[k].append((np.array([a+n, b+n, b-n, a-n]), col, lift))
def path(k, pts_, w, col, dash=None, off=0, lift=0):
    p = np.array(pts_, float); 
    if len(p) < 2: return
    d = np.gradient(p, axis=0); d /= np.hypot(*d.T)[:, None]+1e-9; p = p+np.c_[-d[:,1], d[:,0]]*off; l = LineString(p); s = 0
    st = dash[0] if dash else 2.5; gap = dash[1] if dash else 0
    while s < l.length-.2:
        a, b = l.interpolate(s), l.interpolate(min(l.length, s+st)); kk = k
        if k == 'auto': kk = 'now' if zone.contains(Point(l.interpolate(min(l.length, s+st/2)))) else 'base'
        quad(kk, a.coords[0], b.coords[0], w, col, lift); s += st+gap
interN = {i for i, n in enumerate(nodes) if len(ends[list(ends)[i]]) > 2}
def trim(e, r=9):
    l = LineString(e['p']); a = r if nid[e['a']] in interN else 0; b = r if nid[e['b']] in interN else 0
    if l.length < a+b+3: return None
    return np.array(shapely.ops.substring(l, a, l.length-b).segmentize(4).coords)
for e in edges:
    p = trim(e, 10 if e['c'] < 3 else 8)
    if p is None: continue
    hw = e['w']
    if e['n'] == 'Marlee Avenue' or e['n'] in ('Roselawn Avenue', 'Elm Ridge Drive', 'Glencairn Avenue', 'Oakwood Avenue') and not e['o']:
        if e['n'] == 'Marlee Avenue' and e['o']:                # beside the medians: yellow on the median side only
            if not is_strand(e): path('auto', p, .12, 1, None, -(min(hw, 2.6)-.3)); path('auto', p, .1, 0, None, min(hw, 2.6)-1.2)
            continue
        path('auto', p, .12, 1)
        if e['n'] == 'Marlee Avenue' and p[:,1].max() < -165:   # painted bike lanes north of Roselawn, as today
            path('auto', p, .1, 0, None, hw-1.75); path('auto', p, .1, 0, None, -hw+1.75)
    elif e['c'] == 1:
        if e['o']: path('auto', p, .1, 0, (3, 6), 0)
        else:
            path('auto', p, .1, 1, None, .14); path('auto', p, .1, 1, None, -.14)
            for s in (-1, 1): path('auto', p, .1, 0, (3, 6), s*3.35); path('auto', p, .1, 0, None, s*min(6.6, hw-1.3))
    elif e['c'] == 0:
        path('auto', p, .12, 0, (3, 9), 0 if hw > 3 else 0); path('auto', p, .12, 0, None, hw-.7); path('auto', p, .12, 1, None, -hw+.7)
for ln_ in ([(-295.25, -138.8), (-294.95, -128)], [(-293.75, -138.8), (-293.6, -128)]): path('now', ln_, .12, 1)
path('now', [(-294.3, -127), (-292.4, -116), (-290.9, -107)], .12, 1); path('now', [(-289.95, -138.8), (-289.75, -122)], .1, 0)
def zebra(k, l, w=2.8, rd=None):
    g = l.intersection((rd or allroad).buffer(-.25))
    for s in getattr(g, 'geoms', [g]):
        if s.geom_type != 'LineString' or s.length < 3 or s.length > 34: continue
        c = np.array(s.coords); a, b = c[0], c[-1]; d = (b-a)/np.hypot(*(b-a)); n = np.array([-d[1], d[0]]); x = .3
        while x < s.length-.4: m = a+d*x; quad(k, m-n*w/2, m+n*w/2, .5, 0); x += 1.05
sigT = STRtree([Point(s) for s in sig])
for l, t in zeb:
    if not BB.contains(l): continue
    near = len(sigT.query(l.centroid.buffer(26))) > 0
    if not (near or t.get('crossing') in ('marked', 'zebra', 'traffic_signals') or t.get('crossing:markings') not in (None, 'no')): continue
    c = l.centroid
    if zone.contains(c): zebra('now', l)
    else: zebra('base', l)
# ---- the built project
Pj = L['project']; mz = lambda k, a, b, s=2.0: np.c_[project.mx(np.arange(a, b, s), k) if isinstance(k, int) else k(np.arange(a, b, s)), np.arange(a, b, s)]
rx = lambda f, a, b, s=2.0: np.c_[np.arange(a, b, s), f(np.arange(a, b, s))]
trk = lambda z: (project.mx(z, 2)+project.mx(z, 3))/2
gaps = sorted(project.SIDE.values()); z0 = -134
for a, b in gaps+[(318, 319)]:                           # dashed centre line, broken at the side streets
    path('next', np.c_[trk(np.arange(z0, a-1, 2.)), np.arange(z0, a-1, 2.)], .1, 1, (1, 2), 0, .055); z0 = b+1
for a, b in gaps:
    for k in (2, 3):                                     # 'elephant's feet' of the crossrides
        for z in np.arange(a+.2, b, .8): quad('next', (float(project.mx(z, k)), z), (float(project.mx(z, k)), z+.4), .4, 0, .06)
    x0 = float(project.mx((a+b)/2, 2)); c = (a+b)/2
    path('next', [(x0-.4+2.2, c), (x0+.5, c)], .01, 0)
    for z in np.arange(a+.3, b-.3, 1.05): quad('next', (x0-1.0, z+.25), (x0-3.6, z+.25), .5, 0, .02)
    quad('next', (float(trk(c)), a+.3), (float(trk(c)), b-.3), 2.3, 2, .045)
def bike(k, x, z, ang, s=1.0, col=0, lift=.055):         # simple bicycle pavement symbol
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]]); f = lambda q: np.array([x, z])+R@(np.array(q)*s)
    for cx in (-.42, .42):
        a = np.linspace(0, 2*np.pi, 11); 
        for i in range(10): quad(k, f((cx+.27*np.cos(a[i]), .27*np.sin(a[i]))), f((cx+.27*np.cos(a[i+1]), .27*np.sin(a[i+1]))), .07*s, col, lift)
    for a, b in (((-.42, 0), (-.12, -.42)), ((-.12, -.42), (.28, -.42)), ((.42, 0), (.24, -.58)), ((-.42, 0), (0, 0)), ((0, 0), (.28, -.42)), ((0, 0), (-.16, -.52)), ((.24, -.58), (.4, -.6))): quad(k, f(a), f(b), .07*s, col, lift)
def walker(k, x, z, ang, s=1.0, col=0, lift=.055):       # walking figure, drawn like the bicycle with 'up' towards -y
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]]); f = lambda q: np.array([x, z])+R@(np.array(q)*s)
    quad(k, f((.04, -1.02)), f((.04, -.80)), .22*s, col, lift)
    for a, b, w in (((.02, -.74), (-.03, -.30), .20), ((-.03, -.32), (.20, -.02), .11), ((.20, -.02), (.24, .36), .10), ((-.03, -.32), (-.12, .04), .11), ((-.12, .04), (-.34, .32), .10), ((.02, -.70), (.26, -.50), .08), ((.26, -.50), (.40, -.36), .07), ((.0, -.70), (-.22, -.52), .08), ((-.22, -.52), (-.30, -.30), .07)): quad(k, f(a), f(b), w*s, col, lift)
UP = lambda dx, dz: np.arctan2(dx, -dz)                  # symbols stand upright for the person travelling along (dx, dz), as on the City drawing
def lane(k, x, z, dx, dz, foot, s=.85):                  # in travel order: (person,) bicycle, arrow
    a = UP(dx, dz)
    if foot: walker(k, x-dx*2.1, z-dz*2.1, a, s*1.05)
    bike(k, x, z, a, s); arrow(k, x+dx*1.9, z+dz*1.9, dx, dz)
def arrow(k, x, z, dx, dz, s=1, lift=.055):
    d = np.array([dx, dz], float); n = np.array([-dz, dx]); c = np.array([x, z]); quad(k, c-d*.6*s, c+d*.2*s, .12*s, 0, lift); MK[k].append((np.array([c+d*.75*s, c+d*.2*s+n*.26*s, c+d*.2*s-n*.26*s, c+d*.2*s-n*.26*s]), 0, lift))
for z in (300, 270, 205, 180, 140, 110, 90, 30, 5, -45, -80, -115):
    x = float(trk(z)); lane('next', x-.62, z, 0, 1, 0, .78); lane('next', x+.62, z, 0, -1, 0, .78)
path('next', mz(5, -112, 262), .12, 1)
path('next', mz(lambda z: project.mx(z, 5), 266, 316), .1, 1, None, .45); path('next', mz(lambda z: project.mx(z, 5), 266, 316), .1, 1, None, -.45)
for z in np.arange(268, 316, 4.): x = float(project.mx(z, 5)); quad('next', (x-.42, z), (x+.42, z+.9), .18, 1)
path('next', mz(lambda z: project.mx(z, 4)+3.35, 290, 317), .1, 0); path('next', mz(lambda z: project.mx(z, 5), -134, -112), .1, 1); path('next', mz(lambda z: project.mx(z, 5)+3.2, -134, -116), .1, 0)
quad('next', (float(project.mx(318, 4))+.3, 318.5), (float(project.mx(318, 5))-.5, 318.5), .4, 0); quad('next', (float(project.mx(-134, 5))+.2, -134.5), (-286.9-.3, -134.5), .4, 0)
for x0, a, b in ((-284.2, 1, 1),):
    pass
# Roselawn / Elm Ridge
tc = lambda x: (project.rz(x, 3)+project.BUF+project.rz(x, 4))/2
path('next', rx(tc, -268, -48), .1, 1, (1, 2), 0, .055); path('next', rx(lambda x: project.rz(x, 2), -266, -48), .12, 1)
for x in (-262, -244, -205, -175, -140, -118, -98, -66): z = float(tc(x)); lane('next', x, z+.85, 1, 0, x > -255); lane('next', x, z-.85, -1, 0, x > -255)      # keep right: eastbound on the south side
bz = lambda x: np.interp(x, [-40, 44], [-158.7, -164.45]); sc = lambda x: np.interp(x, [-40, 44], [-155.4, -161.0])
path('next', rx(lambda x: bz(x)-.5, -40, 44), .12, 0); path('next', rx(lambda x: bz(x)+.5, -40, 44), .12, 0)
for x in np.arange(-38, 43, 6.): quad('next', (x-.5, float(bz(x)+.45)), (x+.5, float(bz(x)-.45)), .3, 0)
path('next', rx(lambda x: (bz(x)+.5+sc(x))/2, -40, 44), .1, 1, (1, 2)); path('next', rx(lambda x: np.interp(x, [-40, 44], [-162.5, -168.3]), -40, 44), .12, 1)
for x in (-33, 36): z = float((bz(x)+.5+sc(x))/2); lane('next', x, z+.72, .998, -.066, 1, .78); lane('next', x, z-.72, -.998, .066, 1, .78)
zebra('next', LineString([(-43.6, -166.5), (-43.6, -157.5)]), 4)
OUT['bollards'] = r2([[x, float(bz(x)), 0] for x in np.arange(-37, 43, 4.)])
# crossrides at Marlee / Roselawn, green conflict paint
path('next', [(-298.5, -143.2), (-283.6, -143.2)], 2.6, 2, (1, 0)); path('next', [(-299.6, -142.5), (-299.6, -137)], 2.4, 2, (1, 0))
lane('next', -296.2, -142.6, 1, 0, 0, .7); lane('next', -286.4, -143.8, -1, 0, 0, .7)
for x in np.arange(-298, -284, .8): quad('next', (x, -141.8), (x+.4, -141.8), .35, 0, .02); quad('next', (x, -144.6), (x+.4, -144.6), .35, 0, .02)
for a, b in (((-298.6, -140.2), (-284.6, -140.2)), ((-285, -162.2), (-300, -161.4)), ((-303.0, -157.8), (-302.2, -147.2)), ((-282.0, -159.6), (-281.4, -147.6))): zebra('next', LineString([a, b]), 2.8, box(-400, -400, 0, 0))
# Eglinton crossing for the track
quad('next', (-280.9, 322), (-280.6, 336.2), 2.6, 2)
for z in np.arange(322, 336, .8):
    for s in (-1.5, 1.5): quad('next', (-280.8+s, z), (-280.8+s, z+.4), .35, 0, .02)
for a, b in (((-283.8, 322.6), (-283.4, 336.5)), ((-280.4, 319.9), (-268.0, 320.4))): zebra('next', LineString([a, b]), 2.6, box(-400, 0, 0, 400))
# north of Roselawn: painted lanes become kerb-separated cycle tracks with green at the junction
me = [e for e in edges if e['n'] == 'Marlee Avenue']; sep = []
for e in me:
    p = e['p']; p = p[(p[:,1] < -166) & (p[:,1] > -262)]
    if len(p) > 1:
        path('next', p, .12, 1)
        for s in (-1, 1): sep.append([r2(p), round(s*(e['w']-1.8), 2)]); 
OUT['sep'] = sep
for x, z in ((-301.8+.0, -171),): quad('next', (-300.1, -166), (-300.6, -186), 1.6, 2); quad('next', (-284.9, -166), (-285.4, -176), 1.5, 2)
for k in MK:
    V = []; C = []
    for q, col, lift in MK[k]:
        on = shapely.contains_xy(L['bridge'].buffer(.6), q[:,0], q[:,1]); y = sm(H, q[:,0], q[:,1])
        if on.any(): y = np.array([BR(a)+.02 for a in q])
        else: y = y-.09
        V.append(np.c_[q[:,0], y+.022+(lift+.09 if lift >= .04 else lift), q[:,1]]); C.append(col)
    np.concatenate([np.array(V, 'f4').reshape(-1), np.repeat(np.array(C, 'f4'), 1)]).astype('f4').tofile(f'site/mark_{k}.bin'); print('markings', k, len(V))
# ---------------------------------------------------------------- parked cars
blds = unary_union([b for b in L['bld']]); shapely.prepare(blds); TR = np.fromfile('site/trees.bin', 'f4').reshape(-1, 7); tk = STRtree([Point(t[0], t[2]) for t in TR]); park = []; PQ = []
def okcar(c, a, onroad):
    if not inb(c, 4): return False
    d = np.array([np.sin(a), np.cos(a)]); n = np.array([d[1], -d[0]]); q = Polygon([c+d*2.3+n*.95, c+d*2.3-n*.95, c-d*2.3-n*.95, c-d*2.3+n*.95])
    if blds.intersects(q) or len(tk.query(q.buffer(.35), predicate='intersects')): return False
    if any(np.hypot(*(c-o)) < 2.35 or (np.hypot(*(c-o)) < 5.3 and abs((c-o)@n) < 1.6) for o in PQ[-60:]): return False
    return True
def add(c, a, k, zflag=0): park.append([*r2([c[0], float(sm(H, *c))+(-.09 if k == 0 else .05), c[1]]), round(float(a), 3), k, zflag]); PQ.append(np.array(c))
cutT = STRtree(L['cut'])
for e in edges:
    if e['c'] != 3 or e['br'] or e['w'] < 3.4: continue
    p = trim(e, 13)
    if p is None: continue
    l = LineString(p); side = rng.choice([-1, 1]); s = 3
    while s < l.length-3:
        q = np.array(l.interpolate(s).coords[0]); t = np.array(l.interpolate(s+.5).coords[0])-q; t /= np.hypot(*t)+1e-9; c = q+np.array([-t[1], t[0]])*side*(e['w']-1.15)
        if rng.random() < .42 and not len(cutT.query(Point(c).buffer(2.6), predicate='intersects')) and road.contains(Point(c)) and okcar(c, np.arctan2(*t), 1): add(c, np.arctan2(*t)+(0 if rng.random() < .85 else np.pi), 0)
        s += 5.9
for g in L['cut']:                                       # driveways
    if rng.random() > .62: continue
    m = np.array(g.interpolate(.5, normalized=True).coords[0]); a = np.array(nearest_points(Point(m), road)[1].coords[0]); c = np.array(g.coords); t = c[-1]-c[0]; ln = np.hypot(*t)
    if ln < 1.5 or ln > 9: continue
    n = np.array([-t[1], t[0]])/ln; n = n if not road.contains(Point(m+n*1.2)) else -n
    for D in rng.permutation([6.2, 8.5, 11.5])[:rng.integers(1, 3)]:
        q = m+n*D
        if not road.intersects(Point(q).buffer(2.4)) and not L['walk'].intersects(LineString([q-n*2.2, q+n*2.2]).buffer(.8)) and okcar(q, np.arctan2(*n), 0): add(q, np.arctan2(*n)+(np.pi if rng.random() < .75 else 0), 1)
for g in getattr(L['parking'], 'geoms', [L['parking']]):
    if g.area < 180: continue
    c = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]; a, b = c[1]-c[0], c[2]-c[1]; 
    if np.hypot(*a) < np.hypot(*b): a, b = b, a
    u = a/np.hypot(*a); v = np.array([-u[1], u[0]]); ct = np.array(g.centroid.coords[0]); R0 = np.hypot(*a)/2+5; row = -R0
    for r in np.arange(-np.hypot(*b)/2+2.8, np.hypot(*b)/2, 8.6):
        for s in np.arange(-R0, R0, 2.75):
            q = ct+u*s+v*r
            if rng.random() < .55 and g.buffer(-2.2).contains(Point(q)) and okcar(q, np.arctan2(*v), 0): add(q, np.arctan2(*v)+(np.pi if rng.random() < .4 else 0), 2)
OUT['parked'] = park; print('parked', len(park))
# ---------------------------------------------------------------- surface cover map (0.3 m): R paved private ground, G ballast/gravel/bare, B pools
o = np.load('work/ortho.npy', mmap_mode='r')[::1]; f = np.asarray(o, 'f4'); f = ndi.uniform_filter(f, (3, 3, 1)); r, g, b = f[..., 0], f[..., 1], f[..., 2]; lum = f.mean(2); ex = g-(r+b)/2; wm = r-b
hard = np.clip((3.5-ex)/4, 0, 1)*np.clip((lum-88)/20, 0, 1)*np.clip((44-wm)/14, 0, 1); pool = ((b > r+38) & (g > r+22) & (lum > 95)).astype('f4')
def ras(gs, s=4, w=o.shape[1], h=o.shape[0]):
    m = np.zeros((h, w), 'u1')
    for q in gs:
        for p in getattr(q, 'geoms', [q]):
            if p.geom_type == 'Polygon' and not p.is_empty: cv2.fillPoly(m, [np.round((np.array(p.exterior.coords)+[HX, HZ])*s*16).astype(np.int32)], 1, cv2.LINE_8, 4)
    return m
drv_ = []
for q in L['cut']:
    c = np.array(q.coords); t = c[-1]-c[0]; ln = np.hypot(*t)
    if ln < 1.2 or ln > 14: continue
    m = c.mean(0); n = np.array([-t[1], t[0]])/ln; n = n if not road.contains(Point(m+n*1.5)) else -n; t = t/ln; wd = min(ln*.42, 2.6 if ln < 7 else 5)
    strip = Polygon([m-t*wd, m+t*wd, m+t*wd+n*9, m-t*wd+n*9]); hit = strip.intersection(blds); D = 9
    if hit.area < .3:
        far = Polygon([m-t*wd, m+t*wd, m+t*wd+n*24, m-t*wd+n*24]); D = 9 if far.intersection(blds).area > 3 else 20 if far.intersection(blds).area < .4 and rng.random() < .8 else 9
    drv_.append(Polygon([m-t*wd-n*.6, m+t*wd-n*.6, m+t*wd+n*D, m-t*wd+n*D]))
dm = ras(drv_); pk_ = ras([L['parking']]); parks = ras([Polygon([(35, -612), (260, -612), (215, -512), (60, -505)])])
X = np.arange(o.shape[1])/4-HX; Z = np.arange(o.shape[0])/4-HZ; XX, ZZ = np.meshgrid(X, Z)
hard = ndi.gaussian_filter(np.maximum(np.maximum(ndi.median_filter((hard > .5).astype('u1'), 5), dm), pk_).astype('f4'), 1.3)
t1x = np.interp(Z, T1[0][:,2], (T1[0][:,0]+np.interp(T1[0][:,2], T1[1][:,2], T1[1][:,0]))/2); ball = ((np.abs(XX-t1x[:, None]) < 4.9) & (ZZ < 94)).astype('f4'); near = (np.abs(XX-t1x[:, None]) < 30) & (ZZ < 230); hard = np.where(near, 0, hard)
grav = np.maximum(ndi.gaussian_filter(ball, 1), ndi.gaussian_filter(((ex < 5) & (wm > 16) & (lum > 80)).astype('f4'), 2.2)*(near | (parks > 0)))
n = (3920, 4080); img = np.stack([cv2.resize(np.clip(c, 0, 1), n, interpolation=cv2.INTER_AREA) for c in (hard, grav, ndi.gaussian_filter(ndi.binary_opening(pool > 0, iterations=2).astype('f4'), 1))], 2)
q = (np.round(img*15)*17).astype('u1'); cv2.imwrite('site/cover.webp', q[:, :, ::-1], [cv2.IMWRITE_WEBP_QUALITY, 82]); cv2.imwrite('work/cover.png', q[::3, ::3, ::-1])
json.dump(OUT, open('site/net.json', 'w'), separators=(',', ':'))
