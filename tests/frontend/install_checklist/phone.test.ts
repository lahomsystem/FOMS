/** 기사님 휴대폰의 체크리스트 — 목록, 확인, 위치 보기, 완료 준비. 스크립트는 화면에서처럼 한 번만 읽는다. */
import { beforeAll, beforeEach, expect, test, vi } from 'vitest';
import { settled } from '../support/screen';
import { json, startServer, type Server } from '../support/server';

const CHECK = 'POST /api/orders/7/install-checklist/check';
const row = (id: string, no: number, more = {}) => ({ id, no, text: `내용 ${id}`, changed: false, done: false, ...more });
const LIST = {
  order_id: 7, total: 3, done: 1, can: true,
  sheets: [
    { id: 's-1', no: 1, view: '/d/1.png', rows: [row('a', 1, { x: 739, y: 520, changed: true }), row('b', 2, { done: true, x: 0, y: 0 })] },
    { id: 's-2', no: 2, view: '/d/2.png', rows: [row('c', 1)] }],
};

const $ = <T extends HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;
const swap = (): boolean => document.dispatchEvent(new Event('foms:main-content-swapped'));
const press = async (selector: string): Promise<void> => { $(selector).click(); await settled(); };
let server: Server, toast: ReturnType<typeof vi.fn>;

function show(list: object = LIST): void {
  const data = JSON.stringify(list).replace(/"/g, '&quot;');
  document.body.innerHTML = `<div class="erp-construction-dashboard">
    <a data-cl-line data-cl="${data}"><b data-cl-line-text></b></a>
    <article data-fld-detail><a data-fld-drawing-stage href="/d/1.png"><img data-fld-drawing-img></a><div data-cl-list data-cl="${data}" hidden></div>
      <button data-fld-src="/d/1.png"></button><button data-fld-src="/d/2.png"></button></article>
    <div data-foms-cgate-sheet data-order-id="" hidden><div class="foms-cgate-body"></div></div></div>`;
  swap();
}

beforeAll(async () => { await import('../../../frontend/install_checklist/phone/main'); });
beforeEach(() => {
  server = startServer();
  server.on(CHECK, () => json({ success: true, data: {} }));
  toast = vi.fn();
  vi.stubGlobal('fomsShowToast', toast);
  show();
});

test('지금 고른 도면의 줄과 번호만 보이고, 도면을 바꾸면 따라 바뀐다', async () => {
  expect($('.cl-h em').textContent).toBe('2개 중 1개 확인');
  expect($('[data-cl-list] [data-cl-row="a"]').textContent).toContain('바뀜1. 내용 a');
  expect(document.querySelectorAll('.cl-draw .ck-pin')).toHaveLength(2);
  expect($('.cl-draw .ck-pin').style.left).toBe('50%');
  $('[data-fld-drawing-stage]').setAttribute('href', '/d/2.png');
  await settled();
  expect($('.cl-h em').textContent).toBe('1개 중 0개 확인');
  expect(document.querySelectorAll('.cl-draw .ck-pin')).toHaveLength(0);
  expect(Array.from(document.querySelectorAll('.cl-th small'), (each) => each.textContent)).toEqual(['1/2', '0/1']);
});

test('확인하면 저장하고, 첫 화면 카드의 수도 함께 바뀐다', async () => {
  await press('[data-cl-list] [data-cl-tick][data-cl-row="a"]');
  expect(server.sentTo(CHECK)[0]!.body).toEqual({ sheet_id: 's-1', item_id: 'a', checked: true });
  expect($('[data-cl-line-text]').textContent).toBe('시공 체크리스트 · 3개 중 2개 확인');
  expect($('.cl-h em').className).toBe('all');
});

test('확인을 저장하면 앱이 받아 둔 옛 화면을 버린다', async () => {
  const invalidateFragmentCache = vi.fn();
  vi.stubGlobal('FOMS_ERP_SHELL', { invalidateFragmentCache });
  await press('[data-cl-list] [data-cl-tick][data-cl-row="a"]');
  expect(invalidateFragmentCache).toHaveBeenCalledExactlyOnceWith(true);
});

test('저장하지 못하면 되돌리고 까닭을 알린다', async () => {
  server.on(CHECK, () => json({ success: false, error: '도면팀이 지운 내용입니다.' }, 409));
  await press('[data-cl-list] [data-cl-tick][data-cl-row="a"]');
  expect($('.cl-h em').textContent).toBe('2개 중 1개 확인');
  expect($('[data-cl-list] [data-cl-row="a"]').textContent).toContain('바뀜');
  expect(toast).toHaveBeenCalledWith('도면팀이 지운 내용입니다.');
});

test('번호를 누르면 도면 크게 보기 대신 위치 보기가 열리고, 확인하면 다음 위치로 간다', async () => {
  const opened = vi.fn();
  $('[data-fld-drawing-stage]').addEventListener('click', opened);
  await press('.cl-draw [data-cl-row="a"]');
  expect(opened).not.toHaveBeenCalled();
  expect($('[data-vw-title]').textContent).toBe('도면 1 · 위치 2곳 중 1번째');
  await press('[data-vw-tick]');
  expect(server.sentTo(CHECK)).toHaveLength(1);
  expect($('[data-vw-title]').textContent).toBe('도면 1 · 위치 2곳 중 2번째');
  expect($('[data-vw-tick]').textContent).toBe('확인 취소');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  expect(document.querySelector('.vw')).toBeNull();
});

test('완료 준비에는 모든 도면에서 남은 줄만 보인다', async () => {
  const gate = $('[data-foms-cgate-sheet]');
  gate.dataset.orderId = '7';
  gate.hidden = false;
  await settled();
  expect(Array.from(gate.querySelectorAll('.cl-t'), (each) => each.textContent)).toEqual(['✓도면 1바뀜내용 a', '✓도면 2내용 c']);
  await press('[data-cl-gate] [data-cl-row="c"]');
  expect(gate.querySelectorAll('.cl-t')).toHaveLength(1);
  gate.dataset.orderId = '8';
  await settled();
  expect($('[data-cl-gate]').hidden).toBe(true);
});

test('보기만 할 수 있으면 눌러도 바뀌지 않는다', async () => {
  show({ ...LIST, can: false });
  await press('[data-cl-list] [data-cl-tick][data-cl-row="a"]');
  expect(server.requests).toHaveLength(0);
  expect($('.cl-h em').textContent).toBe('2개 중 1개 확인');
});
