// Shader adapted from the supplied React Bits Heatwave component.
const MAX_COLORS = 8;
const MAX_WAVES = 3;

const VERTEX = `#version 300 es
void main() {
  vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

const FRAGMENT = `#version 300 es
precision highp float;

uniform vec2 uRes;
uniform float uTime;
uniform vec3 uColors[${MAX_COLORS}];
uniform float uColorCount;
uniform vec4 uBackground;
uniform vec2 uOrigin;
uniform float uScale;
uniform float uAngle;
uniform float uSpacing;
uniform float uSpread;
uniform float uStretch;
uniform float uSharpness;
uniform float uHeat;
uniform float uFill;
uniform float uHaze;
uniform float uGrain;
uniform float uSeed;
uniform float uShimmer;
uniform float uFlow;
uniform vec4 uCursor;
uniform vec2 uDrag;
uniform vec2 uWaves[${MAX_WAVES}];
uniform vec2 uIntro;
uniform float uFade;
uniform float uOpacity;
out vec4 outColor;

uint hashu(uint x) {
  x ^= x >> 16u; x *= 0x7feb352du;
  x ^= x >> 15u; x *= 0x846ca68bu;
  x ^= x >> 16u; return x;
}
float hash12(vec2 p) {
  ivec2 c = ivec2(floor(p));
  uint h = hashu(uint(c.x) * 0x9e3779b9u ^ hashu(uint(c.y) + 0x7f4a7c15u));
  return float(h) / 4294967295.0;
}
float speckle(vec2 p) {
  ivec2 c = ivec2(floor(p));
  uint h = hashu(uint(c.x) * 0x9e3779b9u ^ hashu(uint(c.y) + 0x7f4a7c15u + uint(uSeed) * 0x632be5abu));
  return float(h) / 4294967295.0;
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash12(i);
  float b = hash12(i + vec2(1.0, 0.0));
  float c = hash12(i + vec2(0.0, 1.0));
  float d = hash12(i + vec2(1.0, 1.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

vec4 ramp(float v) {
  float x = clamp(v, 0.0, 1.0) * uColorCount;
  vec3 c = vec3(0.0);
  float keep = 1.0;
  for (int i = 0; i < ${MAX_COLORS}; i++) {
    if (float(i) >= uColorCount) break;
    float w = smoothstep(float(i), float(i) + 1.0, x);
    c = mix(c, uColors[i], w);
    keep *= 1.0 - w;
  }
  return vec4(c, 1.0 - keep);
}

float feather(float x, float w) {
  if (w <= 0.0) return 1.0;
  float t = clamp(min(x, 1.0 - x) / w, 0.0, 1.0);
  return t * t * t * (t * (t * 6.0 - 15.0) + 10.0);
}

void main() {
  vec2 R  = max(uRes, vec2(1.0));
  vec2 uv = gl_FragCoord.xy / R;
  float t = uTime;

  vec2 P = (uv - uOrigin) * vec2(R.x / R.y, 1.0) * uScale;
  vec2 toCursor = P - uCursor.xy;
  float spot = dot(toCursor, toCursor);
  float near = exp(-spot / 0.035);
  P -= toCursor * uCursor.w * near + uDrag * exp(-spot / 0.07);
  if (uShimmer > 0.0) {
    vec2 drift = vec2(0.0, -uFlow);
    float n1 = noise(P * vec2(6.0, 4.0) + drift) + 0.5 * noise(P * vec2(13.0, 9.0) + drift * 1.7 + 17.0);
    float n2 = noise(P * vec2(5.0, 7.0) + drift * 1.3 + 31.0);
    P += uShimmer * vec2(0.02 * (n1 - 0.75), 0.01 * (n2 - 0.5));
  }
  float ca = cos(uAngle);
  float sa = sin(uAngle);
  P = vec2(ca * P.x - sa * P.y, sa * P.x + ca * P.y);
  vec2 Q = P * vec2(uStretch, 1.0);
  float r  = length(Q);
  float th = atan(Q.x, Q.y);

  float rise = pow(max(r, 1e-4), 0.65) * 6.5;
  float u = rise / uSpacing - t * 0.15;
  float f = fract(u);

  float sp = f < 0.6 ? 0.5 * f / 0.6 : 0.5 + 0.5 * (f - 0.6) / 0.4;

  float ang  = exp(-pow(abs(th) / (0.68 * uSpread), 2.4));
  float wave = pow(sin(3.14159265 * sp), (1.6 + 2.6 * (1.0 - ang)) * uSharpness);

  float amp = 0.55 + 0.10 * smoothstep(0.14, 0.28, r)
                   + 0.10 * smoothstep(0.28, 0.43, r)
                   + 0.13 * smoothstep(0.43, 0.63, r)
                   + 0.12 * smoothstep(0.63, 0.85, r);
  float core = smoothstep(0.02, 0.12, r);
  amp *= core;

  float floorv = uFill * smoothstep(0.45, 0.85, r);
  float v = amp * ang * mix(wave, 1.0, floorv);
  v += uHaze * exp(-pow(th / uSpread, 2.0)) * smoothstep(0.03, 0.3, r);
  v *= uHeat;

  for (int k = 0; k < ${MAX_WAVES}; k++) {
    vec2 pulse = uWaves[k];
    if (pulse.y <= 0.0) continue;
    float band = rise - pulse.x;
    v += pulse.y * exp(-band * band / 0.2) * ang * core * mix(0.35, 1.0, wave);
  }
  v *= 1.0 + uCursor.z * near;
  v += uCursor.z * near * 0.05 * ang;
  v *= 1.0 - smoothstep(uIntro.x - 1.1, uIntro.x, rise);
  v += uIntro.y * exp(-pow((rise - uIntro.x + 0.45) / 0.4, 2.0)) * ang * core * mix(0.3, 1.0, wave) * 0.5;

  vec4 ink = ramp(v);
  ink *= feather(uv.x, uFade * 0.34) * feather(uv.y, uFade * 0.44);
  float speck = (speckle(gl_FragCoord.xy) - 0.5) * uGrain + (hash12(gl_FragCoord.xy) - 0.5) / 255.0;
  if (uBackground.a > 0.5) {
    vec3 col = ink.rgb + uBackground.rgb * (1.0 - ink.a) + speck;
    outColor = vec4(clamp(col, 0.0, 1.0), 1.0) * uOpacity;
    return;
  }
  vec3 col = ink.rgb + speck * ink.a;
  outColor = vec4(clamp(col, 0.0, ink.a), ink.a) * uOpacity;
}`;

const UNIFORMS = [
  'uRes',
  'uTime',
  'uColors',
  'uColorCount',
  'uBackground',
  'uOrigin',
  'uScale',
  'uAngle',
  'uSpacing',
  'uSpread',
  'uStretch',
  'uSharpness',
  'uHeat',
  'uFill',
  'uHaze',
  'uGrain',
  'uSeed',
  'uShimmer',
  'uFlow',
  'uCursor',
  'uDrag',
  'uWaves',
  'uIntro',
  'uFade',
  'uOpacity'
];

function mountHeatwave(canvas) {
  const tile = canvas.parentElement;
  const toggle = tile.querySelector('.motion-toggle');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  if (reduced.matches) return;

  const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power', failIfMajorPerformanceCaveat: true });
  if (!gl) return;

  function compile(type, source) {
    const shader = gl.createShader(type);
    if (!shader) return null;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (gl.getShaderParameter(shader, gl.COMPILE_STATUS)) return shader;
    gl.deleteShader(shader);
    return null;
  }

  const onLight = canvas.dataset.surface === "light";

  function setup() {
    const vertex = compile(gl.VERTEX_SHADER, VERTEX);
    const fragment = compile(gl.FRAGMENT_SHADER, FRAGMENT);
    const program = gl.createProgram();
    if (program && vertex && fragment) {
      gl.attachShader(program, vertex);
      gl.attachShader(program, fragment);
      gl.linkProgram(program);
    }
    if (vertex) gl.deleteShader(vertex);
    if (fragment) gl.deleteShader(fragment);
    if (!program || !gl.getProgramParameter(program, gl.LINK_STATUS)) {
      if (program) gl.deleteProgram(program);
      return null;
    }
    gl.useProgram(program);
    const u = Object.fromEntries(UNIFORMS.map(name => [name, gl.getUniformLocation(program, name)]));
    const palette = new Float32Array(MAX_COLORS * 3);
    const colours = onLight
      ? [[.78, .9, .82], [.57, .77, .65], [.32, .63, .47], [.21, .53, .37], [.12, .41, .28]]
      : [[.09, .29, .22], [.17, .51, .37], [.39, .72, .48], [.68, .88, .56], [.86, .96, .69]];
    palette.set(colours.flat());
    gl.uniform3fv(u.uColors, palette);
    gl.uniform1f(u.uColorCount, colours.length);
    gl.uniform2f(u.uOrigin, .5, .11);
    gl.uniform2f(u.uIntro, 1000, 0);
    const settings = {
      uScale: 1.12, uSpacing: 1.04, uSpread: 2.45, uStretch: .83,
      uSharpness: 1.65, uHeat: 1.33, uFill: .04, uHaze: .025,
      uFade: .48, uOpacity: onLight ? .55 : .85, uAngle: onLight ? 0 : -.22, uShimmer: .26,
    };
    for (const [name, value] of Object.entries(settings)) gl.uniform1f(u[name], value);
    return u;
  }

  let uniforms = setup();
  if (!uniforms) return;
  let visible = false;
  let paused = false;
  let frame = 0;
  let elapsed = 0;
  let previous = 0;
  let pulseAt = -Infinity;
  const pointer = { x: 0, y: 0, active: false };
  const cursor = { x: 0, y: 0, warmth: 0 };
  const pulses = new Float32Array(MAX_WAVES * 2);

  function resize() {
    const width = tile.clientWidth;
    const height = tile.clientHeight;
    const resolution = Math.min(1, 580 / Math.max(1, width, height));
    canvas.width = Math.max(1, Math.round(width * resolution));
    canvas.height = Math.max(1, Math.round(height * resolution));
    gl.viewport(0, 0, canvas.width, canvas.height);
    if (uniforms && visible && !document.hidden && !reduced.matches) draw();
  }

  function draw() {
    const u = uniforms;
    const age = elapsed - pulseAt;
    pulses[0] = age < 2 ? age * 3.7 : 0;
    pulses[1] = age < 2 ? .5 * (1 - age / 2) ** 2 : 0;
    gl.uniform2f(u.uRes, canvas.width, canvas.height);
    gl.uniform1f(u.uTime, elapsed * .46);
    gl.uniform1f(u.uFlow, elapsed * .45);
    gl.uniform4f(u.uCursor, cursor.x, cursor.y, cursor.warmth * .36, cursor.warmth * .13);
    gl.uniform2fv(u.uWaves, pulses);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  function tick(now) {
    const dt = previous ? Math.min(.05, (now - previous) / 1000) : 0;
    previous = now;
    elapsed += dt;
    const ease = 1 - Math.exp(-dt * 12);
    cursor.x += (pointer.x - cursor.x) * ease;
    cursor.y += (pointer.y - cursor.y) * ease;
    cursor.warmth += (Number(pointer.active) - cursor.warmth) * ease;
    draw();
    frame = requestAnimationFrame(tick);
  }

  function sync() {
    cancelAnimationFrame(frame);
    previous = 0;
    toggle.hidden = !uniforms || reduced.matches;
    canvas.hidden = toggle.hidden;
    if (canvas.hidden || !visible || document.hidden) return;
    if (paused) draw();
    else frame = requestAnimationFrame(tick);
  }

  new ResizeObserver(resize).observe(tile);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(tile);
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', sync);
  tile.addEventListener('pointermove', event => {
    if (event.pointerType !== 'mouse' || paused) return;
    const rect = tile.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width - .5) * rect.width / rect.height * 1.12;
    pointer.y = (.89 - (event.clientY - rect.top) / rect.height) * 1.12;
    pointer.active = true;
  }, { passive: true });
  tile.addEventListener('pointerleave', () => { pointer.active = false; });
  tile.addEventListener('click', event => {
    if (!paused && !event.target.closest('a, button')) pulseAt = elapsed;
  });
  toggle.addEventListener('click', () => {
    paused = !paused;
    toggle.setAttribute('aria-pressed', String(paused));
    sync();
  });
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    uniforms = null;
    sync();
  });
  canvas.addEventListener('webglcontextrestored', () => {
    uniforms = setup();
    resize();
    sync();
  });
  resize();
  sync();
}

const heroWave = document.querySelector('.hero-wave');
if (heroWave) mountHeatwave(heroWave);
