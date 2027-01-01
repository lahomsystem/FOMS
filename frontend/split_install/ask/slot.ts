/** 주문 화면 맨 위의 분할시공 자리. 도면이 정해지지 않았으면 알리고, 정해졌으면 차수 줄을 그린다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { ask as find } from '../../shell/hub';
import { showNotes } from './notes';
import { readSplit } from './server';
import { askDrawings } from './sheet';
import type { OrderSplit, Row } from './types';

type FollowVersion = (orderId: number, change: { base_mutation_version: number; mutation_version: number }) => void;

const slot = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-split-order]');

const row = ({ title, names, word, tone }: Row): Html =>
  html`<div class="spl-r${tone ? ` ${tone}` : ''}"><b>${title}</b><span>${names}</span><em>${word}</em></div>`;

function content(split: OrderSplit, error: string): Html {
  if (!split.ask) return html`<div class="spl" role="group" aria-label="분할시공">${split.rows.map(row)}</div>`;
  const words = error || `${split.ask.names} 도면이 정해지지 않아 모든 날짜에 도면 ${split.unknown.length}장이 다 보입니다.`;
  return html`<div class="spl-warn" role="status"><span>${words}</span>${split.can_pick ? html`<button type="button" data-spl-ask>도면 고르기</button>` : NOTHING}</div>`;
}

function draw(place: HTMLElement, split: OrderSplit, error = ''): void {
  setHtml(place, content(split, error));
  showNotes(split);
}

/** 도면을 고르며 오른 번호를 이어받는다. 그래야 다음 저장이 '다른 사용자가 먼저 수정'으로 막히지 않는다. */
export function followVersion(split: OrderSplit): void {
  const { order_id: orderId, base_mutation_version: before, mutation_version: after } = split;
  if (before !== undefined) find<FollowVersion>('erpFollowRecordVersion')?.(orderId, { base_mutation_version: before, mutation_version: after });
}

/** 화면을 연 뒤에 다른 직원이 도면을 정했을 수 있어, 누를 때 최신 값을 다시 읽는다. */
async function pick(button: HTMLButtonElement): Promise<void> {
  const place = button.closest<HTMLElement>('[data-split-order]');
  if (!place) return;
  button.disabled = true;
  const answer = await readSplit(Number(place.dataset.splitOrder));
  button.disabled = false;
  if (!answer.ok) {
    const split = shownSplit(place);
    if (split) draw(place, split, answer.message);
    return;
  }
  if (!answer.split) return;
  const show = (split: OrderSplit): void => { if (place.isConnected) draw(place, split); };
  show(answer.split);
  await askDrawings(answer.split, (saved) => {
    followVersion(saved);
    show(saved);
  });
}

function shownSplit(place: HTMLElement): OrderSplit | null {
  try {
    return JSON.parse(place.dataset.split ?? 'null') as OrderSplit | null;
  } catch (error) {
    console.warn('분할시공 값을 읽지 못했습니다.', error);
    return null;
  }
}

/** 주문 화면이 열릴 때마다 부른다. */
export function startSlot(): void {
  const place = slot();
  const split = place && shownSplit(place);
  if (place && split) draw(place, split);
}

export function onPress(event: MouseEvent): void {
  const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('[data-spl-ask]') : null;
  if (button) void pick(button);
}
