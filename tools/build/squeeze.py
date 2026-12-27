"""Last step: rewrite ground.bin and height.bin so they compress about 3x better (no change to the shapes), and shrink cover.webp.
Run once on fresh pack.py output, from the repo root. ground: per mesh, vertices in order of first use, stored as zig-zag differences split into
byte planes; indices as distance back from the highest one used so far. height: difference from the plane through three neighbours."""
import gzip, io, json, numpy as np
from PIL import Image
D = 'model/data/'; rd = lambda n: gzip.open(D + n + '.gz').read()
def wr(n, b): open(D + n + '.gz', 'wb').write(gzip.compress(bytes(b), 9, mtime=0)); print(n, len(gzip.compress(bytes(b), 9)))
def zz(d): d = ((d + 32768) & 0xffff) - 32768; return (((d << 1) ^ (d >> 63)) & 0xffff).astype(np.uint16)      # differences wrap at 16 bits, so they always fit
planes = lambda a: np.ascontiguousarray(a).view(np.uint8).reshape(-1, a.itemsize).T.tobytes()
meta = json.loads(rd('ground.json')); assert 'z' not in meta[0], 'already squeezed'
b = rd('ground.bin'); V, I = [], []
for m in meta:
    q = np.frombuffer(b, np.uint16, m['v'] * 4, m['o']).reshape(-1, 4); ix = np.frombuffer(b, np.uint32 if m['w'] == 4 else np.uint16, m['i'], m['o'] + m['v'] * 8)
    u, first = np.unique(ix, return_index=True); order = u[np.argsort(first)]; rm = np.zeros(m['v'], np.int64); rm[order] = np.arange(len(order)); i2 = rm[ix]; v = q[order].astype(np.int64)
    d = np.diff(v, axis=0, prepend=0); V.append(b''.join(planes(zz(d[:, k])) for k in range(4))); hi = np.maximum.accumulate(np.concatenate([[-1], i2[:-1]])); I.append(planes((hi + 1 - i2).astype(np.uint32)))
    m['v'] = len(order); m['z'] = 1; m.pop('o')
wr('ground.bin', b''.join(V) + b''.join(I)); wr('ground.json', json.dumps(meta, separators=(',', ':')).encode())
h = np.frombuffer(rd('height.bin'), np.uint16).reshape(-1, 589).astype(np.int64); p = h.copy(); p[1:, 1:] -= h[:-1, 1:] + h[1:, :-1] - h[:-1, :-1]; p[0, 1:] = np.diff(h[0]); p[1:, 0] = np.diff(h[:, 0]); wr('height.bin', planes(zz(p)))
im = Image.open(D + 'cover.webp'); o = io.BytesIO(); im.save(o, 'webp', quality=58, method=6); open(D + 'cover.webp', 'wb').write(o.getvalue()); print('cover', len(o.getvalue()))
