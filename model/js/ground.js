// Terrain, roads, kerbs, sidewalks, bridges, pavement markings, and the cut sides of the model block.
import { THREE, U, S, HX, HZ, mat, geo, B, hex, height, gz, setHeights, coverURL, clamp } from './core.js';
const FR = `
float cl=floor(vC+.5);vec3 cv=texture2D(uCover,mapUV(vW.xz)).rgb;vec2 q=vW.xz;float dist=length(vW-cameraPosition)*uZ;float nearK=1.-smoothstep(25.,140.,dist);float canopy=texture2D(uMap,mapUV(q)).g;
float rd=textureLod(uCls,mapUV(q),2.6).b;float n1=fbm(q*.22),n2=vn(q*2.7),n3=vn(q*19.);vec3 col;float winter=smoothstep(.0,.4,uSnow);
vec3 asph=vec3(.20,.20,.205)*(.86+.22*n1+.14*(n3-.5)*nearK);asph*=1.-.18*smoothstep(.62,.66,vn(q*.09+31.))*step(.4,n1);
vec3 conc=vec3(.47,.46,.435)*(.88+.16*n1+.08*(n3-.5)*nearK);
if(cl==1.){col=asph;if(uHi>.01&&gl_FragCoord.x>=uSplit){vec2 b_=uBr.zw-uBr.xy,c_=q-uBr.xy;float t_=dot(c_,b_)/max(dot(b_,b_),1.);if(t_>0.&&t_<1.&&length(c_-b_*t_)<1.6&&vW.y>6.5){col=mix(col,vec3(.03,.42,.16)*(.9+.2*n1),uHi*.8);glow+=vec3(.0,.10,.035)*uHi;}}float crack=smoothstep(.022,.0,abs(vn(q*.33+n2*.22+n3*.03+4.)-.5))*nearK*.22*step(.5,n1);col*=1.-crack;float gut=smoothstep(.98,.55,rd);col*=1.-.30*gut*(.6+.6*n2);col=mix(col,col*vec3(1.12,1.05,.92),gut*.5);float lane=dist>260.?0.:smoothstep(.35,.7,vn(vec2(q.x*.08,q.y*.08)+q*.02));col*=1.+.07*lane;{vec2 mc=q/27.+vec2(h21(floor(q/27.))*.0,.3);vec2 mf=(fract(mc)-.5-.3*(vec2(h21(floor(mc)),h21(floor(mc)+9.))-.5))*27.;float md=length(mf);col=mix(col,vec3(.12,.115,.11)*(.8+.5*step(.5,fract(md*7.))),(1.-smoothstep(.33,.36,md))*step(.5,h21(floor(mc)+3.))*step(.97,rd));}snowK=.0;float sl=smoothstep(.15,.6,uSnow)*(.25+.45*smoothstep(.45,.75,fbm(q*.6)));col=mix(col,vec3(.55,.56,.60),sl*.65);}
else if(cl==2.||cl==6.||cl==7.){col=conc*(.86+.28*h21(floor(q/1.5)))*mix(vec3(1.),vec3(1.03,.99,.93),n1);col*=1.-.16*smoothstep(.55,.8,fbm(q*.9));vec2 j=abs(fract(q/1.5)-.5);float jl=smoothstep(.485,.497,max(j.x,j.y));col*=1.-jl*.28*nearK*step(cl,2.5);if(cl==6.)col*=1.06;if(cl==7.){col=vec3(.56,.55,.52)*(.92+.1*n1);}snowK=.35;}
else if(cl==3.){col=vec3(.155,.165,.17)*(.92+.14*n1+.1*(n3-.5)*nearK);snowK=.10;col=mix(col,vec3(.03,.42,.16)*(.9+.2*n1),uHi*.8);glow+=vec3(.0,.10,.035)*uHi;}
else if(cl==4.){col=mix(vec3(.24,.24,.235),vec3(.47,.42,.34),step(q.y,-90.)*0.+uGravel*step(50.,abs(q.x-20.))*step(cl,4.))*(.88+.2*n1+.12*(n3-.5)*nearK);snowK=.45;
 if(q.y<-138.&&q.x>-300.&&q.x<70.)col=vec3(.155,.165,.17)*(.92+.14*n1+.1*(n3-.5)*nearK);if(q.y<-100.&&q.x>-300.&&q.x<70.){col=mix(col,vec3(.03,.42,.16)*(.9+.2*n1),uHi*.8);glow+=vec3(.0,.10,.035)*uHi;snowK=.12;}}
else if(cl==8.){col=vec3(.17,.30,.21)*(.9+.2*n1);snowK=.1;}
else if(cl==5.){float fl=step(.78,h21(floor(q*4.)));float sm=smoothstep(120.,150.,uDay)*(1.-smoothstep(265.,300.,uDay));col=mix(vec3(.23,.17,.11),vec3(.20,.33,.13),(.35+.65*sm)*step(.3,n2));col=mix(col,mix(vec3(.75,.35,.55),vec3(.9,.75,.25),h21(floor(q*4.)+3.)),fl*sm*nearK);}
else{
 vec3 g=uGrass*mix(vec3(.86,.92,.80),vec3(1.16,1.06,.9),smoothstep(.3,.7,fbm(q*.045)))*(.66+.5*n1+.18*(n2-.5)+.25*(n3-.5)*nearK);float worn=smoothstep(.62,.8,fbm(q*.08+9.));g=mix(g,vec3(.42,.36,.24)*(.8+.3*n2),worn*.35);
 g*=1.-.32*canopy;
 vec3 lit=mix(vec3(.62,.30,.08),mix(vec3(.72,.52,.12),vec3(.45,.13,.07),h21(floor(q*3.)+7.)),h21(floor(q*3.)));float ld=smoothstep(.15,.9,canopy)*uLitter;g=mix(g,lit*(.6+.6*n3),smoothstep(1.-ld*.85,1.02-ld*.75,vn(q*3.1)*.6+n3*.4)*.9*step(.01,ld));
 float hd=smoothstep(.42,.58,cv.r+.12*(n2-.5));vec3 pv=mix(vec3(.25,.245,.24),vec3(.47,.455,.43),step(.45,h21(floor(q/11.)+2.)))*(.86+.22*n1+.1*(n3-.5)*nearK);col=mix(g,pv,hd);snowK=mix(1.,.62,hd);
 float gr=smoothstep(.4,.6,cv.g+.2*(n2-.5));col=mix(col,vec3(.40,.35,.29)*(.7+.45*n2+.3*(n3-.5)),gr);
 float pl=smoothstep(.4,.6,cv.b);col=mix(col,vec3(.12,.50,.62),pl*(1.-smoothstep(265.,275.,uDay))*smoothstep(135.,145.,uDay));
}
diffuseColor.rgb=col;
float wet=uWet*(cl>0.5?1.:.35);diffuseColor.rgb*=1.-.38*wet;
if(wet>.01&&vWN.y>.9){vec3 V=normalize(cameraPosition-vW);float f=pow(1.-max(V.y,0.),4.);float pud=smoothstep(.52,.62,fbm(q*.35+5.));glow+=mix(uHaze,uSky,.4)*f*wet*(.25+.6*pud)+vec3(1.,.72,.42)*texture2D(uMap,mapUV(q)).r*uNight*f*wet*.8;}
`;
const VH = 'attribute float aC;varying float vC;', VV = 'vC=aC;';
export function groundMat(sweep) { return mat({ sweep }, { key: 'ground' + sweep, vhead: VH, vert: VV, fhead: 'varying float vC;uniform sampler2D uCover;uniform float uGravel;', frag: FR, uniforms: { uGravel: { value: 1 } } }); }
export async function loadGround(scene, net) {
  const [bin, meta] = await Promise.all([gz('ground.bin'), gz('ground.json', 'json')]);
  const M = { base: groundMat(0), now: groundMat(-1), next: groundMat(1) }, G = { base: new THREE.Group(), now: new THREE.Group(), next: new THREE.Group() };
  for (const k in M) M[k].side = THREE.FrontSide;
  const u8 = new Uint8Array(bin); let vo = 0, io = meta.reduce((a, m) => a + m.v * 8, 0);
  for (const m of meta) {
    const n4 = m.v, q = new Uint16Array(n4 * 4), ix = n4 > 65535 ? new Uint32Array(m.i) : new Uint16Array(m.i); for (let k = 0; k < 4; k++) { let a = 0; for (let i = 0; i < n4; i++) { const z = u8[vo + i] | u8[vo + n4 + i] << 8; a += z >> 1 ^ -(z & 1); q[i * 4 + k] = a; } vo += n4 * 2; } { const c = m.i; let hi = -1; for (let i = 0; i < c; i++) { const v = hi + 1 - (u8[io + i] | u8[io + c + i] << 8 | u8[io + c * 2 + i] << 16); ix[i] = v; if (v > hi) hi = v; } io += c * 4; }
    const p = new Float32Array(m.v * 3), n = new Int8Array(m.v * 3), c = new Uint8Array(m.v);
    for (let i = 0; i < m.v; i++) { const x = q[i * 4] / 50 - HX - 4, z = q[i * 4 + 2] / 50 - HZ - 4, e = 1.5; p[i * 3] = x; p[i * 3 + 1] = q[i * 4 + 1] / 1000 - 20; p[i * 3 + 2] = z; c[i] = q[i * 4 + 3]; const a = height(x - e, z) - height(x + e, z), b = height(x, z - e) - height(x, z + e), l = 127 / Math.hypot(a, 2 * e, b); n[i * 3] = a * l; n[i * 3 + 1] = 2 * e * l; n[i * 3 + 2] = b * l; }
    const g = geo({ position: [p, 3], normal: [n, 3, true], aC: [c, 1] }, ix), o = new THREE.Mesh(g, M[m.k]); o.receiveShadow = true; G[m.k].add(o);
  }
  scene.add(G.base, G.now, G.next);
  const tl = new THREE.TextureLoader(), cv = await tl.loadAsync(coverURL); cv.flipY = false; cv.colorSpace = THREE.NoColorSpace; cv.anisotropy = 4; U.uCover.value = cv;
  await marks(scene); bridges(scene, net); block(scene); return G;
}
async function marks(scene) {
  const COL = [hex(0xf2f1ea), hex(0xe0a928), hex(0x1f8f4e), hex(0x7c96a8)];
  for (const k of ['base', 'now', 'next']) {
    const f = new Float32Array(await gz(`mark_${k}.bin`)), n = f.length / 13, p = f.subarray(0, n * 12), c = new Float32Array(n * 12), nn = new Float32Array(n * 12), ix = new Uint32Array(n * 6);
    for (let i = 0; i < n; i++) { const q = COL[f[n * 12 + i] | 0]; for (let j = 0; j < 4; j++) { c.set(q, i * 12 + j * 3); nn[i * 12 + j * 3 + 1] = 1; } ix.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6); }
    const m = mat({ vertexColors: true, side: THREE.DoubleSide, forceSinglePass: true, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, transparent: true, depthWrite: false, snow: 0, sweep: k === 'now' ? -1 : k === 'next' ? 1 : 0 }, { key: 'mark' + k, post: f => f.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal=normalize(vNormal);'), frag: 'float w_=fbm(vW.xz*3.)*.5+vn(vW.xz*14.)*.5;diffuseColor.a=smoothstep(.12,.42,w_+.12)*(1.-.75*smoothstep(.3,.9,uSnow));' });
    const o = new THREE.Mesh(geo({ position: [p, 3], normal: [nn, 3], color: [c, 3] }, ix), m); o.receiveShadow = true; o.renderOrder = 1; o.frustumCulled = false; scene.add(o);
  }
}
function bridges(scene, net) {
  const b = new B(), conc = hex(0xb3ab9c), dark = hex(0x8b857a), P = [], I = [], C = []; let n = 0;
  for (const g of net.bridges) {
    const pts = []; for (let i = 0; i < g.full.length / 1; i++) pts.push(g.full[i]); const Y = (x, z) => { const s = clamp(((x - g.ct[0]) * g.ax[0] + (z - g.ct[1]) * g.ax[1] - g.s[0]) / (g.s[1] - g.s[0]), 0, .9999) * 8, i = s | 0; return g.y[i] + (g.y[i + 1] - g.y[i]) * (s - i); };
    const L = g.s[1] - g.s[0], nx = [-g.ax[1], g.ax[0]], v = g.full.map(p => (p[0] - g.ct[0]) * nx[0] + (p[1] - g.ct[1]) * nx[1]), rv = g.road.map(p => (p[0] - g.ct[0]) * nx[0] + (p[1] - g.ct[1]) * nx[1]), med = (a, f) => { const s = a.filter(q => f(q)).sort((x, y) => x - y); return s[s.length >> 1]; };
    const r0 = med(rv, q => q < 0), r1 = med(rv, q => q > 0), w0 = Math.min(med(v, q => q < 0), r0 - 1.6), w1 = Math.max(med(v, q => q > 0), r1 + 1.6), N = 24, at = (t, w, dy) => { const s = g.s[0] + L * t, x = g.ct[0] + g.ax[0] * s + nx[0] * w, z = g.ct[1] + g.ax[1] * s + nx[1] * w; return [x, Y(x, z) + dy, z]; };
    const strip = (wa, wb, da, db, cl) => { for (let i = 0; i <= N; i++) { P.push(...at(i / N, wa, da), ...at(i / N, wb, db)); C.push(cl, cl); if (i) I.push(n + i * 2 - 2, n + i * 2, n + i * 2 - 1, n + i * 2 - 1, n + i * 2, n + i * 2 + 1); } n += N * 2 + 2; };
    strip(r0, r1, .0, .0, 1); strip(w0, r0, .15, .15, 2); strip(r1, w1, .15, .15, 2); strip(r0, r0, .15, 0, 6); strip(r1, r1, 0, .15, 6); g.w = [r0, r1, w0, w1];
    for (let i = 0; i < N; i++) for (const [w, s] of [[w0, -1], [w1, 1]]) { const a = at(i / N, w, 0), c = at((i + 1) / N, w, 0), o = (p, dw, dy) => [p[0] + nx[0] * dw, p[1] + dy, p[2] + nx[1] * dw], q = (A, B_, C_, D) => s > 0 ? b.quad(A, B_, C_, D, conc) : b.quad(B_, A, D, C_, conc); q(o(c, s * .35, -1.35), o(a, s * .35, -1.35), o(a, s * .35, 1.05), o(c, s * .35, 1.05)); q(o(a, 0, .1), o(c, 0, .1), o(c, 0, 1.05), o(a, 0, 1.05)); q(o(a, 0, 1.05), o(c, 0, 1.05), o(c, s * .35, 1.05), o(a, s * .35, 1.05)); const rl = [o(a, s * .17, 1.32), o(c, s * .17, 1.32)]; b.tube(rl[0], rl[1], .035, .035, dark, 5); b.tube(o(a, s * .17, 1.02), rl[0], .03, .03, dark, 4); }
    for (let i = 0; i < 6; i++) { const w = w0 + .8 + (w1 - w0 - 1.6) * i / 5; for (let k = 0; k < 12; k++) { const a = at(k / 12, w, -1.5), c = at((k + 1) / 12, w, -1.5); b.quad([a[0] + nx[0] * .25, a[1], a[2] + nx[1] * .25], [c[0] + nx[0] * .25, c[1], c[2] + nx[1] * .25], [c[0] + nx[0] * .25, c[1] + 1.2, c[2] + nx[1] * .25], [a[0] + nx[0] * .25, a[1] + 1.2, a[2] + nx[1] * .25], dark).quad([c[0] - nx[0] * .25, c[1], c[2] - nx[1] * .25], [a[0] - nx[0] * .25, a[1], a[2] - nx[1] * .25], [a[0] - nx[0] * .25, a[1] + 1.2, a[2] - nx[1] * .25], [c[0] - nx[0] * .25, c[1] + 1.2, c[2] - nx[1] * .25], dark).quad([a[0] - nx[0] * .25, a[1], a[2] - nx[1] * .25], [c[0] - nx[0] * .25, c[1], c[2] - nx[1] * .25], [c[0] + nx[0] * .25, c[1], c[2] + nx[1] * .25], [a[0] + nx[0] * .25, a[1], a[2] + nx[1] * .25], dark); } }
    for (let k = 0; k < 24; k++) { const a = at(k / 24, w0, -.3), c = at((k + 1) / 24, w0, -.3), d = at((k + 1) / 24, w1, -.3), e = at(k / 24, w1, -.3); b.quad(a, c, d, e, dark); }
    for (const t of [.27, .5, .73]) { const m = at(t, 0, 0), gy = height(m[0], m[2]); if (m[1] - gy < 3) continue; const r = Math.atan2(-g.ax[1], g.ax[0]); for (let i = 0; i < 4; i++) { const w = w0 + 1.5 + (w1 - w0 - 3) * i / 3, p = at(t, w, 0); b.tube([p[0], height(p[0], p[2]) - .3, p[2]], [p[0], p[1] - 2.2, p[2]], .42, .42, conc, 10); } b.box(m[0], m[1] - 2.3, m[2], 1.1, .8, w1 - w0 - 1, conc, r); }
  }
  const s = new THREE.Mesh(b.build(), mat({ vertexColors: true }, { key: 'conc', frag: 'diffuseColor.rgb*=.8+.3*fbm(vW.xz*.4+vW.y)-.12*smoothstep(.6,.9,vn(vec2(vW.x+vW.z,vW.y*.12)*2.2));' })); s.castShadow = s.receiveShadow = true; s.frustumCulled = false; scene.add(s);
  for (let t = 0; t < I.length; t += 3) { const [a, c, d] = [I[t] * 3, I[t + 1] * 3, I[t + 2] * 3]; if ((P[c + 2] - P[a + 2]) * (P[d] - P[a]) - (P[c] - P[a]) * (P[d + 2] - P[a + 2]) < 0) { const q = I[t + 1]; I[t + 1] = I[t + 2]; I[t + 2] = q; } }
  const gg = geo({ position: [new Float32Array(P), 3], aC: [new Float32Array(C), 1] }, new Uint32Array(I)); gg.computeVertexNormals(); const na = gg.attributes.normal; for (let i = 0; i < na.count; i++) if (na.getY(i) < 0) na.setXYZ(i, -na.getX(i), -na.getY(i), -na.getZ(i)); const m = groundMat(0); m.side = THREE.DoubleSide; const d = new THREE.Mesh(gg, m); d.receiveShadow = d.castShadow = true; d.frustumCulled = false; d.userData.late = 1; scene.add(d);
}
export const DEEP = -27;
function block(scene) {               // the block of earth the model stands on
  const P = [], I = [], N = []; let n = 0; const side = (f, nx, nz, cnt) => { for (let i = 0; i <= cnt; i++) { const [x, z] = f(i / cnt); P.push(x, height(x, z) + .02, z, x, DEEP, z); N.push(nx, 0, nz, nx, 0, nz); if (i) I.push(n + i * 2 - 2, n + i * 2 - 1, n + i * 2, n + i * 2 - 1, n + i * 2 + 1, n + i * 2); } n += cnt * 2 + 2; };
  side(t => [-HX + 2 * HX * t, HZ], 0, 1, 400); side(t => [HX - 2 * HX * t, -HZ], 0, -1, 400); side(t => [HX, HZ - 2 * HZ * t], 1, 0, 400); side(t => [-HX, -HZ + 2 * HZ * t], -1, 0, 400);
  const g = geo({ position: [new Float32Array(P), 3], normal: [new Float32Array(N), 3] }, new Uint32Array(I)); const o = new THREE.Mesh(g, soilMat()); o.frustumCulled = false; scene.add(o);
}
export const SOIL = `float dpt=vW.y+fbm(vec2(vW.x+vW.z,vW.y)*.05)*3.;float u_=vW.x+vW.z;vec3 s1=vec3(.20,.145,.10),s2=vec3(.42,.31,.21),s3=vec3(.38,.345,.30),s4=vec3(.20,.205,.22);vec3 sc=mix(s4,s3,smoothstep(-13.,-9.,dpt));sc=mix(sc,s2,smoothstep(-5.,-1.,dpt));sc*=.78+.35*fbm(vec2(u_*.25,vW.y*1.6));float st=h21(floor(vec2(u_,vW.y)*1.7));sc=mix(sc,vec3(.52,.49,.45),step(.93,st)*.5*smoothstep(.4,.1,length(fract(vec2(u_,vW.y)*1.7)-.5)));diffuseColor.rgb=sc;snowK=0.;`;
export function soilMat(o = {}) { return mat({ snow: 0, lamp: 0, side: THREE.DoubleSide, ...o }, { key: 'soil', frag: SOIL }); }
