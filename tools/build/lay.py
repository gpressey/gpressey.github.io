"""Vector layers in model metres, from City of Toronto topographic mapping + OpenStreetMap."""
import json, numpy as np, shapely
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union, linemerge
from geo import *; import project
def osm():
    d = json.load(open(f'{RAW}/osm.json'))['elements']; N = {e['id']: (e['lon'], e['lat'], e.get('tags', {})) for e in d if e['type'] == 'node'}
    ids = list(N); xz = np.c_[ll2xz([N[i][0] for i in ids], [N[i][1] for i in ids])]; P = dict(zip(ids, xz))
    return N, P, [e for e in d if e['type'] == 'way' and e.get('tags')], d
def layers(poly):
    N, P, W, _ = osm(); BB = box(-HX, -HZ, HX, HZ); L = {}
    rf = load('road'); g = lambda *k: unary_union([poly(f) for f in rf if f['properties']['SUBTYPE_DESC'] in k]).intersection(BB.buffer(5))
    L['bridge'] = g('Road Bridge'); L['road'] = g('Road Edge', 'Intersection', 'Highway Edge', 'Lane Edge').buffer(.05).buffer(-.05).difference(L['bridge']); L['highway'] = g('Highway Edge')
    holes = [Polygon(r) for q in shapely.get_parts(L['road']) for r in q.interiors]; L['median'] = unary_union([q for q in holes if q.area < 60 and 2*q.area/q.length < 1.6])   # concrete medians
    L['bld'] = [q for q in (poly(f) for f in load('building')) if q.intersects(BB)]
    bw = L['bridge'].buffer(3.2)
    L['walk_all'] = unary_union([poly(f) for f in load('sidewalk')]).intersection(BB.buffer(5)); L['walk'] = L['walk_all'].difference(L['bridge'].buffer(.01)).difference(L['road'])
    L['parking'] = unary_union([poly(f) for f in load('parking')]).intersection(BB)
    ln = lambda w: LineString([P[i] for i in w['nodes']])
    tr = [ln(w) for w in W if w['tags'].get('highway') in ('cycleway', 'path') or 'Belt' in w['tags'].get('name', '')]
    L['trail_lines'] = tr
    tr = [t.buffer(1.4) for t in tr if t.length > 5]; L['trail'] = unary_union(tr).difference(L['road']).difference(L['walk']).intersection(BB)
    fw = [ln(w) for w in W if w['tags'].get('highway') in ('footway', 'pedestrian') and w['tags'].get('footway') != 'crossing' and not any(w['tags'].get(k, 'no') != 'no' for k in ('indoor', 'tunnel', 'bridge', 'covered')) and w['tags'].get('level', '0') == '0' and w['tags'].get('layer', '0') == '0' and len(w['nodes']) > 1]
    L['foot'] = unary_union([f.buffer(.8) for f in fw]).difference(unary_union([L['road'], L['walk_all'].buffer(.05), L['trail'], bw, box(-60, 85, 60, 312), *L['bld']])).intersection(BB); L['foot'] = unary_union([q for q in shapely.get_parts(L['foot']) if q.area > 6])   # mapped paths the City sidewalk layer leaves out
    # Cedarvale's one-way bus driveway: in beside the Allen, clockwise round the station, out to Eglinton; wider beside the bays
    bus = [ln(w) for w in W if w['tags'].get('highway') == 'service' and w['tags'].get('bus') == 'yes' and ln(w).intersects(box(-70, 130, 110, 345))]
    m = linemerge(unary_union(bus)); c = list(m.coords); c = c if c[0][0] < c[-1][0] else c[::-1]; L['busline'] = LineString(c)
    L['busway'] = unary_union([L['busline'].buffer(3.7, cap_style='flat')] + [box(x-3.7, 226, x+3.7, 292) for x in (-20.2, 47.4)]).buffer(-1.2).buffer(1.2).difference(unary_union([L['road'], L['walk_all'], L['bridge']]))
    L['cut'] = []
    for f in load('cutcurb'):
        c = f['geometry']['coordinates']; c = c if isinstance(c[0][0], float) else c[0]; c = np.array(c); q = np.c_[ll2xz(c[:,0], c[:,1])]
        if len(q) > 1 and BB.contains(Point(q[0])): L['cut'].append(LineString(q))
    # Allen Greenway: the City sidewalk that follows the east side of the cutting from Elm Ridge to Wembley
    foot = [ln(w) for w in W if w['tags'].get('highway') in ('footway', 'path', 'cycleway')]
    gw = [l for l in foot if l.length > 3 and 40 < l.centroid.x < 75 and -160 < l.centroid.y < 190 and abs(l.coords[0][1]-l.coords[-1][1]) > abs(l.coords[0][0]-l.coords[-1][0])*1.5]
    L['greenway_parts'] = gw; m = linemerge(unary_union(gw)) if gw else None
    gwl = max(getattr(m, 'geoms', [m]), key=lambda l: l.length); L['greenway'] = gwl
    L['project'] = project.build(L['road'], unary_union(gw), L['median']); return L
