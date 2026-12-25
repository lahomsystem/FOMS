/**
 * 승인 대기의 '다시 확인' 보기(?tab=recheck).
 *
 * GET /api/brain/recheck(확인 날이 지났거나 다가오는 지식 · 쓰인 횟수 순 · 내가 결정할 수 있고 볼 수 있는 것만),
 * '아직 맞음' 한 번 = POST /api/brain/recheck/confirm(서버가 확인 날만 바꾸는 제안을 만들어 반영 동작으로 넣는다).
 * 열린 제안이 있는 지식은 승인 대기로 보낸다. 값이 틀리면 지식 카드의 '고칠 말 제안'으로. 폰 폭에서 그대로 쓴다.
 * ADMIN 에게는 지식 줄 아래 다시 볼 연결 줄(data.links)이 같은 카드 꼴로 붙는다: [그대로 두기] · [닫기]
 * (은퇴 줄은 [닫기] 하나) = POST /api/brain/recheck/link(줄마다 한 번 — 한꺼번에 없음).
 * 글은 textContent 만 · 인라인 스타일 없음.
 */

import { clear, el, getJson, postJson, setStatus } from '../shell/dom';
import { actionLabel, elapsed, recheckWhen } from '../shell/review-view';
import { itemHref, linkInfo } from '../shell/view';
import { button, ctx, statusLine, typeTag } from './kit';
import type { InboxCard, InboxCtx } from './types';
import { settleRow, setViewCount } from './viewrow';
import { addressFor } from './view';

interface RecheckItem {
  key: string;
  name: string;
  type: string;
  overdue?: boolean;
  days?: number | null;
  checked_at?: string | null;
  usage_count: number;
  snippet?: string;
  open?: boolean;
  version: number;
}

interface RecheckLink {
  kind: string;
  from: string;
  to: string;
  from_name: string;
  to_name: string;
  version: number;
  close_only?: boolean;
  line: string;
  then?: string;
  now?: string;
  open?: boolean;
}

interface RecheckData {
  items: RecheckItem[];
  links?: RecheckLink[];
  counts: { line: string; total: number; links?: { total: number } };
}

interface Screen {
  c: InboxCtx;
  list: Element;
  line: Element | null;
  status: Element | null;
  linkUrl: string;
  items: Record<string, RecheckItem>;
  links: Record<string, RecheckLink>;
}

const LINK_DONE: Record<string, string> = { keep: '연결을 유지했습니다. 내용이 또 바뀌면 다시 확인 목록에 올립니다.',
  close: '연결을 해제했습니다. AI가 이 연결을 다시 만들지 않습니다.' };

function itemBar(s: Screen, item: RecheckItem, href: string): HTMLDivElement {
  const bar = el('div', { cls: 'f-actions' });
  if (item.open) {
    bar.appendChild(el('a', { cls: 'f-btn', text: '승인 대기 중인 수정 먼저 보기', attrs: { href: addressFor(s.c.urls.page, '', undefined) } }));
  } else {
    const ok = button(actionLabel(s.c.actions, 'recheck'), null, 'f-btn-primary', 'tick');
    ok.setAttribute('data-recheck-ok', '1');
    bar.appendChild(ok);
  }
  bar.appendChild(el('a', { cls: 'f-btn f-btn-minimal', text: '틀린 내용 수정', attrs: { href: href + '#brain-card-propose' } }));
  return bar;
}

function renderRow(s: Screen, item: RecheckItem): HTMLLIElement {
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-recheck' + (item.overdue ? ' is-late' : ''),
                        attrs: { 'data-recheck-key': item.key, 'data-shown-at': Math.round(window.performance.now()) } });
  const href = itemHref(s.c.urls.itemBase, item.key);
  li.appendChild(el('div', { cls: 'f-row f-gap4', children: [typeTag(s.c, item as unknown as InboxCard, null),
    el('a', { cls: 'f-strong', text: item.name, attrs: { href: href } })] }));
  const when = recheckWhen(item) + ', 마지막 확인 ' + (item.checked_at || '없음') + ', ' + item.usage_count + '번 사용됨';
  li.appendChild(el('p', { cls: 'f-small' + (item.overdue ? ' fb-late' : ' f-muted'), text: when }));
  if (item.snippet) li.appendChild(el('p', { cls: 'f-small', text: item.snippet }));
  li.appendChild(itemBar(s, item, href));
  li.appendChild(statusLine('data-recheck-status'));
  return li;
}

function linkId(row: RecheckLink): string {
  return [row.kind, row.from, row.to].join('|');
}

function linkBar(s: Screen, row: RecheckLink): HTMLDivElement {
  const bar = el('div', { cls: 'f-actions' });
  if (row.open) {
    bar.appendChild(el('a', { cls: 'f-btn', text: '승인 대기 중인 수정 먼저 보기', attrs: { href: addressFor(s.c.urls.page, '', undefined) } }));
  } else {
    if (!row.close_only) bar.appendChild(el('button', { cls: 'f-btn f-btn-primary', text: '연결 유지',
                                                        attrs: { type: 'button', 'data-link-answer': 'keep' } }));
    bar.appendChild(el('button', { cls: 'f-btn', text: '연결 해제', attrs: { type: 'button', 'data-link-answer': 'close' } }));
  }
  return bar;
}

/** 연결 줄 — 첫 줄(시작 → 끝 · 연결 이름) · 까닭 줄 · 이을 때 / 지금 글(글이 바뀐 줄만) · 단추. */
function renderLink(s: Screen, row: RecheckLink): HTMLLIElement {
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-recheck',
                        attrs: { 'data-recheck-link': linkId(row), 'data-shown-at': Math.round(window.performance.now()) } });
  li.appendChild(el('div', { cls: 'f-row f-gap4', children: [
    el('a', { cls: 'f-strong', text: row.from_name, attrs: { href: itemHref(s.c.urls.itemBase, row.from) } }),
    el('span', { text: linkInfo(s.c.display, row.kind).out + ': ' + row.to_name })] }));
  li.appendChild(el('p', { cls: 'f-small' + (row.close_only ? ' fb-late' : ''), text: row.line }));
  if (row.then || row.now) {
    li.appendChild(el('p', { cls: 'f-small f-muted', text: '연결 당시 내용: ' + row.then }));
    li.appendChild(el('p', { cls: 'f-small', text: '현재 내용: ' + row.now }));
  }
  li.appendChild(linkBar(s, row));
  li.appendChild(statusLine('data-recheck-status'));
  return li;
}

function setCount(n: number): void {
  setViewCount('recheck', n);
}

function drawRows(s: Screen, data: RecheckData): RecheckLink[] {
  s.items = {};
  s.links = {};
  clear(s.list);
  data.items.forEach(function (item) {
    s.items[item.key] = item;
    s.list.appendChild(renderRow(s, item));
  });
  const rows = data.links || [];
  rows.forEach(function (row) {
    s.links[linkId(row)] = row;
    s.list.appendChild(renderLink(s, row));
  });
  return rows;
}

async function load(s: Screen): Promise<void> {
  setStatus(s.status, '불러오는 중…');
  const res = await getJson<RecheckData>(s.c.urls.recheck);
  if (!res.ok) {
    setStatus(s.status, res.error, 'error');
    return;
  }
  const rows = drawRows(s, res.data);
  if (res.data.counts.links && res.data.counts.links.total && !rows.length) {
    s.list.appendChild(el('li', { cls: 'f-small f-muted', attrs: { 'data-recheck-links-done': '1' },
                                  text: '오늘 확인할 연결은 모두 확인했습니다. 내일 다시 보여 드립니다.' }));
  }
  if (s.line) s.line.textContent = res.data.counts.line;
  setStatus(s.status, '');  // 빈 목록 글은 위 묶음 줄(counts.line)이 이미 말한다
  setCount(res.data.counts.total + rows.length);
}

async function confirmRow(s: Screen, row: Element): Promise<void> {
  const item = s.items[row.getAttribute('data-recheck-key')!];
  const ok = row.querySelector<HTMLButtonElement>('[data-recheck-ok]');
  const rowStatus = row.querySelector('[data-recheck-status]');
  if (!item || !ok) return;
  ok.disabled = true;
  setStatus(rowStatus, '보내는 중…');
  const res = await postJson<{ message: string }>(s.c.urls.recheckConfirm, { key: item.key, version: item.version,
    view_ms: elapsed(Number(row.getAttribute('data-shown-at')), window.performance.now()) });
  settleRow(res, { row, pressed: ok, status: rowStatus }, () => load(s));
}

/** 연결 줄 하나 정하기 — 화면 판이 지금 판과 다르면(다른 사람이 먼저 정함) 알리고 목록을 다시 불러온다. */
async function answerLink(s: Screen, row: Element, answer: string): Promise<void> {
  const link = s.links[row.getAttribute('data-recheck-link')!];
  const buttons = Array.from(row.querySelectorAll<HTMLButtonElement>('[data-link-answer]'));
  const rowStatus = row.querySelector('[data-recheck-status]');
  if (!link || !s.linkUrl) return;
  buttons.forEach(function (b) { b.disabled = true; });
  setStatus(rowStatus, '보내는 중…');
  const res = await postJson<unknown, { code?: string }>(s.linkUrl, { kind: link.kind, from: link.from, to: link.to,
    version: link.version, answer: answer,
    view_ms: elapsed(Number(row.getAttribute('data-shown-at')), window.performance.now()) });
  if (!res.ok) {
    const stale = !!res.data && res.data.code === 'BRAIN_BASE_CHANGED';
    buttons.forEach(function (b) { b.disabled = stale; });
    setStatus(rowStatus, stale ? '그사이 연결이 바뀌었습니다. 목록을 다시 불러옵니다.' : res.error, 'error');
    if (stale) window.setTimeout(() => load(s), 1200);
    return;
  }
  setStatus(rowStatus, LINK_DONE[answer]!);
  row.classList.add('is-done');
  window.setTimeout(() => load(s), 900);
}

function onClick(s: Screen, event: Event): void {
  const target = event.target as Element;
  const answer = target.closest('[data-link-answer]');
  if (answer && s.list.contains(answer)) {
    answerLink(s, answer.closest('[data-recheck-link]')!, answer.getAttribute('data-link-answer')!);
    return;
  }
  const ok = target.closest('[data-recheck-ok]');
  if (!ok || !s.list.contains(ok)) return;
  confirmRow(s, ok.closest('[data-recheck-key]')!);
}

/** '다시 확인' 보기를 켠다. 목록 자리 [data-ds-recheck] 나 읽는 주소가 없으면 아무 일도 하지 않는다. */
export function startRecheck(root: HTMLElement): void {
  const list = root.querySelector('[data-ds-recheck]');
  const c = list && ctx();
  if (!list || !c || !c.urls.recheck) return;
  const s: Screen = { c, list, line: root.querySelector('[data-ds-recheck-line]'),
    status: root.querySelector('[data-ds-recheck-status]'),
    linkUrl: c.root.getAttribute('data-recheck-link-url') || '', items: {}, links: {} };
  list.addEventListener('click', (event) => onClick(s, event));
  load(s);
}
