/** 다시 만들 도면이나 공정을 고르는 창의 그리기. 완료를 취소할 도면을 고를 때도 글만 바꿔 쓴다. */

import { attr } from '../lib/dom';
import { words } from '../lib/links';
import type { ReworkPick } from '../lib/sheet-links';
import { T } from '../lib/words';
import { asObject } from './parts-final-sound';

const UNDO = 'data-foms-rework-undo';
const FIRST_TEXT = 'data-foms-rework-orig';
const NEXT = '[data-foms-rework-next]';
const HINT = '[data-foms-rework-hint]';

/** 완료를 취소할 때 창의 자리마다 적을 글. */
const UNDO_TEXTS: [selector: string, text: string][] = [
  ['#foms-rework-pick-title', '완료를 취소할 도면을 골라 주세요'],
  [NEXT, '완료 취소'],
  [HINT, '고른 도면만 검수가 미정으로 돌아가요. 안 고른 도면은 완료 그대로예요.'],
];

export const rowsOf = (box: Element): HTMLElement[] => Array.from(box.querySelectorAll<HTMLElement>('[data-foms-rework-item]'));

const pickedOf = (box: Element): HTMLElement[] => rowsOf(box).filter((row) => attr(row, 'aria-pressed') === 'true');

export function say(box: Element, text: string): void {
  const message = box.querySelector<HTMLElement>('[data-foms-rework-msg]');
  if (!message) return;
  message.textContent = text;
  message.hidden = !text;
}

/** 하나도 고르지 않았으면 다음으로 못 간다. */
export function showPicked(box: Element): void {
  const none = pickedOf(box).length === 0;
  const next = box.querySelector<HTMLButtonElement>(NEXT);
  const hint = box.querySelector<HTMLElement>(HINT);
  if (next) next.disabled = none;
  if (hint) hint.hidden = !none && !box.hasAttribute(UNDO);
}

/** 영어로는 '완료 취소'만으로 무엇을 취소하는지 알 수 없어 단추에 '제작'을 붙인다. */
const undoText = (selector: string, text: string): string => (
  T(selector === NEXT && words()?.on?.() ? `제작 ${text}` : text));

export function setUndo(box: Element, undo: boolean): void {
  for (const [selector, text] of UNDO_TEXTS) {
    const node = box.querySelector(selector);
    if (!node) continue;
    if (!node.hasAttribute(FIRST_TEXT)) node.setAttribute(FIRST_TEXT, node.textContent ?? '');
    node.textContent = undo ? undoText(selector, text) : node.getAttribute(FIRST_TEXT);
  }
  if (undo) box.setAttribute(UNDO, '');
  else box.removeAttribute(UNDO);
}

/** 저장 요청에 실을 것과, 이어서 뜨는 사유 창에 적을 한 줄. 사유 창은 글을 저절로 번역하는 칸 밖에 있어 여기서 바꾼다. */
export function resultOf(box: Element): [picked: ReworkPick, note: string] {
  const picked = pickedOf(box);
  const keys = picked.map((row) => attr(row, 'data-foms-rework-item'));
  const names = picked.map((row) => attr(row, 'data-foms-rework-word')).join(' · ');
  const translate = (text: string): string => words()?.text?.(text) ?? text;
  if (box.hasAttribute(UNDO)) return [{ keys }, ''];
  if (attr(box, 'data-foms-rework-pick') === 'steps') {
    return [{ steps: keys }, translate(`${asObject(names)} 다시 해요. 그 공정만 미완료로 돌아가요.`)];
  }
  return [{ keys }, translate(`도면 ${names}번(${keys.length}장)을 다시 만들어요. 재단 · 조립 · 검수가 모두 미정으로 돌아가요.`)];
}
