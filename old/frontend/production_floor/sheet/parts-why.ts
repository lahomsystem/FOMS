/** 회색 [제작 완료]를 누르면 무엇이 남아서 못 하는지 보인다. */

import { el } from '../lib/dom';
import { T } from '../lib/words';
import { PART_NAMES, PART_ORDER, readSteps, type StepData } from './parts-steps';

/** 끝나야 제작을 완료할 수 있는 공정. 엣지는 보기만 한다. */
const NEEDED = ['cut', 'assemble', 'inspect'];

const nameOf = (part: string): string => T(PART_NAMES[part] ?? part);

function unfinishedText({ parts = {} }: StepData, usesCards: boolean): string | null {
  const left = NEEDED.filter((part) => parts[part] && !parts[part]?.done);
  if (!left.length) return null;
  if (!usesCards) return T('검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: {steps})', { steps: left.map(nameOf).join(' · ') });
  const counts = left.map((part) => T('{part} {n}장', { part: nameOf(part), n: parts[part]?.left_n }));
  return T('미완료가 있어요 — {left}', { left: counts.join(' · ') });
}

/** 도면이 없거나 자료가 없는 주문은 null 이다. 그때는 부른 쪽이 공정 칸 이름으로 까닭을 댄다. */
export function whyNotComplete(page: Element): string | null {
  const steps = readSteps(page);
  if (!steps?.parts) return null;
  const parts = PART_ORDER.map((part) => steps.parts?.[part]);
  const usesCards = parts.some((part) => part?.uses_cards);
  if (!usesCards && !steps.per_sheet) return null;
  if (usesCards && !steps.sheets && !parts.some((part) => part?.total_n)) {
    return '도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.';
  }
  return unfinishedText(steps, usesCards);
}

export function showWhy(status: Element | null, text: string): void {
  if (!status) return;
  status.textContent = '';
  status.classList.remove('is-ok');
  status.classList.add('is-bad');
  status.appendChild(el('span', 'fpp-why', text));
}
