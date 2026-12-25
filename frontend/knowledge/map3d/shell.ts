/**
 * 뇌 껍데기 — 반투명 두 반구 · 소뇌 · 뇌줄기를 코드로 빚는다(바깥 3D 모델 파일 없음).
 *
 * 가까이 봐도 유리처럼 번들거리지 않게 무광으로 칠하고, 먼 쪽 주름이 겹쳐 어지럽지 않게
 * 깊이만 먼저 그린 뒤 가장 앞 겉면만 칠한다.
 */
import * as L from './layout';
import type { BufferGeometry, Group, ShaderMaterial, Three } from './three-types';

type Vec3 = [number, number, number];
/** 반구의 방향 → 겉 점과 큰 고랑 깊이. */
type Shape = (ux: number, uy: number, uz: number) => { p: number[]; deep: number };
type Groove = (x: number, y: number, z: number, ux: number, uy: number, uz: number) => number;
type ShellUniforms = { uColor: { value: unknown }; uRim: { value: unknown }; uOpacity: { value: number } };

export interface ShellPart {
  group: Group;
  setDim(dim: boolean): void;
  dispose(): void;
}

const VS = [
  'attribute float aGroove;', 'varying vec3 vN;', 'varying vec3 vV;', 'varying float vG;',
  'void main() {',
  '  vec4 mv = modelViewMatrix * vec4(position, 1.0);',
  '  vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); vG = aGroove;',
  '  gl_Position = projectionMatrix * mv;', '}'
].join('\n');

const FS = [
  'uniform vec3 uColor;', 'uniform vec3 uRim;', 'uniform float uOpacity;',
  'varying vec3 vN;', 'varying vec3 vV;', 'varying float vG;',
  'void main() {',
  '  vec3 n = normalize(vN);',
  '  float ndv = clamp(dot(n, normalize(vV)), 0.0, 1.0);',
  '  float rim = pow(1.0 - ndv, 2.5);',
  '  float diff = clamp(dot(n, normalize(vec3(-0.4, 0.8, 0.5))), 0.0, 1.0);',
  '  vec3 col = uColor * (0.32 + 0.68 * diff) * (1.0 - 0.55 * vG);',
  '  col = mix(col, uRim, rim * 0.45);',
  '  float a = uOpacity * (0.55 + 0.45 * rim) * (1.0 - 0.25 * vG);',
  '  gl_FragColor = vec4(col, a);', '}'
].join('\n');

/** 꼭짓점을 나눠 갖는 단위 구(정이십면체를 level 번 나눔) — {position: Float32Array, index: Uint32Array}. */
export function icosphere(level: number): { position: Float32Array; index: Uint32Array } {
  const t = (1 + Math.sqrt(5)) / 2;
  const verts: Vec3[] = ([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t],
               [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]] as Vec3[]).map(function (v): Vec3 {
    const l = Math.hypot(v[0], v[1], v[2]);
    return [v[0] / l, v[1] / l, v[2] / l];
  });
  let faces: Vec3[] = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2],
               [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11],
               [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  for (let l = 0; l < level; l++) {
    var cache = new Map();
    var mid = function (a: number, b: number): number {
      const key = a < b ? a * 1e6 + b : b * 1e6 + a;
      const hit = cache.get(key);
      if (hit !== undefined) return hit;
      const p = verts[a]!, q = verts[b]!;
      const m: Vec3 = [p[0] + q[0], p[1] + q[1], p[2] + q[2]];
      const len = Math.hypot(m[0], m[1], m[2]);
      verts.push([m[0] / len, m[1] / len, m[2] / len]);
      cache.set(key, verts.length - 1);
      return verts.length - 1;
    };
    var next: Vec3[] = [];
    faces.forEach(function (f) {
      const ab = mid(f[0], f[1]), bc = mid(f[1], f[2]), ca = mid(f[2], f[0]);
      next.push([f[0], ab, ca], [f[1], bc, ab], [f[2], ca, bc], [ab, bc, ca]);
    });
    faces = next;
  }
  const position = new Float32Array(verts.length * 3);
  verts.forEach(function (v, i) { position.set(v, i * 3); });
  const index = new Uint32Array(faces.length * 3);
  faces.forEach(function (f, i) { index.set(f, i * 3); });
  return { position: position, index: index };
}

/** shape(u) → {p, deep}(큰 고랑) 로 바탕을 빚고, 법선 쪽으로 작은 고랑(groove)을 판다. */
function sculpt(THREE: Three, lvl: number, shape: Shape, groove: Groove, depth: { small: number; deep: number }): BufferGeometry {
  const sphere = icosphere(lvl);
  const geo = new THREE.BufferGeometry();
  const pos = new THREE.BufferAttribute(sphere.position.slice(), 3);
  geo.setAttribute('position', pos);
  geo.setIndex(new THREE.BufferAttribute(sphere.index, 1));
  const n = pos.count;
  const u = sphere.position;
  const deep = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const r = shape(u[i * 3]!, u[i * 3 + 1]!, u[i * 3 + 2]!);
    pos.setXYZ(i, r.p[0]!, r.p[1]!, r.p[2]!);
    deep[i] = r.deep;
  }
  geo.computeVertexNormals();
  const nor = geo.attributes.normal;
  const g = new Float32Array(n);
  for (let j = 0; j < n; j++) {
    const x = pos.getX(j), y = pos.getY(j), z = pos.getZ(j);
    const small = groove(x, y, z, u[j * 3]!, u[j * 3 + 1]!, u[j * 3 + 2]!);
    const d = depth.small * small + depth.deep * deep[j]!;
    pos.setXYZ(j, x - nor.getX(j) * d, y - nor.getY(j) * d, z - nor.getZ(j) * d);
    g[j] = Math.min(1, Math.max(small, deep[j]!));
  }
  geo.setAttribute('aGroove', new THREE.BufferAttribute(g, 1));
  geo.computeVertexNormals();
  return geo;
}

/** 피질 주름 — 잡음이 0 을 지나는 선을 고랑으로(이마 · 관자엽은 앞뒤로 긴 이랑, 중심 고랑 둘레는 위아래로). */
function foldGroove(s: number, x: number, y: number, z: number, ux: number, uy: number, uz: number): number {
  const along = Math.max(L.smoothstep(0.25, 0.55, uz), L.temporalWeight(s, ux, uy, uz));
  const central = Math.exp(-Math.pow((uz - L.centralZ(uy)) / 0.22, 2)) * L.smoothstep(-0.1, 0.1, uy - L.sylvianY(uz));
  const f = 3.9;
  const w = 0.4 * L.noise3(x * 1.4 + 3.1, y * 1.4, z * 1.4 - 2.2);
  const n1 = L.noise3(x * f + w, y * f * (1 - 0.45 * central) - w, z * f * (1 - 0.5 * along) + 1.7);
  const g1 = 1 - L.smoothstep(0, 0.11, Math.abs(n1));
  return g1 * g1 * (3 - 2 * g1);
}

function hemisphere(THREE: Three, level: number, s: number): BufferGeometry {
  return sculpt(THREE, level, function (ux, uy, uz) {
    return { p: L.hemiPoint(s, ux, uy, uz), deep: L.fissureWeight(s, ux, uy, uz) };
  }, function (x, y, z, ux, uy, uz) { return foldGroove(s, x, y, z, ux, uy, uz); }, { small: 0.04, deep: 0.065 });
}

function cerebellum(THREE: Three, level: number): BufferGeometry {
  const c: Vec3 = [0, -0.4, -0.57], r: Vec3 = [0.5, 0.19, 0.29];
  return sculpt(THREE, Math.max(3, level - 1), function (ux, uy, uz) {
    const midline = Math.exp(-Math.pow(ux / 0.12, 2));
    let y = uy * r[1] * (uy > 0 ? 1 - 0.25 * uz * uz : 1);
    let z = uz * r[2] * (1 - 0.12 * midline);
    if (z > 0.12) z = 0.12 + (z - 0.12) * 0.35;
    y -= 0.04 * midline * Math.max(-uz, 0);
    const great = Math.exp(-Math.pow((uy + 0.05) / 0.08, 2)) * L.smoothstep(0.1, -0.5, uz);
    return { p: [c[0] + ux * r[0], c[1] + y, c[2] + z], deep: Math.max(0.6 * midline * L.smoothstep(0, -0.6, uz), great) };
  }, function (x, y, z, _ux, uy, uz) {
    const a = Math.atan2(uy, -uz) * 21 + 3.2 * L.noise3(x * 2.5, y * 2.5, z * 2.5);
    return 1 - L.smoothstep(0, 0.32, Math.abs(Math.sin(a)));
  }, { small: 0.014, deep: 0.035 });
}

function brainstem(THREE: Three): BufferGeometry {
  const profile = [[0.0, 0.06], [0.09, 0.05], [0.115, -0.04], [0.125, -0.13], [0.1, -0.24], [0.08, -0.34],
                   [0.068, -0.46], [0.05, -0.54], [0.0, -0.55]].map(function (p) { return new THREE.Vector2(p[0]!, p[1]!); });
  const geo = new THREE.LatheGeometry(profile, 48);
  geo.rotateX(-0.26);
  geo.translate(0, -0.24, -0.2);
  geo.setAttribute('aGroove', new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count), 1));
  return geo;
}

function colorMaterial(THREE: Three, opacity: number): ShaderMaterial<ShellUniforms> {
  return new THREE.ShaderMaterial<ShellUniforms>({
    vertexShader: VS, fragmentShader: FS, transparent: true, depthWrite: false, depthFunc: THREE.LessEqualDepth,
    uniforms: { uColor: { value: new THREE.Color('#d8c3cc') }, uRim: { value: new THREE.Color('#efe4f7') },
                uOpacity: { value: opacity } }
  });
}

export function create(THREE: Three, opts?: { level?: number }): ShellPart {
  const level = (opts && opts.level) || 6;
  const group = new THREE.Group();
  const depthMat = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: true });
  const cortexMat = colorMaterial(THREE, 0.42);
  const lowerMat = colorMaterial(THREE, 0.34);
  const geos = [hemisphere(THREE, level, -1), hemisphere(THREE, level, 1), cerebellum(THREE, level), brainstem(THREE)];
  geos.forEach(function (geo, i) {
    const prepass = new THREE.Mesh(geo, depthMat);  // 깊이만 — 가장 앞 겉면만 칠하게
    prepass.renderOrder = 0;
    const paint = new THREE.Mesh(geo, i < 2 ? cortexMat : lowerMat);
    paint.renderOrder = 1;
    group.add(prepass, paint);
  });

  return {
    group: group,
    /** 고른 동안 흐리게. */
    setDim: function (dim: boolean): void {
      cortexMat.uniforms.uOpacity.value = dim ? 0.24 : 0.42;
      lowerMat.uniforms.uOpacity.value = dim ? 0.2 : 0.34;
    },
    dispose: function (): void {
      geos.forEach(function (geo) { geo.dispose(); });
      [depthMat, cortexMat, lowerMat].forEach(function (m) { m.dispose(); });
    }
  };
}
