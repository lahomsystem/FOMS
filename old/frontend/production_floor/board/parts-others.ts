/**
 * 도면 카드가 함께 쓰는 이웃 부품과 설정.
 * 화면을 열 때 한 번 찾아 둔다. 저장한 답이 화면을 떠난 뒤에 와도 새 화면의 창이 아니라 이 화면의 창을 닫아야 한다.
 */

import { attr } from '../lib/dom';
import { type BasicWords, type BoardConfig, root } from '../lib/home';
import { board, type Board, claim, type Claim, crew, type Crew, give, type Give, modal, type Modal } from '../lib/links';

export type Card = HTMLElement;

interface Others {
  board: Board;
  cfg: BoardConfig;
  /** 파트마다 다른 '기본' 글. 그 처리가 없는 파트는 비어 있다. */
  basic: BasicWords;
  /** 도면을 나눠 맡는 파트 직원의 화면인지. */
  mine: boolean;
  /** 확인 창. 읽기만 하는 사람의 화면에는 없다. */
  box: HTMLElement | null;
  claim: Claim | null;
  crew: Crew | null;
  give: Give | null;
  modal: Modal;
}

export let others: Others;

/** 이 화면에 도면 판이 없으면 false 다. */
export function findOthers(): boolean {
  const found = board();
  if (found?.root !== root) return false;
  const { cfg } = found;
  others = {
    board: found,
    cfg,
    basic: cfg.basic ?? {},
    mine: cfg.mode === 'part',
    box: root.querySelector<HTMLElement>('[data-pp-modal]'),
    claim: claim(),
    crew: crew(),
    give: give(),
    modal: modal() as Modal,
  };
  return true;
}

/** 파트가 섞인 화면에서는 그 카드의 파트로 일한다. 이웃 부품이 `cfg.part` 를 그때그때 읽는다. */
export function asPart(card: Card, work: () => void): void {
  const { cfg } = others;
  const keep = cfg.part;
  const part = attr(card, 'data-part');
  if (!part || part === keep) {
    work();
    return;
  }
  cfg.part = part;
  try {
    work();
  } finally {
    cfg.part = keep;
  }
}

/** `key` 를 비우면 그 주문의 카드를 모두 찾는다. */
export function findCard(orderId: number | string | undefined, key?: string | null): Card[] {
  return Array.from(root.querySelectorAll<Card>('[data-pp-card], [data-pp-away]')).filter((card) => (
    attr(card, 'data-order-id') === String(orderId) && (key == null || attr(card, 'data-key') === key)));
}
