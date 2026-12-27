// Shared state: uniforms, clock, sun, seasons, materials, data loading.
import * as THREE from 'three';
export { THREE };
export const HX = 588, HZ = 612, ROT = 14.199 * Math.PI / 180;
export const S = { day: 172, hour: 15, built: 0, builtT: 0, cut: 0, cutT: 0, time: 0, quality: 1, res: 1, snowAmt: 0, rain: 0, snowfall: 0, leaf: 1 };
export const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), sstep = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
export function rng(s) { return () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function noiseTex() { const r = rng(5), a = new Uint8Array(65536); for (let i = 0; i < 65536; i++) a[i] = r() * 256; const t = new THREE.DataTexture(a, 256, 256, THREE.RedFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true; return t; }   // smooth noise is looked up, not computed: far quicker to compile and to draw
export const U = {
  uTime: { value: 0 }, uSnow: { value: 0 }, uWet: { value: 0 }, uNight: { value: 0 }, uDay: { value: 172 }, uLitter: { value: 0 }, uGrass: { value: new THREE.Color(0x5f8a3a) },
  uSky: { value: new THREE.Color() }, uHaze: { value: new THREE.Color() }, uSunCol: { value: new THREE.Color() }, uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uHour: { value: 12 },
  uMap: { value: null }, uCover: { value: null }, uPal: { value: null }, uSplit: { value: 1e6 }, uFogO: { value: 0 }, uZ: { value: 1 }, uHi: { value: 0 }, uVis: { value: null }, uCls: { value: null }, uRoof: { value: null }, uBounce: { value: new THREE.Color() }, uFog: { value: 1 / 5200 }, uFow: { value: 0 }, uNz: { value: noiseTex() }, uFowR: { value: 1 }, uBr: { value: new THREE.Vector4() }, uXmas: { value: 0 },
};
export const cutPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 5000);   // keeps z < constant
export const CUT_Z = 325.5;
// ---- data
const base = new URL('../data/', import.meta.url);
export const progress = { n: 0, total: 11, cb: null };
export async function gz(name, type) {
  const r = await fetch(new URL(name + '.gz', base)); if (!r.ok) throw new Error(name + ' ' + r.status);
  // some hosts already decompress .gz in transit: look at the magic bytes, not the headers
  const raw = await r.arrayBuffer(), h = new Uint8Array(raw, 0, 2); let buf = raw;
  if (h[0] === 0x1f && h[1] === 0x8b) buf = await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  progress.n++; progress.cb && progress.cb(progress.n / progress.total);
  return type === 'json' ? JSON.parse(new TextDecoder().decode(buf)) : buf;
}
export const coverURL = new URL('cover.webp', base).href;
let HT, HW = 589;
export function setHeights(b) {          // stored as differences from the plane through three neighbours, bytes split
  const u = new Uint8Array(b), n = u.length / 2, h = new Uint16Array(n); for (let i = 0; i < n; i++) { const q = u[i] | u[n + i] << 8, d = q >> 1 ^ -(q & 1), c = i % HW, r = i >= HW; h[i] = d + (r && c ? h[i - HW] + h[i - 1] - h[i - HW - 1] : r ? h[i - HW] : c ? h[i - 1] : 0); } HT = h;
}
export function height(x, z) {
  const c = clamp((x + HX) / 2, 0, HW - 1.001), r = clamp((z + HZ) / 2, 0, HT.length / HW - 1.001), i = r | 0, j = c | 0, f = r - i, g = c - j, k = i * HW + j;
  return ((HT[k] * (1 - g) + HT[k + 1] * g) * (1 - f) + (HT[k + HW] * (1 - g) + HT[k + HW + 1] * g) * f) / 1000 - 20;
}
// ---- materials: Lambert plus street-lamp light, snow, haze and the 'built' sweep
const NOISE = `
float h21(vec2 p){uvec2 q=uvec2(ivec2(floor(p*64.+.5)));q*=uvec2(1597334673u,3812015801u);uint n=(q.x^(q.y>>1))*1597334673u;n^=n>>15;n*=2246822519u;n^=n>>13;return float(n>>8)/16777216.;}
uniform sampler2D uNz;float vn(vec2 p){vec2 i=floor(p),f=p-i;return textureLod(uNz,(i+f*f*(3.-2.*f)+.5)/256.,0.).r;}
float fbm(vec2 p){return vn(p)*.5+vn(p*2.03+7.)*.3+vn(p*4.1+3.)*.2;}`;
export const COMMON = `
uniform float uSnK,uTime,uSnow,uWet,uNight,uDay,uLitter,uHour,uSplit,uFogO,uZ,uHi,uFog,uXmas,uFow,uFowR;uniform vec4 uBr;uniform vec3 uGrass,uSky,uHaze,uSunCol,uSunDir;uniform vec3 uBounce;uniform sampler2D uMap,uVis,uCls,uRoof;
varying vec3 vW;varying vec3 vWN;
${NOISE}
vec2 mapUV(vec2 p){return vec2((p.x+${HX}.)/${2 * HX}.,(p.y+${HZ}.)/${2 * HZ}.);}`;
export function mat(o = {}, x = {}) {
  const { snow = 1, sweep = 0, lamp = 1, underground = 0, ...p } = o;
  const m = new (x.basic ? THREE.MeshBasicMaterial : THREE.MeshLambertMaterial)(p); m.fog = false;
  if (!underground) { m.clippingPlanes = [cutPlane]; m.clipShadows = true; }
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, U, { uSnK: { value: snow } }, x.uniforms || {});
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
uniform float uTime,uDay,uSnow,uNight;varying vec3 vW;varying vec3 vWN;${x.vhead || ''}`)
      .replace('#include <beginnormal_vertex>', `#include <beginnormal_vertex>\n${x.vnormal || ''}`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>\n${x.vert || ''}`)
      .replace('#include <project_vertex>', `vec4 wp_=vec4(transformed,1.);vec3 wn_=normal;
#ifdef USE_INSTANCING
wp_=instanceMatrix*wp_;wn_=mat3(instanceMatrix)*wn_;
#endif
vW=(modelMatrix*wp_).xyz;vWN=normalize(mat3(modelMatrix)*wn_);
#include <project_vertex>
${x.vend || ''}`);
    if (x.vpost) s.vertexShader = x.vpost(s.vertexShader);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\n${COMMON}\n${x.fhead || ''}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
vec3 glow=vec3(0.);float snowK=uSnK;
${sweep ? `${sweep > 0 ? 'if(gl_FragCoord.x<uSplit)discard;' : 'if(gl_FragCoord.x>=uSplit)discard;'}` : ''}
${x.frag || ''}
{float up=smoothstep(.45,.8,vWN.y);float sn=up*snowK*smoothstep(0.,.35,uSnow*1.25-vn(vW.xz*.35)*.35);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.86,.89,.95)*(.94+.06*vn(vW.xz*3.)),sn);}`)
      .replace('#include <opaque_fragment>', `
${lamp ? `{vec4 lm=texture2D(uMap,mapUV(vW.xz));float lh=vW.y-texture2D(uVis,mapUV(vW.xz+vWN.xz*2.2)).g;vec3 L=vec3(1.,.74,.45)*lm.r*uNight*smoothstep(10.,4.5,lh)*(vWN.y>.5?smoothstep(6.,2.5,lh):1.);outgoingLight+=diffuseColor.rgb*L*(${x.lampH || '1.'})*1.25;}` : ''}
outgoingLight+=glow;
#include <opaque_fragment>
{float d=max(length(vW-cameraPosition)-uFogO,0.);float f=1.-exp(-pow(d*uFog,1.35));gl_FragColor.rgb=mix(gl_FragColor.rgb,uHaze,max(f*.9,.86*smoothstep(-10.,430.,max(abs(vW.x)-588.,abs(vW.z)-612.))));}
// wide views: everything away from the project sinks into slow drifting mist, so the eye goes to Marlee, Roselawn and Elm Ridge
if(uFow>.004){vec2 p=vW.xz;float q=texture2D(uMap,mapUV(p)).b*255.;float n=vn(p*.017+vec2(uTime*.018,uTime*.010)),f=smoothstep(34.*uFowR,150.*uFowR,q+(n-.5)*70.*uFowR);
vec3 g=vec3(dot(gl_FragColor.rgb,vec3(.3,.59,.11)));g=mix(gl_FragColor.rgb,g,f*.75);gl_FragColor.rgb=mix(gl_FragColor.rgb,mix(g,uHaze*(.94+.12*n),f*(.66+.2*smoothstep(110.,240.,q))),uFow);}`);
    // light from the sky is blocked by whatever stands around a point; sunlit ground throws some warm light back up
    s.fragmentShader = s.fragmentShader.replace('#include <aomap_fragment>', `#include <aomap_fragment>
${underground || x.basic || lamp === 0 && snow === 0 ? '' : `{vec4 vs_=texture2D(uVis,mapUV(vW.xz+vWN.xz*2.2));float hh=clamp((vW.y-vs_.g)/vs_.b,0.,1.);float sv=mix(vs_.r,1.,hh*hh*(3.-2.*hh));sv=mix(.20,1.,sv);reflectedLight.indirectDiffuse*=sv;reflectedLight.indirectDiffuse+=diffuseColor.rgb*uBounce*(.55-.45*vWN.y)*(.35+.65*vs_.r)*exp(-max(vW.y-vs_.g,0.)*.09);}`}`);
    if (x.post) s.fragmentShader = x.post(s.fragmentShader);
  };
  const id = JSON.stringify([snow > 0, sweep, lamp, underground, x.lampH, x.frag, x.vert, x.vhead, x.vend, x.vnormal, x.fhead, x.post && x.key, x.vpost && x.key]); m.customProgramCacheKey = () => id;   // same code, same program: fewer to build
  m.userData.key = x.key;
  return m;
}
export function geo(attrs, index) { const g = new THREE.BufferGeometry(); for (const k in attrs) g.setAttribute(k, attrs[k].isBufferAttribute ? attrs[k] : new THREE.BufferAttribute(attrs[k][0], attrs[k][1], attrs[k][2])); if (index) g.setIndex(index.isBufferAttribute ? index : new THREE.BufferAttribute(index, 1)); return g; }
// small mesh builder for props: boxes, prisms, tubes with vertex colour
export class B {
  constructor() { this.p = []; this.n = []; this.c = []; this.i = []; this.x = []; this.tag = 0; }
  quad(a, b, c, d, col) { const n = this.p.length / 3, u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [d[0] - a[0], d[1] - a[1], d[2] - a[2]]; let N = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; const l = Math.hypot(...N) || 1; N = N.map(q => q / l); for (const q of [a, b, c, d]) { this.p.push(...q); this.n.push(...N); this.c.push(...col); this.x.push(this.tag); } this.i.push(n, n + 1, n + 2, n, n + 2, n + 3); return this; }
  // box centred at x,z with base y; optional rotation about y and taper of the top
  box(x, y, z, w, h, d, col, r = 0, tx = 1, tz = 1, ox = 0) {
    const c = Math.cos(r), s = Math.sin(r), P = (a, b, e, k, kz) => { const X = a * w / 2 * k + (b ? ox : 0), Z = e * d / 2 * kz; return [x + X * c + Z * s, y + b * h, z - X * s + Z * c]; }; const q = (sx, b, sz) => P(sx, b, sz, b ? tx : 1, b ? tz : 1);
    const A = q(-1, 0, 1), Bb = q(1, 0, 1), C = q(1, 0, -1), D = q(-1, 0, -1), E = q(-1, 1, 1), F = q(1, 1, 1), G = q(1, 1, -1), H = q(-1, 1, -1);
    this.quad(A, Bb, F, E, col).quad(Bb, C, G, F, col).quad(C, D, H, G, col).quad(D, A, E, H, col).quad(E, F, G, H, col).quad(D, C, Bb, A, col); return this;
  }
  tube(a, b, r0, r1, col, k = 6) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], l = Math.hypot(...d) || 1, w = d.map(q => q / l), t = Math.abs(w[1]) > .9 ? [1, 0, 0] : [0, 1, 0]; let u = [w[1] * t[2] - w[2] * t[1], w[2] * t[0] - w[0] * t[2], w[0] * t[1] - w[1] * t[0]]; const m = Math.hypot(...u); u = u.map(q => q / m); const v = [w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0]], n = this.p.length / 3;
    for (let i = 0; i <= k; i++) { const q = i / k * Math.PI * 2, c = Math.cos(q), s = Math.sin(q), N = [0, 1, 2].map(j => u[j] * c + v[j] * s); for (const [o, r] of [[a, r0], [b, r1]]) { this.p.push(o[0] + N[0] * r, o[1] + N[1] * r, o[2] + N[2] * r); this.n.push(...N); this.c.push(...col); this.x.push(this.tag); } }
    for (let i = 0; i < k; i++) { const e = n + i * 2; this.i.push(e, e + 1, e + 2, e + 1, e + 3, e + 2); } return this;
  }
  wheel(x, y, z, r, w, col) { this.tube([x - w / 2, y, z], [x + w / 2, y, z], r, r, col, 10); for (const s of [-1, 1]) { const n = this.p.length / 3; this.p.push(x + s * w / 2, y, z); this.n.push(s, 0, 0); this.c.push(.5, .5, .52); this.x.push(this.tag); for (let i = 0; i <= 10; i++) { const q = i / 10 * 6.2832; this.p.push(x + s * w / 2, y + Math.cos(q) * r, z + Math.sin(q) * r); this.n.push(s, 0, 0); this.c.push(...col); this.x.push(this.tag); } for (let i = 1; i <= 10; i++) s > 0 ? this.i.push(n, n + i, n + i + 1) : this.i.push(n, n + i + 1, n + i); } return this; }
  build(extra = {}) { return geo({ position: [new Float32Array(this.p), 3], normal: [new Float32Array(this.n), 3], color: [new Float32Array(this.c), 3], aTag: [new Float32Array(this.x), 1], ...extra }, this.p.length / 3 > 65535 ? new Uint32Array(this.i) : new Uint16Array(this.i)); }
}
export const hex = h => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; };
export function canvasTex(w, h, f, o = {}) { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); if (o.srgb !== 0) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; Object.assign(t, o); return t; }
// ---- calendar
export const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']; const ML = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
export function dateOf(d) { d = Math.floor(((d % 365) + 365) % 365); let m = 0; while (d >= ML[m]) d -= ML[m++]; return { m, d: d + 1, text: MONTHS[m] + ' ' + (d + 1) }; }
export function sunAt(day, hour) {        // Toronto, clock time with daylight saving; returns direction in model axes
  const dst = day > 66 && day < 304 ? 1 : 0, B_ = 2 * Math.PI * (day - 80) / 365, dec = 23.44 * Math.PI / 180 * Math.sin(B_), eot = 9.87 * Math.sin(2 * B_) - 7.53 * Math.cos(B_) - 1.5 * Math.sin(B_), sol = hour - dst + (4 * (-79.437 + 75) + eot) / 60, ha = (sol - 12) * 15 * Math.PI / 180, la = 43.7015 * Math.PI / 180;
  const up = Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(ha), e = -Math.cos(dec) * Math.sin(ha), n = Math.cos(la) * Math.sin(dec) - Math.sin(la) * Math.cos(dec) * Math.cos(ha), c = Math.cos(ROT), s = Math.sin(ROT);
  return new THREE.Vector3(e * c + n * s, up, e * s - n * c);
}
export function sunTimes(day) { let r = null, s = null, p = sunAt(day, 3).y; for (let h = 3; h < 23; h += 1 / 30) { const y = sunAt(day, h).y; if (p < -.0145 && y >= -.0145) r = h; if (p >= -.0145 && y < -.0145) s = h; p = y; } return [r, s]; }
// a typical year, not any particular one
export function climate(day) {
  const d = ((day % 365) + 365) % 365, w = d > 330 ? d - 365 : d, storm = k => { const x = Math.sin(k * 127.1) * 43758.5; return x - Math.floor(x); };
  let snow = sstep(-26, -8, w) * (1 - sstep(58, 82, w)); if (w > 82 && d < 330) snow = 0; snow *= .72 + .28 * Math.sin(d * .55);
  const cell = Math.floor(d / 3), hit = storm(cell + 3) > .72; const cold = w < 78 && w > -30; return { snow: clamp(snow), snowfall: cold && hit ? 1 : 0, rain: !cold && storm(cell + 11) > .84 ? 1 : 0, temp: 9 - 14.5 * Math.cos((d - 22) / 365 * 6.2832) };
}
