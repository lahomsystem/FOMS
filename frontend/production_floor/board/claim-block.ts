/** 지금은 손댈 수 없는 카드의 까닭과, 까닭을 알려 주는 막힌 단추. */

import { attr, button } from '../lib/dom';
import { board } from '../lib/links';

/** 검수보다 먼저 끝나야 하는 파트. 엣지는 보기만 하는 파트라 기다리지 않는다. */
const BEFORE_INSPECT = ['cut', 'assemble'];

export interface Block {
  kind: string;
  text: string;
  why: string;
  /** 시작 취소와 되돌리기까지 모두 막혔다. 주문이 생산 단계가 아닐 때다. */
  all: boolean;
}

/** 지금 그리는 파트. 여러 파트가 섞인 화면은 카드를 그리는 동안 판 설정의 파트를 그 카드 것으로 바꾸므로 부를 때마다 읽는다. */
export const partNow = (): string | undefined => board()?.cfg.part;

/** 끝소리에 받침이 없으면 `open`, 있으면 `closed` 를 붙인다. */
export function josa(name: string, open: string, closed: string): string {
  const code = name.charCodeAt(name.length - 1) - 0xAC00;
  return name + (code >= 0 && code < 11172 && code % 28 === 0 ? open : closed);
}

function isFinished(card: Element, part: string): boolean {
  if (attr(card, 'data-pp-hands').split(' ').includes(part)) return true;
  const state = card.querySelector(`[data-pp-other="${part}"]`)?.classList;
  return !!state && (state.contains('pp-w-done') || state.contains('pp-w-basic'));
}

/** 검수하기 전에 아직 끝나지 않은 파트의 이름. */
function unfinished(card: Element): string[] {
  if (partNow() !== 'inspect') return [];
  return BEFORE_INSPECT.filter((part) => !isFinished(card, part))
    .map((part) => card.querySelector(`[data-pp-other="${part}"] i`)?.textContent ?? part);
}

export function blockOf(card: Element): Block | null {
  const kind = attr(card, 'data-pp-block');
  if (kind) {
    const all = attr(card, 'data-pp-block-code') === 'NOT_IN_PRODUCTION';
    return { kind, text: attr(card, 'data-pp-block-text'), why: attr(card, 'data-pp-block-why'), all };
  }
  const left = unfinished(card);
  if (!left.length) return null;
  const names = left.join(' · ');
  const text = `${names} 미완료`;
  const why = text === attr(card, 'data-pp-pre') ? attr(card, 'data-pp-pre-why')
    : `아직 검수할 수 없어요. ${josa(names, '가', '이')} 미완료예요. 완료되면 검수할 수 있어요.`;
  return { kind: 'pre', text, why, all: false };
}

/** 누르면 까닭 말풍선이 뜨는 막힌 단추. `disabled` 로 막으면 누를 수 없어 까닭을 보여 주지 못한다. */
export function lockedButton(card: Element, cls: string, why: string): HTMLButtonElement {
  const node = button(`fph-wi pp-act ${cls}`, '');
  node.setAttribute('aria-disabled', 'true');
  node.setAttribute('aria-describedby', `pp-why-${attr(card, 'data-order-id')}-${attr(card, 'data-no')}`);
  node.setAttribute('data-pp-why', why);
  return node;
}

export function blockButton(card: Element, block: Block): HTMLButtonElement {
  const node = lockedButton(card, `pp-st-${block.kind}`, block.why);
  node.textContent = block.text;
  return node;
}
