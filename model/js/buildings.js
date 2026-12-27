// Buildings: surveyed footprints and lidar roofs, with facades drawn in the shader at true scale.
import { THREE, U, S, mat, geo, B, hex, height, gz, rng, canvasTex, clamp } from './core.js';
const BRICK = [0x8c4a36, 0x7d3f2f, 0x9a5a43, 0x6f3b2e, 0xa0694c, 0x84523f, 0xb08a62, 0xb99a72, 0x94765a, 0x6b4a3a], STUC = [0xd9cfbd, 0xe4ddcf, 0xc9bda8, 0xb8b2a6, 0xcfc8bd, 0xa9a49b], SIDE = [0xdfe0dc, 0xc6ccd0, 0xe8e2d2, 0x9fb0b8, 0xbfb79f, 0x8c9a8f], STONE = [0xb9b1a2, 0xa79f92, 0xcbc4b5], APT = [0xb7a184, 0xa58468, 0x9c7458, 0xc2b7a3, 0xb0ab9f, 0x8f6b52], TRIM = [0xf0eee8, 0xf0eee8, 0xe7e2d6, 0x2f2c2a, 0x4a3a2e, 0x6b2d27, 0x2f4a3a];
const TYPE = { house: 0, shop: 1, apt: 2, inst: 3, ind: 4, garage: 5 };
const VH = `attribute vec4 aU;attribute vec4 aS;attribute vec3 aT;attribute vec2 aD;varying vec4 vU;varying vec4 vS;varying vec3 vT;varying vec2 vD;`;
const FH = `varying vec4 vU;varying vec4 vS;varying vec3 vT;varying vec2 vD;
float box2(vec2 p,vec2 c,vec2 h){vec2 d=abs(p-c)-h;return max(d.x,d.y);}
float aa(float d,float w){return 1.-smoothstep(-w,w,d);}
vec3 bricks(vec3 c,vec2 p,float fw){vec2 s=vec2(.215,.075);float r=floor(p.y/s.y);vec2 q=vec2(p.x/s.x+.5*mod(r,2.),p.y/s.y);vec2 f=fract(q);float m=1.-smoothstep(.0,.05,min(min(f.x,1.-f.x)*2.8,min(f.y,1.-f.y)))*1.;float k=1.-smoothstep(.02,.07,fw);float v=h21(floor(q)+3.);c*=mix(1.,.80+.38*v,k*.8);return mix(c,vec3(.62,.58,.53)*(.4+.75*length(c)),m*k*.75);}
vec3 glassC;float lampOn(float id){float h=mod(uHour+24.,24.);float a=h21(vec2(id,vS.y));float ev=smoothstep(16.5+a*2.,17.5+a*2.,h)*(1.-smoothstep(21.6+a*2.6,22.+a*2.6,h));float mo=smoothstep(5.6+a,6.+a,h)*(1.-smoothstep(7.4+a,8.+a,h));float late=step(.94,a)*step(h,6.);return max(max(ev*step(.28,fract(a*7.3)),mo*step(.5,fract(a*3.7))),late);}
`;
const FF = `
float u=vU.x,v=vU.y,L=vU.z,H=vU.w;float ty=floor(vS.x+.5),sd=vS.y,fl=floor(vS.z+.5),fr=floor(vS.w+.5);bool face=mod(fr,2.)>.5,party=mod(floor(fr/2.),2.)>.5,isF=mod(floor(fr/4.),2.)>.5;float mt=floor(fr/8.);
vec2 p=vec2(u,v);float fw=length(fwidth(p))*.7;vec3 wall=diffuseColor.rgb;float gl=0.,litK=0.;vec3 litC=vec3(1.,.72,.38);vec3 inC=vec3(.05,.06,.07);vec3 base=wall;
wall*=.92+.16*fbm(p*.5+sd*9.);
if(mt<.5)wall=bricks(wall,p,fw);
else if(mt<1.5)wall*=.95+.1*vn(p*9.);
else if(mt<2.5){float k=1.-smoothstep(.02,.1,fw);wall*=1.-.22*k*smoothstep(.82,1.,fract(v/.13));}
else if(mt<3.5){vec2 s=vec2(.5,.26);float r=floor(p.y/s.y);vec2 q=vec2(p.x/s.x+h21(vec2(r,1.)),p.y/s.y);vec2 f=fract(q);wall*=.8+.34*h21(floor(q));wall*=1.-.35*(1.-smoothstep(0.,.07,min(min(f.x,1.-f.x)*2.,min(f.y,1.-f.y))))*(1.-smoothstep(.05,.2,fw));}
else wall*=1.-.10*step(.97,fract(u/1.2))-.10*step(.97,fract(v/1.45));
float w=max(fw,.012);
if(ty==0.&&!party){
 float n=max(1.,fl);float sh=min(2.9,(H-.35)/n);float f0=max(H-n*sh,.2);
 if(v<f0+.02&&mt!=0.)wall=mix(wall,vec3(.50,.48,.45),.85);if(v<.35)wall=mix(wall,vec3(.52,.50,.47)*(.85+.2*vn(p*6.)),.9);
 float fi=clamp(floor((v-f0)/sh),0.,n-1.);float ly=v-f0-fi*sh;
 float nc=max(1.,floor((L-.5)/(face?2.35:3.5)));float cw=L/nc;float ci=clamp(floor(u/cw),0.,nc-1.);float cx=(ci+.5)*cw;float id=ci+fi*13.+sd*71.;
 float hw=min(cw*.36,face?(fi<.5?.95:.62):.42),hh=face?(fi<.5?.78:.66):.5;float cy=1.52;bool has=true;
 float door=(isF&&vD.x>0.&&fi<.5&&abs(cx-vD.x)<cw*.51)?1.:0.;if(!face&&h21(vec2(id,2.))<.38)has=false;if(H<2.2)has=false;
 if(door>.5){has=false;float d=box2(vec2(u,ly),vec2(vD.x,1.05),vec2(.62,1.12));float dd=box2(vec2(u,ly),vec2(vD.x-.1,1.0),vec2(.44,1.0));vec3 dc=mix(vT*.8,mix(vec3(.45,.10,.09),mix(vec3(.10,.17,.28),vec3(.12,.24,.17),h21(vec2(sd,5.))),h21(vec2(sd,8.))),step(.4,h21(vec2(sd,3.))));wall=mix(wall,vec3(.9,.88,.84),aa(d,w));wall=mix(wall,dc,aa(dd,w));float pn=box2(vec2(u,ly),vec2(vD.x-.1,1.55),vec2(.26,.2));gl=aa(pn,w);litK=lampOn(id);float sl=box2(vec2(u,ly),vec2(vD.x+.47,1.0),vec2(.09,.95));gl=max(gl,aa(sl,w));}
 if(has){vec2 q=vec2(u,ly);float d=box2(q,vec2(cx,cy),vec2(hw,hh));float hdr=box2(q,vec2(cx,cy+hh+.13),vec2(hw+.12,.09));float sil=box2(q,vec2(cx,cy-hh-.08),vec2(hw+.1,.06));if(mt==0.){wall=mix(wall,base*.72,aa(hdr,w)*.6);}wall=mix(wall,vec3(.68,.66,.62),aa(sil,w)*.9);
  wall*=1.-.45*aa(box2(q,vec2(cx,cy+.02),vec2(hw+.05,hh+.05)),.05);
  wall=mix(wall,vT,aa(d,w));float g=box2(q,vec2(cx,cy),vec2(hw-.07,hh-.07));float mv=abs(q.x-cx)-.03;float mh=abs(q.y-cy-(fi<.5&&hw>.8?hh*.45:0.))-.025;float mul=hw>.8?min(abs(q.x-cx-hw*.45)-.025,abs(q.x-cx+hw*.45)-.025):mv;if(h21(vec2(sd,17.))<.3)mul=1.;gl=aa(g,w)*(1.-aa(min(mul,mh),w));litK=lampOn(id);float cur=step(.35,h21(vec2(id,4.)))*smoothstep(hw*.55,hw*.7,abs(q.x-cx));float bl=step(.6,h21(vec2(id,6.)))*step(cy+hh*(1.-1.4*h21(vec2(id,7.))),q.y);inC=mix(inC,vec3(.55,.52,.47)*.6,max(cur,bl)*.75);litC=mix(vec3(1.,.70,.36),vec3(1.,.86,.62),h21(vec2(id,9.)));litC*=mix(1.,.62,max(cur,bl));}
 if(f0>.75&&!isF){float bc=box2(vec2(mod(u,3.4),v),vec2(1.7,f0-.3),vec2(.38,.18));wall=mix(wall,vT,aa(bc,w));gl=max(gl,aa(bc+.05,w));if(bc<0.)litK=lampOn(floor(u/3.4)+99.);}
}
else if(ty==1.&&!party){
 float gh=min(4.0,H*.62);float n=max(1.,floor((H-gh)/3.)+step(H,5.)*-1.);
 if(face&&v<gh){float bw=L/max(1.,floor(L/5.6));float bi=floor(u/bw);vec2 q=vec2(u-bi*bw,v);float id=bi+sd*31.;vec3 fc=mix(vec3(.13,.13,.14),vec3(.55,.53,.5),step(.55,h21(vec2(id,1.))));wall=mix(wall,fc,1.);float g=box2(q,vec2(bw*.5,1.62),vec2(bw*.5-.22,1.12));float dr=box2(q,vec2(bw*(h21(vec2(id,2.))<.5?.2:.8),1.3),vec2(.55,1.3));float m=min(abs(mod(q.x,1.45)-.7)-.03,abs(q.y-2.35)-.03);gl=max(aa(g,w)*(1.-aa(m,w)),aa(dr+.09,w));if(dr<.0&&dr>-.09)wall=vec3(.75);
  float h=mod(uHour,24.);litK=step(.12,h21(vec2(id,4.)))*smoothstep(7.,8.5,h)*(1.-smoothstep(20.5+h21(vec2(id,5.))*4.,21.+h21(vec2(id,5.))*4.,h));litK=max(litK,.25);litC=.62*mix(vec3(1.,.80,.52),vec3(1.,.93,.80),h21(vec2(id,6.)));vec2 z=floor(q*vec2(2.2,3.));float zh=.5+.35*(h21(z+floor(id))-.5);vec3 tn=mix(vec3(1.),vec3(h21(z+2.),h21(z+7.),h21(z+5.)),.35);inC=vec3(.07,.07,.075)+tn*zh*.10*step(q.y,2.3);litC*=(.8+.3*zh)*mix(vec3(1.),tn,.3);}
 else if(H>5.2){float sh=(H-gh)/n;float fi=clamp(floor((v-gh)/sh),0.,n-1.);float ly=v-gh-fi*sh;float nc=max(1.,floor(L/2.7));float cw=L/nc,ci=floor(u/cw);vec2 q=vec2(u,ly);vec2 c=vec2((ci+.5)*cw,sh*.52);float id=ci+fi*7.+sd*51.;if(face||h21(vec2(id,2.))>.5){float d=box2(q,c,vec2(.55,.72));wall=mix(wall,vec3(.7,.68,.63),aa(box2(q,c-vec2(0.,.8),vec2(.65,.06)),w));wall=mix(wall,vT,aa(d,w));gl=aa(d+.07,w)*(1.-aa(abs(q.y-c.y)-.03,w));litK=lampOn(id);}}
 if(v>H-.35)wall=mix(wall,vec3(.45,.43,.4),.55);
}
else if(ty==2.&&!party){
 float n=max(1.,floor(H/2.85+.3));float sh=H/n;float fi=floor(v/sh),ly=v-fi*sh;float nc=max(1.,floor(L/3.1));float cw=L/nc,ci=floor(u/cw);vec2 q=vec2(u-(ci+.5)*cw,ly);float id=ci*3.+fi*57.+sd*91.;
 wall=mix(wall,vec3(.66,.64,.59),aa(abs(ly)-.13,w)*.8);
 float wide=step(.45,h21(vec2(ci,sd*7.)));vec2 hs=vec2(mix(.62,1.15,wide),mix(.68,.78,wide));if(fi<.5&&face){hs=vec2(cw*.44,1.1);}float d=box2(q,vec2(0.,1.5),hs);wall=mix(wall,mix(vec3(.82,.81,.78),vec3(.25,.24,.23),step(.5,sd)),aa(d,w));gl=aa(d+.06,w)*(1.-aa(min(abs(q.x-hs.x*.2)-.03,abs(q.y-.95)-.02),w));litK=lampOn(id);float bl=step(.5,h21(vec2(id,6.)))*step(1.5+hs.y*(1.-1.6*h21(vec2(id,7.))),q.y);inC=mix(inC,vec3(.5,.48,.44)*.7,bl*.8);litC=mix(vec3(1.,.72,.40),vec3(.95,.92,.80),h21(vec2(id,9.)))*mix(1.,.6,bl);
}
else if(ty==3.&&!party){
 float n=max(1.,floor(H/3.7+.3));float sh=H/n;float ly=mod(v,sh);float cx=mod(u,3.6);float d=box2(vec2(cx,ly),vec2(1.8,2.05),vec2(1.45,.95));wall=mix(wall,vec3(.3,.31,.32),aa(d,w));gl=aa(d+.07,w)*(1.-aa(min(abs(mod(cx,.95)-.45)-.03,abs(ly-1.6)-.025),w));float h=mod(uHour,24.);litK=smoothstep(7.,8.,h)*(1.-smoothstep(17.,20.,h))*.8+.12*step(.8,h21(floor(p/3.6)));litC=vec3(.95,.97,.9);
}
else if(ty==5.&&isF){float d=box2(p,vec2(L*.5,1.08),vec2(min(L*.42,2.45),1.08));vec3 dc=mix(vec3(.88,.87,.84),vec3(.42,.34,.27),step(.72,sd));dc*=1.-.18*smoothstep(.9,1.,fract(v/.54))-.1*smoothstep(.94,1.,fract(u/.62));wall=mix(wall,vec3(.9),aa(d-.1,w));wall=mix(wall,dc,aa(d,w));}
else if(ty==4.&&!party){float d=box2(vec2(mod(u,4.6),v),vec2(2.3,H-1.2),vec2(1.7,.5));wall=mix(wall,vec3(.35),aa(d,w));gl=aa(d+.07,w)*(1.-aa(abs(mod(u,.8)-.4)-.03,w));}
wall*=.70+.30*smoothstep(0.,1.1,v);wall*=1.-.30*smoothstep(H-.75,H-.02,v)*(ty==0.?1.:.3);
vec3 V=normalize(cameraPosition-vW);vec3 N=normalize(vWN);vec3 R=reflect(-V,N);float F=.10+.75*pow(1.-max(dot(V,N),0.),3.);
vec3 sky=mix(uHaze*.85,uSky,smoothstep(-.05,.5,R.y));sky=mix(sky,vec3(.10,.12,.09)*(1.-uNight)+.01,smoothstep(.12,-.12,R.y+.10*vn(R.xz*9.)-.08)*.8);float sp=pow(max(dot(R,uSunDir),0.),220.);
diffuseColor.rgb=mix(wall,inC*(1.-litK*.0),gl);float nite=.045+.955*uNight;glow+=gl*(sky*F*.85+uSunCol*sp*2.2*(1.-uNight)+litC*litK*nite*(1.-F*.6)*1.15);
`;
export async function loadBuildings(scene, street) {   // street(x, z): is this point on a road, sidewalk or track, today or as designed?
  const [bin, J] = await Promise.all([gz('buildings.bin'), gz('buildings.json', 'json')]); const [nw, nr, nt] = J.n, info = J.b; let o = 0;
  const W = new Float32Array(bin, o, nw * 10); o += nw * 40; const RP = new Float32Array(bin, o, nr * 3); o += nr * 12; const RI = new Uint32Array(bin, o, nt); o += nt * 4; const RB = new Uint16Array(bin, o, nr);
  const props = new B(), dark = new B(); street = await street; info.tight = [];
  for (const b of info) {
    const r = rng(b.s * 77 + b.id), pick = a => a[r() * a.length | 0]; b.ty = TYPE[b.t]; let m = 0, col; { const g = (b.rc[0] + b.rc[1] + b.rc[2]) / 3; b.rc = b.rc.map(v => (g + (v - g) * .62) * .84); }
    if (b.mat === 'plaster') m = 1; else if (b.mat === 'stone') m = 3; else if (b.mat === 'wood' || b.mat === 'metal') m = 2; else if (/concrete/.test(b.mat || '')) m = 4; else if (b.mat === 'brick') m = 0;
    else if (b.t === 'house') { const big = b.A > 170 && b.e > 5.6; const q = r(); m = big ? (q < .34 ? 3 : q < .62 ? 1 : 0) : q < .74 ? 0 : q < .88 ? 1 : 2; } else if (b.t === 'apt') m = b.e > 40 && r() < .4 ? 4 : 0; else if (b.t === 'garage') m = r() < .5 ? 2 : r() < .5 ? 1 : 0; else if (b.t === 'ind') m = 0; else m = r() < .8 ? 0 : 1;
    col = b.t === 'apt' ? pick(APT) : m === 0 ? pick(BRICK) : m === 1 ? pick(STUC) : m === 2 ? pick(SIDE) : m === 3 ? pick(STONE) : 0xb5afa4; const named = { red: 0x8f3f30, beige: 0xc4ad88, brown: 0x6d4a37, grey: 0x9a9a97, white: 0xe6e3dc, sand: 0xc9b795, slate: 0x4b4d54 }[b.col]; if (named) col = named; b.mt = m; const c = hex(col), j = .9 + r() * .2; b.wc = c.map(x => x * j); b.tc = hex(pick(TRIM));
    b.fl = b.lev || (b.t === 'house' ? (b.e < 4.1 ? 1 : b.e < 7.6 ? 2 : 3) : 1); if (b.t === 'house' && b.e / b.fl < 2.3) b.fl = Math.max(1, Math.floor(b.e / 2.6)); b.door = 0; b.sd = r();
    const [x0, z0, x1, z1, nx, nz] = b.f, L = Math.hypot(x1 - x0, z1 - z0), H = b.m + b.e - b.b;
    if (b.t === 'house' && L > 3.2) {
      const nc = Math.max(1, Math.floor((L - .5) / 2.35)), cw = L / nc, k = r() < .5 ? 0 : nc - 1; b.door = (k + .5) * cw; const sh = Math.min(2.9, (H - .35) / b.fl), f0 = Math.max(H - b.fl * sh, .2), tx = (x1 - x0) / L, tz = (z1 - z0) / L, at = (u, d) => [x0 + tx * u + nx * d, z0 + tz * u + nz * d], ry = Math.atan2(nx, nz), full = r() < .42 && b.fd > 5, stone = hex(0xa9a59b), wood = b.tc; let pw = full ? L * .92 : 2.3, pu = full ? L / 2 : clamp(b.door, pw / 2, L - pw / 2), pd = full ? 2 : 1.35;
      // nothing in front of a house may reach the sidewalk or track: shorten the porch, or turn the stairs along the wall
      const fy = b.b + f0, G = () => { const [x, z] = at(pu, pd / 2); return Math.min(height(x, z), b.b + .3); }, run = Math.max(0, Math.round((fy - G()) / .18)) * .28; let room = 9, side = 0;
      for (let d = .2; d < pd + run + .5 && room > 8; d += .2) for (let u = Math.min(pu - pw / 2, b.door - .7); u <= Math.max(pu + pw / 2, b.door + .7) + .01; u += .6) { const [x, z] = at(u, d); if (street(x, z)) { room = d - .35; break; } }
      if (room < pd + run) { info.tight.push(b.id); if (room - run >= 1.1) pd = room - run; else { side = b.door < L / 2 ? 1 : -1; pd = Math.min(pd, room); if (full) { pw = Math.max(2.3, pw - run); pu = side > 0 ? L * .04 + pw / 2 : L * .96 - pw / 2; } } }
      if (b.fd > 3 && pd > .55) { const [px, pz] = at(pu, pd / 2), gy = G(); props.box(px, gy - .3, pz, pw, fy - gy + .28, pd, stone, ry); const ns = Math.max(0, Math.round((fy - gy) / .18)); for (let i = 0; i < ns; i++) { const [sx, sz] = side ? at(pu + side * (pw / 2 + .28 * i + .14), pd / 2) : at(b.door, pd + .28 * i + .14); props.box(sx, gy - .2, sz, side ? .3 : 1.4, Math.max(.05, fy - gy - .18 * i + .1), side ? Math.min(pd, 1.2) : .3, stone, ry); }
        const [qx, qz] = at(pu, pd / 2 + .1); if (r() < .86) { const top = fy + 2.45; const ov = room < 8 ? .1 : .4; props.box(qx, top, qz, pw + .3, .16, pd + ov, wood, ry); dark.box(qx, top + .16, qz, pw + .34, .5, pd + ov + .04, b.rc.map(v => Math.pow(v / 255, 2.2)), ry, .94, .15); for (const s of full ? [-1, -.33, .33, 1] : [-1, 1]) { const [cx, cz] = at(pu + s * (pw / 2 - .16), pd - .12); r() < .0 ? 0 : props.box(cx, fy, cz, full ? .26 : .13, top - fy, full ? .26 : .13, full && b.mt === 0 ? b.wc : wood, ry); } if (full) for (const s of [-1, 1]) { const [cx, cz] = at(pu + s * (pw / 2 - .1), pd / 2); props.box(cx, fy + .75, cz, .06, .08, pd - .2, wood, ry); } } }
      const lx = b.c[0] + b.ax[0] * b.l * (r() - .5) * 1.1 + -b.ax[1] * b.w * .55 * (r() < .5 ? 1 : -1), lz = b.c[1] + b.ax[1] * b.l * (r() - .5) * 1.1 + b.ax[0] * b.w * .55, cy = b.m + b.e; if (r() < .7) props.box(lx, cy - .2, lz, .62, b.r * .55 + 1.25, .62, b.mt === 0 ? b.wc : hex(0x7a4a3a), Math.atan2(b.ax[0], b.ax[1]));
    }
    if ((b.t === 'shop' || b.t === 'inst' || b.t === 'apt') && b.A > 120) { const n = Math.min(7, 1 + b.A / 260 | 0); for (let i = 0; i < n; i++) { const u = (r() - .5) * 1.4 * b.l, w = (r() - .5) * 1.2 * b.w; props.box(b.c[0] + b.ax[0] * u - b.ax[1] * w, b.m + b.e, b.c[1] + b.ax[1] * u + b.ax[0] * w, 1.4 + r() * 1.6, .9 + r() * .7, 1.2 + r() * 1.3, hex(0xb9bab6), Math.atan2(b.ax[0], b.ax[1])); } }
  }
  // walls
  const P = new Float32Array(nw * 12), N = new Float32Array(nw * 12), Au = new Float32Array(nw * 16), As = new Float32Array(nw * 16), Ac = new Float32Array(nw * 12), At = new Float32Array(nw * 12), Ad = new Float32Array(nw * 8), I = new Uint32Array(nw * 6);
  for (let i = 0; i < nw; i++) {
    const [x0, z0, x1, z1, h0, h1, u0, L, f, bi] = W.subarray(i * 10, i * 10 + 10), b = info[bi], top = b.m + b.e, y0 = b.b - .4, l = Math.hypot(x1 - x0, z1 - z0), fr = f + 8 * b.mt; let nx = (z1 - z0) / l, nz = -(x1 - x0) / l; const flip = b.f ? null : 0;
    const vs = [[x0, y0, z0, u0], [x1, y0, z1, u0 + l], [x1, top + h1, z1, u0 + l], [x0, top + h0, z0, u0]];
    for (let j = 0; j < 4; j++) { const v = vs[j]; P.set([v[0], v[1], v[2]], i * 12 + j * 3); N.set([nx, 0, nz], i * 12 + j * 3); Au.set([v[3], v[1] - b.b, L, top - b.b], i * 16 + j * 4); As.set([b.ty, b.sd, b.fl, fr], i * 16 + j * 4); Ac.set(b.wc, i * 12 + j * 3); At.set(b.tc, i * 12 + j * 3); Ad.set([b.door, 0], i * 8 + j * 2); }
    I.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6);
  }
  fixNormals(W, nw, info, N);
  const wm = mat({ vertexColors: true, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, snow: 0 }, { key: 'wall', vhead: VH, vert: 'vU=aU;vS=aS;vT=aT;vD=aD;', fhead: FH, frag: FF, lampH: 'smoothstep(9.,1.5,vU.y)*.8' });
  chunk(scene, { position: [P, 3], normal: [N, 3], color: [Ac, 3], aU: [Au, 4], aS: [As, 4], aT: [At, 3], aD: [Ad, 2] }, I, wm);
  // roofs, with a fascia board round every edge
  const rc = new Float32Array(nr * 3), fl = new Float32Array(nr); for (let i = 0; i < nr; i++) { const b = info[RB[i]]; b.rl ??= b.rc.map(v => Math.pow(v / 255, 2.2)); rc.set(b.rl, i * 3); fl[i] = b.k === 'flat' ? 1 : 0; }
  const flat = geo({ position: [RP, 3], color: [rc, 3], aF: [fl, 1] }, RI).toNonIndexed(); flat.computeVertexNormals();
  const rm = mat({ vertexColors: true, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide }, { key: 'roof', vhead: 'attribute float aF;varying float vF;', vert: 'vF=aF;', fhead: 'varying float vF;', frag: `if(vF<.5){vec3 n=normalize(vWN);vec2 e=normalize(n.xz+1e-4);float s=dot(vW.xz,vec2(-e.y,e.x));float t=vW.y/max(length(n.xz),.2);float fw=length(fwidth(vec2(s,t)));float k=1.-smoothstep(.03,.16,fw);float r=floor(t/.15);diffuseColor.rgb*=.92+.16*fbm(vW.xz*.6);diffuseColor.rgb*=mix(1.,(.84+.3*h21(vec2(floor(s/.3+.5*mod(r,2.)),r)))*(1.-.25*smoothstep(.8,1.,fract(t/.15))),k);if(!gl_FrontFacing)diffuseColor.rgb=vec3(.75,.73,.69)*.6;}else{diffuseColor.rgb*=.84+.3*fbm(vW.xz*.8)+.12*(vn(vW.xz*16.)-.5);}`, lamp: 0 });
  const rf = new THREE.Mesh(flat, rm); rf.castShadow = rf.receiveShadow = true; rf.frustumCulled = false; scene.add(rf); info.roof = rf;
  { const seen = new Map(), key = (i, j) => { const f = k => `${Math.round(RP[k * 3] * 20)},${Math.round(RP[k * 3 + 1] * 20)},${Math.round(RP[k * 3 + 2] * 20)}`, a = f(i), b = f(j); return a < b ? a + b : b + a; };
    for (let t = 0; t < nt; t += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) { const i = RI[t + a], j = RI[t + b], k = RB[i] + '|' + key(i, j), s = seen.get(k); if (s) s.n++; else seen.set(k, { n: 1, i, j }); }
    const fb = new B(); for (const { n, i, j } of seen.values()) { if (n > 1) continue; const b = info[RB[i]], up = b.k === 'flat' ? .28 : .02, dn = b.k === 'flat' ? .05 : .17, a = [RP[i * 3], RP[i * 3 + 1], RP[i * 3 + 2]], c = [RP[j * 3], RP[j * 3 + 1], RP[j * 3 + 2]], col = b.k === 'flat' ? b.wc.map(v => v * .8) : b.tc; fb.quad([a[0], a[1] - dn, a[2]], [c[0], c[1] - dn, c[2]], [c[0], c[1] + up, c[2]], [a[0], a[1] + up, a[2]], col); }
    add(scene, fb, mat({ vertexColors: true, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, lamp: 0 }, { key: 'fascia' }), false); }
  const pm = mat({ vertexColors: true }, { key: 'props', frag: 'diffuseColor.rgb*=.86+.2*fbm(vW.xz*1.3+vW.y);' }); add(scene, props, pm, true); add(scene, dark, pm, true);
  balconies(scene, info, W, nw); signs(scene, info); return info;
}
function add(scene, b, m, cast) { if (!b.p.length) return; const o = new THREE.Mesh(b.build(), m); o.castShadow = cast; o.receiveShadow = true; o.frustumCulled = false; scene.add(o); return o; }
// wall winding differs between sources: point every normal away from its own footprint
function fixNormals(W, nw, info, N) { const area = new Float64Array(info.length); for (let i = 0; i < nw; i++) { const o = i * 10; area[W[o + 9]] += W[o] * W[o + 3] - W[o + 2] * W[o + 1]; } for (let i = 0; i < nw; i++) if (area[W[i * 10 + 9]] < 0) for (let j = 0; j < 12; j++) N[i * 12 + j] *= -1; }
function chunk(scene, at, I, m) {          // split by place so what is off screen is skipped
  const P = at.position[0], T = new Map(); for (let i = 0; i < I.length; i += 6) { const v = I[i] * 3, k = Math.floor((P[v] + 600) / 200) * 10 + Math.floor((P[v + 2] + 620) / 210); (T.get(k) || T.set(k, []).get(k)).push(I[i] / 4); }
  for (const l of T.values()) { const o = {}; for (const k in at) { const [a, s] = at[k], q = s * 4, b = new Float32Array(l.length * q); l.forEach((w, j) => b.set(a.subarray(w * q, w * q + q), j * q)); o[k] = [b, s]; } const ix = new Uint32Array(l.length * 6); for (let j = 0; j < l.length; j++) ix.set([j * 4, j * 4 + 1, j * 4 + 2, j * 4, j * 4 + 2, j * 4 + 3], j * 6); const M = new THREE.Mesh(geo(o, ix), m); M.castShadow = M.receiveShadow = true; scene.add(M); }
}
function balconies(scene, info, W, nw) {
  const b = new B(), slab = hex(0xc4beb2), rail = hex(0x8d9498), T = info.filter(q => q.t === 'apt' && q.e > 13 && q.A > 260);
  const by = new Map(T.map(q => [q, []])), area = new Map(); for (let i = 0; i < nw; i++) { const o = i * 10, q = info[W[o + 9]]; if (!by.has(q)) continue; by.get(q).push(o); area.set(q, (area.get(q) || 0) + W[o] * W[o + 3] - W[o + 2] * W[o + 1]); }
  for (const q of T) { const H = q.m + q.e - q.b, n = Math.max(1, Math.floor(H / 2.85 + .3)), sh = H / n, r = rng(q.s), col = r() < .5 ? rail : slab, sg = area.get(q) < 0 ? -1 : 1;
    for (const o of by.get(q)) { const x0 = W[o], z0 = W[o + 1], x1 = W[o + 2], z1 = W[o + 3], l = Math.hypot(x1 - x0, z1 - z0), tx = (x1 - x0) / l, tz = (z1 - z0) / l; if (l < 6.5 || (W[o + 8] >> 1 & 1) || Math.abs(tx * q.ax[0] + tz * q.ax[1]) < .8 && l < 22) continue; const px = tz * sg, pz = -tx * sg, cnt = Math.max(1, Math.floor(l / 7.2)), cw = l / cnt, ang = Math.atan2(-tz, tx);
      for (let i = 0; i < cnt; i++) { const u = (i + .5) * cw, bw = Math.min(cw * .62, 5); const x = x0 + tx * u + px * .62, z = z0 + tz * u + pz * .62; for (let f = 1; f < n; f++) { const y = q.b + f * sh; b.box(x, y - .1, z, bw, .18, 1.3, slab, ang); b.box(x + px * .6, y + .1, z + pz * .6, bw, .98, .06, col, ang); for (const e of [-1, 1]) b.box(x + tx * e * bw / 2, y + .1, z + tz * e * bw / 2, .06, .98, 1.25, col, ang); } } } }
  add(scene, b, mat({ vertexColors: true, snow: .6 }, { key: 'balc' }), true);
}
function signs(scene, info) {              // real business names, from OpenStreetMap
  const L = []; for (const b of info) if (b.shop) { const n = b.shop.length; b.shop.forEach((t, i) => L.push([b, t, i, n])); } if (!L.length) return;
  const C = 4, R = Math.ceil(L.length / C), H = 64, W = 512, pal = ['#1f4e8c', '#a3251f', '#22613a', '#2b2b2b', '#f3efe4', '#d98e1f', '#5b2a6b', '#0f6d74'], font = ['700 38px Nunito, Arial', '800 36px Georgia', 'italic 700 38px Georgia', '700 40px "Trebuchet MS"'];
  const t = canvasTex(C * W, R * H, g => L.forEach(([b, s], i) => { const x = (i % C) * W, y = (i / C | 0) * H, k = (b.s + i * 7) % pal.length; g.fillStyle = pal[k]; g.fillRect(x, y, W, H); g.fillStyle = k === 4 ? '#7a1f1a' : k === 5 ? '#241a08' : '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = font[(b.s >> 3) % 4]; g.fillText(s, x + W / 2, y + H / 2 + 2, W - 30); }), { flipY: false, generateMipmaps: true });
  const P = [], N = [], UV = [], I = [], aw = new B(); L.forEach(([b, s, i, n], q) => { const [x0, z0, x1, z1, nx, nz] = b.f, l = Math.hypot(x1 - x0, z1 - z0), tx = (x1 - x0) / l, tz = (z1 - z0) / l, right = nx * tz - nz * tx > 0 ? -1 : 1, slot = l / n, w = Math.min(slot * .86, 6.4), c = slot * (i + .5), h = w / 8 * 1.05, H_ = b.m + b.e - b.b, y = b.b + Math.min(3.05, H_ * .7), o = P.length / 3, d = .16; for (const [a, e] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) { P.push(x0 + tx * (c + a * w / 2) + nx * d, y + e * Math.min(h, .8), z0 + tz * (c + a * w / 2) + nz * d); N.push(nx, 0, nz); UV.push(((q % C) + (right * a > 0 ? 1 : 0)) / C, ((q / C | 0) + 1 - e) / R); } I.push(o, o + 1, o + 2, o, o + 2, o + 3); if ((b.s + i) % 3 === 0) { const col = hex(['#8c2f2a', '#2b5a48', '#2a4a7a', '#4a4a4a'].map(x => parseInt(x.slice(1), 16))[(b.s >> 2) % 4]), A = (u, o_, y_) => [x0 + tx * u + nx * o_, y_, z0 + tz * u + nz * o_]; aw.quad(A(c - w / 2, .1, y - .05), A(c + w / 2, .1, y - .05), A(c + w / 2, 1.35, y - .65), A(c - w / 2, 1.35, y - .65), col); } });
  const g = geo({ position: [new Float32Array(P), 3], normal: [new Float32Array(N), 3], uv: [new Float32Array(UV), 2] }, new Uint32Array(I)), o = new THREE.Mesh(g, mat({ map: t, side: THREE.DoubleSide, snow: 0 }, { key: 'sign', frag: 'glow+=diffuseColor.rgb*uNight*.75;' })); o.frustumCulled = false; scene.add(o); add(scene, aw, mat({ vertexColors: true, side: THREE.DoubleSide }, { key: 'awn', frag: 'diffuseColor.rgb*=.8+.35*step(.5,fract((vW.x+vW.z)*1.6));' }), true);
}
