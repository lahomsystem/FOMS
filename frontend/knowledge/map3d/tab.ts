/**
 * 지식 상세의 '뇌 보기' 탭([data-brain3d]).
 *
 * - 탭을 보일지: 휴대폰 · WebGL 없음 · 소프트웨어 그리기(WEBGL_debug_renderer_info 이름에 SwiftShader · llvmpipe ·
 *   Software …)면 숨긴 채 둔다(서버가 숨겨 그려서 스크립트가 없어도 숨김). 판정은 core.ts 의 canShow3d.
 * - 탭을 열 때만 three.js(?v= 없는 주소: 폴더가 판, OrbitControls 와 같은 인스턴스)와 무대 묶음을 import() 하고,
 *   바탕 점(볼 수 있는 것만 · 이름 없음)과 이웃을 읽는다.
 * - 뇌 전체는 흐리게, 지금 항목과 이웃만 밝게 · 이름표(SVG). 다른 점을 누르면 그 항목 둘레를 다시 읽는다. 옆 패널이
 *   정보를 글로 보여 준다(고른 항목 · 이웃 목록 · 카드 링크 · 부위) — 목록 단추로도 그림에서 고른다.
 * - 탭을 닫으면 무대를 정리한다(renderer · 문맥 놓기). 움직임 줄이기면 자동 돌기 · 빛 흐름을 끈다.
 * - 글은 textContent 만, 인라인 스타일 없음.
 */
import { aroundParams } from '../item/graph-view';
import type { Display } from '../lib/types';
import { getJson, safeJsonParse, setStatus } from '../shell/dom';
import * as core from './core';
import { renderPanel } from './panel';
import type * as sceneModule from './scene';
import type { OrbitControlsMaker, Three } from './three-types';
import type { BrainAround as Around, CanShow, Link, Named, PointRow, PointsAnswer } from './types';

type SceneItem = PointRow & { layer?: string };
type Points = PointsAnswer & { capped?: boolean };

interface Tab {
  root: HTMLElement;
  card: HTMLElement;
  display: Display;
  tabItem: HTMLElement | null;
  status: Element | null;
  panel: HTMLElement;
  startKey: string;
  reduced: boolean;
  stage: sceneModule.Stage | null;
  loading: boolean;
  points: Points | null;
  around: Record<string, Around>;
  items: SceneItem[];
  index: Record<string, number>;
  selected: string | null;
}

interface Loaded {
  three: Three;
  orbit: OrbitControlsMaker;
  create: typeof sceneModule.create;
  points: Points;
  around: Around;
}

/** WebGL 을 잠깐 열어 그리는 이 이름을 읽고 바로 놓는다(소프트웨어 그리기 판별). */
function probe(): { webgl: boolean; renderer: string } {
  try {
    const canvas = document.createElement('canvas');
    const gl = (canvas.getContext('webgl2', { failIfMajorPerformanceCaveat: true }) ||
                canvas.getContext('webgl', { failIfMajorPerformanceCaveat: true })) as WebGLRenderingContext | null;
    if (!gl) return { webgl: false, renderer: '' };
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const name = String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
    const lose = gl.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
    return { webgl: true, renderer: name };
  } catch (error) {
    return { webgl: false, renderer: '' };
  }
}

function media(query: string): boolean {
  return !!(window.matchMedia && window.matchMedia(query).matches);
}

function decide(tab: Tab): CanShow {
  const gpu = probe();
  const verdict = core.canShow3d({ width: window.innerWidth, coarse: media('(pointer: coarse)'), hover: media('(hover: hover)'),
                                   webgl: gpu.webgl, renderer: gpu.renderer });
  tab.root.setAttribute('data-brain3d-verdict', verdict.show ? 'show' : verdict.reason!);
  if (tab.tabItem) tab.tabItem.hidden = !verdict.show;
  return verdict;
}

function hideTab(tab: Tab, reason: string, text: string): void {
  tab.root.setAttribute('data-brain3d-verdict', reason);
  setStatus(tab.status, text, 'error');
}

async function loadAround(tab: Tab, key: string): Promise<Around> {
  const known = tab.around[key];
  if (known) return known;
  const url = tab.root.getAttribute('data-around-url') + '?' + aroundParams({ key: key, depth: 1, limit: 60 });
  const res = await getJson<Around>(url);
  if (!res.ok) throw new Error(res.error);
  tab.around[key] = res.data!;
  return res.data!;
}

/** 바탕 점 + (상한에 잘렸으면) 고른 항목 · 이웃을 더한 점 목록 · 키 → 번호. */
function buildItems(points: Points, around: Around): { list: SceneItem[]; index: Record<string, number> } {
  const list: SceneItem[] = core.decodePoints(points);
  const seen: Record<string, number> = {};
  list.forEach(function (it, i) { seen[it.key] = i; });
  [around.start as Around['items'][number]].concat(around.items).forEach(function (it) {
    if (seen[it.key] !== undefined) return;
    seen[it.key] = list.length;
    list.push({ key: it.key, type: it.type, layer: it.layer, flags: core.flagsOf(it), usage: it.usage_count || 0 });
  });
  return { list: list, index: seen };
}

/** 고른 항목과 이웃 사이 줄. 그림에 없는 점으로 가는 줄은 뺀다. */
function linksOf(tab: Tab, data: Around, key: string): Link[] {
  const at = tab.index[key]!;
  return data.edges.filter(function (e) { return e.from === key || e.to === key; }).map(function (e) {
    const other = e.from === key ? e.to : e.from;
    return { from: at, to: tab.index[other]!, kind: e.kind };
  }).filter(function (l) { return l.to !== undefined; });
}

/** 고른 항목과 이웃을 밝히고 이름표를 단다. 이웃 수를 돌려준다. */
function light(tab: Tab, data: Around, key: string): number {
  const at = tab.index[key]!;
  const direct = data.items.filter(function (it) { return it.depth === 1 && tab.index[it.key] !== undefined; });
  const links = linksOf(tab, data, key);
  const named: Named[] = [{ idx: at, name: data.start.name, type: data.start.type }].concat(direct.map(function (it) {
    return { idx: tab.index[it.key]!, name: it.name, type: it.type };
  }));
  tab.stage!.select(at, direct.map(function (it) { return tab.index[it.key]!; }), links, named);
  return direct.length;
}

async function select(tab: Tab, key: string): Promise<void> {
  if (!tab.stage) return;
  let data: Around;
  try {
    data = await loadAround(tab, key);
  } catch (error) {
    setStatus(tab.status, '연결을 불러오지 못했습니다.', 'error');
    return;
  }
  if (!tab.stage) return;
  tab.selected = key;
  const count = light(tab, data, key);
  renderPanel(tab, data);
  tab.root.setAttribute('data-brain3d-selected', key);
  setStatus(tab.status, "'" + data.start.name + "'에 연결된 지식 " + count + '개를 밝게 표시했습니다(전체 ' +
            tab.items.length.toLocaleString('ko-KR') + '개). 끌면 돌아가고, 휠로 확대하고, 점을 누르면 선택됩니다.' +
            (tab.reduced ? ' 움직임 줄이기가 켜져 있어 빛 흐름과 자동 회전을 끕니다.' : ''));
}

function close(tab: Tab): void {
  if (tab.stage) tab.stage.dispose();
  tab.stage = null;
  tab.root.removeAttribute('data-brain3d-fps');
}

/** 무대 묶음에 만드는 함수를 달라고 한다. 묶음끼리는 export 로 이을 수 없어 문서 사건을 쓴다. */
function askCreate(): typeof sceneModule.create {
  const ask = new CustomEvent<sceneModule.SceneAsk>('foms:brain3d-scene', { detail: {} });
  document.dispatchEvent(ask);
  if (!ask.detail.create) throw new Error('무대 묶음이 없습니다.');
  return ask.detail.create;
}

/** 그림에 쓸 모듈과 점 · 이웃을 받는다. */
async function load(tab: Tab): Promise<Loaded> {
  const mods = await Promise.all(['data-three-url', 'data-orbit-url', 'data-scene-url'].map(function (name) {
    return import(/* @vite-ignore */ tab.root.getAttribute(name)!);
  }));
  if (!tab.points) {
    const res = await getJson<Points>(tab.root.getAttribute('data-points-url')!);
    if (!res.ok) throw new Error(res.error);
    tab.points = res.data;
  }
  const points = tab.points!;
  const around = await loadAround(tab, tab.startKey);
  return { three: mods[0] as Three, orbit: (mods[1] as { OrbitControls: OrbitControlsMaker }).OrbitControls,
           create: askCreate(), points: points, around: around };
}

function makeStage(tab: Tab, got: Loaded): sceneModule.Stage {
  return got.create(got.three, got.orbit, tab.root, {
    items: tab.items, display: tab.display, reduced: tab.reduced,
    onPick: function (i) { if (i >= 0 && tab.items[i]!.key !== tab.selected) select(tab, tab.items[i]!.key); },
    onFps: function (fps) { tab.root.setAttribute('data-brain3d-fps', String(Math.round(fps))); }
  });
}

async function open(tab: Tab): Promise<void> {
  if (tab.stage || tab.loading) return;
  tab.loading = true;
  setStatus(tab.status, '불러오는 중…');
  let got: Loaded;
  try {
    got = await load(tab);
  } catch (error) {
    tab.loading = false;
    setStatus(tab.status, '뇌 보기를 열지 못했습니다. 연결된 지식 탭에서 확인해 주세요.', 'error');
    return;
  }
  const built = buildItems(got.points, got.around);
  tab.items = built.list;
  tab.index = built.index;
  try {
    tab.stage = makeStage(tab, got);
  } catch (error) {
    tab.loading = false;
    hideTab(tab, 'no_webgl', '이 기기에서는 3D 그림을 그릴 수 없습니다. 연결된 지식 탭에서 확인해 주세요.');
    return;
  }
  tab.loading = false;
  show(tab, got.points);
}

/** 막 만든 무대를 보인다. 열고 보니 소프트웨어 그리기면 도로 닫는다. */
function show(tab: Tab, points: Points): void {
  if (core.isSoftwareRenderer(tab.stage!.rendererName())) {
    close(tab);
    hideTab(tab, 'software', '그래픽 장치가 없는 기기라 뇌 보기를 끕니다. 연결된 지식 탭에서 확인해 주세요.');
    return;
  }
  if (points.capped) setStatus(tab.status, '많이 사용한 순으로 ' + points.rows!.length + '개만 그립니다.');
  select(tab, tab.selected || tab.startKey);
}

function makeTab(root: HTMLElement, card: HTMLElement): Tab {
  return {
    root: root, card: card,
    display: safeJsonParse<Display>(card.getAttribute('data-display'), {}),
    tabItem: document.querySelector<HTMLElement>('[data-brain3d-tab-item]'),
    status: root.querySelector('[data-brain3d-status]'),
    panel: root.querySelector<HTMLElement>('[data-brain3d-panel]')!,
    startKey: card.getAttribute('data-brain-key')!,
    reduced: media('(prefers-reduced-motion: reduce)'),
    stage: null, loading: false, points: null, around: {}, items: [], index: {}, selected: null
  };
}

function bind(tab: Tab, button: HTMLElement | null): void {
  tab.panel.addEventListener('click', function (event) {
    const pick = (event.target as Element).closest('[data-brain3d-pick]');
    if (pick) select(tab, pick.getAttribute('data-brain3d-pick')!);
  });
  tab.root.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && tab.selected !== tab.startKey) select(tab, tab.startKey);
  });
  if (button) {
    button.addEventListener('shown.bs.tab', function () { open(tab); });
    button.addEventListener('hidden.bs.tab', function () { close(tab); });
  }
  window.addEventListener('pagehide', function () { close(tab); });
}

type Bootstrap = { Tab?: { getOrCreateInstance(element: Element): { show(): void } } };

export function startBrain3d(): void {
  const root = document.querySelector<HTMLElement>('[data-brain3d]');
  const card = document.querySelector<HTMLElement>('[data-brain-card]');
  if (!root || !card) return;
  const tab = makeTab(root, card);
  const button = document.getElementById('brain-card-brain3d-btn');
  bind(tab, button);
  if (!decide(tab).show || window.location.hash !== '#brain3d' || !button) return;
  const bootstrap = (window as unknown as { bootstrap?: Bootstrap }).bootstrap;
  if (bootstrap && bootstrap.Tab) bootstrap.Tab.getOrCreateInstance(button).show();
}
