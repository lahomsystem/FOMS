/** 협력사 희망 판을 접고 편다. 접어 둔 것은 이 브라우저에 남는다. */
import { board } from './chip';

const FOLD_KEY = 'foms.partnerRequestBoard.folded';

function remembered(): boolean {
  try {
    return window.localStorage.getItem(FOLD_KEY) === '1';
  } catch {
    return false;
  }
}

function show(folded: boolean, head: Element | null | undefined): void {
  board()?.classList.toggle('is-folded', folded);
  head?.setAttribute('aria-expanded', String(!folded));
}

export function restoreFold(): void {
  show(remembered(), board()?.querySelector('[data-prb-fold]'));
}

export function toggleFold(head: Element): void {
  const folded = !board()?.classList.contains('is-folded');
  show(folded, head);
  try {
    window.localStorage.setItem(FOLD_KEY, folded ? '1' : '0');
  } catch (error) {
    console.warn('희망 판을 접어 둔 것을 기억하지 못했습니다.', error);
  }
}
