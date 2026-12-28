/** 설정의 AS 항목, 기사님별 지급 방식, 지난 버전이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press } from '../support/screen';
import type { Reply } from '../support/server';
import { BODY, SAVE, SETTINGS_API, expectSame, look, opened, savedBy, settingsData, tick, write } from './settings-support';
import { MONTH_API, fixToday, good, monthData } from './support';
import type { Opened, Setup } from './support';

type Fill = (screen: Opened) => Promise<unknown> | void;
interface Payload { price_versions: { as_items: object[] }[]; workers: { name: string }[] }

const ACCOUNTS = [
  { id: 11, name: '가나다', username: 'test-a' }, { id: 12, name: '사아자', username: 'test-b' },
  { id: 13, name: '차카타', username: 'test-c' }, { id: 14, name: '차카타', username: 'test-d' },
];
/** 지급 방식 네 가지. */
const TAX_TYPES = 4;
const NAMES = ['가나다', '사아자', '차카타', '파하'];

/** 새 이름은 달 자료에서 온다. */
function monthOf(names: string[]): Reply {
  const [person] = (monthData() as { people: object[] }).people;
  return () => good(monthData({ people: names.map((worker) => ({ ...person, worker, worker_key: `key-${worker}` })) }));
}

function setupOf(settings: unknown, extra: object = {}, names = NAMES): Setup {
  const data = { version: 7, settings, accounts: ACCOUNTS, ...extra };
  return { replies: { [`GET ${MONTH_API}`]: monthOf(names), [`GET ${SETTINGS_API}`]: () => good(data), [`PUT ${SETTINGS_API}`]: () => good({ version: 8, settings }) } };
}

async function saveWith(fill: Fill, settings: unknown = settingsData(), extra: object = {}, names = NAMES): Promise<{ sent: Payload | null; message: string }> {
  const result = await expectSame(setupOf(settings, extra, names), opened(async (screen) => {
    await fill(screen);
    const before = look(screen);
    await press(screen.root, SAVE);
    return [need(screen.root, '[data-settlement-ip-settings-msg]').textContent, before];
  }));
  const [body] = savedBy(result) as { settings: Payload }[];
  return { sent: body?.settings ?? null, message: (result.seen as string[])[0] as string };
}
/** 마지막 버전이 고치는 버전이다. */
const asItems = (sent: Payload | null): object[] => sent?.price_versions[sent.price_versions.length - 1]?.as_items ?? [];
const pressIn = ({ root }: Opened, selector: string): Promise<void> => press(need(root, BODY), selector);

fixToday();

describe('AS 항목', () => {
  const withNew = (label: string, amount: string): Fill => async (screen) => {
    await pressIn(screen, '[data-ip-add-as]');
    write(screen, '[data-ip-as-row] [data-ip-label]', label, -1);
    write(screen, '[data-ip-as-row] [data-ip-price]', amount, -1);
  };
  it('새 항목을 더해 저장한다', async () => {
    const { sent } = await saveWith(withNew('문짝 교체', '1,500'));
    expect(asItems(sent)).toHaveLength(3);
    expect(asItems(sent)[2]).toMatchObject({ label: '문짝 교체', amount: 1500 });
  });
  it('이름이나 금액이 비면 저장하지 않는다. 0 원은 된다', async () => {
    expect(await saveWith(withNew('', '1000'))).toEqual({ sent: null, message: '⑤ AS 항목 이름을 적어 주세요.' });
    expect((await saveWith(withNew('문짝', ''))).sent).toBeNull();
    expect(asItems((await saveWith(withNew('문짝', '0'))).sent)[2]).toMatchObject({ amount: 0 });
    for (const amount of ['-500', '많이', '1.5']) await saveWith(withNew('문짝', amount));
  });
  it('모두 지우면 안내 줄이 나오고, 다시 더하면 사라진다', async () => {
    const clear: Fill = async (screen) => {
      await pressIn(screen, '[data-ip-as-del]');
      await pressIn(screen, '[data-ip-as-del]');
    };
    expect(asItems((await saveWith(clear)).sent)).toEqual([]);
    await saveWith(async (screen) => { await clear(screen); await withNew('다시', '1')(screen); });
  });
  it('키나 이름이 빠진 옛 항목도 같게 그린다', () => saveWith(() => undefined, settingsData({
    price_versions: [{ effective_date: '2026-10-01', min_day_units: 0, as_items: [{ label: '이름만' }, { key: 'x', amount: 5 }] }],
  })));
});

describe('기사님별 지급 방식', () => {
  it('손대지 않은 새 이름은 보내지 않는다. 이름이 같은 계정은 골라 두고 보낸다', async () => {
    const { sent } = await saveWith(() => undefined);
    expect(sent?.workers.map((worker) => worker.name)).toEqual(['가나다', '마바사', '사아자']);
    // happy-dom 은 골라 둔 계정의 값을 브라우저와 다르게 준다. 번호는 옛것과 같은지만 본다.
    expect(sent?.workers[2]).toMatchObject({ name: '사아자', aliases: [], tax_type: null, freight_regions: [] });
  });
  it.each([0, 1, 2, 3, 4])('%s번째 분의 지급 방식을 고르면 설명이 바뀌고 그대로 보낸다', async (row) => {
    for (let at = row * TAX_TYPES; at < (row + 1) * TAX_TYPES; at += 1) await saveWith((screen) => tick(screen, '[data-ip-workers] input[type=radio]', true, at));
  });
  it('계정을 바꾸거나 끊는다', async () => {
    const link = (value: string, at: number): Fill => (screen) => write(screen, '[data-ip-uid-pick]', value, at);
    expect((await saveWith(link('null', 0))).sent?.workers[0]).toMatchObject({ user_id: null, aliases: ['가나'] });
    expect((await saveWith(link('13', 1))).sent?.workers[1]).toMatchObject({ user_id: 13 });
    await saveWith(link('null', 2));
    await saveWith(link('14', 4));
  });
  it('시공팀이 아닌 계정, 이미 이은 계정, 옛 이름이 없는 분', () => saveWith(() => undefined, settingsData({
    workers: [{ name: '사아자', user_id: 99 }, { name: '파하', user_id: 12, tax_type: 'VAT_10' }, { name: '차카타', tax_type: 'NONE' }],
  })));
  it('기사님이 한 분도 없을 때', () => saveWith(() => undefined, settingsData({ workers: [] }), {}, []));
  it('계정 목록이 없을 때', () => saveWith(() => undefined, settingsData(), { accounts: undefined }));
});

describe('지난 버전', () => {
  const toggle = '[data-ip-history]';
  it('펼치고 접는다', () => expectSame(setupOf(settingsData()), opened(async (screen) => {
    await pressIn(screen, toggle);
    const shown = look(screen);
    await pressIn(screen, toggle);
    return shown;
  })));
  it('저장한 버전이 없거나 빈칸이 있을 때', async () => {
    for (const versions of [[], undefined, [{ effective_date: '2026-10-01' }]]) {
      await expectSame(setupOf(settingsData({ price_versions: versions })), opened((screen) => pressIn(screen, toggle)));
    }
  });
});
