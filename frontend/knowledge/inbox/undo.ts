/**
 * 승인 대기 — 방금 정한 것 되돌리기.
 *
 * 거절 칩 · ③ 질문 답(회사 지식이 맞아요 · 바깥 글이 맞아요 · 둘 다 맞아요)을 누른 바로 뒤, 알림 줄 아래 한 줄
 * [data-ds-inbox-undo] 에 '방금 정한 것 「제목」 [되돌리기]' 를 보인다. 누르면 POST /api/brain/proposals/<번호>/reopen
 * {undo_edit} — 서버가 내가 하루 안에 거절한 제안만 다시 열고, 그 답으로 넣은 지식 고침(undo_edit)은 앞 글로 되돌린다.
 * 합치기 카드 승인 바로 뒤에는 같은 줄의 단추가 [합치기 되돌리기]가 되고 POST …/<번호>/merge-undo 를 부른다.
 * 묶음 · 결정 기록 카드 승인 바로 뒤에는 [되돌리기]가 POST …/<번호>/bundle-undo 를 부른다.
 * 묶음 승인 바로 뒤에는 [묶음 되돌리기]가 POST …/proposals/group/undo {group} 을 부른다 — 서버가 그 묶음으로 승인한 줄만 빼고 다시 연다.
 * 새로 고쳐도 남게 이 탭에만 기억한다(sessionStorage · 30분 — 저장이 막히면 이 화면에서만). 다음 결정이 오면 그 결정으로
 * 바뀐다(되돌릴 수 있는 것은 마지막 하나). 글은 textContent 만 · 듣개는 한 번만.
 */

import { postJson, setStatus } from '../shell/dom';
import { ctx } from './kit';
import type { InboxCtx } from './types';

const KEEP_MS = 30 * 60 * 1000;

/** 되돌릴 수 있는 것으로 알릴 결정. */
export interface UndoInfo {
  id: number | string;
  edit?: number | string | null;
  link?: number | string | null;
  title?: string | null;
  merge?: boolean;
  bundle?: boolean;
  group?: string | null;
}

interface Last {
  id: number;
  edit: number | null;
  link: number | null;
  title: string;
  merge: boolean;
  bundle: boolean;
  group: string;
  at: number;
}

interface Refused {
  code?: string;
}

interface Line {
  c: InboxCtx;
  line: HTMLElement;
  button: HTMLButtonElement;
  text: Element | null;
  /** 처음 단추 글. */
  label: string;
  /** sessionStorage 열쇠 — 사람마다 다르다. */
  key: string;
  reload: () => Promise<unknown>;
  last: Last | null;
}

let bound: Line | null = null;

function store(at: Line, value: Last | null): void {
  try {
    if (value) window.sessionStorage.setItem(at.key, JSON.stringify(value));
    else window.sessionStorage.removeItem(at.key);
  } catch (error) {
    console.warn('되돌리기 기억을 저장하지 못했습니다', error);  // 저장 막힘 — 이 화면에서만 기억
  }
}

function read(at: Line): Last | null {
  try {
    const value = JSON.parse(window.sessionStorage.getItem(at.key) || 'null') as Last | null;
    return value && Number(value.id) > 0 && Date.now() - Number(value.at) < KEEP_MS ? value : null;
  } catch (error) {
    console.warn('되돌리기 기억을 읽지 못했습니다', error);  // 저장 막힘 · 깨진 값 = 기억 없음
    return null;
  }
}

function buttonText(at: Line): string {
  if (at.last && at.last.merge) return '합치기 되돌리기';
  return at.last && at.last.group ? '묶음 되돌리기' : at.label;
}

function show(at: Line): void {
  const last = at.last;
  at.line.hidden = !last;
  if (at.text) at.text.textContent = last ? '방금 처리한 항목' + (last.title ? " '" + last.title + "'" : '') : '';
  at.button.textContent = buttonText(at);
  at.button.disabled = false;
}

function positive(value: number | string | null | undefined): number | null {
  return Number(value) > 0 ? Number(value) : null;
}

/** 방금 한 결정 하나를 되돌릴 수 있게 보인다 — id 는 닫힌 제안, edit 는 그 답으로 넣은 지식 고침, link 는 ⑥ 에서 다른 곳을
 *  고르며 같이 넣은 연결 제안(없으면 비움). 되돌리기 줄이 없는 화면에서는 아무 일도 하지 않는다. */
export function offer(info: UndoInfo | null | undefined): void {
  if (!bound || !info || !(Number(info.id) > 0)) return;
  bound.last = { id: Number(info.id), edit: positive(info.edit), link: positive(info.link),
                 title: String(info.title || '').slice(0, 60), merge: !!info.merge, bundle: !!info.bundle,
                 group: String(info.group || '').slice(0, 64), at: Date.now() };
  store(bound, bound.last);
  show(bound);
}

function forget(at: Line): void {
  at.last = null;
  store(at, null);
  show(at);
}

export function clear(): void {
  if (bound) forget(bound);
}

/** 되돌리기를 부를 주소 — 묶음 승인은 번호 없이 묶음 번호로. */
function undoUrl(c: InboxCtx, last: Last): string {
  if (last.group) return c.urls.proposals + '/group/undo';
  // 묶음 · 결정 기록 — 만든 항목 지우기
  const path = last.merge ? '/merge-undo' : last.bundle ? '/bundle-undo' : '/reopen';
  return c.urls.proposals + '/' + last.id + path;
}

function undoBody(last: Last): object {
  if (last.group) return { group: last.group };
  if (last.edit) return { undo_edit: last.edit };
  return last.link ? { undo_link: last.link } : {};
}

async function undo(at: Line): Promise<void> {
  const last = at.last;
  if (!last || at.button.disabled) return;
  const status = at.c.root.querySelector('[data-ds-inbox-status]');
  at.button.disabled = true;
  setStatus(status, '되돌리는 중…');
  const res = await postJson<{ message?: string }, Refused>(undoUrl(at.c, last), undoBody(last));
  if (!res.ok) {
    const refused = res.data as Refused | null;
    const gone = res.status === 404 || (refused && refused.code === 'BRAIN_TARGET');  // 이미 되돌렸거나 되돌릴 수 없는 것
    if (gone) forget(at); else at.button.disabled = false;
    setStatus(status, res.error, 'error');
    return;
  }
  forget(at);
  await at.reload();
  const done = res.data as { message?: string } | null;
  setStatus(status, (done && done.message) || '되돌렸습니다. 다시 처리해 주세요.');
}

/** 되돌리기 줄을 켠다(한 번만) — reload 는 화면 본체의 다시 읽기. 되돌리기 줄이 없으면 아무 일도 하지 않는다. */
export function startUndo(reload: () => Promise<unknown>): void {
  const c = ctx();
  if (!c || bound) return;
  const line = c.root.querySelector<HTMLElement>('[data-ds-inbox-undo]');
  const button = line && line.querySelector<HTMLButtonElement>('[data-ds-inbox-undo-do]');
  if (!line || !button) return;
  const shell = c.root.closest('[data-ds-shell]') || document.body;
  const at: Line = { c, line, button, text: line.querySelector('[data-ds-inbox-undo-text]'), label: button.textContent || '',
                     key: 'foms-ds-inbox-undo:' + (shell.getAttribute('data-ds-uid') || 'anon'), reload, last: null };
  bound = at;
  button.addEventListener('click', function () { void undo(at); });
  at.last = read(at);
  show(at);
}
