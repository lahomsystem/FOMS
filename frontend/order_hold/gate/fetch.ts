/** 보류한 주문을 넘기려는 요청을 한곳에서 받아 묻고, 고른 대로 다시 보낸다. 단추마다 고치지 않아도 된다. */
import { movesTo } from '../dialog/next';
import { toastAcrossReload } from '../lib/toast';
import type { Choice, HeldOrder, Question } from '../lib/types';
import { askOne, askSeveral, askToHold } from './ask';
import { heldOrders, mergeAnswers, movedCount, targetOf } from './bulk';
import { answerWith, NOT_MOVED, quietAnswer } from './quiet';
import { recall, remember } from './remember';
import { isWrite, requestWith, urlOf, valuesOf, type Args, type Values } from './request';

type Send = (args: Args) => Promise<Response>;

interface Stopped {
  args: Args;
  response: Response;
  body: Values;
  send: Send;
}

/** 표의 체크 · 날짜 · 상태 칸을 저장하는 주소. 칸의 값이 먼저 바뀌고 나서 부른다. */
const CELL_SAVE = /\/api\/update_order_(field|status)$/;

/** 물음을 그냥 닫았다. 표의 칸에는 저장하지 않은 값이 남아 있으므로 화면을 새로 읽어 원래 값을 보인다. */
function leaveAsIs({ args, response, body }: Stopped): Response {
  if (CELL_SAVE.test(urlOf(args))) {
    toastAcrossReload(NOT_MOVED);
    window.location.reload();
  }
  return quietAnswer(response, body, 'move');
}

/** 물음이 실릴 수 있는 답인지. 한꺼번에 바꾸는 주소는 보류하지 않은 주문을 바꾸고 200 으로 답하기도 한다. */
const mayAsk = (args: Args, response: Response): boolean => response.status === 409 || urlOf(args).includes('/bulk');

async function read(response: Response): Promise<Values | null> {
  if (!response.headers.get('Content-Type')?.includes('json')) return null;
  return await response.clone().json().catch(() => null) as Values | null;
}

const isQuestion = (body: Values): boolean => body.code === 'HOLD_CONFIRM' && !!(body.data as Question | null)?.hold;

/** 고른 대로 넘긴 뒤에 알릴 글. */
function wordsOf(choice: Choice, to: string): string {
  const how = choice === 'keep' ? '보류한 채' : '보류를 풀고';
  return to ? `${how} ‘${to}’ 단계로 넘겼습니다.` : `${how} 그대로 진행했습니다.`;
}

async function isDone(response: Response): Promise<boolean> {
  return response.ok && (await read(response))?.success !== false;
}

async function moveOne(stopped: Stopped): Promise<Response> {
  const { args, body, send } = stopped;
  const order = body.data as Question;
  const choice = recall(args) ?? await askOne(order);
  const again = choice && requestWith(args, { hold_choice: choice });
  if (!again) return leaveAsIs(stopped);
  const second = await answerFor(again, await send(again), send);
  if (await isDone(second)) toastAcrossReload(wordsOf(choice, movesTo(order)));
  else remember(args, choice);
  return second;
}

async function moveSeveral({ args, response, body, send }: Stopped, orders: HeldOrder[]): Promise<Response> {
  const move = targetOf(valuesOf(args) ?? {}, body, orders);
  const count = movedCount(body);
  const choice = await askSeveral(orders, move, count ? `보류하지 않은 ${count}건은 바꿨습니다.` : '');
  const again = choice && requestWith(args, { order_ids: orders.map((order) => order.order_id), hold_choice: choice });
  if (!again) return response.ok ? answerWith(response, body) : quietAnswer(response, body, 'move');
  const second = await answerFor(again, await send(again), send);
  const more = await read(second);
  if (second.ok && more && more.success !== false) {
    toastAcrossReload(wordsOf(choice, move.to));
    // 고른 주문이 모두 보류 중이면 처음 답에는 물음밖에 없다.
    return 'updated' in body || response.ok ? answerWith(response, mergeAnswers(body, more), 200) : second;
  }
  if (!response.ok) return second;
  toastAcrossReload(String(more?.message ?? more?.error ?? '보류한 주문은 넘기지 못했습니다.'));
  return answerWith(response, body);
}

/** 상태에서 '보류'를 골랐을 때. 어느 주문인지 하나로 정해지지 않으면 서버의 글을 그대로 보인다. */
async function holdInstead({ args, response, body }: Stopped): Promise<Response> {
  const sent = valuesOf(args) ?? {};
  const several = Array.isArray(sent.order_ids) ? sent.order_ids as unknown[] : [];
  const orderId = Number(sent.order_id ?? (several.length === 1 ? several[0] : undefined) ?? /\/orders\/(\d+)\//.exec(urlOf(args))?.[1]);
  if (several.length > 1 || !orderId) return response;
  await askToHold(orderId);
  return quietAnswer(response, body, 'hold');
}

async function answerFor(args: Args, response: Response, send: Send): Promise<Response> {
  if (!mayAsk(args, response)) return response;
  const body = await read(response);
  // 본문을 읽지 못하면 고른 답을 붙여 다시 보낼 수 없으므로 묻지 않는다.
  if (!body || !valuesOf(args)) return response;
  const stopped = { args, response, body, send };
  const orders = heldOrders(body);
  if (orders.length) return moveSeveral(stopped, orders);
  if (isQuestion(body)) return moveOne(stopped);
  if (body.code === 'HOLD_REASON_NEEDED') return holdInstead(stopped);
  return response;
}

/** 문서마다 한 번만 부른다. */
export function guardFetch(): void {
  const original = window.fetch;
  const send: Send = (args) => original.apply(window, args);
  window.fetch = function heldFetch(this: unknown, ...args: Args): Promise<Response> { // noqa: FOMS1 — 단계를 옮기는 단추가 화면마다 따로 있다
    const reply = original.apply((this || window) as Window & typeof globalThis, args);
    // 시험이나 다른 도구가 바꿔 둔 fetch 는 약속이 아닌 것을 돌려주기도 한다.
    return isWrite(args) && typeof reply?.then === 'function' ? reply.then((response) => answerFor(args, response, send)) : reply;
  };
}
