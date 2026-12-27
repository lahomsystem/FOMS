import { expect, it } from 'vitest';
import type { Confirm, ScheduleRow, Waiting } from '../../../frontend/my_tasks/lib/types';
import { dateBox, lateBox, unownedBox, unplannedBox, workingBox } from '../../../frontend/my_tasks/lib/parts';
import { cameText, confirmBadge, confirmLeft, confirmSub, dayAndLeft, dayLeft, waitingText } from '../../../frontend/my_tasks/lib/text';
import { build, drawn, words } from './rows';

const TODAY = '2026-12-24';

const confirm = (state: Confirm['state'], days: number | null, more: Partial<Confirm> = {}): Confirm => ({
  id: 9102, name: '김가상', phone: '', round: '2차', state, since: '', days, just_now: false, late: false, sub: '둘째 줄',
  due: '', files: [], can: [], ...more,
});

it('시공일까지 며칠인지 적는다. 지났으면 며칠 지났는지 적는다', () => {
  expect(dayAndLeft('2026-12-28', TODAY)).toBe('12/28(월) · D-4');
  expect([dayLeft(TODAY, TODAY), dayLeft('2026-12-22', TODAY), dayLeft('2027-01-02', TODAY)]).toEqual(['오늘', '2일 지남', 'D-9']);
});

it('도면이 온 때는 오늘 · 어제 · 날짜로 적는다', () => {
  expect(cameText('2026-12-24T14:20', TODAY)).toEqual(['오늘', '14:20']);
  expect(cameText('2026-12-23T17:05', TODAY)).toEqual(['어제', '17:05']);
  expect(cameText('2026-12-18T09:30', TODAY)).toEqual(['12/18', '09:30']);
});

it.each([
  [confirm('sent', 6), '6일', '보낸 지 6일'],
  [confirm('sent', 0), '오늘', '오늘 보냄'],
  [confirm('sent', 0, { just_now: true }), '방금', '방금 보냄'],
  [confirm('link', 2), '2일', '링크 만든 지 2일'],
  [confirm('link', 0, { just_now: true }), '방금', '방금 만듦'],
  [confirm('unsent', 3), '안 보냄', '도면 온 지 3일'],
  [confirm('append', 0), '안 보냄', '오늘 온 도면'],
  [confirm('failed', null), '안 보냄', '안 보냄'],
  [confirm('unsure', 1), '확인 필요', '확인 필요'],
])('고객 컨펌이 며칠째인지 휴대폰과 PC 의 말로 적는다 %#', (row, phone, desk) => {
  expect([confirmLeft(row), confirmBadge(row)]).toEqual([phone, desk]);
});

it('아직 안 보낸 도면만 둘째 줄 앞에 온 지 며칠인지 붙인다', () => {
  expect(confirmSub(confirm('unsent', 3))).toBe('도면 온 지 3일 · 둘째 줄');
  expect(confirmSub(confirm('unsent', null))).toBe('둘째 줄');
  expect(confirmSub(confirm('failed', 3))).toBe('둘째 줄');
});

it('도면팀 작업 중은 이틀 넘은 것이 몇 건인지 적고, 펼치면 주문마다 시공일이 보인다', () => {
  const rows: Waiting[] = [
    { id: 1, name: '장임시', days: 4, just_now: false, kind: 'construction', due: '2026-12-31' },
    { id: 2, name: '임가정', days: 1, just_now: false, kind: 'as', due: '' },
  ];
  expect(words(drawn(workingBox(rows, new Set())))).toBe('도면팀 작업 중 2건 · 이틀 넘음 1건');
  const lines = [...drawn(workingBox(rows, new Set(['working']))).querySelectorAll('li')].map(words);
  expect(lines).toEqual(['장임시 #1시공 12/31(목) · 4일째', '임가정 #2AS 방문일 미정 · 1일째']);
  expect(waitingText({ id: 1, name: '', days: null, just_now: false, kind: 'construction', due: '' })).toBe('');
});

it('실측한 지 한 달 넘은 주문은 접힌 한 줄이고, 펼치면 실측한 날과 주문으로 가는 고리가 있다', () => {
  const rows = [{ id: 9301, name: '노가상', phone: '', measured: '2026-11-10', item: '' }];
  expect(words(drawn(unplannedBox([], new Set(), 'phone')))).toBe('');
  expect(words(drawn(unplannedBox(rows, new Set(), 'phone')))).toBe('시공일 미정 · 실측한 지 한 달 넘음 1건');
  const opened = drawn(unplannedBox(rows, new Set(['unplanned']), 'phone'));
  expect(words(opened)).toContain('실측 11/10(화)');
  expect(opened.querySelector('a')?.getAttribute('href')).toBe('/erp/orders/9301/mobile');
});

it('시공일 칸은 오늘부터 고를 수 있고, 고객 이름에 든 기호는 글자 그대로 적는다', () => {
  const input = drawn(dateBox(build([], { id: 9, name: '<b>가"나' }), TODAY)).querySelector('input');
  expect([input?.getAttribute('min'), input?.getAttribute('aria-label')]).toEqual([TODAY, '<b>가"나 시공일']);
});

it('시공일이 지난 주문은 접힌 한 줄이고, 펼치면 시공일과 남은 일이 나온다', () => {
  const rows: ScheduleRow[] = [{
    date: '2026-12-22', kind: 'construction', id: 7, name: '김가상', phone: '', item: '', address: '', tags: [['risk', '출고 전'], ['warn', '잔금 48만']],
  }];
  expect(words(drawn(lateBox([], new Set(), 'desk')))).toBe('');
  expect(words(drawn(lateBox(rows, new Set(), 'desk')))).toBe('시공일 지남 · 시공 완료 전 1건');
  expect(words(drawn(lateBox(rows, new Set(['late']), 'desk')))).toContain('시공 12/22(화) · 출고 전 · 잔금 48만');
});

it('담당 없는 주문은 시공일이 지난 건수를 함께 적고, 펼치면 적힌 이름과 시공일이 나온다', () => {
  const rows = [
    { id: 1, name: '김가상', manager: '', due: '2026-12-22' },
    { id: 2, name: '이가상', manager: '없는직원', due: '2026-12-28' },
    { id: 3, name: '박가상', manager: '', due: '' },
  ];
  expect(words(drawn(unownedBox(rows, TODAY, new Set(), 'desk')))).toBe('담당 없는 주문 3건 · 시공일 지남 1건');
  const lines = [...drawn(unownedBox(rows, TODAY, new Set(['unowned']), 'desk')).querySelectorAll('li')].map(words);
  expect(lines).toEqual(['김가상 #1시공 12/22(화) · 2일 지남', '이가상 #2없는직원 · 시공 12/28(월) · D-4', '박가상 #3시공일 미정']);
  expect(drawn(unownedBox([], TODAY, new Set(), 'desk')).childElementCount).toBe(0);
});
