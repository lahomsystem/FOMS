/** 불량 줄의 끝 칸. 처리한 사람과 때, [처리했어요]나 [처리 취소]가 나온다. */

import { button, el } from '../lib/dom';
import { T } from '../lib/words';

export const ACT = 'data-foms-defect-act';

/** 불량을 처리한 사람과 때. 아직 처리하지 않았으면 null 이다. */
export type Resolved = { by: string; at: string } | null;

function empty(end: Element): void {
  Array.from(end.children).forEach((child) => { child.remove(); });
}

function actButton(done: boolean): HTMLButtonElement {
  const node = button(done ? 'foms-prod-home__btn' : 'foms-prod-home__btn foms-prod-home__btn--pri', T(done ? '처리 취소' : '처리했어요'));
  node.setAttribute(ACT, done ? 'unresolve' : 'resolve');
  return node;
}

/** 화면을 처음 그리는 서버 조각(`home_defects.html` 의 `fdf_end`)과 짜임이 같아야 한다. */
export function paint(row: Element, end: Element, resolved: Resolved): void {
  empty(end);
  row.classList.toggle('is-done', resolved !== null);
  if (resolved) {
    const { by, at } = resolved;
    const label = el('span', 'fdf-ok');
    label.append(el('b', '', by ? T('{name} 처리', { name: by }) : T('처리')), el('small', '', at));
    end.append(label);
  }
  end.append(actButton(resolved !== null));
}

/** 답을 기다리지 않고 먼저 바꾼다. 저장하지 못했을 때 그대로 되돌리는 함수를 준다. */
export function paintAhead(row: Element, end: Element, resolved: Resolved): () => void {
  const before = Array.from(end.children);
  const wasDone = row.classList.contains('is-done');
  paint(row, end, resolved);
  return () => {
    empty(end);
    end.append(...before);
    row.classList.toggle('is-done', wasDone);
  };
}
