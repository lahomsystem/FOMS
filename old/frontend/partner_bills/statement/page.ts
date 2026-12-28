/** 지금 열린 명세서와 고치는 중인 값, 서버로 보내는 길, 화면 아래쪽 알림 글. */
import { el, part } from '../lib/dom';
import { call } from '../lib/request';
import type { Edit, Statement } from './types';

export type Page = {
  root: HTMLElement;
  api: string;
  id: string;
  stmt: Statement;
  /** 저장 전에 고친 단가와 금액(줄 번호로 찾는다). */
  edits: Record<string, Edit>;
  /** 고른 도면. 0부터 세고 -1 은 전체다. */
  pick: number;
  /** 큰 그림 자리에 보이는 도면. */
  bigAt: number;
  draw: () => void;
};

export function won(n: number | null | undefined): string { return n == null ? '' : Number(n).toLocaleString('ko-KR'); }

export function status(page: Page, text: string): void { part(page.root, '[data-pse-status]').textContent = text || ''; }

export function input(className: string, value: string | number | null | undefined, label: string): HTMLInputElement {
  const node = el('input', 'foms-pse__input ' + className);
  node.value = value == null ? '' : String(value);
  node.setAttribute('aria-label', label);
  return node;
}

export function editList(page: Page): Edit[] { return Object.values(page.edits); }

/** 고친 값이 남아 있으면 먼저 저장하라고 알리고 참을 준다. */
export function mustSaveFirst(page: Page): boolean {
  if (!editList(page).length) return false;
  status(page, '고친 값을 먼저 저장해 주세요.');
  return true;
}

/** 보고 있는 판과 함께 보낸다. 거절되면 까닭을 알리고 null 을 준다. */
export async function post<T>(page: Page, path: string, body: object = {}): Promise<T | null> {
  const res = await call<T>(page.api + '/' + page.id + path, { version: page.stmt.version, ...body });
  if (res.ok) return res.data;
  status(page, res.error);
  return null;
}

/** 새로 계산된 명세서를 받아 다시 그린다. 고치던 값은 버리고, 풀리거나 옮겨 붙은 값이 있으면 알린다. */
export function accept(page: Page, stmt: Statement): void {
  page.edits = {};
  page.stmt = stmt;
  page.draw();
  lost(page, stmt);
}

export async function act(page: Page, path: string, body?: object): Promise<Statement | null> {
  const stmt = await post<Statement>(page, path, body);
  if (stmt) accept(page, stmt);
  return stmt;
}

function lost(page: Page, data: Statement): void {
  const list = data.lost_edits || [];
  if (list.length) status(page, '다시 계산하면서 확인할 값이 있습니다:' + list.join(' / '));
}

export function button(text: string, className: string, handler: () => Promise<unknown>): HTMLButtonElement {
  const b = el('button', 'foms-ps__btn ' + className, text);
  b.type = 'button';
  lockWhile(b, handler);
  return b;
}

/** 누르는 동안 잠가 두 번 눌리지 않게 한다. */
export function lockWhile(b: HTMLButtonElement, handler: () => unknown): void {
  b.addEventListener('click', async function () {
    b.disabled = true;
    try { await handler(); } finally { b.disabled = false; }
  });
}
