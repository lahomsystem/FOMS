/**
 * 승인 대기의 묶음 카드. 서버가 `data.groups` 로 내려 준 묶음(같은 끝 · 같은 시작의 규칙 잇기, 같은 값 표시 연결)을
 * 그 묶음의 맨 앞 카드로 그린다.
 *
 * - 카드 하나: 서버 질문 · 줄마다 이름과 글 앞머리 · [예, 모두 맞습니다] [아니요, 틀린 것이 있습니다] [모르겠음].
 * - 아니요를 누르면 줄마다 '틀림'을 표시하고 [표시한 것만 빼고 저장]. 표시가 하나도 없으면 저장하지 않고 안내만 한다.
 * - 모르겠음은 묶음 안 카드마다 서버에 남기고 목록을 다시 읽는다(서버는 모르겠음 카드를 묶지 않아 낱장 맨 뒤로 간다).
 * - 저장 뒤 승인한 줄이 있으면 방금 정한 줄에 [묶음 되돌리기]를 놓는다.
 * - 본 시간은 묶음 카드가 처음 그려진 때부터 센다.
 * - 목록 꾸러미에는 묶음마다 '자리표 카드' 하나를 맨 앞에 넣어 수 · 묶음 줄 · 폰 나누기가 그대로 돌게 한다.
 */

import { el, postJson, setStatus as showStatus } from '../shell/dom';
import { button, ctx } from './kit';
import type { Group, InboxCard, InboxData } from './types';
import { offer } from './undo';

type GroupRow = Group['rows'][number];

/** 묶음 저장의 답. */
interface Saved {
  message?: string;
  failed?: unknown[];
  applied?: { id: number }[];
  group?: string | null;
}

const known: Record<string, Group> = {};  // 묶음 번호 → 묶음
const shown: Record<string, number> = {};  // 묶음 번호 → 처음 그린 시각(ms)
const busy: Record<string, boolean> = {};
let reload: (() => Promise<unknown>) | null = null;

function now(): number {
  return window.performance && window.performance.now ? window.performance.now() : Date.now();
}

/** 묶음 → 자리표 카드(수 · 묶음 줄 · 폰 나누기용). 같은 값 표시 연결은 표시 묶음, 그 밖은 규칙 잇기 묶음. */
function stubOf(group: Group): InboxCard {
  known[group.id] = group;
  return { id: group.id, group: group, bin: group.kind === 'copy_in' ? 'mark' : 'rules', type: '', title: group.question,
           name: group.question, attached: [], main: { id: -1, bulk_ok: false, link: { kind: group.kind } } } as unknown as InboxCard;
}

/** 목록 꾸러미 맨 앞에 묶음 자리표 카드를 넣는다(묶음에 든 카드는 서버가 이미 뺐다). */
export function merge(data: InboxData | null | undefined): void {
  if (!data) return;
  data.cards = (data.groups || []).map(stubOf).concat(data.cards || []);
}

function setStatus(card: Element, text: string, kind?: string): void {
  showStatus(card.querySelector('[data-ds-group-status]'), text, kind);
}

/** 이름 없음 줄 — 시작 글 머리 · 끝 글 머리를 위아래로 나란히(상대 이름이 글에 없어 두 글을 보고 판단한다). */
function pairOf(item: GroupRow): HTMLDivElement {
  function line(label: string, text: string | undefined): HTMLParagraphElement {
    return el('p', { cls: 'f-small fb-group-pair-line', children: [
      el('span', { cls: 'f-muted fb-group-pair-tag', text: label }), el('span', { text: text || '(글 없음)' })] });
  }
  return el('div', { cls: 'f-col f-gap4 fb-group-pair', children: [line('시작 글', item.front_from), line('끝 글', item.front_to)] });
}

function row(item: GroupRow): HTMLLIElement {
  const wrong = button('틀림', null, 'f-btn-small f-btn-minimal', null);
  wrong.setAttribute('data-ds-group-wrong', String(item.id));
  wrong.setAttribute('aria-pressed', 'false');
  wrong.hidden = true;
  const pair = item.front_from !== undefined || item.front_to !== undefined;
  const cells: HTMLElement[] = [
    el('span', { cls: 'f-small f-muted f-num', text: String(item.n) }),
    el('span', { cls: 'f-strong f-ellipsis', text: item.name || '' })];
  if (!pair) cells.push(el('span', { cls: 'f-small f-muted f-ellipsis', text: item.front || '' }));
  cells.push(wrong);
  if (pair) cells.push(pairOf(item));
  return el('li', { cls: 'f-row-nw fb-group-row' + (pair ? ' fb-group-row-pair' : ''), children: cells });
}

/** 단추 하나 — data-ds-group-act 를 단다. */
function groupButton(text: string, act: string, cls: string | undefined, iconName: string | null): HTMLButtonElement {
  const node = button(text, null, cls, iconName);
  node.setAttribute('data-ds-group-act', act);
  return node;
}

function actions(): HTMLDivElement {
  const yes = groupButton('예, 모두 맞습니다', 'yes', 'f-btn-primary', 'tick');
  const no = groupButton('아니요, 틀린 것이 있습니다', 'no', undefined, null);
  const unsureButton = groupButton('모르겠음', 'unsure', 'f-btn-minimal', null);
  const saveButton = groupButton('표시한 것만 빼고 저장', 'save', 'f-btn-primary', 'tick');
  const back = groupButton('돌아가기', 'back', 'f-btn-minimal', null);
  saveButton.hidden = back.hidden = true;
  return el('div', { cls: 'f-actions fb-ask-row', children: [yes, no, unsureButton, saveButton, back] });
}

function statusRow(): HTMLParagraphElement {
  return el('p', { cls: 'fb-status', attrs: { role: 'status', 'aria-live': 'polite', 'data-ds-group-status': '1' } });
}

/** 묶음 카드 하나 — li[data-ds-group]. */
export function build(card: InboxCard): HTMLLIElement {
  const group = card.group!;
  known[group.id] = group;
  if (!shown[group.id]) shown[group.id] = now();
  const list = el('ul', { cls: 'f-col f-gap4 fb-group-rows' });
  (group.rows || []).forEach(function (item) { list.appendChild(row(item)); });
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-icard fb-group', attrs: { 'data-card-id': group.id, 'data-ds-group': group.id } });
  li.appendChild(el('p', { cls: 'f-strong fb-ask-q', text: group.question || '' }));
  li.appendChild(list);
  li.appendChild(actions());
  li.appendChild(statusRow());
  return li;
}

/** 표 묶음(PC) — 묶음 카드는 표 위(접은 것은 보류 칸)에 놓고, 표에 남을 카드만 돌려준다. */
export function place(list: Node, later: Node | null | undefined, cards: InboxCard[] | null | undefined,
                      deferred: Record<string, unknown> | null | undefined): InboxCard[] {
  const rest: InboxCard[] = [];
  (cards || []).forEach(function (card) {
    if (!card.group) { rest.push(card); return; }
    const node = build(card);
    if ((deferred || {})[card.id] && later) later.appendChild(node); else list.appendChild(node);
  });
  return rest;
}

/** 폰 — 묶음은 폰에서 승인하지 않는다('PC에서 처리할 항목' 칸에 안내 · [PC에서 보기] 안내 단추 · [모르겠음]). */
export function stub(card: InboxCard): HTMLLIElement {
  const group = card.group!;
  const li = el('li', { cls: 'f-card f-card-e1 f-col fb-phone-card', attrs: { 'data-card-id': card.id, 'data-ds-group-phone': card.id } });
  li.appendChild(el('p', { cls: 'f-strong', text: group.question || '' }));
  li.appendChild(el('p', { cls: 'f-help', text: '같은 종류의 제안 ' + group.count + '건을 한 번에 확인하는 묶음입니다. PC에서 처리해 주세요.' }));
  const pc = groupButton('PC에서 보기', 'pc', 'f-btn-small', null);
  const unsureButton = groupButton('모르겠음', 'unsure', 'f-btn-small f-btn-minimal', null);
  li.appendChild(el('div', { cls: 'f-actions fb-ask-row', children: [pc, unsureButton] }));
  li.appendChild(statusRow());
  return li;
}

function mode(card: Element, wrong: boolean): void {
  Array.from(card.querySelectorAll<HTMLButtonElement>('[data-ds-group-act]')).forEach(function (b) {
    const act = b.getAttribute('data-ds-group-act');
    b.hidden = wrong ? !(act === 'save' || act === 'back') : (act === 'save' || act === 'back');
  });
  Array.from(card.querySelectorAll<HTMLButtonElement>('[data-ds-group-wrong]')).forEach(function (b) {
    b.hidden = !wrong;
    b.setAttribute('aria-pressed', 'false');
  });
  setStatus(card, wrong ? '틀린 줄에 「틀림」을 눌러 표시한 뒤 저장해 주세요.' : '');
}

function wrongIds(card: Element): number[] {
  return Array.from(card.querySelectorAll('[data-ds-group-wrong][aria-pressed="true"]'))
    .map(function (b) { return Number(b.getAttribute('data-ds-group-wrong')); });
}

function idOf(card: Element): string {
  return (card.getAttribute('data-ds-group') || card.getAttribute('data-ds-group-phone'))!;
}

function disable(buttons: HTMLButtonElement[], off: boolean): void {
  buttons.forEach(function (b) { b.disabled = off; });
}

/** 보내는 동안 카드 단추를 잠그고 알림 줄에 적는다. */
function hold(card: Element, id: string, words: string): HTMLButtonElement[] {
  busy[id] = true;
  const buttons = Array.from(card.querySelectorAll('button'));
  disable(buttons, true);
  setStatus(card, words);
  return buttons;
}

/** [모르겠음] — 묶음 안 카드마다 서버에 남기고 목록을 다시 읽는다(브라우저에만 남기지 않는다). 하나라도 막히면 거기서 멈추고 알린다. */
async function unsure(card: Element): Promise<void> {
  const id = idOf(card);
  const group = known[id];
  const c = ctx();
  if (!group || !c || busy[id]) return;
  const buttons = hold(card, id, '모르겠음으로 남기는 중…');
  for (const proposal of group.ids) {
    const res = await postJson(c.urls.proposals + '/' + proposal + '/unsure', {});
    if (!res.ok) {
      busy[id] = false;
      disable(buttons, false);
      setStatus(card, res.error, 'error');
      return;
    }
  }
  busy[id] = false;
  if (reload) await reload();
}

/** 저장한 결과를 화면 위 알림 줄에 남기고, 승인한 줄이 있으면 [묶음 되돌리기]를 놓는다. */
async function report(data: Saved, group: Group): Promise<void> {
  const failed = (data.failed || []).length;
  const text = (data.message || '저장했습니다.') + (failed ? ' 저장하지 못한 것이 ' + failed + '건 있습니다.' : '');
  if (reload) await reload();
  showStatus(document.querySelector('[data-ds-inbox-status]'), text, failed ? 'error' : '');
  const first = (data.applied || [])[0];  // 거절만 한 묶음은 줄마다 되돌린다
  if (first && data.group) offer({ id: first.id, group: data.group, title: group.label || '' });
}

/** 저장 — 보낸 뒤 목록을 다시 읽고 결과를 알린다. */
async function save(card: Element, wrong: number[]): Promise<void> {
  const id = card.getAttribute('data-ds-group')!;
  const group = known[id];
  const c = ctx();
  if (!group || !c || busy[id]) return;
  const buttons = hold(card, id, '저장하는 중…');
  const body: { ids: number[]; wrong: number[]; seen_ms?: number } = { ids: group.ids, wrong: wrong };
  const ms = Math.round(now() - (shown[id] || now()));
  if (ms > 0) body.seen_ms = ms;  // 0 은 '못 잼' — 싣지 않는다
  const res = await postJson<Saved>(c.urls.proposals + '/group', body);
  busy[id] = false;
  if (!res.ok) {
    disable(buttons, false);
    setStatus(card, res.error, 'error');
    return;
  }
  await report(res.data || {}, group);
}

/** 표시 없이 저장하면 전부 승인돼 버리므로 틀린 줄이 있을 때만 보낸다. */
function saveMarked(card: Element): void {
  const marked = wrongIds(card);
  if (!marked.length) setStatus(card, '틀린 줄을 하나 이상 눌러 주세요.', 'error');
  else void save(card, marked);
}

function run(card: Element, act: string): void {
  if (act === 'yes') void save(card, []);
  else if (act === 'save') saveMarked(card);
  else if (act === 'pc') setStatus(card, '이 묶음은 PC 화면의 승인 대기에서 확인해 주세요.');
  else if (act === 'no' || act === 'back') mode(card, act === 'no');
  else if (act === 'unsure') void unsure(card);
}

function onClick(event: Event): void {
  const target = event.target as Element | null;
  const pressed = target && target.closest ? target.closest('[data-ds-group-act], [data-ds-group-wrong]') : null;
  const card = pressed && pressed.closest('[data-ds-group], [data-ds-group-phone]');
  if (!pressed || !card) return;
  const act = pressed.getAttribute('data-ds-group-act');
  if (!act) { pressed.setAttribute('aria-pressed', pressed.getAttribute('aria-pressed') === 'true' ? 'false' : 'true'); return; }
  run(card, act);
}

/** 묶음 카드 단추를 받기 시작한다. `again` 은 목록 다시 읽기. */
export function startGroup(again: () => Promise<unknown>): void {
  reload = again;
  (document.body || document).addEventListener('click', onClick);
}
