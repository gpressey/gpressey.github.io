// What the rider sees of their own bike.
import { THREE, mat, B, hex } from './core.js';
export function handlebars(scene) {
  const b = new B(), blk = hex(0x1b1c1f), met = hex(0xa9adb0), teal = hex(0x1f8f8a), skin = hex(0xb98563), coat = hex(0xd1662e), brass = hex(0xc9a24a), Z = .60, Y = 1.03, g = new THREE.Group();
  // swept-back city bar
  const P = [[-.31, Y, Z - .16], [-.24, Y + .012, Z - .05], [-.13, Y + .012, Z], [0, Y, Z + .01], [.13, Y + .012, Z], [.24, Y + .012, Z - .05], [.31, Y, Z - .16]]; for (let i = 1; i < P.length; i++) b.tube(P[i - 1], P[i], .0125, .0125, met, 10);
  for (const s of [-1, 1]) { b.tube([s * .262, Y + .008, Z - .08], [s * .322, Y - .001, Z - .18], .0175, .0175, blk, 10); b.tube([s * .235, Y - .012, Z - .03], [s * .30, Y - .03, Z - .10], .006, .005, blk, 6);
    const h = [s * .29, Y + .012, Z - .128]; b.tube([h[0] - s * .012, h[1] + .010, h[2] + .040], [h[0] + s * .018, h[1] + .012, h[2] - .052], .034, .040, skin, 10); for (let i = 0; i < 4; i++) { const t = i / 3, x = h[0] - s * (.024 - t * .040), z = h[2] + .048 - t * .078; b.tube([x, h[1] + .026, z], [x - s * .004, h[1] - .020, z + .022], .0115, .010, skin, 7); } b.tube([h[0] - s * .030, h[1] + .012, h[2] - .01], [h[0] - s * .052, h[1] - .004, h[2] + .035], .012, .010, skin, 7);
    b.tube([h[0] + s * .018, h[1] + .012, h[2] - .050], [h[0] + s * .045, h[1] + .030, h[2] - .115], .034, .036, skin, 10); b.tube([h[0] + s * .042, h[1] + .026, h[2] - .105], [h[0] + s * .10, h[1] + .19, h[2] - .46], .047, .066, coat, 12); }
  b.tube([0, Y - .16, Z - .035], [0, Y + .012, Z + .005], .018, .018, met, 10); b.tube([0, Y - .36, Z + .045], [0, Y - .14, Z - .035], .022, .022, teal, 10);
  b.tube([-.085, Y + .016, Z + .002], [-.085, Y + .040, Z + .002], .026, .024, brass, 14); b.tube([-.085, Y + .040, Z + .002], [-.085, Y + .052, Z + .002], .024, .004, brass, 14);
  // cables, basket and front wheel
  for (const s of [-1, 1]) b.tube([s * .2, Y, Z + .01], [s * .03, Y - .17, Z + .07], .004, .004, blk, 5);
  const wk = hex(0x9b7448), q = (x, y, z) => [x, y, z], bx = .17, z0 = Z + .10, z1 = Z + .33, y0 = Y - .27, y1 = Y - .05; for (const y of [y0, y0 + .055, y0 + .11, y0 + .165, y1]) { const r = y === y1 ? .010 : .006; b.tube(q(-bx, y, z0), q(bx, y, z0), r, r, wk, 5); b.tube(q(-bx, y, z1), q(bx, y, z1), r, r, wk, 5); b.tube(q(-bx, y, z0), q(-bx, y, z1), r, r, wk, 5); b.tube(q(bx, y, z0), q(bx, y, z1), r, r, wk, 5); } for (let i = 0; i <= 8; i++) { const x = -bx + i / 8 * bx * 2; b.tube(q(x, y0, z0), q(x, y1, z0), .004, .004, wk, 4); b.tube(q(x, y0, z1), q(x, y1, z1), .004, .004, wk, 4); if (i < 6) for (const s of [-1, 1]) { const z = z0 + i / 5 * (z1 - z0); b.tube(q(s * bx, y0, z), q(s * bx, y1, z), .004, .004, wk, 4); } } b.box(0, y0, (z0 + z1) / 2, bx * 2, .008, z1 - z0, wk);
  const hz = Z + .24, hy = .35; for (let i = 0; i < 28; i++) { const a = i / 28 * 6.2832, e = (i + 1) / 28 * 6.2832, p = (t, r) => [0, hy + Math.sin(t) * r, hz + Math.cos(t) * r]; b.tube(p(a, .33), p(e, .33), .021, .021, blk, 7); b.tube(p(a, .305), p(e, .305), .011, .011, met, 5); if (i % 2) b.tube(p(a, .3), [0, hy, hz], .0016, .0016, met, 3); } b.tube([-.05, hy, hz], [.05, hy, hz], .016, .016, met, 8);
  for (const s of [-1, 1]) { b.tube([0, Y - .35, Z + .045], [s * .042, Y - .40, Z + .062], .014, .013, teal, 7); b.tube([s * .042, Y - .40, Z + .062], [s * .045, hy, hz], .013, .010, teal, 7); }
  const m = new THREE.Mesh(b.build(), mat({ vertexColors: true, snow: 0, side: THREE.DoubleSide }, { key: 'bars' })); m.frustumCulled = false; m.receiveShadow = true; g.add(m); g.visible = false; scene.add(g);
  const ax = new THREE.Vector3(0, 0, Z - .03); g.userData.steer = (t, s) => { const c = Math.cos(t * .5), n = Math.sin(t * .5); m.rotation.y = t * .5; m.position.set(ax.x - (ax.x * c + ax.z * n), Math.sin(s * 5.1) * .0016, ax.z - (-ax.x * n + ax.z * c)); };
  return g;
}
