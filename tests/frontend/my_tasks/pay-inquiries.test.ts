import { expect, it } from 'vitest';
import type { MyTasks, PayInquiry } from '../../../frontend/my_tasks/lib/types';
import { todoBody } from '../../../frontend/my_tasks/desk/todo';
import { todoList } from '../../../frontend/my_tasks/phone/todo';
import { need, textOf } from '../support/screen';
import { drawn, words } from './rows';

const URL = '/erp/settlement?tab=installer-pay&ip_month=2026-12&ip_open=key&ip_ask=3';
const inquiry = (more: Partial<PayInquiry> = {}): PayInquiry => ({
  id: 3, worker: '가람', month: '2026-12', day: '2026-12-09', customer: '김가상', item: '붙박이장', reason: '자수가 달라요', message: '<b>2자</b> 더 있어요',
  came_at: '2026-12-24T09:10:00+09:00', url: URL, ...more,
});
const tasks = (asked: PayInquiry[]): MyTasks => ({
  today: '2026-12-24', counts: { todo: asked.length, late: 0, risky: 0 }, as_drawings: [], confirms: [], payments: [], holds: [], pay_inquiries: asked, waiting: [],
  builds: [], unbuilt: [], overdue: [], unpaid_after: [], schedule: [], undated: [], unplanned: [], unowned: [],
});
const desk = (...asked: PayInquiry[]) => drawn(todoBody(tasks(asked), new Set()));
const phone = (...asked: PayInquiry[]) => drawn(todoList(tasks(asked), new Set()));

it('PC 에서는 누가 무엇을 물었는지와 답하러 가는 단추가 보인다', () => {
  const box = desk(inquiry(), inquiry({ id: 4, day: '', customer: '', item: '', message: '' }));
  expect(textOf(box, '.dwrd-sec')).toBe('기사님 시공비 문의 2');
  const [first, second] = [...box.querySelectorAll('.dwrd-it')].map(words);
  expect(first).toContain('가람 기사님');
  expect(first).toContain('자수가 달라요 · 시공 12/9(수) · 김가상 · 붙박이장');
  expect(first).toContain('<b>2자</b> 더 있어요');
  expect(second).toContain('자수가 달라요 · 12월 전체');
  expect(need(box, 'a').getAttribute('href')).toBe(URL);
});

it('휴대폰에서는 줄을 누르면 바로 그 시공비로 간다', () => {
  const box = phone(inquiry());
  expect(words(box)).toContain('기사님 시공비 문의 1건');
  expect(words(need(box, 'a')).replace(/\s/g, '')).toContain('가람기사님자수가달라요시공12/9(수)·김가상·붙박이장·<b>2자</b>더있어요');
  expect(need(box, '.mytask-row a').getAttribute('href')).toBe(URL);
});

it('문의가 없으면 할 일을 모두 마쳤다고 한다', () => {
  expect(words(desk())).toBe('할 일을 모두 마쳤습니다.');
  expect(words(phone())).not.toContain('시공비 문의');
});
