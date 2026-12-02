/* ==========================================================================
   Hero orb — a living iridescent orb behind the crest (home page only).
   Plain WebGL, no libraries. Progressive enhancement: if WebGL is missing,
   the visitor asked for reduced motion / data saving, or the device is too slow,
   nothing is added and the existing crest, rays and halo are shown as before.
   - breathes (scale 1 → 1.04 on a 4 s sine), edge displaced by 3D simplex noise
   - fresnel + thin-film iridescence in the crest palette (royal, gold, a touch of crimson)
   - eases toward the pointer (lerp .06)
   - pauses off-screen and when the tab is hidden
   - drops resolution, then switches itself off, if frames are slow (low-end phones)
   ========================================================================== */
(function () {
  'use strict';
  var stage = document.querySelector('[data-hero] [data-crest]');
  if (!stage) return;

  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var conn = navigator.connection || {};
  if (conn.saveData) return;

  var canvas = document.createElement('canvas');
  canvas.className = 'orb';
  canvas.setAttribute('aria-hidden', 'true');
  var gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power' });
  if (!gl) return;

  var VERT = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
  var FRAG = [
    'precision highp float;',
    'uniform vec2 uRes;uniform float uT;uniform vec2 uM;uniform float uMotion;',
    // 3D simplex noise (Ashima Arts / Ian McEwan, MIT)
    'vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}',
    'vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}',
    'vec4 perm(vec4 x){return mod289(((x*34.)+1.)*x);}',
    'vec4 tis(vec4 r){return 1.79284291400159-.85373472095314*r;}',
    'float snoise(vec3 v){',
    ' const vec2 C=vec2(1./6.,1./3.);const vec4 D=vec4(0.,.5,1.,2.);',
    ' vec3 i=floor(v+dot(v,C.yyy));vec3 x0=v-i+dot(i,C.xxx);',
    ' vec3 g=step(x0.yzx,x0.xyz);vec3 l=1.-g;vec3 i1=min(g.xyz,l.zxy);vec3 i2=max(g.xyz,l.zxy);',
    ' vec3 x1=x0-i1+C.xxx;vec3 x2=x0-i2+C.yyy;vec3 x3=x0-D.yyy;',
    ' i=mod289(i);',
    ' vec4 p=perm(perm(perm(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));',
    ' float n_=.142857142857;vec3 ns=n_*D.wyz-D.xzx;',
    ' vec4 j=p-49.*floor(p*ns.z*ns.z);vec4 x_=floor(j*ns.z);vec4 y_=floor(j-7.*x_);',
    ' vec4 x=x_*ns.x+ns.yyyy;vec4 y=y_*ns.x+ns.yyyy;vec4 h=1.-abs(x)-abs(y);',
    ' vec4 b0=vec4(x.xy,y.xy);vec4 b1=vec4(x.zw,y.zw);',
    ' vec4 s0=floor(b0)*2.+1.;vec4 s1=floor(b1)*2.+1.;vec4 sh=-step(h,vec4(0.));',
    ' vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;',
    ' vec3 p0=vec3(a0.xy,h.x);vec3 p1=vec3(a0.zw,h.y);vec3 p2=vec3(a1.xy,h.z);vec3 p3=vec3(a1.zw,h.w);',
    ' vec4 norm=tis(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));',
    ' p0*=norm.x;p1*=norm.y;p2*=norm.z;p3*=norm.w;',
    ' vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m=m*m;',
    ' return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));',
    '}',
    'void main(){',
    ' vec2 p=(gl_FragCoord.xy/uRes-.5)*2.;',                       // canvas spans [-1,1]
    ' float t=uT;',
    ' float breathe=1.+.04*sin(t*1.5708)*uMotion;',                  // 4 s sine, 1 → 1.04
    ' float r=length(p);',
    ' vec2 dir=r>.0001?p/r:vec2(1.,0.);',
    ' float edge=snoise(vec3(dir*1.3,t*.22))*.028*uMotion;',         // gently displaced silhouette
    ' float R=.8*breathe+edge;',
    ' float q=r/R;',
    ' vec3 col=vec3(0.);float a=0.;',
    ' if(q<1.){',
    '  float z=sqrt(1.-q*q);vec3 n=vec3(p/R,z);',
    '  n.xy+=uM*.22;n=normalize(n);',                                // lean toward the pointer
    '  vec3 w=vec3(snoise(n*1.7+vec3(0.,0.,t*.18)),snoise(n*1.7+vec3(9.1,3.7,t*.18)),0.);',
    '  vec3 nn=normalize(n+.34*w);',
    '  float fres=pow(1.-clamp(nn.z,0.,1.),2.2);',
    '  float swirl=snoise(nn*1.4+vec3(0.,t*.12,0.));',
    '  float film=nn.z*2.4+swirl*1.1+t*.07;',
    '  vec3 royal=vec3(.165,.192,.64);vec3 royalHi=vec3(.36,.42,1.);vec3 gold=vec3(.87,.725,.39);vec3 crimson=vec3(.77,.17,.2);',
    '  col=mix(royal,royalHi,.5+.5*swirl);',
    '  col=mix(col,gold,smoothstep(.35,1.,fres)*(.55+.45*sin(film*3.)));',
    '  col=mix(col,crimson,.16*smoothstep(.2,.9,.5+.5*sin(film*2.2+1.7))*fres);',
    '  col+=.14*(.5+.5*cos(6.2832*(film+vec3(0.,.33,.67))))*(.35+fres);',   // thin-film shimmer
    '  vec3 L=normalize(vec3(-.5,.6,.65));',
    '  float spec=pow(max(dot(reflect(-L,nn),vec3(0.,0.,1.)),0.),28.);',
    '  col+=vec3(1.,.96,.86)*spec*.55;',
    '  a=mix(.5,.97,fres)*smoothstep(1.,.97,q);',                  // hollow centre so the crest reads on top
    ' }',
    ' vec3 gc=mix(vec3(.23,.26,.85),vec3(.87,.7,.34),.5+.5*sin(t*.3+r*3.));',
    ' float ga=(q>=1.?exp(-(q-1.)*5.5)*.55:0.)*(1.-smoothstep(.72,.98,r));',   // soft halo, fully faded before the canvas edge
    ' vec3 outc=col*a+gc*ga*.7;',
    ' float oa=clamp(a+ga*.7,0.,1.);',
    ' gl_FragColor=vec4(outc,oa);',
    '}'
  ].join('\n');

  function sh(type, src) {
    var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { return null; }
    return s;
  }
  var vs = sh(gl.VERTEX_SHADER, VERT), fs = sh(gl.FRAGMENT_SHADER, FRAG);
  if (!vs || !fs) return;
  var prog = gl.createProgram(); gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
  gl.useProgram(prog);

  var buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  var loc = gl.getAttribLocation(prog, 'a'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
  var uRes = gl.getUniformLocation(prog, 'uRes'), uT = gl.getUniformLocation(prog, 'uT'),
      uM = gl.getUniformLocation(prog, 'uM'), uMotion = gl.getUniformLocation(prog, 'uMotion');
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  gl.clearColor(0, 0, 0, 0);

  var small = window.matchMedia('(max-width: 640px)').matches;
  var quality = Math.min(window.devicePixelRatio || 1, small ? 1.25 : 1.75);
  var mx = 0, my = 0, tx = 0, ty = 0;
  var running = false, visible = true, raf = 0, last = 0, t0 = performance.now();
  var slowFrames = 0, frames = 0, lost = false;

  function size() {
    var w = Math.max(2, Math.round(canvas.clientWidth * quality)), h = Math.max(2, Math.round(canvas.clientHeight * quality));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
  }
  function draw(now) {
    size();
    var motion = reduce ? 0 : 1;
    mx += (tx - mx) * .06; my += (ty - my) * .06;
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform2f(uRes, canvas.width, canvas.height);
    gl.uniform1f(uT, reduce ? 4.2 : (now - t0) / 1000);
    gl.uniform2f(uM, mx, my);
    gl.uniform1f(uMotion, motion);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  function stop() { running = false; cancelAnimationFrame(raf); }
  function giveUp() { stop(); canvas.remove(); stage.classList.remove('has-orb'); }
  function tick(now) {
    if (!running) return;
    raf = requestAnimationFrame(tick);
    var dt = now - last; last = now;
    draw(now);
    // adapt to slow devices: shrink the render size, and if that is not enough, switch off
    if (++frames > 20 && dt > 34) { slowFrames++; } else if (dt < 22 && slowFrames > 0) { slowFrames--; }
    if (slowFrames > 25) {
      slowFrames = 0;
      if (quality > .55) { quality = Math.max(.5, quality * .75); } else { giveUp(); }
    }
  }
  function start() {
    if (running || reduce || lost || !visible || document.hidden) return;
    running = true; last = performance.now(); raf = requestAnimationFrame(tick);
  }

  canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); lost = true; stop(); }, false);
  canvas.addEventListener('webglcontextrestored', function () { giveUp(); }, false);

  stage.insertBefore(canvas, stage.firstChild);
  stage.classList.add('has-orb');
  draw(performance.now());                                     // first frame (also the whole story for reduced motion)

  if (!reduce) {
    var hero = document.querySelector('[data-hero]');
    hero.addEventListener('pointermove', function (e) {
      var r = stage.getBoundingClientRect();
      tx = Math.max(-1, Math.min(1, (e.clientX - (r.left + r.width / 2)) / (r.width * 1.1)));
      ty = Math.max(-1, Math.min(1, -(e.clientY - (r.top + r.height / 2)) / (r.height * 1.1)));
    }, { passive: true });
    hero.addEventListener('pointerleave', function () { tx = 0; ty = 0; });
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (en) { visible = en[0].isIntersecting; if (visible) start(); else stop(); }, { threshold: 0 }).observe(stage);
    }
    document.addEventListener('visibilitychange', function () { if (document.hidden) stop(); else start(); });
    start();
  }
  window.addEventListener('resize', function () { if (!running) draw(performance.now()); });
})();
