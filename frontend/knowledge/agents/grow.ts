/**
 * 'AI 시험' 칸의 '고친 답 시험 문제' 확인([data-ds-evals-grow] — ADMIN 에게만 있다).
 *
 * - 직원을 그릴 때마다 나는 document 'ds:agents-detail' 이벤트({key})를 듣는다. 상담 AI(cs)면 GET data-grow-url 로 '시험에
 *   넣을지 물어볼 고친 답'과 '이미 넣은 문제'를 읽는다. 다른 직원이면 자리를 숨긴다.
 * - 물어볼 줄: 손님 글 · AI 초안 · 직원 답 세 덩어리 + 'AI 판정' 한 줄 + [시험에 넣기] [넣지 않기].
 *   POST data-grow-url {id, action: approve | reject} → 그 줄을 걷고 한 줄 수를 고친다. 이미 처리했거나 가득 찬 때(409)는
 *   서버 글을 빨간 줄로 보이고 목록을 다시 읽는다.
 * - 넣은 문제는 접어 둔다('넣은 문제 N개 보기'). 펼친 줄은 같은 모양에 [빼기] 하나(action: remove).
 */

import { clear, el, postJson } from '../shell/dom';
import { block, button, readLatest, setDisabled, watchCs } from './marks';
import type { ActionButton, GrowItem, GrowView } from './types';

/** AI 판정 코드 한 개의 말. 사진 답은 따로 문장 전체를 쓴다. */
const VERDICT: Record<string, string> = {
  pass: '통과',
  fail_conflict: '사실이 틀림',
  fail_promise: '없는 약속',
  fail_unanswered: '답을 빠뜨림'
};
const PHOTO_TEXT = '직원 답이 사진이라 글만으로는 판단할 수 없습니다';
const OTHER_TEXT = '규칙에 걸림';
const state = { key: '', busy: false, seq: 0, cap: 0 };

function root(): HTMLElement | null { return document.querySelector<HTMLElement>('[data-ds-evals-grow]'); }

function part(name: string): HTMLElement | null {
  const box = root();
  return box ? box.querySelector<HTMLElement>('[data-ds-evals-grow-' + name + ']') : null;
}

/** 코드 하나 → 말(모르는 코드는 '규칙에 걸림'). */
function word(code: string): string { return Object.prototype.hasOwnProperty.call(VERDICT, code) ? VERDICT[code]! : OTHER_TEXT; }

/** 'a,b' 꼴 코드 → 'AI 판정: …' 한 줄 글. 코드가 비면 빈 글(줄을 그리지 않는다). */
export function verdictText(code: string | null | undefined): string {
  const parts = String(code || '').split(',').map(function (one) { return one.trim(); }).filter(Boolean);
  if (!parts.length) return '';
  if (parts.indexOf('photo') >= 0) return 'AI 판정: ' + PHOTO_TEXT;
  if (parts.length === 1) return 'AI 판정: ' + word(parts[0]!);
  if (parts[0] === parts[1]) return 'AI 판정: 두 번 다 ' + word(parts[0]!);
  return 'AI 판정: 한 번은 ' + word(parts[0]!) + ', 한 번은 ' + word(parts[1]!);
}

/** 맨 위 한 줄 수 — 오류 글이 오면 그 글(빨강). */
function paintCount(errorText?: string): void {
  const node = part('count');
  const list = part('list');
  if (!node || !list) return;
  const shown = list.children.length;
  node.textContent = errorText || (shown ? '시험에 넣을지 물어볼 고친 답 ' + shown + '건' : '지금은 물어볼 고친 답이 없습니다.');
  node.classList.toggle('is-error', Boolean(errorText));
  list.hidden = !shown;
}

/** 접힌 칸 — 넣은 문제 수 · 빈 칸이면 숨김. */
function paintAdded(): void {
  const box = part('added');
  const list = part('added-list');
  const title = part('added-title');
  if (!box || !list || !title) return;
  const count = list.children.length;
  title.textContent = '넣은 문제 ' + count + '개 보기' + (state.cap ? ' (최대 ' + state.cap + '개)' : '');
  box.hidden = !count;
}

/** 누른 일 하나 보내기 — 되면 목록을 서버 답 그대로 다시 읽는다(수 · 넣은 문제가 함께 맞는다). 안 되면 서버 글을 빨간 줄로. */
async function send(li: Element, item: GrowItem, action: ActionButton['action']): Promise<void> {
  const box = root();
  if (!box || state.busy) return;
  state.busy = true;
  setDisabled(li, true);
  const res = await postJson<unknown, { code?: string }>(box.getAttribute('data-grow-url')!, { id: item.id, action: action });
  state.busy = false;
  if (res.ok) {
    await load();
    return;
  }
  const conflict = res.data && /^EVAL_GROW_GONE$|^EVAL_ADDED_FULL$/.test(res.data.code || '');
  const message = res.error || '저장하지 못했습니다.';
  if (conflict) await load();
  else setDisabled(li, false);
  paintCount(message);
}

/** 줄 하나 — 손님 글 · AI 초안 · 직원 답 · AI 판정 한 줄 · 단추. */
function row(item: GrowItem, buttons: ActionButton[]): HTMLLIElement {
  const li = el('li', { cls: 'f-col fb-evals-mark', attrs: { 'data-ds-evals-grow-item': String(item.id) } });
  li.appendChild(block('고객 문의', item.question));
  li.appendChild(block('AI 초안', item.draft));
  li.appendChild(block('직원 답변', item.staff));
  const verdict = verdictText(item.code);
  if (verdict) li.appendChild(el('p', { cls: 'f-small fb-evals-grow-verdict', text: verdict }));
  const acts = el('div', { cls: 'fb-evals-mark-acts' });
  buttons.forEach(function (spec) {
    acts.appendChild(button(spec.label, spec.cls, function () { send(li, item, spec.action); }));
  });
  li.appendChild(acts);
  return li;
}

function fill(list: Element, items: GrowItem[] | undefined, buttons: ActionButton[]): void {
  clear(list);
  (items || []).forEach(function (item) { list.appendChild(row(item, buttons)); });
}

/** GET data-grow-url → 두 목록을 새로 그린다. */
async function load(): Promise<void> {
  const box = root();
  if (!box) return;
  const res = await readLatest<GrowView>(state, box, 'data-grow-url');
  if (!res) return;
  box.hidden = false;
  if (!res.ok || !res.data) {
    fill(part('list')!, [], []);
    fill(part('added-list')!, [], []);
    paintCount(res.error || '고친 답 시험 문제를 불러오지 못했습니다.');
    paintAdded();
    return;
  }
  state.cap = res.data.added_cap || 0;
  fill(part('list')!, res.data.pending, [
    { label: '시험에 넣기', cls: 'f-btn-success', action: 'approve' },
    { label: '넣지 않기', cls: 'f-btn-danger', action: 'reject' }]);
  fill(part('added-list')!, res.data.added, [{ label: '빼기', cls: 'f-btn-danger', action: 'remove' }]);
  paintCount();
  paintAdded();
}

/** 고친 답 시험 문제 칸을 켠다. 화면마다 한 번만 부른다. */
export function startGrow(): void {
  watchCs(state, root, load);
}
