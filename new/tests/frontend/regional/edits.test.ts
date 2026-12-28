/** 날짜 칸과 표 안의 칸을 고쳤을 때 보내는 요청 · 안내 · 줄 색, 그리고 찾은 줄 표시. */

import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import type { Mock } from 'vitest';
import { startDateEdits } from '../../../frontend/regional/date-edit';
import { startHighlight } from '../../../frontend/regional/highlight';
import { startInlineEdits } from '../../../frontend/regional/inline-edit';
import { applyShippingDateColors } from '../../../frontend/regional/row-colors';
import { need, textOf } from '../support/screen';
import { cut, json, startServer } from '../support/server';
import type { Reply, Server } from '../support/server';

// 체크 칸 파일은 읽히는 순간 알림 자리와 부트스트랩을 찾는다.
vi.hoisted(() => {
  document.body.innerHTML = '<div id="status-toast"><div class="toast-body"></div></div>';
  Object.assign(globalThis, { bootstrap: { Toast: class { show(): void { /* 그리지 않는다 */ } } } });
});

const TODAY = '2030-01-05';
const SAVE = 'POST /api/update_order_field';
const SHIPPING = 'shipping_scheduled_date';

let server: Server;
let reload: Mock<() => void>;
let alerts: Mock<(message: string) => void>;
let leaving: AbortController;

beforeEach(() => {
  vi.useFakeTimers();
  server = startServer();
  server.on(SAVE, () => json({ success: true }));
  reload = vi.fn<() => void>();
  vi.spyOn(window.location, 'reload').mockImplementation(reload);
  alerts = vi.fn<(message: string) => void>();
  vi.stubGlobal('alert', alerts);
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  vi.spyOn(console, 'log').mockImplementation(() => undefined);
  leaving = new AbortController();
  onTestFinished(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    document.body.replaceChildren();
  });
});

/** 칸 하나가 있는 줄을 띄운다. */
function openField(kind: 'editable-date' | 'inline-edit', field: string, rowClass = '', section = ''): HTMLInputElement {
  document.body.innerHTML = `<div id="${section}"><table><tbody><tr class="construction-row ${rowClass}"><td>
    <input class="${kind}" data-order-id="7" data-field="${field}" value="2030-01-01"></td></tr></tbody></table></div>`;
  startDateEdits(TODAY, leaving.signal);
  startInlineEdits(leaving.signal);
  return need<HTMLInputElement>(document, 'input');
}

function change(input: HTMLInputElement, value: string): void {
  input.dispatchEvent(new Event('focus'));
  input.value = value;
  input.dispatchEvent(new Event('change'));
  input.dispatchEvent(new Event('blur'));
}

const wait = (ms: number) => vi.advanceTimersByTimeAsync(ms);
const saved = (field: string, value: string) => ({ order_id: '7', field_name: field, new_value: value });
const bodies = (): unknown[] => server.sentTo(SAVE).map(({ body }) => body);

describe('날짜 칸', () => {
  it('저장하면 초록으로 칠했다가 되돌린다', async () => {
    const input = openField('editable-date', 'scheduled_date');
    change(input, '2030-02-01');
    await wait(0);
    expect(bodies()).toEqual([saved('scheduled_date', '2030-02-01')]);
    expect(input.style.backgroundColor).toBe('#d4edda');
    await wait(1500);
    expect(input.style.backgroundColor).toBe('');
    expect(reload).not.toHaveBeenCalled();
  });

  it.each([['2030-01-04', 'SCHEDULED'], [TODAY, 'SHIPPED_PENDING'], ['2030-01-06', 'SHIPPED_PENDING']])(
    '상차일이 %s 이면 상태를 %s 로 맞추고 새로 고친다', async (date, status) => {
      change(openField('editable-date', SHIPPING), date);
      await wait(500);
      expect(bodies()).toEqual([saved(SHIPPING, date), saved('status', status)]);
      expect(reload).toHaveBeenCalledTimes(1);
    });

  it.each([['', '', ''], [TODAY, 'as-order-row', ''], [TODAY, '', 'section-completed']])(
    '날짜를 지웠거나 AS · 완료된 줄이면 상태는 두고 새로 고친다 (%s %s %s)', async (date, rowClass, section) => {
      change(openField('editable-date', SHIPPING, rowClass, section), date);
      await wait(500);
      expect(bodies()).toEqual([saved(SHIPPING, date)]);
      expect(reload).toHaveBeenCalledTimes(1);
    });

  it.each<[string, Reply, string]>([
    ['서버가 거절하면', () => json({ success: false, message: '고칠 수 없습니다.' }), '오류: 고칠 수 없습니다.'],
    ['통신이 끊기면', () => cut, '네트워크 오류가 발생했습니다.'],
  ])('%s 까닭을 알리고 상태를 건드리지 않는다', async (_, reply, message) => {
    server.on(SAVE, reply);
    change(openField('editable-date', SHIPPING), TODAY);
    await wait(2000);
    expect(alerts.mock.calls).toEqual([[message]]);
    expect(bodies()).toHaveLength(1);
    expect(reload).not.toHaveBeenCalled();
  });
});

describe('표 안의 칸', () => {
  it('Enter 로 한 번만 저장하고, 알린 뒤 새로 고친다', async () => {
    const input = openField('inline-edit', SHIPPING);
    input.focus();
    input.value = TODAY;
    input.dispatchEvent(new KeyboardEvent('keypress', { key: 'Enter' }));
    await wait(0);
    expect(bodies()).toEqual([saved(SHIPPING, TODAY)]);
    expect(textOf(document, '.toast.bg-success')).toBe('주문 #7의 상차예정일이 성공적으로 업데이트되었습니다.');
    await wait(500);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('고치지 않고 떠나면 저장하지 않는다', async () => {
    change(openField('inline-edit', SHIPPING), '2030-01-01');
    await wait(0);
    expect(bodies()).toEqual([]);
  });

  it('서버 글은 태그가 섞여 있어도 글자로만 보이고 3초 뒤 사라진다', async () => {
    server.on(SAVE, () => json({ success: false, message: '<b>안 됩니다</b>' }));
    const input = openField('inline-edit', SHIPPING);
    change(input, TODAY);
    await wait(0);
    expect(textOf(document, '.toast.bg-danger')).toBe('오류: <b>안 됩니다</b>');
    expect(input.style.backgroundColor).toBe('#f8d7da');
    await wait(3000);
    expect(document.querySelector('.toast')).toBeNull();
    expect(input.style.backgroundColor).toBe('');
  });

  it('통신이 끊기면 알리고 새로 고치지 않는다', async () => {
    server.on(SAVE, () => cut);
    change(openField('inline-edit', SHIPPING), TODAY);
    await wait(1000);
    expect(textOf(document, '.toast.bg-danger')).toBe('서버 통신 중 오류가 발생했습니다.');
    expect(reload).not.toHaveBeenCalled();
  });
});

it.each(['editable-date', 'inline-edit'] as const)('다른 화면으로 옮긴 뒤에는 새로 고치지 않는다 (%s)', async (kind) => {
  change(openField(kind, SHIPPING), '');
  await wait(0);
  leaving.abort();
  await wait(500);
  expect(bodies()).toHaveLength(1);
  expect(reload).not.toHaveBeenCalled();
});

it('상차일이 같은 줄은 같은 색이고, 날짜를 지운 줄은 색이 빠진다', () => {
  const row = (date: string) => `<tr class="construction-row"><td><input data-field="${SHIPPING}" value="${date}"></td></tr>`;
  document.body.innerHTML = `<table>${['2030-01-09', '2030-01-02', '', '2030-01-09'].map(row).join('')}</table>`;
  const colors = () => Array.from(document.querySelectorAll('tr'), ({ style }) => style.backgroundColor + style.getPropertyPriority('background-color'));
  applyShippingDateColors();
  expect(colors()).toEqual(['#f1f8e9important', '#e3f2fdimportant', '', '#f1f8e9important']);
  need<HTMLInputElement>(document, 'input').value = '';
  applyShippingDateColors();
  expect(colors()).toEqual(['', '#e3f2fdimportant', '', '#f1f8e9important']);
});

it('찾은 말이 든 줄을 모두 표시하고 첫 줄로 옮겨 간다', () => {
  document.body.innerHTML = '<table><tr data-order-id="1"><td>책장</td></tr><tr data-order-id="2"><td>Desk A</td></tr><tr data-order-id="3"><td>desk B</td></tr></table>';
  const moved = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => undefined);
  const marked = () => Array.from(document.querySelectorAll<HTMLElement>('.highlight-row'), (row) => row.dataset.orderId);
  startHighlight('');
  expect(marked()).toEqual([]);
  startHighlight('DESK');
  expect(marked()).toEqual(['2', '3']);
  expect(moved.mock.contexts).toEqual([need(document, '[data-order-id="2"]')]);
});
