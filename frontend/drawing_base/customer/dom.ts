/** 고객에게 보내기 · 고객 확인 창들이 함께 쓰는 작은 도구. */

import { reasonText } from '../../shell/api';

type Maybe<T> = T | null | undefined;

/** 답을 받지 못했으면 `thrown` 이 참이고, 답이 JSON 이 아니면 `data` 가 null 이다. */
export interface Answer<T> {
  status: number;
  data: T | null;
  thrown: boolean;
}

/** 서버가 거절할 때 까닭을 적는 자리. */
export interface Refusal {
  success?: boolean;
  message?: unknown;
  error?: unknown;
  /** 보류한 주문이라 물었더니 그냥 닫았다. 잘못된 일이 아니므로 실패 글을 적지 않는다. */
  left_as_is?: boolean;
}

export function q<T extends Element = HTMLElement>(root: Maybe<ParentNode>, selector: string): T | null {
  return root ? root.querySelector<T>(selector) : null;
}

export function attr(element: Maybe<Element>, name: string): string {
  return element ? String(element.getAttribute(name) || '') : '';
}

/** 글을 적고 보여 준다. 글이 비었으면 감춘다. */
export function show(element: Maybe<Element>, text: string): void {
  if (!element) return;
  element.textContent = text;
  element.classList.toggle('d-none', !text);
}

export function setDisabled(control: Maybe<HTMLButtonElement | HTMLInputElement>, isOff: boolean): void {
  if (control) control.disabled = isOff;
}

/** 칸에 적힌 글. 칸이 없으면 빈 글이다. */
export function typed(root: Maybe<ParentNode>, selector: string): string {
  return String(q<HTMLInputElement | HTMLTextAreaElement>(root, selector)?.value || '').trim();
}

/** 이벤트가 난 요소. 문서 자체에서 난 것이면 없다. */
export function targetOf(event: Event): Element | null {
  return event.target instanceof Element ? event.target : null;
}

/** 부트스트랩 창을 연 단추. */
export function openerOf(event: Event): Element | null {
  return (event as Event & { relatedTarget?: Element | null }).relatedTarget ?? null;
}

/** 속성에 담긴 JSON 을 읽는다. 읽을 수 없거나 묶음이 아니면 null 이다. */
export function readJson<T extends object>(text: string): Partial<T> | null {
  try {
    const value = JSON.parse(text) as unknown;
    return value && typeof value === 'object' && !Array.isArray(value) ? value as Partial<T> : null;
  } catch {
    return null;
  }
}

/** 같은 저장이 두 번 닿아도 서버가 한 번만 처리하게 붙이는 열쇠. */
export function newKey(prefix: string): string {
  try {
    if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  } catch { /* 난수를 못 만들면 아래 값으로 대신한다. */ }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

/** 저장을 부탁하고 답을 읽는다. 연결이 끊기면 브라우저가 준 까닭을 그대로 던진다. */
export async function sendJson<T extends object>(
  url: string, body: object, headers: Record<string, string> = {},
): Promise<Answer<T & Refusal>> {
  const response = await fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...headers },
    body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null) as (T & Refusal) | null;
  return { status: response.status, data, thrown: false };
}

/** 저장을 부탁한다. 연결이 끊겨도 던지지 않는다. */
export async function postJson<T extends object>(url: string, body: object): Promise<Answer<T & Refusal>> {
  try {
    return await sendJson<T>(url, body);
  } catch {
    return { status: 0, data: null, thrown: true };
  }
}

/** 서버가 적은 까닭. 적힌 것이 없으면 상태 번호나 끊겼다는 글이다. */
export function reasonOf({ data, status, thrown }: Answer<Refusal>): string {
  return reasonText(data?.message) || reasonText(data?.error) || (thrown ? '네트워크 오류' : `HTTP ${status}`);
}

/**
 * 문서에서 한 번만 시작한다.
 *
 * 내 할 일 화면은 옛 스크립트를 싣는다. 그 탭에서 도면 화면으로 옮겨 와도 단추 하나에 두 스크립트가 붙지 않도록 옛 스크립트와 같은 표시를 쓴다.
 */
export function startOnce(mark: string, start: () => void): void {
  const marks = window as unknown as Record<string, unknown>;
  if (marks[mark]) return;
  marks[mark] = true;
  start();
}
