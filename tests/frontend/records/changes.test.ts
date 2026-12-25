import { describe, expect, test, vi } from 'vitest';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { MY_CHANGES, open, shapeOf } from './records-screens';
import type { Opened, Side } from './records-screens';

const LIST = '#events-container';
const REVERT = 'POST /api/orders/12/change-events/7/compensate';
const BAD = '<img src=x onerror="alert(1)">';

const EVENT = {
  id: 7, order_id: 12, event_type: 'STAGE_CHANGED', customer_name: '시험손님가', when: '2026-12-16 09:00', what_label: '단계 변경',
  how_text: '접수 → 실측', reason: '고객 요청', is_override: false,
};
const EVENTS = [
  EVENT,
  { ...EVENT, id: 8, is_override: true, reason: '' },
  { ...EVENT, id: 9, event_type: 'CHANGE_REVERTED' },
  { ...EVENT, id: 10, event_type: 'CHANGE_REVERTED', is_override: true },
  { ...EVENT, id: 11, customer_name: null, when: null, what_label: null, how_text: null, reason: null },
  { ...EVENT, id: 12, customer_name: BAD, when: BAD, what_label: BAD, how_text: BAD, reason: BAD },
];

const listed = (events: object[], total = events.length): Reply => () => json({ success: true, events, total });

async function reviseWith(side: Side, reply: Reply, reason: string, agree = true): Promise<Opened> {
  const screen = await open(side, 'changes', { replies: { [MY_CHANGES]: listed(EVENTS), [REVERT]: reply }, agree });
  await press(screen.main, `${LIST} button`);
  need<HTMLTextAreaElement>(screen.main, '#revert-reason').value = reason;
  await press(screen.main, '#btn-confirm-revert');
  return screen;
}

/** 옛 화면과 새 화면에서 똑같아야 하는 것. */
function resultOf({ main, alerts, confirms, calls }: Opened) {
  return { list: shapeOf(need(main, LIST)), dialog: shapeOf(need(main, '#revertModal')), alerts, confirms, calls,
    isOpen: need(main, '#revertModal').classList.contains('show') };
}

const ANSWERS: [string, Reply][] = [
  ['목록', listed(EVENTS)],
  ['적힌 총수가 다른 목록', listed([EVENT], 250)],
  ['빈 목록', listed([])],
  ['까닭 있는 실패', () => json({ success: false, message: '사용자를 찾을 수 없습니다.' }, 401)],
  ['까닭 없는 실패', () => json({ success: false }, 500)],
  ['JSON 이 아닌 답', () => page(502)],
  ['끊긴 인터넷', () => cut],
  ['목록이 빠진 답', () => json({ success: true })],
];

test.each(ANSWERS)('%s 를 옛 화면과 똑같이 그린다', async (_name, reply) => {
  const before = resultOf(await open('old', 'changes', { replies: { [MY_CHANGES]: reply } }));
  const after = resultOf(await open('new', 'changes', { replies: { [MY_CHANGES]: reply } }));
  // 없는 칸을 읽었다는 말에는 코드 속 이름이 들어 있어 그 말만 뺀다.
  const plain = (shape: string): string => shape.replace(/(네트워크 오류: )Cannot read[^<]*/, '$1');
  expect({ ...after, list: plain(after.list) }).toEqual({ ...before, list: plain(before.list) });
  expect(after.list).not.toBe('');
});

const REVERTS: [string, Reply, string, boolean][] = [
  ['성공', () => json({ success: true }), '  잘못 눌렀음 ', true],
  ['서버가 거절', () => json({ success: false, message: '이미 되돌린 변경입니다.' }, 409), '잘못 눌렀음', true],
  ['까닭 없는 거절', () => json({ success: false, error: '안 됨' }, 400), '잘못 눌렀음', true],
  ['끊김', () => cut, '잘못 눌렀음', true],
  ['사유 없음', () => cut, '   ', true],
  ['묻는 창에서 취소', () => cut, '잘못 눌렀음', false],
];

test.each(REVERTS)('되돌리기 %s 이(가) 옛 화면과 똑같다', async (_name, reply, reason, agree) => {
  const before = resultOf(await reviseWith('old', reply, reason, agree));
  const after = resultOf(await reviseWith('new', reply, reason, agree));
  expect(after).toEqual(before);
});

describe('새 화면', () => {
  test('카드마다 표시와 단추를 가려 그린다', async () => {
    const { main, calls } = await open('new', 'changes', { replies: { [MY_CHANGES]: listed(EVENTS) } });
    expect(calls).toEqual([{ url: '/api/me/change-events?limit=200', init: undefined }]);
    expect(textOf(main, `${LIST} > .mb-3`)).toBe('총 6건의 변경 이력');
    const cards = Array.from(main.querySelectorAll('.event-card'));
    expect(cards.map((card) => card.className)).toEqual([
      'event-card card', 'event-card card override', 'event-card card reverted', 'event-card card reverted override',
      'event-card card', 'event-card card']);
    expect(cards.map((card) => card.querySelectorAll('button').length)).toEqual([1, 1, 0, 0, 1, 1]);
    expect(cards.map((card) => card.querySelectorAll('.event-reason').length)).toEqual([1, 0, 1, 1, 0, 1]);
    expect(textsOf(main, '.badge.ms-2')).toEqual(['긴급 권한 사용', '되돌림', '긴급 권한 사용', '되돌림']);
    expect(main.querySelector('.event-card a')?.getAttribute('href')).toBe('/edit/12?open=erp-order');
  });

  test('기록에 든 태그는 글로만 보인다', async () => {
    const { main } = await open('new', 'changes', { replies: { [MY_CHANGES]: listed([{ ...EVENT, customer_name: BAD, when: BAD, what_label: BAD, how_text: BAD, reason: BAD }]) } });
    await press(main, `${LIST} button`);
    expect(main.querySelectorAll('img')).toHaveLength(0);
    expect(textOf(main, '.event-card a')).toBe(BAD);
    expect(textOf(main, '.event-reason span')).toBe(BAD);
    expect(textOf(main, '#revert-event-info .event-change')).toBe(BAD);
  });

  test('기다리는 동안만 불러오는 중이 보인다', async () => {
    const waiting = delayed();
    const { main } = await open('new', 'changes', { replies: { [MY_CHANGES]: () => waiting.reply } });
    expect(need(main, '#loading').hidden).toBe(false);
    waiting.send(json({ success: true, events: [], total: 0 }));
    await settled();
    expect(need(main, '#loading').hidden).toBe(true);
  });

  test('인터넷이 끊겨도 불러오는 중은 사라진다', async () => {
    const { main } = await open('new', 'changes', { replies: { [MY_CHANGES]: () => cut } });
    expect(need(main, '#loading').hidden).toBe(true);
  });

  test('사유를 적고 되돌리면 창을 닫고 목록을 다시 받는다', async () => {
    const { main, server, alerts, confirms, calls } = await reviseWith('new', () => json({ success: true }), ' 잘못 눌렀음 ');
    expect(confirms).toEqual(['정말 이 변경을 되돌리시겠습니까?']);
    expect(alerts).toEqual(['✓ 변경이 성공적으로 되돌려졌습니다.']);
    expect(server.sentTo(REVERT)).toMatchObject([{ body: { reason: '잘못 눌렀음' } }]);
    expect(calls[1]?.init?.headers).toEqual({ 'Content-Type': 'application/json' });
    expect(need(main, '#revertModal').classList.contains('show')).toBe(false);
    expect(server.sentTo(MY_CHANGES)).toHaveLength(2);
    expect(main.querySelectorAll('.event-card')).toHaveLength(6);
  });

  test('사유가 없거나 취소하면 아무것도 보내지 않는다', async () => {
    const empty = await reviseWith('new', () => cut, '  ');
    expect(empty.alerts).toEqual(['되돌리기 사유를 입력해주세요.']);
    expect(empty.confirms).toEqual([]);
    expect(empty.calls).toHaveLength(1);
    const canceled = await reviseWith('new', () => cut, '까닭', false);
    expect(canceled.alerts).toEqual([]);
    expect(canceled.calls).toHaveLength(1);
    expect(need(canceled.main, '#revertModal').classList.contains('show')).toBe(true);
  });

  test('다시 열면 앞서 적은 사유가 비고 고른 기록이 바뀐다', async () => {
    const { main } = await reviseWith('new', () => json({ success: false, message: '안 됨' }), '앞 사유');
    const second = need(main, '.event-card.override:not(.reverted)');
    await press(second, 'button');
    expect(need<HTMLTextAreaElement>(main, '#revert-reason').value).toBe('');
    need<HTMLTextAreaElement>(main, '#revert-reason').value = '둘째';
    const sent = vi.fn(() => json({ success: true }));
    vi.stubGlobal('fetch', async (url: string) => { sent(); expect(url).toMatch(/change-events\/8\/compensate|\/me\//); return json({ success: true, events: [], total: 0 })(); });
    await press(main, '#btn-confirm-revert');
    expect(sent).toHaveBeenCalledTimes(2);
  });
});

test('답을 기다리다 새로고침을 누르면 옛 화면처럼 목록이 두 벌 이어진다', async () => {
  const counts: number[] = [];
  for (const side of ['old', 'new'] as const) {
    const waiting = delayed();
    const { main } = await open(side, 'changes', { replies: { [MY_CHANGES]: () => waiting.reply } });
    need(main, '#btn-refresh-events').click();
    waiting.send(json({ success: true, events: [EVENT], total: 1 }));
    await settled();
    counts.push(main.querySelectorAll('.event-card').length);
  }
  expect(counts).toEqual([2, 2]);
});
