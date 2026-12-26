"""Last step for cover.webp: the strip in front of shops is paved even where the aerial photo shows it in shadow. Safe to run twice."""
import gzip, json, cv2, numpy as np
b = json.load(gzip.open('model/data/buildings.json.gz'))['b']; im = cv2.imread('model/data/cover.webp'); h, w = im.shape[:2]; m = np.zeros((h, w), 'u1')
for q in b:
    if q['t'] not in ('shop', 'ind'): continue
    c, a = np.array(q['c']), np.array(q['ax']); n = np.array([-a[1], a[0]]); L, W = q['l'] + 4.5, q['w'] + 4.5
    cv2.fillPoly(m, [np.round((np.array([c+a*L+n*W, c-a*L+n*W, c-a*L-n*W, c+a*L-n*W]) + [588, 612]) * [w/1176, h/1224]).astype(np.int32)], 1)
im[..., 2] = np.maximum(im[..., 2], (cv2.GaussianBlur(m.astype('f4'), (0, 0), 1.5) * 255).astype('u1')); cv2.imwrite('model/data/cover.webp', im, [cv2.IMWRITE_WEBP_QUALITY, 82]); print('paved', m.mean())
# the station forecourt: smooth away speckle that came from shadows and glare in the photo
im = cv2.imread('model/data/cover.webp'); px = lambda x, z: (int((x+588)*w/1176), int((z+612)*h/1224)); (a, b0), (c, d) = px(-60, 200), px(75, 312); r = im[b0:d, a:c, 2].astype('f4')/255
im[b0:d, a:c, 2] = np.clip((cv2.GaussianBlur(r, (0, 0), 7)-.62)*9, 0, 1)*255; cv2.imwrite('model/data/cover.webp', im, [cv2.IMWRITE_WEBP_QUALITY, 82])
