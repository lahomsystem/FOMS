/**
 * 점 · 신경 줄 · 빛 흐름. 점은 InstancedMesh 하나라 수천 개도 한 번에 그린다.
 *
 * 평소에는 줄이 실뭉치처럼 엉켜 보여 그리지 않고, 고른 항목과 이웃 사이 줄만 그린다. 점은 겹쳐도 하얗게 타지
 * 않게 보통 섞기로 그리고, 수가 많으면 점과 번짐을 줄인다.
 */
import type { Display } from '../lib/types';
import * as core from './core';
import * as L from './layout';
import type { BufferAttribute, BufferGeometry, Disposable, Drawn, InstancedMesh, Scene, ShaderMaterial, Three } from './three-types';
import type { Link, PointRow } from './types';

type NodeUniforms = { uSel: { value: number }; uScale: { value: number }; uDim: { value: number }; uHalo: { value: number } };

export interface NodeOptions {
  items: PointRow[];
  /** 점 자리 — x, y, z 차례. */
  pos: Float32Array;
  display?: Display;
}

export interface Nodes {
  mesh: InstancedMesh;
  select(idx: number, lit: number[], links: Link[], withPulses: boolean): void;
  flowing(): boolean;
  update(t: number): void;
  dispose(): void;
}

/** 점 하나하나의 모양 값. */
interface Attrs {
  aColor: BufferAttribute;
  aGlow: BufferAttribute;
  aRing: BufferAttribute;
  aHi: BufferAttribute;
}

const NODE_VS = [
  'attribute vec3 aColor;', 'attribute float aGlow;', 'attribute float aRing;', 'attribute float aHi;',
  'uniform float uSel;', 'uniform float uScale;',
  'varying vec3 vColor;', 'varying float vGlow;', 'varying float vRing;', 'varying float vHi;', 'varying vec2 vUv;',
  'void main() {',
  '  vec4 mv = modelViewMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);',
  '  float size = uScale * (0.8 + 0.5 * aGlow);',
  '  if (uSel > 0.5) size *= aHi > 1.5 ? 2.6 : (aHi > 0.5 ? 1.6 : 0.8);',
  '  mv.xy += position.xy * size;',
  '  gl_Position = projectionMatrix * mv;',
  '  vColor = aColor; vGlow = aGlow; vRing = aRing; vHi = aHi; vUv = uv;', '}'
].join('\n');

const NODE_FS = [
  'uniform float uSel;', 'uniform float uDim;', 'uniform float uHalo;',
  'varying vec3 vColor;', 'varying float vGlow;', 'varying float vRing;', 'varying float vHi;', 'varying vec2 vUv;',
  'void main() {',
  '  float r = length(vUv - 0.5) * 2.0;',
  '  if (r > 1.0) discard;',
  '  float core = smoothstep(0.42, 0.28, r);',
  '  float halo = exp(-r * r * 5.0) * 0.35 * uHalo;',
  '  float ring = smoothstep(0.1, 0.0, abs(r - 0.52));',
  '  float bright = 0.5 + 0.5 * vGlow;',
  '  vec3 col = vColor;',
  '  float a = vRing > 0.5 ? ring * 0.7 : max(core, halo) * bright;',
  '  if (uSel > 0.5) {',
  '    if (vHi > 1.5) { col = mix(col, vec3(1.0), 0.55 * core); a = max(core, ring * 0.9) + halo; }',
  '    else if (vHi > 0.5) { a = max(a, max(core, halo) * 0.95); }',
  '    else { a *= uDim; }',
  '  }',
  '  gl_FragColor = vec4(col, clamp(a, 0.0, 1.0));', '}'
].join('\n');

const PULSE_VS = [
  'attribute vec3 aColor;', 'uniform float uSize;', 'varying vec3 vColor;',
  'void main() {',
  '  vec4 mv = modelViewMatrix * vec4(position, 1.0);',
  '  gl_PointSize = uSize / -mv.z;', '  gl_Position = projectionMatrix * mv;', '  vColor = aColor;', '}'
].join('\n');

const PULSE_FS = [
  'varying vec3 vColor;',
  'void main() {',
  '  float r = length(gl_PointCoord - 0.5) * 2.0;',
  '  float a = exp(-r * r * 5.0);',
  '  gl_FragColor = vec4(mix(vColor, vec3(1.0), 0.45 * a), a);', '}'
].join('\n');

const SEGMENTS = 20;
const PULSES_PER_LINK = 2;

/** 점마다 쓸 색 · 밝기 · 테 · 강조 칸을 네모판에 단다. */
function addAttributes(THREE: Three, plane: BufferGeometry, n: number): Attrs {
  function attr(size: number): BufferAttribute { return new THREE.InstancedBufferAttribute(new Float32Array(n * size), size); }
  const aColor = attr(3), aGlow = attr(1), aRing = attr(1), aHi = attr(1);
  plane.setAttribute('aColor', aColor);
  plane.setAttribute('aGlow', aGlow);
  plane.setAttribute('aRing', aRing);
  plane.setAttribute('aHi', aHi);
  return { aColor: aColor, aGlow: aGlow, aRing: aRing, aHi: aHi };
}

function nodeMaterial(THREE: Three, many: boolean): ShaderMaterial<NodeUniforms> {
  return new THREE.ShaderMaterial<NodeUniforms>({
    vertexShader: NODE_VS, fragmentShader: NODE_FS, transparent: true, depthWrite: false, depthTest: false,
    uniforms: { uSel: { value: 0 }, uScale: { value: many ? 0.032 : 0.05 }, uDim: { value: many ? 0.3 : 0.38 },
                uHalo: { value: many ? 0.35 : 1 } }
  });
}

/** 점 자리를 놓고 유형 · 쓰인 횟수 · 상태에 맞춰 칠한다. */
function placeNodes(THREE: Three, nodes: InstancedMesh, attrs: Attrs, opts: NodeOptions): void {
  const items = opts.items;
  const pos = opts.pos;
  const maxUses = items.reduce(function (m, it) { return Math.max(m, it.usage || 0); }, 0);
  const m = new THREE.Matrix4();
  items.forEach(function (it, i) {
    m.makeTranslation(pos[i * 3]!, pos[i * 3 + 1]!, pos[i * 3 + 2]!);
    nodes.setMatrixAt(i, m);
    const c = core.pointColor(it.type, it.flags, opts.display);
    attrs.aColor.setXYZ(i, c[0], c[1], c[2]);
    attrs.aGlow.setX(i, core.glow(it.usage, maxUses, it.flags));
    attrs.aRing.setX(i, it.flags & core.FLAG_DRAFT ? 1 : 0);
  });
}

/** 고른 항목과 이웃을 잇는 줄 · 그 위를 흐르는 빛. */
class Wires {
  private lines: Drawn | null = null;
  private pulses: Drawn | null = null;
  private flows: Link[] = [];
  private readonly tmp: number[] = [0, 0, 0];
  private readonly lineMat: Disposable;
  private readonly pulseMat: Disposable;

  constructor(private readonly THREE: Three, private readonly scene: Scene, private readonly opts: NodeOptions) {
    this.lineMat = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.85, depthWrite: false,
                                                 depthTest: false, blending: THREE.AdditiveBlending });
    this.pulseMat = new THREE.ShaderMaterial({
      vertexShader: PULSE_VS, fragmentShader: PULSE_FS, transparent: true, depthWrite: false, depthTest: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uSize: { value: 110 * Math.min(window.devicePixelRatio || 1, 2) } }
    });
  }

  clear(): void {
    if (this.lines) { this.scene.remove(this.lines); this.lines.geometry.dispose(); this.lines = null; }
    if (this.pulses) { this.scene.remove(this.pulses); this.pulses.geometry.dispose(); this.pulses = null; }
    this.flows = [];
  }

  show(links: Link[], withPulses: boolean): void {
    if (!links.length) return;
    this.lines = this.buildLines(links);
    this.scene.add(this.lines);
    if (!withPulses) return;
    this.flows = links;
    this.pulses = this.buildPulses(links);
    this.scene.add(this.pulses);
  }

  /** 고른 항목 → 이웃 줄(곡선) — 링크 종류 색. */
  private buildLines(links: Link[]): Drawn {
    const THREE = this.THREE, pos = this.opts.pos, display = this.opts.display, tmp = this.tmp;
    const p = new Float32Array(links.length * SEGMENTS * 6);
    const c = new Float32Array(links.length * SEGMENTS * 6);
    let k = 0;
    links.forEach(function (l) {
      const col = core.linkColor(l.kind, display);
      for (let s = 0; s < SEGMENTS; s++) {
        [s / SEGMENTS, (s + 1) / SEGMENTS].forEach(function (t) {
          L.curvePoint(pos, l.from, l.to, t, tmp);
          p.set(tmp, k);
          c.set(col, k);
          k += 3;
        });
      }
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(p, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(c, 3));
    const seg = new THREE.LineSegments(geo, this.lineMat);
    seg.frustumCulled = false;
    seg.renderOrder = 15;
    return seg;
  }

  private buildPulses(links: Link[]): Drawn {
    const THREE = this.THREE, display = this.opts.display;
    const geo = new THREE.BufferGeometry();
    const count = links.length * PULSES_PER_LINK;
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    const col = new Float32Array(count * 3);
    links.forEach(function (l, i) {
      const c = core.linkColor(l.kind, display);
      for (let k = 0; k < PULSES_PER_LINK; k++) col.set(c, (i * PULSES_PER_LINK + k) * 3);
    });
    geo.setAttribute('aColor', new THREE.BufferAttribute(col, 3));
    const pts = new THREE.Points(geo, this.pulseMat);
    pts.frustumCulled = false;
    pts.renderOrder = 30;
    return pts;
  }

  /** 빛 흐름이 있나(있으면 매 장면 그린다). */
  flowing(): boolean { return !!this.pulses; }

  /** 매 장면 — 빛 흐름 자리. t = 초. */
  update(t: number): void {
    const pulses = this.pulses, pos = this.opts.pos, tmp = this.tmp;
    if (!pulses) return;
    const arr = pulses.geometry.attributes.position.array;
    this.flows.forEach(function (l, i) {
      for (let k = 0; k < PULSES_PER_LINK; k++) {
        const phase = (t * 0.55 + k / PULSES_PER_LINK + (i * 0.137) % 1) % 1;
        L.curvePoint(pos, l.from, l.to, phase, tmp);
        arr.set(tmp, (i * PULSES_PER_LINK + k) * 3);
      }
    });
    pulses.geometry.attributes.position.needsUpdate = true;
  }

  dispose(): void {
    this.clear();
    [this.lineMat, this.pulseMat].forEach(function (mm) { mm.dispose(); });
  }
}

export function create(THREE: Three, scene: Scene, opts: NodeOptions): Nodes {
  const n = opts.items.length;
  const many = n > 1000;
  const plane = new THREE.PlaneGeometry(1, 1);
  const attrs = addAttributes(THREE, plane, n);
  const aHi = attrs.aHi;
  const nodeMat = nodeMaterial(THREE, many);
  const nodes = new THREE.InstancedMesh(plane, nodeMat, Math.max(1, n));
  nodes.count = n;
  nodes.frustumCulled = false;
  nodes.renderOrder = 20;
  placeNodes(THREE, nodes, attrs, opts);
  scene.add(nodes);
  const wires = new Wires(THREE, scene, opts);

  return {
    mesh: nodes,
    /**
     * 고르기 — idx = -1 이면 해제. links 는 고른 항목 쪽이 from, lit 은 이웃 번호들이다.
     * withPulses 면 고른 항목에서 이웃 쪽으로 빛이 흐른다(움직임 줄이기면 끈다).
     */
    select: function (idx: number, lit: number[], links: Link[], withPulses: boolean): void {
      wires.clear();
      aHi.array.fill(0);
      nodeMat.uniforms.uSel.value = idx >= 0 ? 1 : 0;
      if (idx >= 0) {
        lit.forEach(function (i) { aHi.setX(i, 1); });
        aHi.setX(idx, 2);
        wires.show(links, withPulses);
      }
      aHi.needsUpdate = true;
    },
    flowing: function (): boolean { return wires.flowing(); },
    update: function (t: number): void { wires.update(t); },
    dispose: function (): void {
      wires.clear();
      scene.remove(nodes);
      nodes.dispose();
      plane.dispose();
      nodeMat.dispose();
      wires.dispose();
    }
  };
}
