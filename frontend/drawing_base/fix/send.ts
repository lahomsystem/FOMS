/**
 * 생산으로 넘어간 주문의 도면을 고쳐 보내기 전에 미리 보고, 한 번 묻고, 보낸다.
 *
 * '바뀐 도면' 줄과 경고 글은 서버가 전달할 때와 같은 셈으로 만든다. 여기서는 받은 글을 그리기만 한다.
 */

import { reasonText } from '../../shell/api';

export const NOTE_MSG = '공장에 남길 메모를 적어 주세요.';
export const PICK_MSG = '바꿀 도면을 골라 주세요.';
export const HOTFIX_TEXT = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';
/** 서버가 보내지 않고 되묻는 까닭. */
const ASK_CODES: Record<string, boolean> = { WORKED_DRAWING: true, ORDER_MADE: true, PEN_FINAL_LOST: true };
/** 묻는 사이에 공장 작업이 또 나아가면 서버가 다시 묻는다. 끝없이 묻지 않게 여기서 멈춘다. */
const MOST_ASKS = 3;

/** 이번에 보내려는 것. */
export interface SendPlan {
  sheets?: string[];
  /** 바꿀 도면을 직접 고른 시트. `시트 id:도면 key` 나 `시트 id:NEW` 다. */
  sheetPicks?: string[];
  picks?: string[];
  targets?: string[];
  mode?: string;
  retransfer?: boolean;
}

export interface Warning {
  text?: string;
  /** 한 줄로 줄인 글. 펜 화면의 보내기 창이 쓴다. */
  short?: string;
  /** 공장이 어디까지 했는지 적은 줄. */
  line?: string;
  /** 이미 작업한 도면의 열쇠. */
  ident?: string;
  order_made?: boolean;
}

/** 서버가 미리 셈한 결과. */
interface Preview {
  /** 지금 도면의 번호로 적은, 이번에 바뀌고 빠지는 도면. */
  changed?: { removed?: number[] } | null;
  changed_line?: string;
  warnings?: Warning[];
  error?: string | null;
  sheet_taken?: string[];
  targets_needed?: boolean;
}

/** 직원이 알고도 보내겠다고 한 것. 서버는 여기 없는 작업된 도면이 있으면 다시 묻는다. */
interface Ack {
  idents: string[];
  orderMade: boolean;
}

interface Gate {
  ok: boolean;
  ack: Ack;
}

interface PostBody {
  ack_worked?: string[];
  ack_order_made?: boolean;
  [name: string]: unknown;
}

interface PostAnswer {
  success?: boolean;
  cancelled?: boolean;
  message?: string;
  error?: string;
  data?: { code?: string; warnings?: Warning[] } | null;
}

/** 미리 보기 주소의 물음표 뒷부분. 보낼 것이 없어도 미리 보기를 받도록 빈 `sheet` 를 넣는다. */
function query({ sheets, sheetPicks, picks, targets, mode, retransfer }: SendPlan): string {
  const listed = (name: string, values?: string[] | null): string[] => (values || []).map((value) => `${name}=${encodeURIComponent(value || '')}`);
  const parts = [...listed('sheet', sheets), ...listed('sheetpick', sheetPicks), ...listed('pick', picks), ...listed('target', targets)];
  if (mode) parts.push(`mode=${encodeURIComponent(mode)}`);
  if (retransfer) parts.push('retransfer=1');
  if (!sheets?.length && !picks?.length) parts.push('sheet=');
  return parts.join('&');
}

/** 미리 보기를 받는다. 읽지 못했거나 권한이 없으면 null 이다. */
export async function preview(orderId: number | string, plan?: SendPlan | null): Promise<Preview | null> {
  try {
    const response = await fetch(`/api/orders/${orderId}/drawing/fix/progress?${query(plan || {})}`,
      { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const answer = await response.json() as { success?: boolean; data?: { plan?: Preview | null } | null } | null;
    return answer?.success === true ? answer.data?.plan || null : null;
  } catch (error) {
    console.warn('[drawing-fix] preview', error);
    return null;
  }
}

/** '바뀐 도면' 줄을 그린다. 바뀐 것이 없으면 감춘다. */
export function setChanged(element: HTMLElement | null, plan: Preview | null | undefined): void {
  if (!element) return;
  const text = plan?.changed_line || '';
  element.textContent = text;
  element.hidden = !text;
}

function node<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = '', children: Node[] = []): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag);
  element.className = className;
  if (text) element.textContent = text;
  element.append(...children);
  return element;
}

function button(className: string, text: string): HTMLButtonElement {
  const element = node('button', `dfx-btn ${className}`, text);
  element.type = 'button';
  return element;
}

function warningBox({ text, line }: Warning): HTMLElement {
  const lines = [node('div', 'dfx-warn__text', text)];
  if (line) lines.push(node('div', 'dfx-warn__line', line));
  return node('div', 'dfx-warn', '', lines);
}

/** <dialog> 를 모르는 브라우저에서는 같은 글을 브라우저 확인 창으로 묻는다. */
function askPlainly(warnings: Warning[], note: string): boolean {
  const texts = warnings.map(({ text, line }) => `${text}${line ? `\n${line}` : ''}`);
  return window.confirm(texts.join('\n\n') + (note ? `\n\n${note}` : ''));
}

/** 보내기 전 확인 창. 보내겠다고 하면 참이다. `host` 는 떠 있는 부트스트랩 창이다. 그 안에 붙여야 초점이 갇히지 않는다. */
export function ask(warnings: Warning[] | null | undefined, note: string, host?: Element | null): Promise<boolean> {
  const shown = (warnings || []).filter((warning) => warning?.text);
  const dialog = node('dialog', 'dfx-dialog');
  if (typeof dialog.showModal !== 'function') return Promise.resolve(askPlainly(shown, note));
  const head = node('div', 'dfx-dialog__head', '보내기 전 확인');
  head.id = 'dfx-dialog-head';
  dialog.setAttribute('aria-labelledby', head.id);
  const body = node('div', 'dfx-dialog__body', '', shown.map(warningBox));
  if (note) body.append(node('p', 'dfx-dialog__note mb-0', note));
  const cancel = button('dfx-btn--cancel', '취소');
  const go = button('dfx-btn--go', '그래도 보내기');
  dialog.append(head, body, node('div', 'dfx-dialog__foot', '', [cancel, go]));
  (host || document.body).append(dialog);
  return new Promise((resolve) => {
    let isGoing = false;
    cancel.addEventListener('click', () => { dialog.close(); });
    go.addEventListener('click', () => { isGoing = true; dialog.close(); });
    dialog.addEventListener('close', () => {
      dialog.remove();
      resolve(isGoing);
    });
    dialog.showModal();
    go.focus();
  });
}

export function noAck(): Ack {
  return { idents: [], orderMade: false };
}

/** 물어본 경고에서 서버에 실어 보낼 것을 모은다. */
export function ackOf(warnings: Warning[] | null | undefined): Ack {
  const asked = (warnings || []).filter(Boolean);
  return {
    idents: [...new Set(asked.flatMap(({ ident }) => (ident ? [ident] : [])))],
    orderMade: asked.some((warning) => warning.order_made),
  };
}

/**
 * 보내기 전에 한 번 묻는다. 경고가 있으면 확인 창으로, 없으면 `words` 로 묻는다.
 * 미리 보기를 받지 못했어도 묻는다. 보내면 바로 최종 도면이 되므로 묻지 않고 지나가는 길을 두지 않는다.
 * 서버가 거절할 계획이면 묻지 않는다. 보내도 아무것도 바뀌지 않는다.
 */
export async function gate(
  orderId: number | string, sending: SendPlan | null | Promise<SendPlan | null>, words: string | ((plan: Preview) => string),
  host?: Element | null, oldText?: string,
): Promise<Gate> {
  const chosen = await sending;
  const plan = chosen ? await preview(orderId, chosen) : null;
  if (!plan) return { ok: window.confirm(oldText || (typeof words === 'string' ? words : HOTFIX_TEXT)), ack: noAck() };
  if (plan.error) return { ok: true, ack: noAck() };
  const warnings = plan.warnings || [];
  if (!warnings.length) return { ok: window.confirm(typeof words === 'function' ? words(plan) : words), ack: noAck() };
  const ok = await ask(warnings, HOTFIX_TEXT, host);
  return { ok, ack: ok ? ackOf(warnings) : noAck() };
}

async function postJson(url: string, body: PostBody): Promise<PostAnswer> {
  const response = await fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body),
  });
  try {
    return await response.json() as PostAnswer | null || {};
  } catch {
    return { success: false, message: `응답을 해석할 수 없습니다. (${response.status})` };
  }
}

function isAsking({ success, data }: PostAnswer): boolean {
  return success !== true && Boolean(ASK_CODES[data?.code ?? '']);
}

/** 앞서 알고도 보내겠다고 한 것에 이번에 물어본 것을 더한다. */
function withAck(body: PostBody, warnings: Warning[]): PostBody {
  const { idents, orderMade } = ackOf(warnings);
  const before = body.ack_worked || [];
  return {
    ...body,
    ack_worked: [...before, ...idents.filter((ident) => !before.includes(ident))],
    ack_order_made: Boolean(body.ack_order_made) || orderMade,
  };
}

/** 보낸다. 서버가 되물으면 그 글로 묻고, 그래도 보내겠다고 하면 다시 보낸다. 그만두면 `cancelled` 가 참이다. */
export async function post(url: string, body: PostBody, host?: Element | null): Promise<PostAnswer> {
  let sending = body;
  let answer = await postJson(url, sending);
  for (let asks = 0; asks < MOST_ASKS && isAsking(answer); asks += 1) {
    const warnings = answer.data?.warnings || [{ text: reasonText(answer.error) || reasonText(answer.message) }];
    if (!await ask(warnings, HOTFIX_TEXT, host)) return { success: false, cancelled: true, message: '' };
    sending = withAck(sending, warnings);
    answer = await postJson(url, sending);
  }
  return answer;
}
