import { expect, test } from 'vitest';
import { need, settled, textOf, textsOf } from '../support/screen';
import { cut, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { open, shapeOf, STATS } from './records-screens';
import type { Opened } from './records-screens';

const ROOT = '#change-reason-stats';
const NUMBERS = {
  required: 3, attached: 2, skipped: 1,
  by_code: [{ label: '고객 요청', count: 2 }, { label: '<b>그 밖</b>', count: 0 }],
};
const answered = (data: object): Reply => () => json({ success: true, data });

const ANSWERS: [string, Reply][] = [
  ['숫자', answered(NUMBERS)],
  ['모두 붙은 때', answered({ ...NUMBERS, attached: 3, skipped: 0 })],
  ['기록이 없는 때', answered({ required: 0, attached: 0, skipped: 0, by_code: [] })],
  ['까닭 있는 실패', () => json({ success: false, error: '권한이 없습니다.' }, 403)],
  ['까닭 없는 실패', () => json({ success: false }, 500)],
  ['글로 온 성공', () => json({ success: 'true', data: NUMBERS })],
  ['빈 답', () => json(null)],
  ['끊긴 인터넷', () => cut],
  ['JSON 이 아닌 답', () => page(502)],
];

const resultOf = ({ main, calls }: Opened) => ({ shape: shapeOf(need(main, ROOT)), calls });

async function pick({ main }: Opened, days: string): Promise<void> {
  const select = need<HTMLSelectElement>(main, '[data-role="days"]');
  select.value = days;
  select.dispatchEvent(new Event('change', { bubbles: true }));
  await settled();
}

test.each(ANSWERS)('%s 을(를) 옛 화면과 똑같이 그린다', async (_name, reply) => {
  const before = resultOf(await open('old', 'reasons', { replies: { [STATS]: reply } }));
  const after = resultOf(await open('new', 'reasons', { replies: { [STATS]: reply } }));
  expect(after).toEqual(before);
  expect(after.shape).not.toContain('불러오는 중');
});

test('처음에는 30일을 세고, 기간을 바꾸면 다시 센다', async () => {
  const screen = await open('new', 'reasons', { replies: { [STATS]: answered(NUMBERS) } });
  await pick(screen, '7');
  expect(screen.server.requests.map((sent) => sent.query)).toEqual([{ days: '30' }, { days: '7' }]);
  expect(screen.main.querySelectorAll('[data-role="rows"] tr')).toHaveLength(2);
});

test('입력률은 물은 저장 가운데 사유가 붙은 비율이다', async () => {
  const { main } = await open('new', 'reasons', { replies: { [STATS]: answered(NUMBERS) } });
  expect(textsOf(main, '.fs-4')).toEqual(['3', '2', '1', '67']);
  expect(main.querySelectorAll('.border-warning')).toHaveLength(1);
  expect(textsOf(main, '[data-role="rows"] td')).toEqual(['고객 요청', '2', '<b>그 밖</b>', '0']);
});

test('다시 세다 실패하면 앞의 숫자는 두고 까닭을 적는다', async () => {
  const shapes = [];
  for (const side of ['old', 'new'] as const) {
    const screen = await open(side, 'reasons', { replies: { [STATS]: answered(NUMBERS) } });
    screen.server.on(STATS, () => cut);
    await pick(screen, '90');
    expect(textOf(screen.main, '[data-role="rows"]')).toBe('집계를 불러오지 못했습니다: Failed to fetch');
    shapes.push(shapeOf(need(screen.main, ROOT)));
  }
  expect(shapes[1]).toBe(shapes[0]);
});
