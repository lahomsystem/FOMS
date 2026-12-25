/** 뇌 보기 탭과 무대를 통째로 켜서 옛 스크립트와 새 코드를 단계마다 견준다. 옛 코드를 지울 때 함께 지운다. */
import { readFileSync } from 'node:fs';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { startBrain3d } from '../../../frontend/knowledge/map3d/tab';
import { browser, html, ORBIT_URL, SCENE_URL, server, settle, THREE_URL, type Fake, type Setup } from './map3d-page';

const OLD_PARTS = ['brain-view.js', 'brain-dom.js', 'brain-graph-view.js', 'brain3d-core.js', 'brain3d-layout.js',
  'brain3d-shell.js', 'brain3d-nodes.js', 'brain3d-labels.js', 'brain3d-scene.js'];
const source = (file: string): string => readFileSync(`static/js/brain/${file}`, 'utf8');

beforeAll(async () => {
  for (const file of OLD_PARTS) new Function('module', source(file))(undefined);
  for (const url of [THREE_URL, ORBIT_URL, SCENE_URL]) await import(/* @vite-ignore */ url);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** 옛 탭 스크립트의 import() 를 시험의 것으로 바꿔 돌린다. */
function startOld(): void {
  const load = (url: string): Promise<unknown> => (url.startsWith('old:') ? Promise.resolve({}) : import(/* @vite-ignore */ url));
  delete (window as unknown as Record<string, unknown>).__FOMS_BRAIN3D_TAB_BOUND;
  new Function('load', source('brain3d-tab.js').replace(/\bimport\(/g, 'load('))(load);
}

type Press = (fake: Fake, clock: { now: number }) => void;

const find = (selector: string): HTMLElement => document.querySelector<HTMLElement>(selector)!;
const fire = (selector: string, type: string): void => {
  find(selector).dispatchEvent(new CustomEvent(type, { bubbles: true }));
};
const key = (name: string): void => {
  find('[data-brain3d]').dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true }));
};
const point = (type: string, x: number, y: number): void => {
  document.querySelector('[data-brain3d-canvas] canvas')?.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, bubbles: true }));
};

/** 첫 이름표가 가리키지 않는 다른 이름표의 점 자리. */
function otherPoint(): [number, number] {
  const marks = Array.from(document.querySelectorAll('[data-brain3d-labels] line'));
  const line = marks[1];
  return [Number(line?.getAttribute('x1') || 0), Number(line?.getAttribute('y1') || 0)];
}

const STEPS: Array<[string, Press]> = [
  ['켠 뒤', () => {}],
  ['탭을 연 뒤', () => fire('#brain-card-brain3d-btn', 'shown.bs.tab')],
  ['한 장면', (fake) => fake.loop?.()],
  ['1초 뒤 장면', (fake, clock) => { clock.now += 1500; fake.loop?.(); }],
  ['목록에서 고른 뒤', () => find('[data-brain3d-pick="b"]')?.click()],
  ['고른 뒤 장면', (fake, clock) => { clock.now += 200; fake.loop?.(); }],
  ['Esc', () => key('Escape')],
  ['끌기', (fake) => { point('pointerdown', 10, 10); point('pointerup', 90, 90); fake.loop?.(); }],
  ['점 누르기', (fake) => {
    const [x, y] = otherPoint();
    point('pointerdown', x, y);
    point('pointerup', x, y);
    fake.loop?.();
  }],
  ['탭을 닫은 뒤', () => fire('#brain-card-brain3d-btn', 'hidden.bs.tab')],
  ['다시 연 뒤', () => fire('#brain-card-brain3d-btn', 'shown.bs.tab')],
  ['화면을 떠남', () => window.dispatchEvent(new Event('pagehide'))],
];

async function play(side: 'old' | 'new', setup: Setup): Promise<string[]> {
  const clock = { now: 1000 };
  const fake = browser(setup, clock);
  const asked: string[] = [];
  const shown: string[] = [];
  vi.stubGlobal('fetch', server(setup, asked));
  window.location.hash = setup.hash || '';
  (window as unknown as Record<string, unknown>).bootstrap = { Tab: { getOrCreateInstance: (button: Element) => ({
    show: () => { fake.log.push(['bootstrap', button.id]); },
  }) } };
  const modules = JSON.stringify({ layout: 'old:1', shell: 'old:2', nodes: 'old:3', labels: 'old:4', scene: 'old:5' });
  document.body.innerHTML = html(side === 'old' ? `data-modules='${modules}'` : `data-scene-url="${SCENE_URL}"`);
  // 무대 코드의 주소를 적는 칸만 옛것과 새것이 다르다. 그 칸은 빼고 견준다.
  const snapshot = (): string => {
    const card = find('[data-brain-card]').cloneNode(true) as HTMLElement;
    card.querySelector('[data-brain3d]')!.removeAttribute('data-modules');
    card.querySelector('[data-brain3d]')!.removeAttribute('data-scene-url');
    return JSON.stringify({ page: card.outerHTML, asked, log: fake.log });
  };
  if (side === 'old') startOld();
  else startBrain3d();
  for (const [name, press] of STEPS) {
    press(fake, clock);
    await settle(snapshot);
    shown.push(name + ' ' + snapshot());
    fake.log.length = 0;
  }
  return shown;
}

const CASES: Array<[string, Setup, RegExp]> = [
  ['보통', {}, /밝게 표시했습니다/],
  ['점을 잘라 보낼 때와 이웃이 잘렸을 때', { capped: true, truncated: true }, /앞의 3개만 표시/],
  ['움직임 줄이기', { reduced: true }, /자동 회전을 끕니다/],
  ['휴대폰', { phone: true }, /data-brain3d-verdict=\\"phone/],
  ['소프트웨어 그리기', { probeName: 'Google SwiftShader' }, /data-brain3d-verdict=\\"software/],
  ['열고 보니 소프트웨어', { stageName: 'llvmpipe' }, /뇌 보기를 끕니다/],
  ['renderer 를 만들 수 없음', { broken: true }, /3D 그림을 그릴 수 없습니다/],
  ['점을 못 받음', { failPoints: true }, /뇌 보기를 열지 못했습니다/],
  ['처음 이웃을 못 받음', { failAround: 'a' }, /뇌 보기를 열지 못했습니다/],
  ['고른 항목의 이웃을 못 받음', { failAround: 'b' }, /연결을 불러오지 못했습니다/],
  ['주소 끝이 #brain3d', { hash: '#brain3d' }, /"bootstrap","brain-card-brain3d-btn"/],
];

describe('뇌 보기 탭 · 무대', () => {
  it.each(CASES)('옛것과 새것이 단계마다 같다: %s', async (_name, setup, seen) => {
    const old = await play('old', setup);
    const made = await play('new', setup);
    expect(made).toEqual(old);
    expect(made.join('\n')).toMatch(seen);
  }, 30000);
});
