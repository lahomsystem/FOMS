/** 보류한 주문을 넘기기 전에 한 번 묻는 창. 주문 하나와 여러 건이 함께 쓴다. */
import { html, NOTHING, type Html } from '../../shell/html';
import type { Choice, HeldOrder, Question } from '../lib/types';
import { holdText } from '../lib/words';
import { aboutOrder } from './fields';
import { openFrame, type Frame } from './frame';

export interface Answering {
  returnTo: () => HTMLElement | null;
  /** 골랐다. 창은 받은 쪽이 닫는다. */
  onChoose: (choice: Choice, frame: Frame) => void;
  onClosed: () => void;
}

/** 단추와 물음에 쓸 말. */
interface Move {
  completes: boolean;
  /** 단계 이름. 비우면 단계는 그대로인 일이다. */
  to: string;
  canRelease: boolean;
}

function question({ completes, to }: Move): string {
  if (completes) return '완료하면 보류도 함께 끝납니다.';
  return to ? `그래도 ‘${to}’ 단계로 넘길까요? 보류한 채 넘기면 다음 단계에서도 보류로 보입니다.`
    : '그래도 그대로 진행할까요? 보류한 채 진행하면 계속 보류로 보입니다.';
}

function buttons({ completes, to, canRelease }: Move): Html {
  const act = to ? '넘기기' : '진행하기';
  if (completes && !canRelease) return html`<button type="button" class="hd-go" data-press="keep">그래도 완료하기</button>`;
  const keep = html`<button type="button" class="${canRelease ? 'hd-t' : 'hd-go'}" data-press="keep">보류한 채 ${act}</button>`;
  const release = html`<button type="button" class="hd-go" data-press="release">보류 풀고 ${completes ? '완료하기' : act}</button>`;
  return html`${completes ? NOTHING : keep}${canRelease ? release : NOTHING}`;
}

function ask(title: string, about: string, now: Html, move: Move, { returnTo, onChoose, onClosed }: Answering): void {
  const frame = openFrame(returnTo, onClosed);
  frame.show({
    title, about, body: html`${now}<p class="hd-note">${question(move)}</p>`, foot: buttons(move),
    onPress: (name) => onChoose(name as Choice, frame),
  });
}

const isSome = (order: HeldOrder): boolean => order.hold.scope === 'some';

/** 제작 시작처럼 단계가 그대로인 일이면 빈 글이다. */
export const movesTo = (order: Question): string => (order.stage === order.next_stage ? '' : order.next_stage_name);

export function askNext(order: Question, answering: Answering): void {
  ask(isSome(order) ? '보류 중인 제품이 있습니다' : '보류 중인 주문입니다', aboutOrder(order),
    html`<div class="hd-dlg__now">${holdText(order.hold)}</div>`,
    { completes: order.completes, to: movesTo(order), canRelease: order.can_release }, answering);
}

/** 여러 주문을 한꺼번에 묻는다. `about` 은 함께 고른 나머지 주문이 어떻게 됐는지 적은 글이다. */
export function askMany(orders: readonly HeldOrder[], move: { completes: boolean; to: string }, about: string, answering: Answering): void {
  const row = (order: HeldOrder): Html => html`<li><b>${order.customer_name} #${order.order_id}</b>
    <span>${order.hold.reason || '까닭 없음'}${order.hold.items.length ? html` · <span class="hd-only">${order.hold.items.join(', ')}만 멈춤</span>` : NOTHING}</span></li>`;
  ask(`보류 중인 주문이 ${orders.length}건 있습니다`, about, html`<ul class="hd-many">${orders.map(row)}</ul>`,
    { ...move, canRelease: orders.every((order) => order.can_release) }, answering);
}
