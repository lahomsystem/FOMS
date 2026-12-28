/**
 * 날짜 목록의 AS 줄에 있는 [AS 생산 완료]와 [취소].
 * 저장하면 그 칸만 서버가 준 값으로 다시 그린다. 다른 사람이 먼저 눌렀으면 그 사람 이름과 때가 나온다.
 */

import { attr, button, el } from '../lib/dom';
import { root } from '../lib/home';
import { words } from '../lib/links';
import { T } from '../lib/words';
import { write } from '../lib/write';
import { refusedText } from './refused';

interface AsDone {
  by?: string;
  at_text?: string;
}

interface Answer {
  success: boolean;
  error: unknown;
  data: { as_done?: AsDone | null } | null;
}

const CELL = '[data-foms-as-done]';
const FAILED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const CHECK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg>';
const FAILURE_SHOWN_MS = 10000;

let statusTimer = 0;

function showFailure(text: string): void {
  const box = root.querySelector('[data-foms-home-status]');
  if (!box) return;
  window.clearTimeout(statusTimer);
  box.classList.remove('is-undo');
  box.textContent = text;
  box.classList.add('is-bad');
  statusTimer = window.setTimeout(() => {
    // 그사이 다른 부품이 적은 글은 지우지 않는다.
    if (box.textContent !== text) return;
    box.textContent = '';
    box.classList.remove('is-bad');
  }, FAILURE_SHOWN_MS);
}

/** 화면을 처음 그리는 서버 조각(`home_date_macros.html` 의 `fph_asdone`)과 짜임이 같아야 한다. */
function doneLabel({ by, at_text: at }: AsDone): HTMLElement {
  const isEnglish = words()?.on?.() ?? false;
  const label = el('span', 'fph-asok');
  const who = el('small', '', `${by || ''} · ${at || ''}`);
  if (isEnglish) who.setAttribute('translate', 'no');
  label.append(el('b', '', `✓ ${T('생산 완료')}`), who, button('', isEnglish ? T('생산 완료 취소') : '취소'));
  return label;
}

function doneButton(): HTMLButtonElement {
  const node = button('fph-asdone', '');
  node.innerHTML = CHECK;
  node.append(T('AS 생산 완료'));
  return node;
}

function paint(cell: Element, done: AsDone | null | undefined): void {
  cell.textContent = '';
  cell.append(done ? doneLabel(done) : doneButton());
}

function lock(cell: Element, on: boolean): void {
  cell.querySelectorAll('button').forEach((node) => { node.disabled = on; });
  if (on) cell.setAttribute('aria-busy', 'true');
  else cell.removeAttribute('aria-busy');
}

async function save(cell: Element, done: boolean): Promise<void> {
  lock(cell, true);
  const url = `/api/orders/${encodeURIComponent(attr(cell, 'data-foms-as-done'))}/production/as-done`;
  const result = await write<Answer>(url, { done });
  lock(cell, false);
  if (result.ok && result.data.success === true) paint(cell, result.data.data?.as_done);
  else showFailure(refusedText(result, FAILED));
}

function onClick(event: Event): void {
  const pressed = (event.target as Element).closest<HTMLButtonElement>(`${CELL} button`);
  const cell = pressed?.closest(CELL);
  // 답을 기다리는 칸을 또 누르면 버린다.
  if (!pressed || !cell || pressed.disabled || cell.getAttribute('aria-busy') === 'true') return;
  event.preventDefault();
  void save(cell, pressed.classList.contains('fph-asdone'));
}

/** 다른 날을 고르면 목록이 바뀌므로 줄이 아니라 뿌리에서 듣는다. */
export function startAsDone(): void {
  root.addEventListener('click', onClick);
}
