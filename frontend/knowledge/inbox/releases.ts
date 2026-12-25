/**
 * 승인 대기의 '판 · 기록' 보기(?tab=releases).
 *
 * 판 목록 · 층별 동작 수 · 차이 요약: GET /api/brain/releases · /api/brain/releases/<번호>(내 보기 범위 안의 바뀜만).
 * 층 되돌리기는 ADMIN 만(data-is-admin) — 한 번 누르면 확인 줄(무엇이 되돌아가는지 한 줄)이 열리고 '판 N 층 되돌리기'를 한 번
 * 더 눌러야 POST /api/brain/releases/<번호>/rollback {layer, confirm_number} 를 보낸다(같은 판 번호를 다시 보내 확인 — 서버가
 * 다시 본다). 되돌린 층은 '되돌림 — 판 N 에서' 로 남는다. 글은 textContent 만.
 */

import { clear, el, getJson, postJson, setStatus } from '../shell/dom';
import { rollbackText } from '../shell/review-view';
import { countsText, linkInfo, pager } from '../shell/view';
import { button, ctx, statusLine } from './kit';
import type { InboxCtx } from './types';

interface ReleaseLayer {
  layer: string;
  counts: Record<string, number>;
  rollback?: { into: number; at: string } | null;
}

interface Release {
  number: number;
  day?: string | null;
  import?: boolean;
  layers: ReleaseLayer[];
}

interface ReleaseList {
  items: Release[];
  page: number;
  pages: number;
  total: number;
  per_page: number;
}

interface ReleaseChange {
  op: string;
  title?: string | null;
  name?: string | null;
  key?: string;
  link_kind?: string | null;
  link_to_title?: string | null;
  link_to_name?: string | null;
  link_to?: string;
}

interface ReleaseDiff {
  layers: { layer: string; total: number; more?: number; changes: ReleaseChange[] }[];
}

interface Screen {
  c: InboxCtx;
  list: Element;
  status: Element | null;
  prev: HTMLButtonElement | null;
  next: HTMLButtonElement | null;
  pageText: Element | null;
  page: number;
}

const ROLLBACK_NOTE = '이 반영에서 새로 등록한 지식은 삭제되고, 수정하거나 사용 중지하거나 삭제한 지식과 연결은 이 반영 이전 상태로 돌아갑니다. 변경 이력은 남습니다.';

function layerLabel(s: Screen, layer: string): string {
  return (s.c.display.layers || {})[layer] || layer || '분야 구분 없음';
}

function releaseTitle(item: Release): string {
  const title = item.number + '차 반영' + (item.day ? ' · ' + item.day : '');
  return item.import ? title + ' · 지식 문서에서 가져온 내용' : title;
}

/** 바뀜 한 줄 — '고침 · 이름' 또는 '연결 더함 · 시작의 적용 대상: 끝'(이름은 한글 이름 먼저 · 연결 이름은 linkInfo out). */
function changeText(s: Screen, change: ReleaseChange): string {
  const op = (s.c.display.ops || {})[change.op] || change.op;
  const name = change.title || change.name || change.key;
  if (change.link_kind) {
    return op + ' · ' + name + '의 ' + linkInfo(s.c.display, change.link_kind).out + ': ' +
      (change.link_to_title || change.link_to_name || change.link_to);
  }
  return op + ' · ' + name;
}

function renderDiff(s: Screen, box: Element, data: ReleaseDiff): void {
  clear(box);
  data.layers.forEach(function (layer) {
    box.appendChild(el('span', { cls: 'f-h6', text: layerLabel(s, layer.layer) + ' ' + layer.total + '건' }));
    const ul = el('ul', { cls: 'f-col f-gap4 f-small' });
    layer.changes.forEach(function (change) { ul.appendChild(el('li', { text: changeText(s, change) })); });
    if (layer.more) ul.appendChild(el('li', { cls: 'f-muted', text: '그 외 ' + layer.more + '건' }));
    box.appendChild(ul);
  });
}

async function toggleDiff(s: Screen, toggle: Element, box: HTMLElement, number: number): Promise<void> {
  box.hidden = !box.hidden;
  toggle.setAttribute('aria-expanded', box.hidden ? 'false' : 'true');
  if (box.hidden || box.getAttribute('data-loaded') === '1') return;
  box.textContent = '불러오는 중…';
  const res = await getJson<ReleaseDiff>(s.c.urls.releases + '/' + encodeURIComponent(number));
  if (!res.ok) {
    box.textContent = res.error;
    return;
  }
  box.setAttribute('data-loaded', '1');
  renderDiff(s, box, res.data);
}

/** 되돌리기를 정말 누른 뒤 — 같은 판 번호를 다시 보내 확인한다. */
async function rollback(s: Screen, yes: HTMLButtonElement, note: Element, number: number, layer: string): Promise<void> {
  yes.disabled = true;
  setStatus(note, '되돌리는 중…');
  const res = await postJson<{ message: string }>(s.c.urls.releases + '/' + encodeURIComponent(number) + '/rollback',
                                                  { layer: layer, confirm_number: number });
  if (!res.ok) {
    yes.disabled = false;
    setStatus(note, res.error, 'error');
    return;
  }
  setStatus(note, res.data.message);
  load(s);
}

/** 층 되돌리기 — 첫 누름은 확인 줄만 연다. */
function rollbackControl(s: Screen, number: number, layer: string): HTMLSpanElement {
  const box = el('span', { cls: 'f-row f-gap4' });
  const start = button(layerLabel(s, layer) + ' 지식만 되돌리기', null, 'f-btn-small', 'undo');
  const ask = el('span', { cls: 'f-row f-gap4' });
  ask.hidden = true;
  const noteId = 'ds-release-undo-' + number + '-' + layer;
  const what = el('span', { cls: 'f-help', text: ROLLBACK_NOTE, attrs: { id: noteId, 'data-ds-rollback-note': '1' } });
  const yes = button(number + '차 반영의 ' + layerLabel(s, layer) + ' 지식 되돌리기', null, 'f-btn-small f-btn-danger');
  yes.setAttribute('aria-describedby', noteId);
  const no = button('취소', null, 'f-btn-small f-btn-minimal');
  const note = statusLine('data-ds-rollback-status');
  [what, yes, no].forEach(function (n) { ask.appendChild(n); });
  [start, ask, note].forEach(function (n) { box.appendChild(n); });
  start.addEventListener('click', function () { start.hidden = true; ask.hidden = false; yes.focus(); });
  no.addEventListener('click', function () { ask.hidden = true; start.hidden = false; });
  yes.addEventListener('click', () => rollback(s, yes, note, number, layer));
  return box;
}

function layerRow(s: Screen, item: Release, layer: ReleaseLayer): HTMLLIElement {
  const row = el('li', { cls: 'f-row f-gap4' });
  row.appendChild(el('span', { cls: 'f-tag f-tag-minimal', text: layerLabel(s, layer.layer) }));
  row.appendChild(el('span', { cls: 'f-small', text: countsText(layer.counts, s.c.display) }));
  if (layer.rollback) {
    row.appendChild(el('span', { cls: 'f-tag f-tag-minimal f-tag-warning', text: rollbackText(layer.rollback) }));
  } else if (s.c.isAdmin && !item.import) {
    row.appendChild(rollbackControl(s, item.number, layer.layer));
  }
  return row;
}

function renderRelease(s: Screen, item: Release): HTMLLIElement {
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-release' });
  const boxId = 'ds-release-diff-' + item.number;
  const diffButton = button('변경 내용 보기', null, 'f-btn-small f-push');
  diffButton.setAttribute('aria-expanded', 'false');
  diffButton.setAttribute('aria-controls', boxId);
  li.appendChild(el('div', { cls: 'f-row', children: [el('h2', { cls: 'f-h5', text: releaseTitle(item) }), diffButton] }));
  const layers = el('ul', { cls: 'f-col f-gap4' });
  item.layers.forEach(function (layer) { layers.appendChild(layerRow(s, item, layer)); });
  li.appendChild(layers);
  const box = el('div', { cls: 'f-col f-gap4 fb-release__diff', attrs: { id: boxId } });
  box.hidden = true;
  li.appendChild(box);
  diffButton.addEventListener('click', function () { toggleDiff(s, diffButton, box, item.number); });
  return li;
}

async function load(s: Screen): Promise<void> {
  setStatus(s.status, '불러오는 중…');
  const res = await getJson<ReleaseList>(s.c.urls.releases + '?page=' + s.page);
  if (!res.ok) {
    setStatus(s.status, res.error, 'error');
    return;
  }
  const data = res.data;
  s.page = data.page;
  clear(s.list);
  data.items.forEach(function (item) { s.list.appendChild(renderRelease(s, item)); });
  setStatus(s.status, data.total ? ('반영 기록 ' + data.total + '건') : '아직 반영 기록이 없습니다.');
  const info = pager(data.page, data.pages, data.total, data.per_page);
  if (s.pageText) s.pageText.textContent = data.total ? (data.page + '/' + data.pages + '쪽') : '';
  if (s.prev) s.prev.disabled = !info.hasPrev;
  if (s.next) s.next.disabled = !info.hasNext;
}

/** '판 · 기록' 보기를 켠다. 목록 자리 [data-ds-releases] 나 읽는 주소가 없으면 아무 일도 하지 않는다. */
export function startReleases(root: HTMLElement): void {
  const list = root.querySelector('[data-ds-releases]');
  const c = list && ctx();
  if (!list || !c || !c.urls.releases) return;
  const s: Screen = { c, list, status: root.querySelector('[data-ds-releases-status]'),
    prev: root.querySelector<HTMLButtonElement>('[data-ds-releases-prev]'),
    next: root.querySelector<HTMLButtonElement>('[data-ds-releases-next]'),
    pageText: root.querySelector('[data-ds-releases-text]'), page: 1 };
  if (s.prev) s.prev.addEventListener('click', function () { s.page = Math.max(1, s.page - 1); load(s); });
  if (s.next) s.next.addEventListener('click', function () { s.page += 1; load(s); });
  load(s);
}
