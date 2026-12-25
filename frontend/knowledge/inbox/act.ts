/**
 * 승인 대기의 결정 보내기.
 * POST /api/brain/proposals/<번호>/apply · reject · bulk-apply(fetch 는 shell/dom 한 곳 — try/catch + data.success).
 *
 * - 승인: 기준 판 · 카드를 본 시간(clock — 잰 값이 있을 때만) · 확인 글을 같이 보낸다(서버가 다시 본다 — 결정한 사람은 서버가
 *   로그인 사용자로만 정한다). 확인 칸을 안 눌렀으면 보내지 않는다.
 * - 고쳐서 승인: 누르면 고칠 칸이 열리고 단추가 '수정 닫기'로 바뀐다(다시 누르면 닫힘).
 * - 거절: 거절 칸을 열고, 까닭 칩 하나를 고르고(눌림 표시만) 한 줄을 적어 [거절 보내기](연결 카드는 한 줄만 · 코드 other).
 *   바로 뒤 undo 가 [되돌리기]를 보인다. 나중에 · PC에서 처리: 이 화면에서만 접는다(서버 쓰기 없음).
 * - 고르기(linkpick): POST …/<번호>/pick — 다른 곳을 고른 뒤에도 [되돌리기](같이 넣은 연결을 뺀다). 다시 보기 '틀려요 — 빼기'는
 *   거절 칸과 같은 한 줄(꼭 적는다).
 * - 표: 체크한 줄만, 확인 창 한 번 뒤 — 안 고친 줄은 50개씩 한꺼번에, 이름을 고친 줄은 하나씩 '고쳐서 승인'. 표가 보인 시간을
 *   줄 수로 나눠 보낸다.
 * - 간단한 제안 모두 승인: 확인 창 한 번 뒤 한꺼번에.
 * 오류 글은 서버가 정한 말 그대로 그 제안 줄에 적는다.
 */

import { postJson, setStatus } from '../shell/dom';
import { applyBody, type Edits } from '../shell/review-view';
import * as ask from './ask';
import { pickChip, rejectReady } from './ask-reject';
import { editsOf, syncGate } from './card';
import { done as clockDone, ms as clockMs } from './clock';
import { bodyOf } from './linkpick';
import { RECHECK } from './kit';
import { collect, prefField, type Collected } from './table';
import type { InboxChange, InboxHooks } from './types';
import { offer, type UndoInfo } from './undo';
import { confirmTableText, doneText } from './view';

/** 화면 본체가 주는 것 — 번호는 data-* 글 그대로 넘긴다. */
export interface ActDeps extends Omit<InboxHooks, 'findView' | 'defer'> {
  findView(changeId: number | string): InboxChange | null | undefined;
  defer(cardId: number | string): void;
}

interface Sent {
  message?: string;
  added?: number | null;
}

interface Applied {
  applied: unknown[];
  failed?: unknown[];
}

/** 보낸 뒤 되돌리기 — 서버 답을 봐야 알면 함수. */
type Undo = UndoInfo | ((data: Sent) => UndoInfo | null) | null;

interface Tally {
  done: number;
  failed: number;
}

function propStatus(box: Element, text: string | null, kind?: string): void {
  setStatus(box.querySelector('[data-ds-prop-status]'), text, kind);
}

function busy(box: Element, on: boolean): void {
  Array.from(box.querySelectorAll<HTMLButtonElement>('[data-ds-act]')).forEach(function (b) { b.disabled = on; });
  if (!on) syncGate(box);  // 확인이 필요한 카드는 체크 전까지 [승인] 잠금
}

async function send(deps: ActDeps, box: Element, url: string, body: object, undo: Undo): Promise<void> {
  busy(box, true);
  propStatus(box, '보내는 중…');
  const res = await postJson<Sent>(url, body);
  if (!res.ok) {
    busy(box, false);
    propStatus(box, res.error, 'error');
    return;
  }
  clockDone(box.getAttribute('data-change-id')!);  // 정한 카드는 더 세지 않는다
  propStatus(box, (res.data && res.data.message) || '처리했습니다.');
  await deps.reload();
  const info = typeof undo === 'function' ? undo(res.data || {}) : undo;
  if (info) offer(info);
}

/** 이 카드를 본 시간(밀리초 — 못 쟀으면 0, 보내는 쪽이 싣지 않는다). */
function viewMs(box: Element): number {
  return clockMs(box.getAttribute('data-change-id')!);
}

function titleOf(box: Element): string {
  const head = (box.closest('[data-card-id]') || box).querySelector('.f-strong');
  return head ? head.textContent! : '';
}

/** [거절 보내기] — 연결 카드는 코드 other, 다시 보기 카드는 빼기(pick drop). */
function sendReject(deps: ActDeps, box: Element, prop: InboxChange, pressed: Element): void {
  const rbox = pressed.closest('[data-ds-reject-box]');
  if (!rejectReady(rbox)) { propStatus(box, '거절 사유를 고르고 한 줄로 적어 주세요.', 'error'); return; }
  const note = rbox!.querySelector<HTMLInputElement>('[data-ds-reject-note]')!.value.trim();
  const url = deps.urls.proposals + '/' + prop.id;
  if (prop.action === RECHECK) {
    void send(deps, box, url + '/pick', bodyOf(prop, 'drop', { note: note, viewMs: viewMs(box) }), null);
    return;
  }
  const chip = rbox!.querySelector('[data-reject-code][aria-pressed="true"]');
  const body: { code: string; note: string; view_ms?: number } = { code: chip ? chip.getAttribute('data-reject-code')! : 'other', note: note };
  const ms = viewMs(box);
  if (ms >= 1) body.view_ms = ms;
  void send(deps, box, url + '/reject', body, { id: prop.id, title: titleOf(box) });
}

/** ⑥ 고르기 단추 — 다른 곳을 골랐으면 되돌리기에 같이 넣은 연결 번호를 넘긴다. */
function sendPick(deps: ActDeps, box: Element, prop: InboxChange, pressed: Element): void {
  const pick = pressed.getAttribute('data-pick')!;
  const when = box.querySelector<HTMLInputElement>('[data-ds-pick-when]');
  const body = bodyOf(prop, pick, { to: pressed.getAttribute('data-pick-to'), viewMs: viewMs(box),
                                    when: pick === 'both' && when ? when.value.trim() : '' });
  const title = titleOf(box);
  void send(deps, box, deps.urls.proposals + '/' + prop.id + '/pick', body, pick === 'other' && prop.action !== RECHECK
    ? function (data: Sent) { return { id: prop.id, link: data.added, title: title }; } : null);
}

function confirmed(box: Element): boolean {
  const input = box.querySelector<HTMLInputElement>('[data-ds-confirm]');
  if (!input) return !!box.querySelector('[data-ds-ask-yes]');  // 질문 카드는 확인란이 없다 — [예] 를 누른 것이 확인
  return !!input.checked;
}

function apply(deps: ActDeps, box: Element, prop: InboxChange, edits: Edits | null): void {
  if (prop.confirm && !confirmed(box)) {
    propStatus(box, '중요한 값이 바뀌는 제안입니다. 바뀌는 값을 확인하고 확인란에 체크해 주세요.', 'error');
    return;
  }
  const body = applyBody(prop, { viewMs: viewMs(box), confirmed: confirmed(box), edits: edits });
  const owner = prop.merge || prop.bundle;  // 합치기 · 묶음 · 결정 기록 — 바로 뒤 [되돌리기](그 카드 되돌리기 주소)
  const undo = owner ? { id: prop.id, title: titleOf(box), merge: !!prop.merge, bundle: !!prop.bundle } : null;
  void send(deps, box, deps.urls.proposals + '/' + prop.id + '/apply', body, undo);
}

/** [수정 후 승인] — 자세히 보기 표의 바뀔 글 칸을 그 자리에서 입력 칸으로 열고 닫는다. */
function toggleEdit(box: Element, start: Element): void {
  const table = box.querySelector('[data-ds-side]');
  if (!table) return;
  const open = !start.hasAttribute('data-ds-editing');
  if (!start.hasAttribute('data-ds-label')) start.setAttribute('data-ds-label', start.textContent!);
  const drawer = table.closest('details');
  if (open && drawer) drawer.open = true;
  showEdit(table, open);
  start.removeChild(start.childNodes[start.childNodes.length - 1]!);  // 아이콘은 두고 글만 바꾼다
  start.appendChild(document.createTextNode(open ? '수정 닫기' : start.getAttribute('data-ds-label')!));
  start.setAttribute('aria-expanded', open ? 'true' : 'false');
  if (open) start.setAttribute('data-ds-editing', '1'); else start.removeAttribute('data-ds-editing');
  const first = open ? table.querySelector<HTMLInputElement>('[data-ds-edit]') : null;
  if (first) first.focus();
}

function showEdit(table: Element, open: boolean): void {
  Array.from(table.querySelectorAll<HTMLElement>('[data-ds-edit]')).forEach(function (input) { input.hidden = !open; });
  Array.from(table.querySelectorAll<HTMLElement>('[data-ds-side-view]')).forEach(function (view) {
    view.hidden = open && !!(view.parentNode as Element).querySelector('[data-ds-edit]');
  });
  Array.from(table.querySelectorAll<HTMLElement>('[data-ds-extra]')).forEach(function (row) { row.hidden = !open; });
}

/** 거절 칸 · '둘 다' 칸을 열고 닫는다. */
function togglePanel(box: Element, pressed: Element, selector: string): void {
  const open = box.querySelector<HTMLElement>(selector);
  if (open) open.hidden = !open.hidden;
  pressed.setAttribute('aria-expanded', open && !open.hidden ? 'true' : 'false');
  const field = open && !open.hidden ? open.querySelector('input') : null;
  if (field) field.focus();
}

function defer(deps: ActDeps, pressed: Element): void {
  const card = pressed.closest('[data-card-id]');
  if (card) deps.defer(card.getAttribute('data-card-id')!);
}

type Act = (deps: ActDeps, box: Element, prop: InboxChange, pressed: Element) => void;

/** 누른 단추(data-ds-act)마다 하는 일. */
const ACTS = new Map<string, Act>([
  ['apply', function (deps, box, prop) { apply(deps, box, prop, editsOf(box, prop)); }],
  ['edit', function (_deps, box, _prop, pressed) { toggleEdit(box, pressed); }],
  ['reject', function (_deps, box, _prop, pressed) { togglePanel(box, pressed, '[data-ds-reject-box]'); }],
  ['pick-both', function (_deps, box, _prop, pressed) { togglePanel(box, pressed, '[data-ds-pick-both-box]'); }],
  ['reject-code', function (_deps, _box, _prop, pressed) { pickChip(pressed); }],
  ['reject-send', sendReject],
  ['pick', sendPick],
  ['later', function (deps, _box, _prop, pressed) { defer(deps, pressed); }],
]);

/** 표의 안 고친 줄 — 50개씩 한꺼번에. */
async function sendIds(deps: ActDeps, pick: Collected, spent: number, total: number, tally: Tally): Promise<void> {
  for (let i = 0; i < pick.ids.length; i += 50) {
    const part = pick.ids.slice(i, i + 50);
    const share = Math.round(spent * part.length / total);  // 서버가 줄 수로 다시 나눈다(줄마다 ms_share)
    const res = await postJson<Applied>(deps.urls.bulk, share >= 1 ? { ids: part, view_ms: share } : { ids: part });
    if (!res.ok) { tally.failed += part.length; continue; }
    tally.done += res.data.applied.length;
    tally.failed += (res.data.failed || []).length;
  }
}

/** 표의 이름을 고친 줄 — 하나씩 '고쳐서 승인'. */
async function sendNames(deps: ActDeps, pick: Collected, spent: number, total: number, tally: Tally): Promise<void> {
  for (let j = 0; j < pick.edits.length; j += 1) {
    const view = deps.findView(pick.edits[j]!.id);
    const edits: Edits = {};
    edits[prefField] = pick.edits[j]!.name;
    const one = view && await postJson(deps.urls.proposals + '/' + view.id + '/apply',
                                       applyBody(view, { viewMs: spent / total, confirmed: true, edits: edits }));
    if (one && one.ok) tally.done += 1; else tally.failed += 1;
  }
}

/** 표의 체크한 줄 승인. */
async function applyTable(deps: ActDeps, pressed: HTMLButtonElement): Promise<void> {
  const list = pressed.closest('[data-ds-inbox-cards]') || deps.root;
  const tableStatus = list.querySelector('[data-ds-table-status]');
  const pick = collect(list);
  if (!pick.ids.length && !pick.edits.length) { setStatus(tableStatus, '체크한 항목이 없습니다.', 'error'); return; }
  const total = pick.ids.length + pick.edits.length;
  if (!confirm(confirmTableText(total))) return;  // 취소면 안 보낸다
  const spent = clockMs('table:' + pressed.getAttribute('data-ds-table-apply'));  // 표가 보인 시간
  pressed.disabled = true;
  setStatus(tableStatus, '승인하는 중…');
  const tally: Tally = { done: 0, failed: 0 };
  await sendIds(deps, pick, spent, total, tally);
  await sendNames(deps, pick, spent, total, tally);
  await deps.reload();
  deps.status(doneText(tally.done, tally.failed), tally.failed ? 'error' : undefined);
}

/** 간단한 제안 모두 승인 — 확인 창 한 번 뒤. */
async function bulk(deps: ActDeps, pressed: HTMLButtonElement, ids: number[]): Promise<void> {
  if (!ids.length || !confirm('간단한 제안 ' + ids.length + '건을 한 번에 승인할까요?')) return;
  pressed.disabled = true;
  const res = await postJson<Applied>(deps.urls.bulk, { ids: ids });
  pressed.disabled = false;
  if (!res.ok) {
    deps.status(res.error!, 'error');
    return;
  }
  await deps.reload();
  deps.status(doneText(res.data.applied.length, (res.data.failed || []).length));
}

/** deps 로 화면 본체와 잇는다. 돌려주는 것: { onAct, applyTable, bulk }. */
export function create(deps: ActDeps) {
  const asker = ask.create(deps, {  // 질문 카드(되묻기 · 까닭 문장 · 모르겠음)
    sendReject: function (box, prop, pressed) { sendReject(deps, box, prop, pressed); },
    propStatus: propStatus,
  });
  function onAct(pressed: HTMLElement): void {
    const box = pressed.closest<HTMLElement>('[data-change-id]');
    const prop = box && deps.findView(box.getAttribute('data-change-id')!);
    if (!box || !prop) return;
    const act = pressed.getAttribute('data-ds-act')!;
    if (asker.onAct(act, pressed, box, prop)) return;
    const run = ACTS.get(act);
    if (run) run(deps, box, prop, pressed);
  }
  return {
    onAct: onAct,
    applyTable: function (pressed: HTMLButtonElement) { return applyTable(deps, pressed); },
    bulk: function (pressed: HTMLButtonElement, ids: number[]) { return bulk(deps, pressed, ids); },
  };
}
