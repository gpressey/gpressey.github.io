"""Run after pack, from the folder that holds work/. Overhead wires show up in the lidar as thin ridges 7 to 14 m high, and trees.py took
their high points for tree tops. This removes those, gives real City trees under wires a height from their trunk size, and applies corrections
seen in street photos. Usage: python tree_fix.py path/to/model/data/trees.bin.gz (safe to run twice)"""
import sys, gzip, numpy as np
from scipy.spatial import cKDTree
from geo import *
F = sys.argv[1]; t = np.frombuffer(gzip.open(F).read(), 'f4').reshape(-1, 7).copy(); n0 = len(t)
c = np.load('work/dsm.npy') - np.load('work/h.npy')
at = lambda x, z: c[np.clip(np.round(z+HZ).astype(int), 0, c.shape[0]-1), np.clip(np.round(x+HX).astype(int), 0, c.shape[1]-1)]
def wire(x, z, h):          # same height for 24 m along one line, and next to nothing 4 m to either side
    L = np.arange(-12, 13, 1.); best = (0, 0, 0)
    for a in np.arange(0, np.pi, np.pi/24):
        dx, dz = np.cos(a), np.sin(a); g = lambda k: at(x+dx*L-dz*k, z+dz*L+dx*k)
        cont = np.mean(np.abs(np.max([g(-1), g(0), g(1)], 0)-h) < 1.6); s = np.array([g(-4), g(4)])
        both = np.mean(s.max(0) < .35*h); best = max(best, (cont*(.5*np.mean(s.min(0) < .3*h)+.5*both), cont, both))
    return best[1] > .85 and best[2] > .35
near = lambda P, x, z: any(np.hypot(x-a, z-b) < .8 for a, b in P)
KEEP = np.loadtxt(__file__.replace('tree_fix.py', 'tree_keep.txt'), ndmin=2)      # checked by eye on the 2025 aerial: real crowns that touch wires
DROP = [(-297, -77), (-292, 44), (-285, 223)]                                     # wires over pavement or lawn that the test misses
dbh = [(*map(float, ll2xz(*f['geometry']['coordinates'][:2])), f['properties']['TREE_SIZE_DBH'] or 5) for f in load('uftree')]; kd = cKDTree([d[:2] for d in dbh])
out = []; low = 0
for r in t:
    x, z, h = float(r[0]), float(r[2]), float(r[3]); w = h >= 7 and wire(x, z, h)
    if r[6] == 0 and (near(DROP, x, z) or w and not near(KEEP, x, z)): continue
    if r[6] == 1 and w:
        d, j = kd.query([x, z]); hh = float(np.clip(2.6+dbh[j][2]*.27, 2.8, 16))
        if d < 4 and hh < h-1: r[3] = hh; r[4] = min(r[4], np.clip(.7+dbh[j][2]*.09, .8, 6)); low += 1
    if np.hypot(x+286.51, z-230.76) < .5: r[0], r[2], r[3], r[4] = -288.4, 231.3, 10.5, 3.1   # old white cedar at Livingstone: crown measured without the wires beside it
    if np.hypot(x+289, z-101) < .5: r[0], r[3], r[4], r[5] = -290.4, 2.6, 1.6, 13             # a hedge under the wires
    out.append(r)
out = np.array(out, 'f4'); open(F, 'wb').write(gzip.compress(out.tobytes(), 9, mtime=0)); print(n0, '->', len(out), 'trees;', low, 'heights corrected')
