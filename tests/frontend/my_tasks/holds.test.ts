import { beforeEach, expect, it, onTestFinished, vi } from 'vitest';
import { closeCover, isCovered } from '../../../frontend/my_tasks/lib/overlays';
import { closeRow, toggleRow } from '../../../frontend/my_tasks/lib/open-row';
import type { HoldCheck, MyTasks } from '../../../frontend/my_tasks/lib/types';
import { todoBody } from '../../../frontend/my_tasks/desk/todo';
import { todoList } from '../../../frontend/my_tasks/phone/todo';
import { anOrder, dialog, HOLD, openPage, press } from '../order_hold/scene';
import { need, settled, textOf } from '../support/screen';
import { json, startServer } from '../support/server';
import { drawn, words } from './rows';

const TODAY = '2026-12-29';

const hold = (more: Partial<HoldCheck> = {}): HoldCheck => ({
  id: 7, name: '홍길동', phone: '010-0000-0000', item: '붙박이장 외 1', reason: '고객 답을 기다림', only: [], memo: '', check_date: TODAY,
  late: false, due: '2027-01-15', can: true, ...more,
});
const late = hold({ id: 8, name: '김가상', check_date: '2026-12-26', late: true, only: ['신발장'], memo: '오후에 전화', due: '' });

const tasks = (holds: HoldCheck[]): MyTasks => ({
  today: TODAY, counts: { todo: holds.length, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], holds, pay_inquiries: [], waiting: [],
  builds: [], unbuilt: [], overdue: [], unpaid_after: [], schedule: [], undated: [], unplanned: [], unowned: [],
});
const desk = (...holds: HoldCheck[]) => drawn(todoBody(tasks(holds), new Set()));
const phone = (...holds: HoldCheck[]) => drawn(todoList(tasks(holds), new Set()));
const openers = (box: Element) => [...box.querySelectorAll<HTMLElement>('[data-hold-do]')].map(({ dataset }) => [dataset.holdDo, dataset.orderId]);

beforeEach(() => closeRow());

it('PC 줄에는 확인할 날과 까닭, 두 단추가 있다', () => {
  const box = desk(late, hold());
  expect(textOf(box, '.dwrd-sec')).toBe('보류 확인 2 · 확인일 지남 1');
  const [first, second] = [...box.querySelectorAll('.dwrd-it')].map(words);
  expect(first).toContain('김가상 #8확인일 3일 지남');
  expect(first).toContain('시공일 미정 · 붙박이장 외 1');
  expect(first).toContain('고객 답을 기다림 · 신발장만 멈춤 · 오후에 전화');
  expect(second).toContain('홍길동 #7오늘 확인');
  expect(openers(box)).toEqual([['more', '8'], ['free', '8'], ['more', '7'], ['free', '7']]);
});

it('휴대폰 줄은 눌러 펼치면 두 단추와 [주문 열기]가 나온다', () => {
  expect(openers(phone(late))).toEqual([]);
  expect(words(phone(late))).toContain('보류 확인 1건확인일 빠른 순확인일 지남 1건 — 더 기다릴지 보류를 풀지 골라 주세요');
  toggleRow('hold:8');
  const box = phone(late);
  expect(need(box, '.mytask-row').className).toContain('is-late');
  expect(words(need(box, '.mytask-open'))).toBe('12/26(토)에 다시 확인하기로 한 주문입니다.오후에 전화더 기다리기보류 풀기주문 열기 →');
  expect(openers(box)).toEqual([['more', '8'], ['free', '8']]);
});

it('바꿀 권한이 없으면 단추 대신 까닭을 적는다', () => {
  toggleRow('hold:7');
  for (const box of [desk(hold({ can: false })), phone(hold({ can: false }))]) {
    expect(openers(box)).toEqual([]);
    expect(words(box)).toContain('보류를 바꿀 권한이 없습니다.');
  }
});

it('보류가 없으면 전과 같이 할 일을 모두 마쳤다고 한다', () => {
  expect(words(desk())).toBe('할 일을 모두 마쳤습니다.');
  expect(words(phone())).toBe('✓ 할 일을 모두 마쳤습니다.');
});

it('줄의 단추로 연 창에서 저장하면 화면을 새로 읽지 않고 저장했다고 알린다', async () => {
  openPage(desk(hold()).innerHTML);
  const server = startServer();
  server.on('GET /api/orders/7/hold', () => json({ success: true, data: anOrder({ hold: HOLD }) }));
  server.on('PATCH /api/orders/7/hold', () => json({ success: true, data: anOrder({ hold: HOLD, version: 4 }) }));
  const add = vi.spyOn(document, 'addEventListener');
  await import('../../../frontend/order_hold/main');
  const added = [...add.mock.calls];
  add.mockRestore();
  const saved = vi.fn();
  document.addEventListener('foms:hold-saved', saved, { once: true });
  onTestFinished(() => { for (const [type, listener, options] of added) document.removeEventListener(type, listener as EventListener, options); });

  need(document.body, '[data-hold-do="more"]').click();
  await settled();
  expect(textOf(document.body, '.hd-dlg h2')).toBe('언제 다시 확인할까요?');
  expect(isCovered()).toBe(true);
  await press('ok');
  expect(dialog()).toBeNull();
  expect(saved).toHaveBeenCalledOnce();
  expect(textOf(document.body, '.hd-toast')).toContain('더 기다립니다');
  expect(sessionStorage.getItem('foms:hold-toast')).toBeNull();

  need(document.body, '[data-hold-do="free"]').click();
  await settled();
  closeCover();
  expect([dialog(), isCovered()]).toEqual([null, false]);
});
