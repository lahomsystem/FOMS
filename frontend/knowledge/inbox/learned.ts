/**
 * 승인 대기의 'AI 가 배운 것' 보기(?tab=learned — ADMIN 만).
 *
 * 상담에서 배워 승인 없이 바로 넣은 지식을 ADMIN 이 나중에 확인하고 고치거나 지운다. GET /api/brain/learned(아직 안 본 것 먼저 ·
 * 새 것부터), [맞아요] = POST …/<번호>/seen(지식은 그대로) · [고치기] = POST …/<번호>/fix {after: {text}} · [지우기] =
 * POST …/<번호>/undo(새 지식은 지우고, 고친 것은 앞 글로 되돌린다 — 한 번 더 눌러야 지운다).
 * 글은 textContent 만 · 인라인 스타일 없음.
 */

import { clear, el, getJson, postJson, setStatus } from '../shell/dom';
import { itemHref } from '../shell/view';
import { button, ctx, statusLine, typeTag } from './kit';
import type { InboxCard, InboxCtx } from './types';
import { settleRow, setViewCount } from './viewrow';

interface LearnedItem {
  id: number;
  key: string;
  state?: string;
  seen?: boolean;
  kind: string;
  type: string;
  title: string;
  text: string;
  before?: string | null;
  now?: string | null;
  at: string;
  why: string;
  can_fix?: boolean;
  can_undo?: boolean;
}

interface LearnedData {
  items: LearnedItem[];
  counts: { line: string; new: number };
}

interface Screen {
  c: InboxCtx;
  list: Element;
  line: Element | null;
  status: Element | null;
  items: Record<string, LearnedItem>;
}

/** 누른 단추와 그 줄. */
interface Press {
  s: Screen;
  row: Element;
  item: LearnedItem;
  pressed: HTMLButtonElement;
}

const STATE_NOTES: Record<string, string> = { changed: '그 뒤에 다른 사람이 수정한 지식입니다. 현재 내용: ', gone: '지금은 없는 지식입니다.' };

function act(text: string, name: string, cls: string, iconName?: string): HTMLButtonElement {
  const made = button(text, null, cls, iconName);
  made.setAttribute('data-learned-act', name);
  return made;
}

function rowHead(s: Screen, item: LearnedItem, href: string | null): HTMLDivElement {
  const head = el('div', { cls: 'f-row f-gap4', children: [
    el('span', { cls: 'f-tag f-tag-primary', text: item.kind }), typeTag(s.c, item as unknown as InboxCard, null),
    el(href ? 'a' : 'span', { cls: 'f-strong', text: item.title, attrs: { href: href } })] });
  if (item.seen) head.appendChild(el('span', { cls: 'f-tag f-tag-success', text: '확인 완료' }));
  return head;
}

function rowBar(item: LearnedItem, href: string | null): HTMLDivElement {
  const bar = el('div', { cls: 'f-actions', attrs: { 'data-learned-bar': '1' } });
  if (!item.seen) bar.appendChild(act('확인', 'seen', 'f-btn-primary', 'tick'));
  if (item.can_fix) bar.appendChild(act('수정', 'edit', '', 'edit'));
  if (item.can_undo) bar.appendChild(act('삭제', 'undo', 'f-btn-minimal', 'cross'));
  else if (href) bar.appendChild(el('a', { cls: 'f-btn f-btn-minimal', text: '회사 지식에서 보기', attrs: { href: href } }));
  return bar;
}

function renderRow(s: Screen, item: LearnedItem): HTMLLIElement {
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-learned' + (item.seen ? ' is-seen' : ''),
                        attrs: { 'data-learned-id': item.id } });
  const href = item.state === 'gone' ? null : itemHref(s.c.urls.itemBase, item.key);
  li.appendChild(rowHead(s, item, href));
  li.appendChild(el('p', { text: item.text, attrs: { 'data-learned-text': '1' } }));
  if (item.before) li.appendChild(el('p', { cls: 'f-small f-muted', text: '수정 전 내용: ' + item.before }));
  const note = STATE_NOTES[item.state!];
  if (note) li.appendChild(el('p', { cls: 'f-small fb-late', text: note + (item.now || '') }));
  li.appendChild(el('p', { cls: 'f-small f-muted', text: item.at + ' · ' + item.why }));
  li.appendChild(rowBar(item, href));
  li.appendChild(statusLine('data-learned-status'));
  return li;
}

function setCount(n: number): void {
  setViewCount('learned', n);
}

async function load(s: Screen): Promise<void> {
  setStatus(s.status, '불러오는 중…');
  const res = await getJson<LearnedData>(s.c.urls.learned);
  if (!res.ok) {
    setStatus(s.status, res.error, 'error');
    return;
  }
  s.items = {};
  clear(s.list);
  res.data.items.forEach(function (item) {
    s.items[item.id] = item;
    s.list.appendChild(renderRow(s, item));
  });
  if (s.line) s.line.textContent = res.data.counts.line;
  setStatus(s.status, '');
  setCount(res.data.counts.new);
}

/** [고치기] — 줄 안에 글 칸을 연다(지금 글을 채워서). */
function openEditor(row: Element, item: LearnedItem): void {
  if (row.querySelector('[data-learned-editor]')) return;
  const area = el('textarea', { cls: 'f-input', attrs: { rows: '4', maxlength: '2000', 'aria-label': '수정할 내용' } });
  area.value = item.now || item.text;
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-learned-editor': '1' }, children: [area,
    el('div', { cls: 'f-actions', children: [act('수정 반영', 'fix', 'f-btn-primary', 'tick'), act('취소', 'cancel', 'f-btn-minimal')] })] });
  row.insertBefore(box, row.querySelector('[data-learned-status]'));
  area.focus();
}

async function send(press: Press, path: string, body: object): Promise<void> {
  const { s, row, item, pressed } = press;
  const rowStatus = row.querySelector('[data-learned-status]');
  pressed.disabled = true;
  setStatus(rowStatus, '보내는 중…');
  const res = await postJson<{ message: string }>(s.c.urls.learned + '/' + item.id + '/' + path, body || {});
  settleRow(res, { row, pressed, status: rowStatus }, () => load(s));
}

function sendFix(press: Press, editor: Element | null): void {
  const text = editor ? editor.querySelector('textarea')!.value.trim() : '';
  if (!text) return void setStatus(press.row.querySelector('[data-learned-status]'), '수정할 내용을 적어 주세요.', 'error');
  return void send(press, 'fix', { after: { text: text } });
}

/** 지우기 첫 누름 — 한 번 더 눌러야 지운다. */
function armUndo(pressed: HTMLButtonElement): void {
  pressed.setAttribute('data-learned-act', 'undo-sure');
  pressed.lastChild!.textContent = '정말 삭제할까요? 한 번 더 누르면 삭제됩니다.';
  pressed.disabled = true;  // 빠르게 두 번 눌러 확인 없이 지워지지 않게
  window.setTimeout(function () { pressed.disabled = false; }, 700);
}

function onClick(s: Screen, event: Event): void {
  const pressed = (event.target as Element).closest<HTMLButtonElement>('[data-learned-act]');
  const row = pressed && pressed.closest('[data-learned-id]');
  const item = row && s.items[row.getAttribute('data-learned-id')!];
  if (!item || !s.list.contains(pressed)) return;
  const press: Press = { s, row: row!, item, pressed: pressed! };
  const name = pressed!.getAttribute('data-learned-act');
  const editor = row!.querySelector('[data-learned-editor]');
  if (name === 'seen') return void send(press, 'seen', {});
  if (name === 'edit') return void openEditor(row!, item);
  if (name === 'cancel') return void (editor && editor.remove());
  if (name === 'fix') return void sendFix(press, editor);
  if (name === 'undo') return void armUndo(pressed!);
  if (name === 'undo-sure') send(press, 'undo', {});
}

/** 'AI 가 배운 것' 보기를 켠다. 목록 자리 [data-ds-learned] 나 읽는 주소가 없으면 아무 일도 하지 않는다. */
export function startLearned(root: HTMLElement): void {
  const list = root.querySelector('[data-ds-learned]');
  const c = list && ctx();
  if (!list || !c || !c.urls.learned) return;
  const s: Screen = { c, list, line: root.querySelector('[data-ds-learned-line]'),
    status: root.querySelector('[data-ds-learned-status]'), items: {} };
  list.addEventListener('click', (event) => onClick(s, event));
  load(s);
}
