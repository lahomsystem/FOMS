import { afterEach, expect, it, vi } from 'vitest';

import { startChannelStats } from '../../../frontend/company_admin/home';

const GOOD = {
  readiness: 'ok',
  metrics: { delivery_success_rate: 95, duplicate_rate: 2, parse_success_rate: 90 },
  queue: { backlog_count: 0 },
};

function draw(): HTMLElement {
  document.body.innerHTML = `<div id="card"><button data-channel-refresh></button><b data-channel-push>-</b>
    <b data-channel-duplicate>-</b><b data-channel-parse>-</b><b data-channel-backlog>-</b><p data-channel-alerts>옛 글</p></div>`;
  return document.querySelector('#card') as HTMLElement;
}

/** 서버가 `body` 로 답할 때의 카드. */
async function show(body: unknown, status = 200) {
  const text = typeof body === 'string' ? body : JSON.stringify(body);
  const ask = vi.fn(async (_url: string) => new Response(text, { status }));
  vi.stubGlobal('fetch', ask);
  const card = draw();
  startChannelStats(card);
  await settle();
  const numbers = [...card.querySelectorAll('b')].map((one) => one.textContent);
  return { card, ask, numbers, alerts: alertsOf(card) };
}

const settle = () => new Promise((done) => setTimeout(done, 5));
const alertsOf = (card: HTMLElement) => card.querySelector('[data-channel-alerts]')?.innerHTML.split('<br>');

afterEach(() => vi.restoreAllMocks());

it('지표를 단위와 함께 채우고, 경계에 걸친 값은 경고하지 않는다', async () => {
  const { ask, numbers, alerts } = await show(GOOD);
  expect(ask.mock.calls).toEqual([['/api/channel/health']]);
  expect(numbers).toEqual(['95%', '2%', '90%', '0건']);
  expect(alerts).toEqual(['']);
});

it('값이 없으면 줄표를 보인다', async () => {
  expect((await show({})).numbers).toEqual(['-', '-', '-', '-']);
});

it('503 으로 온 지표도 읽고, 나쁜 값마다 한 줄씩 경고한다', async () => {
  const bad = { delivery_success_rate: 94.9, duplicate_rate: 2.1, parse_success_rate: 89.9 };
  const answer = { readiness: 'fail', flag_violations: ['A', 'B'], metrics: bad, queue: { backlog_count: 3 } };
  const { numbers, alerts } = await show(answer, 503);
  expect(numbers).toEqual(['94.9%', '2.1%', '89.9%', '3건']);
  expect(alerts).toEqual([
    '⚠️ Push 성공률이 95% 미만입니다.',
    '⚠️ 중복 비율이 2%를 초과했습니다.',
    '⚠️ 파싱 성공률이 낮습니다.',
    '⚠️ 시스템 상태가 fail입니다: A, B',
  ]);
});

it('까닭 없이 fail 이면 설정을 보라고 알린다', async () => {
  const { alerts } = await show({ ...GOOD, readiness: 'fail', flag_violations: [] }, 503);
  expect(alerts).toEqual(['⚠️ 채널톡 연동 환경변수 또는 Worker가 정상 설정되지 않았습니다 (readiness: fail).']);
});

it.each([
  [{ error: '막힘', message: '다른 글' }, 403, '막힘'],
  [{ message: '다른 글' }, 500, '다른 글'],
  [{}, 500, 'Network response was not ok'],
  ['', 500, 'Network response was not ok'],
  ['서버가 쉽니다', 502, '서버가 쉽니다'],
  ['', 200, 'Empty response'],
])('%j(%i) 를 받으면 까닭을 보인다', async (body, status, reason) => {
  const log = vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const { numbers, alerts } = await show(body, status);
  expect(alerts).toEqual([`상태를 불러올 수 없습니다. (${reason})`]);
  expect(numbers).toEqual(['-', '-', '-', '-']);
  expect(log).toHaveBeenCalledOnce();
});

it('성공 답이 JSON 이 아니면 읽기 오류를 보인다', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const { alerts } = await show('<b>글</b>');
  expect(alerts?.join()).toMatch(/^상태를 불러올 수 없습니다. \(.*JSON.*\)$/);
});

it('서버가 준 글을 태그로 읽지 않는다', async () => {
  const { card } = await show({ readiness: 'fail', flag_violations: ['<img src=x>'] }, 503);
  expect(card.querySelector('img')).toBeNull();
});

it('새로고침을 누르면 다시 불러온다', async () => {
  const { card, ask } = await show(GOOD);
  ask.mockImplementation(async () => new Response(JSON.stringify({ queue: { backlog_count: 7 } })));
  card.querySelector('button')?.click();
  await settle();
  expect(ask).toHaveBeenCalledTimes(2);
  expect(card.querySelector('[data-channel-backlog]')?.textContent).toBe('7건');
});

it('지표가 null 이어도 불러오기 실패로 보지 않는다', async () => {
  const { numbers, alerts } = await show({ metrics: null });
  expect(alerts).toEqual(['']);
  expect(numbers).toEqual(['-', '-', '-', '-']);
});

it('성공률이 null 이면 0 으로 보고 알린다', async () => {
  const { alerts } = await show({
    metrics: { delivery_success_rate: null, duplicate_rate: null, parse_success_rate: null },
  });
  expect(alerts).toEqual(['⚠️ Push 성공률이 95% 미만입니다.', '⚠️ 파싱 성공률이 낮습니다.']);
});
