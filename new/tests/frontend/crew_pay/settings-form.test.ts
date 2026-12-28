/** 설정 칸을 그리고, 적은 것을 저장할 값으로 모으는 일이 옛것과 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { need, press } from '../support/screen';
import { BODY, SAVE, SETTINGS_API, answer, expectSame, look, opened, savedBy, settingsData, tick, write } from './settings-support';
import { fixToday, good } from './support';
import type { Opened, Setup } from './support';

type Fill = (screen: Opened) => Promise<unknown> | void;
interface Version { effective_date: string; min_day_units: number; rates: Record<string, number>; extras: { unit_price: number; unit: string }[] }
interface Payload { price_versions: Version[]; category_rules: object[]; phone_level: string; office_phone: string; pay_day: number | null }

const replies = (settings: unknown): Setup => ({
  replies: { [`GET ${SETTINGS_API}`]: answer(settings), [`PUT ${SETTINGS_API}`]: () => good({ version: 8, settings }) },
});
const add = ({ root }: Opened, what: string): Promise<void> => press(need(root, BODY), `[data-ip-add-${what}]`);

/** 칸을 고쳐 저장하고, 보낸 설정을 준다. 틀린 칸이 있으면 화면에 뜬 까닭을 준다. */
async function saveWith(fill: Fill, settings: unknown = settingsData()): Promise<{ sent: Payload | null; message: string }> {
  const result = await expectSame(replies(settings), opened(async (screen) => {
    await fill(screen);
    const before = look(screen);
    await press(screen.root, SAVE);
    return [need(screen.root, '[data-settlement-ip-settings-msg]').textContent, before];
  }));
  const [body] = savedBy(result) as { settings: Payload }[];
  return { sent: body?.settings ?? null, message: (result.seen as string[])[0] as string };
}
const lastOf = ({ sent }: { sent: Payload | null }): Version => sent?.price_versions[sent.price_versions.length - 1] as Version;

fixToday();

describe('그리기', () => {
  it('빠진 값이 있어도 옛것과 같게 그린다', async () => {
    const shapes: unknown[] = [
      {}, null, settingsData({ price_versions: [] }), settingsData({ category_rules: [], height_rules: [], phone_level: 'odd', pay_day: 0 }),
      settingsData({ price_versions: [{ effective_date: '2026-10-01' }], height_rules: undefined, phone_level: 'all', office_phone: null }),
      settingsData({ price_versions: [{ effective_date: '2026-10-01', min_day_units: 0, rates: { '시공비 아님': 1, 아일랜드: null }, extras: [{ label: '이름만' }, { key: '', label: '', free_amount: true }] }] }),
      settingsData({ height_rules: [{ from: '부엌가구', to: '아일랜드', max_height: 900 }, { from: '붙박이장', to: '하프장', max_height: 1 }, { from: '붙박이장', to: '상부장', max_height: 2 }] }),
    ];
    for (const shape of shapes) await expectSame(replies(shape), opened(() => undefined));
  });
});

describe('단가표', () => {
  it('빈 단가는 빼고 0 원은 그대로 보낸다', async () => {
    const result = await saveWith((screen) => { write(screen, '[data-ip-rate]', ''); write(screen, '[data-ip-rate]', '0', 2); });
    expect(lastOf(result).rates).toEqual({ 하프장: 0, 상부장: 0, 특수장: 30000 });
  });
  it('음수, 쉼표, 글자, 소수', async () => {
    for (const text of ['-1000', '1,234,567', '많이', '12.5', ' 300 ', '1e3', '-', '0']) await saveWith((screen) => write(screen, '[data-ip-rate]', text));
    // 칠 때는 글자가 지워지지만, 칸에 남아 있으면 저장하지 않는다.
    const left = await saveWith((screen) => { need<HTMLInputElement>(need(screen.root, BODY), '[data-ip-rate]').value = '많이'; });
    expect(left).toEqual({ sent: null, message: "'붙박이장' 단가을 숫자로 적어 주세요." });
  });
  it('새 분류를 더하고, 이름이 겹치면 저장하지 않는다', async () => {
    const withNew = (name: string, price: string): Fill => async (screen) => {
      await add(screen, 'rate');
      write(screen, '[data-ip-cat]', name);
      write(screen, '[data-ip-rate]', price, -1);
    };
    expect(lastOf(await saveWith(withNew('새장', '50000'))).rates.새장).toBe(50000);
    await saveWith(withNew('', '50000'));
    await saveWith(withNew('새장', ''));
    await saveWith(withNew('constructor', '1'));
    expect((await saveWith(withNew('붙박이장', '1'))).message).toBe("단가표에 '붙박이장' 분류가 두 번 있습니다.");
  });
  it('하루 최소 자수', async () => {
    for (const text of ['', '0', '-1', '0.5', '0.3', '20', '20.5', '7.5']) await saveWith((screen) => write(screen, '[data-ip-min]', text));
    expect(lastOf(await saveWith((screen) => write(screen, '[data-ip-min]', ''))).min_day_units).toBe(5);
    expect((await saveWith((screen) => write(screen, '[data-ip-min]', '0'))).sent).toBeNull();
  });
  it('날짜를 바꾸면 새 단가표가 생기고, 있던 날짜면 그것을 바꾼다', async () => {
    const datesFor = async (date: string) => (await saveWith((screen) => write(screen, '[data-ip-date]', date))).sent?.price_versions.map((version) => version.effective_date);
    expect(await datesFor('2026-12-01')).toEqual(['2026-01-01', '2026-10-01', '2026-12-01']);
    expect(await datesFor('2026-01-01')).toEqual(['2026-10-01', '2026-01-01']);
    expect(await datesFor('')).toBeUndefined();
  });
  it('처음이고 적은 것이 없으면 단가표를 만들지 않는다', async () => {
    const empty = settingsData({ price_versions: [], origin: {} });
    expect((await saveWith(() => undefined, empty)).sent?.price_versions).toEqual([]);
    expect((await saveWith((screen) => write(screen, '[data-ip-rate]', '0'), empty)).message).toBe('① 단가표의 적용 시작일을 골라 주세요.');
    const first = await saveWith((screen) => { write(screen, '[data-ip-rate]', '0'); write(screen, '[data-ip-date]', '2026-12-01'); }, empty);
    expect(first.sent?.price_versions).toHaveLength(1);
  });
});

describe('추가 항목표', () => {
  it('금액을 비우면 저장하지 않고, 그때 적는 항목은 0 원으로 보낸다', async () => {
    expect((await saveWith((screen) => write(screen, '[data-ip-extras] [data-ip-price]', ''))).message).toBe("'사다리차' 금액을 적어 주세요.");
    const free = await saveWith((screen) => { tick(screen, '[data-ip-free]', true); write(screen, '[data-ip-extras] [data-ip-price]', ''); });
    expect(lastOf(free).extras[0]).toMatchObject({ unit_price: 0, free_amount: true });
    await saveWith((screen) => { tick(screen, '[data-ip-free]', false, 1); });
    for (const text of ['0', '-5', '글자']) await saveWith((screen) => write(screen, '[data-ip-extras] [data-ip-price]', text));
  });
  it('항목을 더한다', async () => {
    const withNew = (label: string, price: string, unit: string): Fill => async (screen) => {
      await add(screen, 'extra');
      write(screen, '[data-ip-extras] [data-ip-label]', label);
      write(screen, '[data-ip-extras] [data-ip-price]', price, -1);
      write(screen, '[data-ip-unit]', unit, -1);
    };
    expect(lastOf(await saveWith(withNew('철거', '70000', ''))).extras[2]).toMatchObject({ unit_price: 70000, unit: '건' });
    expect((await saveWith(withNew('', '70000', '개'))).message).toBe('추가 항목 이름을 적어 주세요.');
    await saveWith(withNew('철거', '', '개'));
  });
  it('항목을 모두 지운다', async () => {
    const result = await saveWith(async (screen) => {
      for (let left = 2; left; left -= 1) await press(need(screen.root, BODY), '[data-ip-extras] [data-ip-del]');
    });
    expect(lastOf(result).extras).toEqual([]);
  });
});

describe('분류 규칙', () => {
  const pressAt = async ({ root }: Opened, selector: string, at: number): Promise<void> => {
    root.querySelectorAll<HTMLElement>(`${BODY} ${selector}`)[at]?.click();
  };
  it('위아래로 옮긴 차례대로 보낸다', async () => {
    for (const [selector, at] of [['[data-ip-up]', 0], ['[data-ip-up]', 2], ['[data-ip-down]', 0], ['[data-ip-down]', 2], ['[data-ip-rules] [data-ip-del]', 1]] as const) {
      await saveWith((screen) => pressAt(screen, selector, at));
    }
    const { sent } = await saveWith((screen) => pressAt(screen, '[data-ip-down]', 0));
    expect(sent?.category_rules[0]).toEqual({ contains: '손잡이', category: '시공비 아님' });
  });
  it('빈 규칙은 저장하지 않는다', async () => {
    expect((await saveWith((screen) => add(screen, 'rule'))).message).toBe('분류 규칙의 글자와 분류를 모두 넣어 주세요.');
    await saveWith((screen) => write(screen, '[data-ip-contains]', '  '));
    await saveWith(async (screen) => { await add(screen, 'rule'); write(screen, '[data-ip-contains]', '문', -1); });
  });
  it('방금 더한 분류도 고를 수 있다', async () => {
    const { sent } = await saveWith(async (screen) => {
      await add(screen, 'rate');
      write(screen, '[data-ip-cat]', '새장');
      const pick = need(need(screen.root, BODY), '[data-ip-rcat]');
      pick.dispatchEvent(new Event('focusin', { bubbles: true }));
      write(screen, '[data-ip-rcat]', '새장');
      await add(screen, 'rule');
      write(screen, '[data-ip-contains]', '문', -1);
      write(screen, '[data-ip-rcat]', '시공비 아님', -1);
    });
    expect(sent?.category_rules).toHaveLength(4);
    expect(sent?.category_rules[0]).toEqual({ contains: '붙박이', category: '새장' });
  });
});

describe('기사님 폰에 보일 범위', () => {
  it('범위와 전화번호', async () => {
    for (const at of [0, 1, 2, 3]) await saveWith((screen) => { tick(screen, '[data-ip-phone-vis]', true, at); write(screen, '[data-ip-phone]', at ? ' 031-000-0000 ' : ''); });
    const { sent } = await saveWith((screen) => { tick(screen, '[data-ip-phone-vis]', true, 3); write(screen, '[data-ip-phone]', ''); });
    expect(sent).toMatchObject({ phone_level: 'all', office_phone: '' });
  });
  it('돈 드리는 날', async () => {
    const dayFor = async (text: string) => (await saveWith((screen) => write(screen, '[data-ip-payday]', text))).sent?.pay_day;
    expect(await dayFor('')).toBeNull();
    expect(await dayFor('31')).toBe(31);
    expect(await dayFor('05')).toBe(5);
    for (const text of ['0', '32', '-1', '1.5', '십일', '100']) expect(await dayFor(text)).toBeUndefined();
  });
});
