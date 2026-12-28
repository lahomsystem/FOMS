/** 거래명세서 화면 시험이 함께 쓰는 화면과 자료. 이름과 금액은 모두 지어낸 것이다. */

import { onTestFinished, vi } from 'vitest';
import type { Line, Statement } from '../../../frontend/partner_bills/statement/types';
import { need, plainHtml, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Server } from '../support/server';

export const API = '/api/partner-statements';

/** 템플릿을 문서에 붙이고, 서버가 채워 주던 값을 뿌리에 단다. */
export function mount(template: string, rootSelector: string, values: Record<string, string>): HTMLElement {
  const box = document.createElement('div');
  box.innerHTML = plainHtml(template).replace(/<(script|link)\b[^>]*>(<\/script>)?/g, '');
  document.body.append(box);
  onTestFinished(() => box.remove());
  const root = need(box, rootSelector);
  Object.entries(values).forEach(([name, value]) => root.setAttribute(name, value));
  return root;
}

/** 화면을 떠나는 일은 실제로 하지 않고 어디로 가려 했는지만 적는다. */
export function watchLeaving(): string[] {
  const went: string[] = [];
  const spy = vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { went.push(url); });
  onTestFinished(() => spy.mockRestore());
  return went;
}

/** 묻는 창에 정해 둔 답을 하고, 물은 글을 적는다. */
export function answerWith(kind: 'confirm' | 'prompt', answer: boolean | string | null): string[] {
  const asked: string[] = [];
  vi.stubGlobal(kind, (text: string) => { asked.push(text); return answer; });
  return asked;
}

export function line(values: Partial<Line> = {}): Line {
  return { ref: '1-1', name: '슬라이딩', spec: '3700', qty: '12.5', unit: '자', source: 'auto', unit_price: 100000, amount: 1250000,
    basis: '가로 3,700 ÷ 300', width: 3700, width_minus: 0, width_reason: '', ...values };
}

export const customLine = line({ ref: '1-2', name: '커스텀: 선반', qty: 1, unit: '개', source: 'custom', unit_price: null, amount: null, width: null,
  basis: '' });

export function statement(values: Partial<Statement> = {}): Statement {
  return { id: 7, version: 3, status: 'DRAFT', status_text: '초안', order_id: 101, date: '2026-12-16', needs: [], total: 1250000,
    supply: 1136364, vat: 113636, groups: [{ ref: '1', title: '슬라이딩', subtotal: 1250000, item_uid: 'u1', lines: [line(), customLine] }],
    partner_org_id: 4, ...values };
}

/** 서버 흉내를 켜고 화면 코드를 새로 읽어 시작한다. */
export async function open(entry: () => Promise<unknown>, prepare: (server: Server) => void): Promise<Server> {
  const server = startServer();
  prepare(server);
  vi.resetModules();
  await entry();
  await settled();
  return server;
}

export async function type(field: HTMLInputElement, value: string, event = 'input'): Promise<void> {
  field.value = value;
  field.dispatchEvent(new Event(event, { bubbles: true }));
  await settled();
}

/** 글자가 꼭 맞는 단추. */
export function buttonNamed(root: ParentNode, name: string): HTMLButtonElement {
  const found = Array.from(root.querySelectorAll('button')).find((b) => b.textContent === name || b.getAttribute('aria-label') === name);
  if (!found) throw new Error(`"${name}" 단추가 없습니다.`);
  return found;
}

export async function pressNamed(root: ParentNode, name: string): Promise<void> {
  buttonNamed(root, name).click();
  await settled();
}
