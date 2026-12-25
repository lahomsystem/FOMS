/** 네이버 정산 탭의 카드들이 함께 쓰는 작은 부품. */

import { make } from '../lib/dom';
import { isNegative, wonText } from './text';
import type { Amount, SyncStatus } from './model';

/** 감추거나 다시 보인다. `hidden` 보다 앞서는 display 규칙이 있어 클래스도 함께 붙인다. */
export function hideWithClass(node: HTMLElement, hidden: boolean): void {
  node.hidden = hidden;
  node.classList.toggle('s-ch-hidden', hidden);
}

export function cardHead(title: string, sub: string): HTMLElement {
  return make('div', 's-ch-card-head', [make('span', 's-ch-card-title', title), make('span', 's-ch-card-sub', sub)]);
}

export function note(text: string): HTMLElement {
  return make('div', 's-ch-note', text);
}

/** 음수면 빨간 글자가 되는 클래스를 붙인다. */
export function signed(className: string, amount: Amount): string {
  return isNegative(amount) ? `${className} s-ch-neg` : className;
}

/** 표의 금액 칸. */
export function moneyCell(tag: 'td' | 'th', amount: Amount): HTMLTableCellElement {
  return make(tag, signed('s-ch-num', amount), wonText(amount));
}

/** 보일 것이 없다는 안내. 아직 동기화하지 않았으면 0 이 아니라 모르는 것이라 다른 글을 보인다. */
export function emptyBox(sync: SyncStatus, text: string): HTMLElement {
  if (sync.never) {
    return make('div', 's-ch-empty', [
      make('b', '', '아직 동기화되지 않았습니다'),
      make('div', '', '[지금 동기화]를 누르면 네이버에서 정산 자료를 받아옵니다. 0 이라는 뜻이 아닙니다.'),
    ]);
  }
  const box = make('div', 's-ch-empty', [make('b', '', text)]);
  if (sync.coverage_from && sync.coverage_to) {
    box.append(make('div', '', `적재 구간은 ${sync.coverage_from} ~ ${sync.coverage_to} 입니다.`));
  }
  return box;
}
