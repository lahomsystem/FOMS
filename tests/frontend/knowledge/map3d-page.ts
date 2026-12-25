/** 뇌 보기 탭 시험의 화면 · 가짜 서버 · 가짜 브라우저 기능. */
import { resolve } from 'node:path';
import { vi } from 'vitest';

export interface Fake {
  log: unknown[][];
  loop: (() => void) | null;
  broken: boolean;
  /** 탭을 보일지 정할 때 읽는 그래픽 이름. */
  probeName: string;
  /** 무대를 만든 뒤 읽는 그래픽 이름. */
  stageName: string;
}

export interface Setup {
  capped?: boolean;
  truncated?: boolean;
  reduced?: boolean;
  phone?: boolean;
  broken?: boolean;
  probeName?: string;
  stageName?: string;
  failPoints?: boolean;
  failAround?: string;
  hash?: string;
}

export const THREE_URL = resolve('tests/frontend/knowledge/fake-three.mjs');
export const ORBIT_URL = resolve('static/vendor/three-0.187.0/OrbitControls.js');
export const SCENE_URL = resolve('frontend/knowledge/map3d/scene.ts');

const DISPLAY = { types: { spec: { label: '규격', color: '#0f0' } }, links: { applies_to: { out: '적용 대상', label: '적용', color: '#2563eb' } } };
const NAMES: Record<string, string> = { a: '지어낸 규격', b: '지어낸 가격', c: '지어낸 상담', far: '그림 밖 지식' };
const TYPES: Record<string, string> = { a: 'spec', b: 'price_rule', c: 'template', far: 'case' };

const item = (key: string, depth: number) => ({
  key: key, name: NAMES[key], type: TYPES[key], layer: 'common', status: key === 'c' ? 'draft' : 'active', stale: key === 'b',
  usage_count: 3, depth: depth, via: ['applies_to'],
});

function around(key: string, setup: Setup): object {
  const others = ['a', 'b', 'c', 'far'].filter((other) => other !== key);
  return {
    start: item(key, 0), items: others.map((other, i) => item(other, i === 2 ? 2 : 1)),
    edges: others.map((other, i) => ({ kind: 'applies_to', from: i ? key : other, to: i ? other : key })),
    counts: {}, total: others.length, truncated: !!setup.truncated,
  };
}

const POINTS = { types: ['spec', 'price_rule', 'template'], rows: [['a', 0, 0, 9], ['b', 1, 4, 2], ['c', 2, 1, 0]] };

/** 부른 주소를 적으며 답하는 가짜 서버. */
export function server(setup: Setup, asked: string[]): (url: string) => Promise<unknown> {
  return async (url: string) => {
    asked.push(url);
    const key = new URL(url, 'http://test').searchParams.get('key');
    const failed = key ? key === setup.failAround : !!setup.failPoints;
    const data = key ? around(key, setup) : Object.assign({ capped: !!setup.capped }, POINTS);
    return { status: 200, json: async () => (failed ? { success: false, error: '안 됩니다' } : { success: true, data: data }) };
  };
}

export function html(tabs: string): string {
  return `<div data-brain-card data-brain-key="a" data-item-base="/brain/i/" data-display='${JSON.stringify(DISPLAY)}'>
  <button id="brain-card-brain3d-btn" data-brain3d-tab-item hidden>뇌 보기</button>
  <div data-brain3d data-three-url="${THREE_URL}" data-orbit-url="${ORBIT_URL}" ${tabs}
       data-points-url="/api/brain/points" data-around-url="/api/brain/around">
    <p data-brain3d-status></p>
    <div data-brain3d-canvas></div><svg data-brain3d-labels></svg>
    <div data-brain3d-panel></div>
  </div></div>`;
}

/** 브라우저에만 있는 것(WebGL · 크기 · 매체 물음 · 시계)을 끼운다. */
export function browser(setup: Setup, clock: { now: number }): Fake {
  const fake: Fake = { log: [], loop: null, broken: !!setup.broken,
    probeName: setup.probeName || 'Fake GPU', stageName: setup.stageName || 'Fake GPU' };
  const gl = { RENDERER: 1, getExtension: () => ({ UNMASKED_RENDERER_WEBGL: 2, loseContext: () => {} }),
    getParameter: () => fake.probeName };
  vi.stubGlobal('brain3dFake', fake);
  vi.stubGlobal('ResizeObserver', class { observe(): void {} disconnect(): void {} });
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduced-motion') ? !!setup.reduced
    : setup.phone ? query === '(pointer: coarse)' : query === '(hover: hover)' || query === '(pointer: fine)' }));
  vi.stubGlobal('innerWidth', setup.phone ? 390 : 1400);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(gl as never);
  vi.spyOn(performance, 'now').mockImplementation(() => clock.now);
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(800);
  vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600);
  return fake;
}

/** 화면과 부른 것이 더 바뀌지 않을 때까지 기다린다. */
export async function settle(state: () => string): Promise<void> {
  let last = '';
  for (let same = 0; same < 4;) {
    await new Promise((done) => setTimeout(done, 15));
    const now = state();
    same = now === last ? same + 1 : 0;
    last = now;
  }
}
