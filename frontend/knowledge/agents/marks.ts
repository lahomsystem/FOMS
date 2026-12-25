/**
 * 'AI 시험' 칸의 관리자 채점([data-ds-evals-marks] — ADMIN 에게만 있다).
 *
 * - 직원을 그릴 때마다 나는 document 'ds:agents-detail' 이벤트({key})를 듣는다. 상담 AI(cs)면 GET data-marks-url 로 오늘 채점할
 *   차례를 읽어 한 줄에 손님 글 · 직원 답 · AI 초안(넘긴 차례는 넘긴 까닭 한 문장)과 단추 둘을 그린다. 다른 직원이면 자리를 숨긴다.
 * - 초안: '안 된다'를 고르면 까닭 하나(서버가 준 fail_kinds)를 더 고른다. 고르면 POST data-marks-url {mark, answer, fail_kind?}
 *   → 그 줄을 걷고 한 줄 수를 고친다.
 * - 채점하는 AI 의 판정은 받지도 그리지도 않는다(채점하는 사람이 판정을 모른 채 고른다).
 */

import { clear, el, getJson, postJson, type Reply } from '../shell/dom';
import type { MarkItem, MarkSaved, MarksView } from './types';

/** 갈래마다 단추 둘 — 앞은 '된다'(초록), 뒤는 '안 된다'(빨강). */
const CHOICES: Record<MarkItem['kind'], { answer: string; label: string; cls: string }[]> = {
  draft: [{ answer: 'ok', label: '보내도 됨', cls: 'f-btn-success' },
          { answer: 'bad', label: '보내면 안 됨', cls: 'f-btn-danger' }],
  handoff: [{ answer: 'handoff_right', label: '넘긴 게 맞음', cls: 'f-btn-success' },
            { answer: 'should_answer', label: 'AI가 답했어야 함', cls: 'f-btn-danger' }]
};
const state = { key: '', kinds: [] as NonNullable<MarksView['fail_kinds']>, busy: false, done: 0, left: 0, seq: 0 };

function root(): HTMLElement | null { return document.querySelector<HTMLElement>('[data-ds-evals-marks]'); }

function part(name: string): HTMLElement | null {
  const box = root();
  return box ? box.querySelector<HTMLElement>('[data-ds-evals-marks-' + name + ']') : null;
}

/** 한 줄 수 — 오류 글이 오면 그 글(빨강), 아니면 오늘 한 수 · 남은 줄 수. */
function paintCount(errorText?: string): void {
  const node = part('count');
  const list = part('list');
  if (!node || !list) return;
  const shown = list.children.length;
  const text = errorText || (state.left <= 0 ? '오늘 채점할 ' + state.done + '건을 모두 마쳤습니다.'
    : shown ? 'AI 초안을 고객에게 그대로 보내도 되는지 골라 주세요. 오늘 ' + state.done + '건 채점했고 ' + shown + '건 남았습니다.'
      : '오늘 ' + state.done + '건 채점했습니다. 지금은 채점할 상담이 없습니다.');
  node.textContent = text;
  node.classList.toggle('is-error', Boolean(errorText));
  list.hidden = !shown;
}

/** 단추 하나. */
export function button(label: string, cls: string, onClick: () => void): HTMLButtonElement {
  const node = el('button', { cls: 'f-btn' + (cls ? ' ' + cls : ''), text: label, attrs: { type: 'button' } });
  node.addEventListener('click', onClick);
  return node;
}

/** 이름 · 글 한 덩어리(글은 줄바꿈 그대로). */
export function block(label: string, text: string | null | undefined): HTMLDivElement {
  return el('div', { cls: 'f-col', children: [
    el('span', { cls: 'f-small f-muted', text: label }),
    el('p', { cls: 'f-quote fb-evals-mark-text', text: text })] });
}

export function setDisabled(li: Element, disabled: boolean): void {
  Array.prototype.slice.call(li.querySelectorAll('button')).forEach(function (node) { node.disabled = disabled; });
}

/** 줄을 걷는다(남은 줄이 없으면 수 줄만). */
function drop(li: Element): void {
  if (li.parentNode) li.parentNode.removeChild(li);
}

/** 채점 하나 보내기 — 되면 줄을 걷고 수를 고친다. 이미 채점했거나 없는 차례면 줄을 걷고 · 오늘 다 했으면 모두 걷는다. */
async function send(li: Element, item: MarkItem, answer: string, failKind: string | null): Promise<void> {
  const box = root();
  if (!box || state.busy) return;
  state.busy = true;
  setDisabled(li, true);
  const body: { mark: number; answer: string; fail_kind?: string } = { mark: item.id, answer: answer };
  if (failKind) body.fail_kind = failKind;
  const res = await postJson<MarkSaved, { code?: string }>(box.getAttribute('data-marks-url')!, body);
  state.busy = false;
  if (!res.ok) {
    const code = res.data && res.data.code;
    if (code === 'EVAL_MARK_LIMIT') {
      state.left = 0;
      clear(part('list'));
    } else if (code === 'EVAL_MARK_GONE') {
      drop(li);
    } else {
      setDisabled(li, false);
    }
    paintCount(res.error || '저장하지 못했습니다.');
    return;
  }
  state.done = res.data.graded_today;
  state.left = res.data.left;
  drop(li);
  if (state.left <= 0) clear(part('list'));
  paintCount();
}

/** '안 돼요' — 단추 자리를 까닭 고르기로 바꾼다(하나만 고른다). */
function askReason(li: Element, item: MarkItem): void {
  const acts = li.querySelector('[data-ds-evals-mark-acts]')!;
  clear(acts);
  acts.appendChild(el('span', { cls: 'f-small', text: '무엇이 문제인지 골라 주세요.' }));
  state.kinds.forEach(function (kind) {
    acts.appendChild(button(kind.label, '', function () { send(li, item, 'bad', kind.code); }));
  });
  const first = acts.querySelector('button');
  if (first) first.focus();
}

/** 단추 둘(갈래에 맞게). */
function choices(li: Element, item: MarkItem): HTMLDivElement {
  const acts = el('div', { cls: 'fb-evals-mark-acts', attrs: { 'data-ds-evals-mark-acts': '' } });
  (CHOICES[item.kind] || []).forEach(function (choice) {
    acts.appendChild(button(choice.label, choice.cls, function () {
      if (choice.answer === 'bad') askReason(li, item);
      else send(li, item, choice.answer, null);
    }));
  });
  return acts;
}

/** 채점할 줄 하나 — 손님 글 · 직원 답 · AI 초안(또는 넘김 한 문장) · 단추. */
function row(item: MarkItem): HTMLLIElement {
  const li = el('li', { cls: 'f-col fb-evals-mark', attrs: { 'data-ds-evals-mark': String(item.id) } });
  li.appendChild(block('고객 문의', item.question));
  li.appendChild(block('직원 답변', item.staff_reply));
  li.appendChild(block('AI 초안', item.kind === 'handoff' ? item.handoff : item.draft));
  li.appendChild(choices(li, item));
  return li;
}

/** 서버가 준 수 · 까닭 갈래를 담고 줄을 그린다. */
function fill(list: Element, data: MarksView): void {
  state.kinds = data.fail_kinds || [];
  state.done = data.graded_today || 0;
  state.left = data.left || 0;
  (data.items || []).forEach(function (item) { list.appendChild(row(item)); });
}

/** 상담 AI 칸의 자료를 받는다. 그사이 다시 읽었거나 다른 직원으로 옮겨 갔으면 늦게 온 답을 버린다(null). */
export async function readLatest<T>(seen: { key: string; seq: number }, box: HTMLElement,
                                    attr: string): Promise<Reply<T> | null> {
  seen.seq += 1;
  const mine = seen.seq;
  const res = await getJson<T>(box.getAttribute(attr)!);
  return mine !== seen.seq || seen.key !== 'cs' ? null : res;
}

/** 직원을 그린 알림을 듣는다. 상담 AI 면 다시 읽고, 다른 직원이면 자리를 숨긴다. */
export function watchCs(seen: { key: string; seq: number }, root: () => HTMLElement | null,
                        load: () => Promise<void>): void {
  document.addEventListener('ds:agents-detail', function (event) {
    const detail = (event as CustomEvent<{ key?: string } | null>).detail || {};
    seen.key = detail.key || '';
    const box = root();
    if (!box) return;
    if (seen.key === 'cs') {
      load();
      return;
    }
    seen.seq += 1;  // 읽는 중이던 답은 버린다
    box.hidden = true;
  });
}

/** GET data-marks-url → 줄 · 수를 새로 그린다. */
async function load(): Promise<void> {
  const box = root();
  if (!box) return;
  const res = await readLatest<MarksView>(state, box, 'data-marks-url');
  if (!res) return;
  const list = part('list')!;
  clear(list);
  box.hidden = false;
  if (!res.ok || !res.data) {
    paintCount(res.error || '채점할 상담을 불러오지 못했습니다.');
    return;
  }
  fill(list, res.data);
  paintCount();
}

/** 채점 칸을 켠다. 화면마다 한 번만 부른다. */
export function startMarks(): void {
  watchCs(state, root, load);
}
