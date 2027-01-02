/** 시공비 고치기 창이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { dayFixButton, lineFixButton, openFix } from '../../../frontend/crew_pay/tab/entries/override';
import type { Fix } from '../../../frontend/crew_pay/tab/entries/fix-form';
import type { DayLine } from '../../../frontend/crew_pay/tab/line-types';
import type { Day, Person } from '../../../frontend/crew_pay/tab/types';
import { need, press, settled } from '../support/screen';
import { cut, delayed } from '../support/server';
import type { Reply } from '../support/server';
import { ALT, ENTRIES_API, OK, choose, entriesIn, look, save, windowsSame, write } from './entries-support';
import type { Ways } from './entries-support';
import { bad, fixToday, good } from './support';

const POST = `POST ${ENTRIES_API}`;
const VOID = `${POST}/77/void`;
const DAY = '2026-11-05';
const NUMBER = 'input:not([type=radio])';
const [RATE, UNITS, PEOPLE, AMOUNT] = [0, 1, 2, 3];
const PERSON: Person = { worker: '가나다', worker_key: 'key-1' };
const LINE: DayLine = {
  order_id: 501, item_ref: 'r1', item_name: '붙박이장', customer_name: '시험 고객', item_units: 9.3, share: 4.65, units: 4.65,
  unit_price: 10000, amount: 46500, auto_amount: 46500,
};
const TEAM: DayLine = { ...LINE, co_workers: [{ worker: '라마바' }, { worker: '사아자', override_entry_id: null }] };
const FIXED: DayLine = { ...LINE, overridden: true, override_entry_id: 77, override_mode: 'AMOUNT', amount: 50000 };
const DAY_DATA: Day = {
  day: DAY, units: 3.5, min_units: 5, far_km: 96, freight: 20000, freight_auto: 20000, freight_entry_id: null, fill: 60000, fill_auto: 60000, fill_entry_id: null,
};

type Act = (root: HTMLElement) => Promise<unknown> | void;
type Replies = () => Record<string, Reply>;
const none: Replies = () => ({ [VOID]: () => good({ id: 78 }) });

const lineSame = (line: DayLine, act: Act, replies = none) => windowsSame({
  old: (names, tab) => (names.run('lineFixButton', tab, PERSON, DAY, line) as HTMLElement).click(),
  now: (tab) => lineFixButton(tab, PERSON, DAY, line).click(),
}, replies, act);
const daySame = (day: Day, target: 'FREIGHT' | 'FILL', act: Act) => windowsSame({
  old: (names, tab) => (names.run('dayFixButton', tab, PERSON, day, target) as HTMLElement).click(),
  now: (tab) => dayFixButton(tab, PERSON, day, target).click(),
}, none, act);
const reason = (root: HTMLElement, text = ' 계단이 좁음 '): void => write(root, 'textarea', text);
const nothing = (): void => undefined;

fixToday();

describe('여는 모습', () => {
  it.each([
    ['보통', LINE], ['함께 시공', TEAM], ['이미 고침', FIXED], ['함께 시공하고 이미 고침', { ...TEAM, override_entry_id: 77 }],
    ['함께한 분만 고침', { ...LINE, co_workers: [{ worker: '라마바', override_entry_id: 9 }] }], ['자수 0', { ...LINE, units: 0, override_mode: 'AMOUNT' }],
    ['빈 값', { order_id: 501 }], ['null 값', { ...LINE, units: null, unit_price: null, amount: null, auto_amount: null, item_name: '', customer_name: null, item_units: null }],
    ['자동 금액 0', { ...LINE, auto_amount: 0, amount: 0 }], ['글로 온 숫자', { ...LINE, units: '4.65', unit_price: '10000', auto_amount: '46500', amount: '46500' }],
  ] as [string, DayLine][])('%s', async (_name, line) => { await lineSame(line, nothing); });
  it('나누기 전 자수와 사람 수를 되짚는다', async () => {
    const cases = [[10, 5, 5], [10, 3.33, 3.33], [10, 5, 2.5], [10, 0, 5], [10, 5, 7], [10, 20, 10], [0, 1, 4], [10, 5, 0.004], [7, null, 3.5], [10, 3.33, -1], [10, 4, 3.33]];
    for (const [item_units, share, units] of cases) await lineSame({ ...LINE, item_units, share, units: units as number }, nothing);
  });
  it('함께 고친 자수는 고친 뒤의 나누기 전 자수로 채운다', async () => {
    const seen: string[][] = [];
    for (const shared of [[17.6, 2, 8.8], [17.5, 3, 5.83], [18.8, 2, 8.8]]) {
      const line = { ...TEAM, item_units: 15.6, share: 7.8, units: shared[2], units_overridden: true, shared_units: shared[0], shared_people: shared[1] };
      await lineSame(line, (root) => {
        seen.push(Array.from(root.querySelectorAll<HTMLInputElement>('.s-ip-fld-cols input'), ({ value }) => value).slice(1));
      });
    }
    expect(seen.filter((_row, at) => at % 2 === 0)).toEqual([['17.6', '2'], ['17.5', '3'], ['8.8', '1']]);
    expect(seen.filter((_row, at) => at % 2 === 1)).toEqual(seen.filter((_row, at) => at % 2 === 0));
  });
  it('운임과 채움', async () => {
    const changes = [{}, { far_km: null }, { far_km: 0, freight: 0, freight_auto: 0 }, { freight_entry_id: 77, fill_entry_id: 77, freight_auto: null, fill_auto: undefined }, { units: null, min_units: 4.5 }];
    for (const change of changes) for (const target of ['FREIGHT', 'FILL'] as const) await daySame({ ...DAY_DATA, ...change }, target, nothing);
  });
  it('단추 없이 바로 연다', async () => {
    const fix: Fix = { target: 'ITEM', person: PERSON, day: DAY, line: LINE, auto: 46500, current: 46500 };
    const ways: Ways = { old: (names, tab) => names.run('openFix', tab, fix), now: (tab) => openFix(tab, fix) };
    await windowsSame(ways, none, nothing);
  });
});

describe('단가와 자수로 고치기', () => {
  it('보내는 값', async () => {
    const result = await lineSame(LINE, (root) => { reason(root); write(root, NUMBER, '12,000', RATE); return save(root); });
    expect(entriesIn(result)).toEqual([{
      kind: 'OVERRIDE', work_date: DAY, worker_name: '가나다', override_target: 'ITEM', override_mode: 'RATE_UNITS', auto_amount: 46500, reason: '계단이 좁음',
      order_id: 501, item_ref: 'r1', snapshot: { item_name: '붙박이장', item_units: 9.3 }, override_units: 4.65, override_rate: 12000,
    }]);
  });
  it.each(['', '0', '-3', '1.5', '10.005', '많이', '1,000'])('칸이 "%s" 일 때', async (text) => {
    for (const at of [RATE, UNITS, PEOPLE]) await lineSame(LINE, (root) => { reason(root); write(root, NUMBER, text, at); return save(root); });
  });
  it('자수가 0 인 줄은 단가와 자수로만 고친다', async () => {
    const result = await lineSame({ ...LINE, units: 0, override_mode: 'AMOUNT' }, (root) => { reason(root); write(root, NUMBER, '3', UNITS); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ override_mode: 'RATE_UNITS' }]);
  });
});

describe('금액으로 고치기', () => {
  it.each(['', '0', '-500', '46,500', '1.5', '많이', '51,000'])('금액이 "%s" 일 때', async (text) => {
    for (const line of [LINE, FIXED]) await lineSame(line, (root) => { choose(root, 'AMOUNT'); reason(root); write(root, NUMBER, text, AMOUNT); return save(root); });
  });
  it('0 원은 보내고, 자동 금액과 같으면 막는다', async () => {
    const withAmount = (text: string) => lineSame(LINE, (root) => { choose(root, 'AMOUNT'); reason(root); write(root, NUMBER, text, AMOUNT); return save(root); });
    const zero = entriesIn(await withAmount('0'));
    expect(zero).toMatchObject([{ override_mode: 'AMOUNT', amount: 0 }]);
    expect(zero[0]).not.toHaveProperty('override_units');
    expect(entriesIn(await withAmount('46500'))).toEqual([]);
  });
  it.each(['FREIGHT', 'FILL'] as const)('%s', async (target) => {
    for (const text of ['0', '30,000', '20,000', '60,000', '']) await daySame(DAY_DATA, target, (root) => { reason(root); write(root, NUMBER, text); return save(root); });
    const result = await daySame({ ...DAY_DATA, freight_entry_id: 77, fill_entry_id: 77 }, target, (root) => { reason(root); write(root, NUMBER, '1'); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ override_target: target, replaces: 77, amount: 1 }]);
    expect(entriesIn(result)[0]).not.toHaveProperty('order_id');
  });
});

describe('함께 시공한 분', () => {
  it('아무도 고치지 않았으면 함께 고친다', async () => {
    const result = await lineSame(TEAM, (root) => { reason(root); write(root, NUMBER, '9000', RATE); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ together: 'FIRST' }]);
  });
  it.each(['ALL', 'ONE'])('이미 고친 줄이면 먼저 고른다: %s', async (value) => {
    const line = { ...TEAM, override_entry_id: 77 };
    const result = await lineSame(line, async (root) => { reason(root); const blocked = await save(root); choose(root, value); return [blocked, await save(root)]; });
    expect(entriesIn(result)).toMatchObject([{ together: value, replaces: 77 }]);
  });
});

describe('함께 시공한 분의 운임', () => {
  const together: Day = { ...DAY_DATA, freight_with: [{ worker: '라마바', override_entry_id: null }] };
  it('아무도 고치지 않았으면 함께 고친다', async () => {
    const result = await daySame(together, 'FREIGHT', (root) => { reason(root); write(root, NUMBER, '35000'); return save(root); });
    expect(entriesIn(result)).toMatchObject([{ override_target: 'FREIGHT', amount: 35000, together: 'FIRST' }]);
  });
  it.each(['ALL', 'ONE'])('이미 고친 운임이면 먼저 고른다: %s', async (value) => {
    for (const day of [{ ...together, freight_entry_id: 77 }, { ...together, freight_with: [{ worker: '라마바', override_entry_id: 9 }] }]) {
      const result = await daySame(day, 'FREIGHT', async (root) => {
        reason(root);
        write(root, NUMBER, '1');
        const blocked = await save(root);
        choose(root, value);
        return [blocked, await save(root)];
      });
      expect(entriesIn(result)).toMatchObject([{ together: value }]);
    }
  });
  it('함께 바뀌지 않는 때를 창에 알린다', async () => {
    const said = async (day: Partial<Day>, target: 'FREIGHT' | 'FILL' = 'FREIGHT'): Promise<string> => {
      let text = '';
      await daySame({ ...DAY_DATA, ...day }, target, (root) => { text = root.textContent ?? ''; });
      return text;
    };
    const fixedMate = { worker: '라마바', override_entry_id: 9 };
    expect(await said({ freight_apart: ['사아자'] })).toContain('여기서 고쳐도 사아자 님 운임은 바뀌지 않습니다');
    expect(await said({ freight_entry_id: 77, freight_with: [fixedMate] })).toContain('라마바 님 운임은 고친 그대로 남으니');
    expect(await said({ freight_with: [fixedMate] })).not.toContain('고친 그대로 남으니');
    expect(await said({ freight_with: [{ worker: '라마바', locked: true }] })).toContain('라마바 님 줄의 [확인 풀기]를 먼저');
    expect(await said({ freight_apart: ['사아자'], freight_with: [{ worker: '라마바', locked: true }] }, 'FILL')).not.toMatch(/사아자|라마바/);
  });
  it.each([['ALL', []], ['ONE', [{ together: 'ONE', amount: 35000 }]]])('함께한 분의 줄이 잠겨 있으면 이 사람만 고친다: %s', async (value, sent) => {
    const day = { ...DAY_DATA, freight_with: [{ worker: '라마바', locked: true }] };
    const result = await daySame(day, 'FREIGHT', (root) => { reason(root); write(root, NUMBER, '35000'); choose(root, value); return save(root); });
    expect(entriesIn(result)).toMatchObject(sent);
  });
  it('채움은 함께 고치지 않는다', async () => {
    const result = await daySame(together, 'FILL', (root) => { reason(root); write(root, NUMBER, '1'); return save(root); });
    expect(entriesIn(result)[0]).not.toHaveProperty('together');
  });
});

describe('까닭과 되돌리기', () => {
  it('까닭이 없으면 저장하지 않는다', async () => {
    const result = await lineSame(LINE, (root) => { reason(root, '   '); return save(root); });
    expect(entriesIn(result)).toEqual([]);
  });
  it('되돌리려면 까닭이 있어야 한다', async () => {
    const result = await lineSame(FIXED, async (root) => {
      await press(root, ALT);
      const refused = look(root);
      reason(root);
      await press(root, ALT);
      return refused;
    });
    expect(result.sent.filter(({ method }) => method === 'POST')).toMatchObject([{ path: `${ENTRIES_API}/77/void`, body: { reason: '계단이 좁음' } }]);
  });
  it.each([400, 403, 409, 500])('%s 이면 까닭을 보인다', async (status) => {
    const refuse: Reply = () => bad(status, '이미 마감한 달입니다.');
    await lineSame(FIXED, async (root) => { reason(root); const seen = await save(root); await press(root, ALT); return seen; }, () => ({ [POST]: refuse, [VOID]: refuse }));
  });
  it('끊김', async () => { await lineSame(LINE, (root) => { reason(root); return save(root); }, () => ({ [POST]: () => cut })); });
  it('답이 늦을 때 겹쳐 눌러도 한 번만 보내고, 그동안 고친 칸도 미리 보인다', async () => {
    const waiting: ReturnType<typeof delayed>[] = [];
    const replies: Replies = () => { const late = delayed(); waiting.push(late); return { [POST]: () => late.reply }; };
    const result = await lineSame(LINE, async (root) => {
      reason(root);
      await press(root, OK);
      need(root, OK).click();
      write(root, NUMBER, '7000', RATE);
      const during = look(root);
      waiting[waiting.length - 1]?.send(good({ id: 1 }));
      await settled();
      return during;
    }, replies);
    expect(entriesIn(result)).toHaveLength(1);
  });
});
