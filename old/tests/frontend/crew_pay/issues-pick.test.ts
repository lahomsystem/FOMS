/** 확인 필요 카드에서 시공자 · 분류 · 이름을 고르고 유상 AS 의 시공비를 정하기. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, startServer } from '../support/server';
import type { Reply } from '../support/server';
import { BOX, ENTRIES_API, calm, click, endText, fill, issue, issuesSame, kind, look, sentTo, tick, withKinds } from './issues-support';
import { SETTINGS_API, answer, settingsData } from './settings-support';
import { bad, fixToday, good, openBoth } from './support';

fixToday();

const saved: Reply = ({ body }) => good({ version: 8, settings: (body as { settings: unknown }).settings });
const putSettings = (reply: Reply = saved) => () => ({ [`PUT ${SETTINGS_API}`]: reply });
const names = (count: number): object => ({ workers: Array.from({ length: count }, (_, at) => ({ name: `기사${at}` })) });
const REFUSALS: [string, Reply][] = [['400', () => bad(400, '품목이 바뀌었습니다.')], ['403', () => bad(403, null)], ['409', () => bad(409, '그사이 바뀌었습니다.')], ['끊김', () => cut]];

describe('시공자 정하기', () => {
  it.each([['NO_WORKER', { worker: '' }], ['NO_WORKER', { worker: '', entry_id: 55, item_units: 0 }], ['WORKERS_CHANGED', { worker: null }]])('%s 에 두 명을 고른다', async (code, extra) => {
    const same = await issuesSame(withKinds(() => [kind(code, [issue(extra)])]), async ({ root }) => {
      tick(root, '마바사');
      const one = look(root);
      tick(root, '가나다');
      const two = look(root);
      await click(root, '시공자 정하기', { times: 3 });
      return [one, two];
    });
    expect(sentTo(same, ENTRIES_API)).toMatchObject([{ kind: 'WORKER', workers: ['가나다', '마바사'] }]);
    expect(endText(same)).toContain('가나다 · 마바사 님으로 정했습니다');
  });

  it('아무도 고르지 않거나 일곱 명을 고르면 보내지 않는다', async () => {
    const replies = () => ({ [`GET ${SETTINGS_API}`]: answer(settingsData(names(8))) });
    const same = await issuesSame(withKinds(() => [kind('NO_WORKER', [issue({ worker: '' })])], replies), async ({ root }) => {
      await click(root, '시공자 정하기');
      const none = look(root);
      for (let at = 0; at < 7; at += 1) tick(root, `기사${at}`);
      await click(root, '시공자 정하기');
      const seven = look(root);
      tick(root, '기사0');
      await click(root, '시공자 정하기');
      return [none, seven];
    });
    expect(sentTo(same, ENTRIES_API)).toHaveLength(1);
  });

  it.each([null, '', 0, 2.5])('자수가 %s 일 때', async (units) => {
    await issuesSame(withKinds(() => [kind('NO_WORKER', [issue({ worker: '', item_units: units })])]));
  });

  it.each([['없음', { workers: [] }], ['빈 이름', { workers: [{ name: '' }, null] }], ['칸이 없음', { workers: undefined }]])('설정에 기사님이 %s', async (_, extra) => {
    await issuesSame(withKinds(() => [kind('NO_WORKER')], () => ({ [`GET ${SETTINGS_API}`]: answer(settingsData(extra)) })));
  });

  it.each(REFUSALS)('거절 %s', async (_, reply) => {
    const same = await issuesSame(withKinds(() => [kind('NO_WORKER', [issue({ worker: '' })])], () => ({ [`POST ${ENTRIES_API}`]: reply })), async ({ root }) => {
      tick(root, '가나다');
      await click(root, '시공자 정하기');
      const refused = look(root);
      await click(root, '시공자 정하기');
      return refused;
    });
    expect(sentTo(same, ENTRIES_API)).toHaveLength(2);
  });
});

describe('분류 정하기', () => {
  const oneOnly = (root: HTMLElement): void => { need(root, `${BOX} .s-ipi-rule input`).click(); };

  it('다음부터 자동으로 처리할 규칙을 설정에 더한다', async () => {
    const same = await issuesSame(withKinds(() => [kind('NO_CATEGORY', [issue({ item_name: '  수납장 큰 것' })])], putSettings()), async ({ root }) => {
      await click(root, '분류 정하기');
      const none = look(root);
      fill(root, '분류 고르기', '선반장');
      await click(root, '분류 정하기', { times: 2 });
      return none;
    });
    const [put] = sentTo(same, SETTINGS_API, 'PUT') as { base_version: number; settings: { category_rules: object[] } }[];
    expect(put?.base_version).toBe(7);
    expect(put?.settings.category_rules[3]).toEqual({ contains: '수납장', category: '선반장' });
  });

  it.each([{}, { entry_id: 77 }, { item_units: 0 }, { item_units: null }, { item_name: '' }])('이 한 건만 정한다 %j', async (extra) => {
    await issuesSame(withKinds(() => [kind('NO_CATEGORY', [issue(extra)])]), async ({ root }) => {
      oneOnly(root);
      fill(root, '분류 고르기', '붙박이장');
      await click(root, '분류 정하기');
    });
  });

  it.each([null, '', '   '])('품목 이름이 %j 이면 규칙을 만들지 않는다', async (name) => {
    const same = await issuesSame(withKinds(() => [kind('NO_CATEGORY', [issue({ item_name: name })])], putSettings()), async ({ root }) => {
      fill(root, '분류 고르기', '붙박이장');
      await click(root, '분류 정하기');
    });
    expect(sentTo(same, SETTINGS_API, 'PUT')).toEqual([]);
  });

  it.each(['2026-01-01', '2025-05-05', '2026-09-30', '2026-10-01', null])('%s 에 쓰던 단가의 분류를 보인다', async (date) => {
    await issuesSame(withKinds(() => [kind('NO_CATEGORY', [issue({ day: date })]), kind('ZERO_UNITS', [issue({ day: date })])]));
  });

  it('단가와 규칙이 없는 설정이어도 규칙을 더한다', async () => {
    const replies = () => ({ [`GET ${SETTINGS_API}`]: answer({ category_rules: null, price_versions: [{ effective_date: null, rates: { 장: 1 } }] }), ...putSettings()() });
    await issuesSame(withKinds(() => [kind('NO_CATEGORY')], replies), async ({ root }) => {
      fill(root, '분류 고르기', '장');
      await click(root, '분류 정하기');
    });
  });

  it.each(REFUSALS)('설정 저장 거절 %s', async (_, reply) => {
    await issuesSame(withKinds(() => [kind('NO_CATEGORY')], putSettings(reply)), async ({ root }) => {
      fill(root, '분류 고르기', '붙박이장');
      await click(root, '분류 정하기');
    });
  });

  it('저장하려고 다시 읽은 설정이 바뀌었으면 바뀐 설정에 더한다', async () => {
    const same = await issuesSame(withKinds(() => [kind('NO_CATEGORY')], putSettings()), async ({ root, server }) => {
      server.on(`GET ${SETTINGS_API}`, answer(settingsData({ category_rules: [] }), 12));
      fill(root, '분류 고르기', '붙박이장');
      await click(root, '분류 정하기');
    });
    expect(sentTo(same, SETTINGS_API, 'PUT')).toMatchObject([{ base_version: 12, settings: { category_rules: [{ contains: '붙박이장' }] } }]);
  });
});

describe('이름 바꾸기', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('structuredClone 이 없는 옛 기기에서도 저장한다', async () => {
    const same = await issuesSame(withKinds(() => [kind('UNKNOWN_NAME', [issue({ worker: '마바' })])], putSettings()), async ({ root }) => {
      await click(root, '이름 바꾸기');
      fill(root, '설정에 있는 이름 고르기', '마바사');
      vi.stubGlobal('structuredClone', undefined);
      await click(root, '이름 바꾸기', { times: 2 });
      vi.unstubAllGlobals();
    });
    expect(sentTo(same, SETTINGS_API, 'PUT')).toHaveLength(1);
    expect(endText(same)).toContain('마바사 님 이름으로 바꿨습니다');
  });

  it.each([['처음 보는 이름', '마바', '마바사'], ['이미 있는 옛 이름', '가나', '가나다']])('%s', async (_, worker, chosen) => {
    const same = await issuesSame(withKinds(() => [kind('UNKNOWN_NAME', [issue({ worker })])], putSettings()), async ({ root }) => {
      await click(root, '이름 바꾸기');
      const none = look(root);
      fill(root, '설정에 있는 이름 고르기', chosen);
      await click(root, '이름 바꾸기', { times: 2 });
      return none;
    });
    expect(sentTo(same, SETTINGS_API, 'PUT')).toHaveLength(1);
    expect(endText(same)).toContain(`${chosen} 님 이름으로 바꿨습니다`);
  });

  it('그사이 설정에서 빠진 기사님이면 알린다', async () => {
    const same = await issuesSame(withKinds(() => [kind('UNKNOWN_NAME', [issue({ worker: '마바' })])], putSettings()), async ({ root, server }) => {
      server.on(`GET ${SETTINGS_API}`, answer(settingsData({ workers: [] })));
      fill(root, '설정에 있는 이름 고르기', '마바사');
      await click(root, '이름 바꾸기');
    });
    expect(endText(same)).toContain('그 기사님을 찾지 못했습니다');
  });
});

describe('유상 AS 의 시공비', () => {
  const paidVisit = (extra: object = {}): unknown[] => [kind('AS_PAY_DECIDE', [issue({ order_id: 911, item_ref: null, ...extra })])];

  it.each(['30000', '1,234,567', '0', '', '-5', '만원', '12.5'])('%j 원을 드린다', async (amount) => {
    await issuesSame(withKinds(() => paidVisit()), async ({ root }) => {
      fill(root, '드릴 시공비', amount);
      await click(root, '시공비 드림', { times: 2 });
      await calm();
    });
  });

  it.each([{}, { entry_id: 31 }, { order_id: 912 }, { worker: '' }])('0원으로 닫는다 %j', async (extra) => {
    const same = await issuesSame(withKinds(() => paidVisit(extra)), ({ root }) => click(root, '0원으로 닫기'));
    expect(sentTo(same, ENTRIES_API)).toMatchObject([{ kind: 'AS_VISIT', amount: 0 }]);
  });

  it.each(REFUSALS)('거절 %s', async (_, reply) => {
    await issuesSame(withKinds(() => paidVisit(), () => ({ [`POST ${ENTRIES_API}`]: reply })), ({ root }) => click(root, '0원으로 닫기'));
  });
});

it('받아 둔 설정이 있으면 다시 받지 않고, 새로 읽으라면 받는다', async () => {
  const { now: { tab } } = await openBoth();
  const { readSettings, settingsOf } = await import('../../../frontend/crew_pay/tab/issues/settings-cache');
  const server = startServer();
  server.on(`GET ${SETTINGS_API}`, answer());
  await settingsOf(tab);
  await settingsOf(tab);
  expect(server.requests).toHaveLength(1);
  await readSettings(tab);
  expect(server.requests).toHaveLength(2);
});
