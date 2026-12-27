"""The proposed Beltline Gap Connection, read off the City's 1:500 preliminary design drawings
(T952L100-02 Marlee, T952L100-01 Roselawn/Elm Ridge, June/March 2025) after georeferencing with drawings.py."""
import numpy as np
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union
# z: sidewalk west edge | track west | track east | road-side curb | centre line | east curb   (all x, metres)
M = np.array([
 [322,-284.6,-282.1,-279.6,-279.1,-272.2,-268.1],[314,-284.6,-282.4,-279.9,-279.4,-272.6,-268.4],[296,-285.3,-283.1,-280.6,-280.1,-273.1,-269.2],[290,-285.2,-283.3,-280.8,-280.3,-273.3,-269.4],
 [284,-284.8,-282.9,-280.4,-279.9,-273.6,-269.65],[272,-283.9,-282.05,-279.6,-279.1,-274.1,-270.1],[260,-283.6,-281.65,-279.2,-278.7,-274.7,-270.6],[254,-284.5,-282.55,-280.0,-279.5,-275.1,-271.0],
 [247,-286.4,-283.6,-280.9,-279.8,-275.8,-271.7],[240,-286.6,-283.9,-281.2,-280.1,-276.7,-272.6],[236,-286.2,-284.3,-281.6,-280.4,-277.0,-273.1],[230,-286.1,-284.0,-281.6,-280.8,-277.3,-273.8],[218,-286.7,-284.6,-281.9,-281.3,-277.9,-274.4],
 [212,-286.9,-284.75,-282.1,-281.6,-278.2,-274.7],[170,-288.8,-286.5,-283.8,-283.3,-279.8,-276.4],[164,-289.8,-287.1,-284.4,-283.5,-280.0,-276.6],[152,-290.4,-287.9,-285.0,-283.9,-280.5,-277.1],[146,-290.3,-287.9,-285.1,-284.3,-280.7,-277.4],
 [134,-289.8,-287.9,-285.2,-284.7,-281.1,-277.8],[104,-291.1,-289.05,-286.4,-285.9,-281.9,-279.0],[86,-292.2,-290.2,-287.4,-286.9,-282.9,-279.8],[74,-294.0,-291.2,-288.4,-287.1,-283.4,-280.2],[67,-294.6,-291.3,-288.6,-287.4,-283.7,-280.5],
 [62,-294.7,-290.8,-288.2,-287.6,-284.0,-280.7],[50,-294.9,-290.9,-288.6,-288.1,-284.5,-281.2],[8,-296.5,-293.0,-290.4,-289.8,-286.3,-282.9],[-4,-297.1,-294.2,-291.7,-290.3,-286.8,-283.4],[-16,-297.5,-295.0,-292.3,-290.7,-287.2,-283.9],
 [-28,-297.2,-294.9,-292.1,-291.4,-287.6,-284.3],[-34,-296.8,-294.65,-292.0,-291.5,-287.9,-284.5],[-64,-298.1,-295.9,-293.2,-292.7,-289.2,-285.8],[-94,-300.4,-297.95,-295.3,-294.8,-291.0,-285.7],[-124,-302.2,-299.4,-296.9,-296.4,-292.8,-286.4],
 [-137,-303.7,-300.8,-298.2,-297.7,-293.6,-286.9]], float)[::-1]
# x: north curb | centre line | road-side curb | trail south edge
R = np.array([[-279,-158.6,-155.3,-146.9,-143.6],[-275,-158.7,-155.4,-148.9,-144.6],[-271,-158.8,-155.5,-150.25,-145.8],[-264,-159.1,-155.8,-152.3,-147.1],[-250,-159.6,-156.2,-152.8,-148.2],[-180,-161.3,-158.1,-154.5,-150.7],[-131,-162.8,-159.5,-156.0,-152.4],
 [-124,-162.7,-159.5,-155.9,-152.4],[-117,-161.7,-158.3,-154.8,-151.3],[-110,-160.7,-157.3,-153.9,-150.5],[-103,-160.5,-157.2,-153.7,-150.3],[-54,-164.0,-160.6,-157.1,-152.6],[-44,-165.3,-162.0,-158.0,-153.6]], float)
def mx(z, k): return np.interp(z, M[:,0], M[:,k])          # k 1..6
def rz(x, k): return np.interp(x, R[:,0], R[:,k])          # k 1..4
Zs = np.unique(np.r_[np.arange(-137, 322, 3.0), M[:,0]]); Xs = np.unique(np.r_[np.arange(-279, -44, 3.0), R[:,0]])
def mstrip(a, b, z0=-137, z1=322):
    z = Zs[(Zs >= z0) & (Zs <= z1)]; f = lambda k: mx(z, k) if isinstance(k, int) else k(z)
    return Polygon(np.r_[np.c_[f(a), z], np.c_[f(b), z][::-1]])
def rstrip(a, b, x0=-279, x1=-44):
    x = Xs[(Xs >= x0) & (Xs <= x1)]; f = lambda k: rz(x, k) if isinstance(k, int) else k(x)
    return Polygon(np.r_[np.c_[x, f(a)], np.c_[x, f(b)][::-1]])
SIDE = {'Livingstone': (240.7, 247.0), 'Belgravia': (152.5, 158.5), 'Whitmore': (67.2, 73.5), 'Hopewell': (-22.0, -14.8)}
PLAT = [(214.5, 230.5), (40.0, 56.0)]                      # 16 m TTC platforms, southbound
BUF = 0.35
def build(road, greenway, median):
    """road: existing road polygon. greenway: centre line of the Allen Greenway path. Returns polygons for the 'built' version."""
    out = {}
    marlee = mstrip(lambda z: mx(z, 4)-16, 4)              # everything from the new curb to 16 m west is no longer road...
    marlee = marlee.difference(unary_union([box(-400, 322, 0, 400), box(-400, -500, 0, -137)]))
    mouths = []
    for n, (a, b) in SIDE.items():                         # ...except the narrowed side-street mouths
        c = (a+b)/2; e = float(mx(c, 4))
        mouths.append(Polygon([(e+.5, a-1.6), (e-2.0, a), (e-15, a), (e-19, a-2.4), (e-19, b+2.4), (e-15, b), (e-2.0, b), (e+.5, b+1.6)]))
    mouths = unary_union(mouths)
    rs = rstrip(3, lambda x: rz(x, 4)+6)                   # Roselawn south side
    lyon = unary_union([Polygon([(-238,-162),(-229.8,-166),(-229.8,-183),(-234,-188),(-240,-188)]), Polygon([(-213.5,-162.6),(-221.4,-166),(-221.4,-176),(-218,-181),(-212,-181)])])
    take = unary_union([marlee.difference(mouths), rs])
    out['road'] = unary_union([road.difference(take).difference(lyon.intersection(road)), median.intersection(box(-300, -216, -285, -120)).buffer(.06)])   # the drawing says 'remove concrete median' on both sides of Roselawn
    out['mouths'] = mouths
    trk = mstrip(2, 3, -137, 319)
    out['crossride'] = unary_union([trk.intersection(box(-400, a, 0, b)) for a, b in SIDE.values()])
    out['platform'] = unary_union([mstrip(2, 4, a, b) for a, b in PLAT])
    out['track'] = trk.difference(out['platform'])
    out['walk'] = mstrip(1, 2).buffer(.01)
    out['buffer'] = mstrip(3, 4).difference(out['platform'])
    out['trail'] = rstrip(lambda x: rz(x, 3)+BUF, 4, -270, -44)
    out['rbuffer'] = rstrip(3, lambda x: rz(x, 3)+BUF, -270, -44)
    out['ramp'] = Polygon([(-283.2,-141.5),(-279,-146.6),(-275,-148.6),(-270,-150.2),(-270,-146.0),(-275,-144.3),(-279,-143.3),(-281.5,-140)])
    out['greenway'] = greenway.buffer(1.75, cap_style=2) if greenway is not None else Polygon()
    beds = []                                              # planting: bulb-outs and wide buffers
    for a, b in SIDE.values():
        for s, z in ((-1, a), (1, b)):
            e = float(mx(z, 1)); beds.append(Polygon([(e-1.2, z+s*.5), (e-12, z+s*.5), (e-15.5, z+s*1.7), (e-15.5, z+s*2.1), (e-2.2, z+s*2.1)]))
    beds.append(mstrip(lambda z: mx(z, 2)-2.9, lambda z: mx(z, 2)-1.3, 8, 36)) # 'planting opportunity' beside 100 Marlee
    out['beds'] = unary_union([b.buffer(0) for b in beds])
    zone = unary_union([mstrip(lambda z: mx(z, 4)-21, lambda z: mx(z, 6)+3), rstrip(lambda x: rz(x, 1)-28, lambda x: rz(x, 4)+7), out['greenway'].buffer(3), box(-300, -175, -266, -136), box(-306, -217, -280, -150)])
    out['zone'] = zone
    return out
