/** 확인 필요 화면을 열고 닫기, 카드와 목록, 늦거나 틀린 답. */

import { describe, expect, it } from 'vitest';
import { need, press } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { BOX, CHECKS_BUTTON, ISSUES_API, busyMonth, calm, click, endText, issue, issuesSame, kind, look, tick, watchScroll, withKinds } from './issues-support';
import { SETTINGS_API } from './settings-support';
import { MONTH_API, bad, fixToday, good } from './support';
import { expectSame, person } from './table-support';

fixToday();

const many = (count: number, extra: (at: number) => object = () => ({})): object[] =>
  Array.from({ length: count }, (_, at) => issue({ item_ref: `p${at}`, item_name: `붙박이장 ${at}`, ...extra(at) }));

const CODES = ['NO_CATEGORY', 'NO_DISTANCE', 'NO_WORKER', 'UNKNOWN_NAME', 'ZERO_UNITS', 'AS_CHECK', 'ORPHAN_OVERRIDE', 'NO_TAX_TYPE', 'NO_RATE',
  'NOT_INSTALL', 'NAME_SPLIT_FAILED', 'AS_NAME_ON_MAIN', 'WORKERS_CHANGED', 'FILL_HELD', 'FREIGHT_HELD', 'NO_REGION', 'AS_PAY_DECIDE', 'OTHER', 'NEW_KIND'];

describe('카드', () => {
  it.each(CODES)('%s', async (code) => {
    const bare = { day: null, worker: null, order_id: null, order_no: null, item_ref: null, item_name: null, item_units: null, customer_name: null, address: null };
    const items = [issue({ entry_id: 7 }), issue({ worker: '', item_units: 0 }), issue({ order_id: 911, item_ref: '' }), issue({ day: '2026-11-09', order_id: 999 }), bare];
    const same = await issuesSame(withKinds(() => [kind(code, items)]));
    expect(endText(same)).toContain('확인 필요 5건');
  });

  it.each(['LINE', 'ITEM', 'FILL', 'FREIGHT', 'OVERRIDE', 'PAY', 'ODD', null])('합계에서 빠진 것 %s', async (left) => {
    await issuesSame(withKinds(() => [kind('OTHER', [issue()], { left_out: left }), kind('NAME_SPLIT_FAILED', [issue()], { left_out: left, how: null })]));
  });

  it('이름과 주소를 태그로 읽지 않는다', async () => {
    const odd = '<img src=x onerror=alert(1)>';
    const same = await issuesSame(withKinds(() => [kind('OTHER', [issue({ item_name: odd, customer_name: odd, address: odd })], { how: odd, reason: odd })]));
    expect(endText(same)).toContain(odd);
  });
});

describe('목록', () => {
  it('다섯 장까지만 보이고 나머지는 더 보기를 눌러 편다', async () => {
    const same = await issuesSame(withKinds(() => [kind('OTHER', many(5)), kind('NO_RATE', many(8), { count: 30 })]), async ({ root }) => {
      const folded = root.querySelectorAll(`${BOX} .s-ipi-card[hidden]`).length;
      await press(root, `${BOX} .s-ipi-more`);
      return folded;
    });
    expect(same.seen).toMatchObject({ seen: 3 });
    expect(endText(same)).toContain('확인 필요 35건');
  });

  it.each([['빈 목록', []], ['비어 있는 종류', [kind('OTHER', [])]], ['건수만 있는 종류', [kind('OTHER', [], { count: 4 })]],
    ['항목이 없는 종류', [{ code: 'OTHER', reason: 'x' }]]])('%s', async (_, kinds) => {
    await issuesSame(withKinds(() => kinds));
  });

  it('답에 내용이 없어도 연다', async () => {
    await issuesSame(withKinds(() => [], () => ({ [`GET ${ISSUES_API}`]: () => good(null) })));
  });
});

describe('열고 닫기', () => {
  it('돌아가면 비우고, 다시 열면 새로 받는다', async () => {
    const same = await issuesSame(withKinds(() => [kind('OTHER')]), async ({ root }) => {
      await click(root, '돌아가기');
      const closed = look(root);
      await press(root, CHECKS_BUTTON);
      return closed;
    });
    expect(same.requests.filter(({ path }) => path === ISSUES_API)).toHaveLength(2);
  });

  it('열어 둔 채 해 보기로 바꾸면 닫힌다', async () => {
    const same = await issuesSame(withKinds(() => [kind('OTHER')]), async ({ root }) => {
      await press(root, '[data-settlement-ip-mode="year"]');
      const year = look(root);
      await press(root, '[data-settlement-ip-mode="month"]');
      return year;
    });
    expect(endText(same)).toBe('');
  });

  it('마감한 달에서는 고칠 수 없다고 알린다', async () => {
    const same = await issuesSame(withKinds(() => [kind('OTHER')], undefined, () => busyMonth({ closed: true })), ({ root }) => click(root, '돌아가기'));
    expect(same.requests.some(({ path }) => path === ISSUES_API)).toBe(false);
  });

  it('이름 옆 확인을 누르면 그 사람의 첫 카드로 간다', async () => {
    const scrolled = watchScroll();
    const month = () => busyMonth({ people: [person('가나다', { checks: ['자수 없음'] }), person('라마바', { checks: ['주소 없음'] }), person('산들', { checks: ['x'] })] });
    const items = many(9, (at) => ({ worker: at > 6 ? '라마바' : '가나다' }));
    for (const worker of ['라마바', '산들']) {
      await expectSame(withKinds(() => [kind('OTHER', items), kind('NEW_KIND', items)], undefined, month), async ({ root }) => {
        need(root, `[data-settlement-ip-issues-for="${worker}"]`).click();
        await calm();
        const first = look(root);
        await click(root, '돌아가기');
        await press(root, CHECKS_BUTTON);
        return first;
      });
    }
    expect(scrolled).toHaveLength(2);
    expect(scrolled[1]).toBe(scrolled[0]);
  });
});

describe('늦거나 틀린 답', () => {
  const failures: [string, Reply][] = [['거절', () => bad(403, '권한이 없습니다.')], ['까닭 없는 거절', () => bad(400, null)], ['오류 화면', () => page(502)], ['끊김', () => cut]];
  it.each(failures)('목록 %s', async (_, reply) => {
    const same = await issuesSame(withKinds(() => [], () => ({ [`GET ${ISSUES_API}`]: reply })), ({ root }) => click(root, '돌아가기'));
    expect((same.seen as { first: { box: { html: string[] } } }).first.box.html.join('')).toContain('목록을 읽지 못했습니다');
  });

  it.each(failures)('설정 %s 이어도 목록은 보인다', async (_, reply) => {
    const same = await issuesSame(withKinds(() => CODES.map((code) => kind(code)), () => ({ [`GET ${SETTINGS_API}`]: reply })));
    expect(endText(same)).toContain(`확인 필요 ${CODES.length}건`);
  });

  it.each([['목록', good({ kinds: [kind('OTHER')] })], ['거절', bad(500, '잠시 뒤에 다시 해 주세요.')]])('닫은 뒤에 온 %s', async (_, late) => {
    let wait = delayed();
    await issuesSame(withKinds(() => [], () => {
      wait = delayed();
      return { [`GET ${ISSUES_API}`]: () => wait.reply };
    }), async ({ root }) => {
      const waiting = look(root);
      await press(root, '[data-settlement-ip-mode="year"]');
      wait.send(late);
      return waiting;
    });
  });

  it.each([['목록', good({ kinds: [kind('NO_RATE'), kind('OTHER')] })], ['거절', bad(500, '늦은 거절')]])('다시 연 뒤에 온 앞의 %s은 버린다', async (_, late) => {
    let first = delayed();
    const same = await issuesSame(withKinds(() => [], () => {
      let asked = 0;
      first = delayed();
      return { [`GET ${ISSUES_API}`]: () => ((asked += 1) === 1 ? first.reply : good({ kinds: [kind('OTHER')] })) };
    }), async ({ root }) => {
      await press(root, CHECKS_BUTTON);
      await calm();
      first.send(late);
    });
    expect(endText(same)).toContain('확인 필요 1건');
  });
});

describe('고친 카드', () => {
  it('고쳤다고 남겨 두고, 다른 달로 가거나 닫으면 지운다', async () => {
    const setup = (): ReturnType<ReturnType<typeof withKinds>> => {
      let isFixed = false;
      return withKinds(() => [kind('NO_WORKER', isFixed ? [issue({ worker: '', item_ref: 'p2' })] : [issue({ worker: '' }), issue({ worker: '', item_ref: 'p2' })]),
        kind('OTHER')], () => ({ 'POST /api/installer-pay/entries': () => { isFixed = true; return good({ id: 1 }); } }))();
    };
    const same = await issuesSame(setup, async ({ root, server }) => {
      tick(root, '가나다');
      await click(root, '시공자 정하기');
      const fixed = look(root);
      server.on(`GET ${MONTH_API}`, () => good(busyMonth({ month: '2026-10' })));
      const month = need<HTMLSelectElement>(root, '[data-settlement-ip-month]');
      month.value = '2026-10';
      month.dispatchEvent(new Event('change', { bubbles: true }));
      await calm();
      return fixed;
    });
    expect((same.seen as { seen: { box: { html: string[] } } }).seen.box.html.join('')).toContain('님으로 정했습니다');
    expect(endText(same)).not.toContain('님으로 정했습니다');
  });
});
