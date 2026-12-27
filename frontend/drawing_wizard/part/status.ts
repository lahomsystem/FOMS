/**
 * 앱바의 그림 종류 칩. 알아보는 중 · 미분류 몇 장 · 딱지 숨기기 단추를 그린다.
 */

/** 알아보는 중인 묶음. */
interface Busy {
  done: number;
  total: number;
  /** 모델을 받는 중인가. null 이면 모델이 이 브라우저에 있는지 아직 모른다. */
  loading: boolean | null;
  /** 다 끝났지만 읽을 수 있게 잠깐 더 보이는 중. */
  keep: boolean;
  /** 칩이 뜬 때. */
  since: number;
}

/** 진행 칩에 적는 글. */
export interface ProgressParts { text: string; short: string; count: string; title: string }

/** 칩을 누르거나 진행이 끝났을 때 부르는 것. */
export interface StatusHandlers { next?(): void; eye?(): void; changed?(): void }

/** 진행을 알릴 때 붙이는 것. */
export interface ProgressOptions { loading?: boolean | null }

/** 다음 미분류를 고를 때 보는 그림. */
export interface SpottedPicture { id: string; x: number; y: number; unsure: boolean }

interface Chips {
  box: HTMLElement;
  busy: HTMLElement;
  text: HTMLElement;
  count: HTMLElement;
  unsure: HTMLElement;
  eye: HTMLElement;
}

const MIN_SHOW = 800; // 진행 칩은 적어도 이만큼(ms) 보인다. 더 짧으면 읽을 수 없다
const ROW = 80; // 다음 미분류 고르기: 위쪽 끝이 80px 안이면 같은 줄로 본다
const SVG_NS = 'http://www.w3.org/2000/svg';
// 딱지 모양 그림. 딱지를 숨긴 동안에는 CSS 가 `.dws-part-eye-slash` 빗금을 보인다.
const TAG: [string, Record<string, string>][] = [['svg', { viewBox: '0 0 24 24', width: '15', height: '15', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.7',
  'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' }],
  ['path', { d: 'M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z' }], ['circle', { cx: '7.5', cy: '7.5', r: '1.4' }],
  ['line', { 'class': 'dws-part-eye-slash', x1: '3', y1: '21', x2: '21', y2: '3' }]];
const IDLE: Busy = { done: 0, total: 0, loading: false, keep: false, since: 0 };

let chips: Chips | null = null;
let on: StatusHandlers = {};
let timer: number | undefined;
let busy = IDLE;

function count(v: number): number { return (typeof v === 'number' && isFinite(v)) ? Math.max(0, Math.floor(v)) : 0; }

/** 진행 칩 글 — 넓은 글 · 좁은 앱바용 짧은 글 · 장수('3/8') · 풍선 말. 다 알아봤으면 null(keep = 끝난 뒤 잠깐 'N/N').
    모델이 이 브라우저에 있는지 아직 모르면(loading = null) 장수만 보인다. 글이 금방 바뀌며 깜빡이지 않게 한다. */
export function progressParts(done: number, total: number, loading: boolean | null, keep?: boolean): ProgressParts | null {
  if (!(total > 0) || (done >= total && !keep)) { return null; }
  const n = Math.min(done, total) + '/' + total;
  if (loading === null) { return { text: '', short: '', count: n, title: '그림 종류 ' + n }; }
  const text = loading ? '모델 받는 중' : '그림 종류 알아보는 중';
  return { text: text, short: loading ? '모델 받는 중' : '분류 중', count: n,
    title: text + ' ' + n + (loading ? ' — 처음 한 번만 받아요' : '') };
}

export function progressText(done: number, total: number, loading: boolean | null): string {
  const p = progressParts(done, total, loading, false);
  return p ? p.text + ' ' + p.count : '';
}

export function unsureText(n: number): string { return n > 0 ? '미분류 ' + n + '장 ›' : ''; }

function num(v: number): number { return (typeof v === 'number' && isFinite(v)) ? v : 0; }

/** '미분류' 칩 — 다음에 볼 미분류 그림 id: 읽는 순서(위 줄부터, 줄 안에서는 왼쪽부터)로 지금 그림 다음, 끝이면 처음으로. */
export function nextUnsorted(items: SpottedPicture[], currentId: string | null): string | null {
  const list = items.slice().sort(function (a, b) {
    const ra = Math.round(num(a.y) / ROW), rb = Math.round(num(b.y) / ROW);
    return (ra - rb) || (num(a.x) - num(b.x)) || (num(a.y) - num(b.y));
  });
  let start = -1;
  for (let i = 0; i < list.length; i++) { if (list[i]!.id === currentId) { start = i; break; } }
  for (let k = 1; k <= list.length; k++) {
    const it = list[(start + k) % list.length]!;
    if (it.unsure) { return it.id; }
  }
  return null;
}

/** 화면 칸 [lo, hi] 안에 [a, b] 가 들어오게 옮길 거리 — 이미 보이면 0, 칸보다 크면 앞쪽 끝을 맞춘다. */
export function scrollShift(a: number, b: number, lo: number, hi: number): number {
  if (a >= lo && b <= hi) { return 0; }
  if (a < lo || b - a > hi - lo) { return a - lo; }
  return b - hi;
}

/** 알아보는 중인가(이름표 없는 그림을 '미분류'로 세지 않고 딱지 없이 둔다). */
export function waiting(): boolean { return busy.total > 0 && busy.done < busy.total; }

/** 진행 상태를 바꾼다 — done >= total 이면 숨기되, 뜬 지 0.8초가 안 됐으면 'N/N' 으로 남은 시간만 더 둔다. 바뀌면 true. */
export function progress(done: number, total: number, opts?: ProgressOptions): boolean {
  const d = count(done), t = count(total), now = Date.now();
  if (t > 0 && d < t) {
    clearTimeout(timer);
    const ld = (opts && opts.loading === null) ? null : !!(opts && opts.loading);
    busy = { done: d, total: t, loading: ld, keep: false, since: busy.total > 0 ? busy.since : now };
    return true;
  }
  if (!(busy.total > 0) || busy.keep) { return false; }
  const left = MIN_SHOW - (now - busy.since);
  if (!(left > 0)) { busy = IDLE; return true; }
  busy = { done: busy.total, total: busy.total, loading: false, keep: true, since: busy.since };
  timer = setTimeout(function () {
    busy = IDLE;
    if (on.changed) { on.changed(); }
  }, left);
  return true;
}

function el<K extends 'span' | 'button'>(tag: K, cls: string): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  e.className = cls;
  return e;
}

function set(node: HTMLElement, text: string): void { if (node.textContent !== text) { node.textContent = text; } }

/** 딱지 숨기기 단추 그림. `TAG` 의 첫 칸이 svg 이고 나머지는 그 안의 선이다. */
function tagIcon(): Element {
  const parts = TAG.map(function (t) {
    const e = document.createElementNS(SVG_NS, t[0]);
    Object.entries(t[1]).forEach(function ([name, value]) { e.setAttribute(name, value); });
    return e;
  });
  return parts.reduce(function (svg, line) { svg.appendChild(line); return svg; });
}

/** 칩 묶음을 만든다(템플릿에 없으면 anchor 바로 앞에). on 은 매번 바꿀 수 있다. */
export function init(anchor: HTMLElement | null, handlers: StatusHandlers): Chips | null {
  on = handlers || {};
  if (chips) { return chips; }
  let box = document.getElementById('dws-part-status');
  if (!box) {
    if (!anchor || !anchor.parentNode) { return null; }
    box = el('span', 'dws-part-status');
    box.id = 'dws-part-status';
    anchor.parentNode.insertBefore(box, anchor);
  }
  const busyEl = el('span', 'dws-part-status-chip dws-part-status-busy');
  // 글과 '3/8' 을 따로 담는다 — 좁은 앱바에서 글만 말줄임(또는 짧은 글)되고 장수는 늘 보이게
  const text = busyEl.appendChild(el('span', 'dws-part-status-busy-text'));
  const countEl = busyEl.appendChild(el('span', 'dws-part-status-busy-count'));
  const unsure = el('button', 'dws-part-status-chip dws-part-status-unsure');
  unsure.type = 'button';
  unsure.title = '다음 미분류 그림으로 — 숫자키 1~9로 종류를 고르세요';
  // 새 화면의 '확인할 그림' 상자가 먼저 받았으면(preventDefault) 다음 그림으로 건너뛰지 않는다
  unsure.addEventListener('click', function (e) { if (!e.defaultPrevented && on.next) { on.next(); } });
  const eye = el('button', 'dws-part-status-chip dws-part-status-eye');
  eye.type = 'button';
  eye.appendChild(tagIcon());
  eye.addEventListener('click', function () { if (on.eye) { on.eye(); } });
  [busyEl, unsure, eye].forEach(function (x) { x.hidden = true; box.appendChild(x); });
  box.hidden = true;
  chips = { box: box, busy: busyEl, text: text, count: countEl, unsure: unsure, eye: eye };
  watchWidth(busyEl, box.closest('.dws-appbar'));
  return chips;
}

/** 칩이나 앱바의 폭이 바뀌면 다음 그림 틀에 칩 글을 다시 맞춘다. 그러지 않으면 한 장이 끝날 때까지 글이 잘려 보인다. */
function watchWidth(chip: HTMLElement, bar: Element | null): void {
  let raf = window.requestAnimationFrame || function (f: () => void) { return setTimeout(f, 16); }, queued = false;
  const again = function () {
    if (queued) { return; }
    queued = true;
    raf(function () { queued = false; fit(); });
  };
  if (window.ResizeObserver) {
    const ro = new window.ResizeObserver(again);
    ro.observe(chip);
    if (bar) { ro.observe(bar); }
  } else {
    window.addEventListener('resize', again);
  }
}

/** 칩 글 맞추기 — 넓은 글부터 대 보고 잘리면 짧은 글('분류 중'). 장수 칸은 이 묶음에서 가장 넓은 꼴('N/N')로 놓고 재
    (9/19 → 10/19 처럼 자리수가 늘 때 글이 중간에 바뀌지 않게) 진짜 장수로 돌린다. 장수만 보일 때(글 없음)는 그대로. */
function fit(): void {
  const c = chips, p = c && !c.busy.hidden && progressParts(busy.done, busy.total, busy.loading, busy.keep);
  if (!c || !p || !p.text) { return; }
  set(c.count, ' ' + busy.total + '/' + busy.total);
  set(c.text, p.text);
  if (c.text.scrollWidth > c.text.clientWidth + 1) { set(c.text, p.short); }
  set(c.count, ' ' + p.count);
}

/** 칩을 그린다 — unsure: 미분류 장수 · badges: 지금 보이는(숨기기 전) 딱지 수(0 이면 숨기기 단추도 숨김) · off: 딱지를 숨겼나. */
export function paint(unsureN: number, badges: number, off: boolean): void {
  const c = chips;
  if (!c) { return; }
  const u = unsureText(unsureN), p = progressParts(busy.done, busy.total, busy.loading, busy.keep);
  const label = off ? '그림 종류 딱지 다시 보이기' : '그림 종류 딱지 숨기기 — 딱지가 치수를 가릴 때';
  set(c.unsure, u);
  c.unsure.hidden = !u;
  c.busy.hidden = !p;
  c.busy.title = p ? p.title : '';   // 말줄임·짧은 글이어도 마우스를 올리면 전체 글
  c.count.hidden = !p;
  c.eye.hidden = !(badges > 0);
  c.eye.title = label;
  c.eye.setAttribute('aria-label', label);
  c.eye.setAttribute('aria-pressed', off ? 'true' : 'false');
  c.box.hidden = !u && !p && c.eye.hidden;
  if (!p) { return; }
  c.text.hidden = !p.text;   // 모델이 있는지 아직 모르면 글 없이 장수만
  if (!p.text) { set(c.text, ''); set(c.count, p.count); return; }
  fit();   // 좁은 칩에서 글이 잘리면('그림 종…') 짧은 글로 — 칩이 보이게 한 뒤에 잰다
}
