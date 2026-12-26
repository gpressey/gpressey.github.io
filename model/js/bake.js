// One-off maps drawn from the model itself when it loads (all share mapUV):
//  ground[0|1]  R surface class, G ground height, B paved-road mask (mipmapped: gives distance to the kerb), A 1   for today / built
//  roof         R roof height, or -100
//  vis          R how much open sky a point on the ground can see, G ground height, B mean height of what blocks it
import { THREE, U, HX, HZ } from './core.js';
const quad = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)), null); quad.frustumCulled = false; const qs = new THREE.Scene(); qs.add(quad); const qc = new THREE.Camera();
export function pass(r, m, t) { quad.material = m; r.setRenderTarget(t); r.render(qs, qc); }
export const VQ = 'varying vec2 vUv;void main(){vUv=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}';
export function bake(renderer, ground, roof, T) {
  const tgt = (w, mip) => new THREE.WebGLRenderTarget(w, w, { type: THREE.HalfFloatType, minFilter: mip ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: !!mip });
  const top = (attr, out, inst = '') => new THREE.ShaderMaterial({ side: THREE.DoubleSide, vertexShader: `${attr}varying float vY;varying float vA;void main(){vec4 p=vec4(position,1.);${inst}vY=p.y;vA=${attr ? 'aC' : '0.'};gl_Position=vec4(p.x/${HX}.,p.z/${HZ}.,-p.y/200.,1.);}`, fragmentShader: `varying float vY;varying float vA;void main(){${out}}` });
  const old = renderer.getClearColor(new THREE.Color()), oa = renderer.getClearAlpha(), ac = renderer.autoClear; renderer.autoClear = true; renderer.setClearColor(0, 0);
  const draw = (geos, m, t) => { const s = new THREE.Scene(); geos.forEach(g => { const o = g.isInstancedMesh ? g : new THREE.Mesh(g, m); o.frustumCulled = false; s.add(o); }); renderer.setRenderTarget(t); renderer.render(s, qc); };
  const gm = top('attribute float aC;', 'float c=floor(vA+.5);gl_FragColor=vec4(c,vY,(c==1.||c==3.)?1.:0.,1.);'), G = [tgt(2048, 1), tgt(2048, 1)], gs = k => ground[k].children.map(o => o.geometry);
  draw([...gs('base'), ...gs('now')], gm, G[0]); draw([...gs('base'), ...gs('next')], gm, G[1]);
  const R = tgt(2048), rm = top('', 'gl_FragColor=vec4(vY,1.,0.,1.);'); draw([roof.geometry], rm, R);
  const disc = new THREE.CircleGeometry(1, 10); disc.rotateX(-Math.PI / 2); const im = new THREE.InstancedMesh(disc, top('', 'gl_FragColor=vec4(vY,0.,1.,1.);', 'p=instanceMatrix*p;'), T.length), M = new THREE.Matrix4(); T.forEach((t, i) => { M.makeScale(t.r * .85, 1, t.r * .85); M.setPosition(t.x, t.y + t.h * .72, t.z); im.setMatrixAt(i, M); }); const O = tgt(1024); draw([roof.geometry, im], rm, O);
  const V = tgt(1024); pass(renderer, new THREE.ShaderMaterial({ depthTest: false, uniforms: { g: { value: G[0].texture }, o: { value: O.texture } }, vertexShader: VQ, fragmentShader: `uniform sampler2D g,o;varying vec2 vUv;float h(vec2 p){vec4 t=texture2D(o,p);return t.a>.5?t.r*(t.b>.5?.86:1.):-99.;}
void main(){float y=textureLod(g,vUv,1.).g,v=0.,mh=0.;for(int i=0;i<20;i++){float a=(float(i)+.5)/20.*6.2832;vec2 d=vec2(cos(a)/${2 * HX}.,sin(a)/${2 * HZ}.);float t=0.;float s=1.6;for(int k=0;k<11;k++){float e=h(vUv+d*s)-y;t=max(t,e/s);mh=max(mh,e*.8);s*=1.38;}float n=t/sqrt(1.+t*t);v+=1.-n;}gl_FragColor=vec4(clamp(v/20.,.0,1.),y,clamp(mh,2.,60.),1.);}` }), V);
  U.uVis.value = V.texture; U.uCls.value = G[0].texture; U.uRoof.value = R.texture;
  renderer.setRenderTarget(null); renderer.setClearColor(old, oa); renderer.autoClear = ac; [O].forEach(t => t.dispose());
  return { ground: G.map(t => t.texture) };
}
