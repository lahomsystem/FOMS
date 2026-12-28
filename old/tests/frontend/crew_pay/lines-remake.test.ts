/** 재시공 줄과 재시공 표시를 옛것과 견준다. 이름은 모두 지어낸 것이다. */

import { describe, expect, it, vi } from 'vitest';
import { decoratePerson } from '../../../frontend/crew_pay/tab/closing/check-cell';
import { add } from '../../../frontend/crew_pay/tab/dom';
import type { RemakeLine } from '../../../frontend/crew_pay/tab/line-types';
import { panelState } from '../../../frontend/crew_pay/tab/panel/adjust';
import { firstPayNote, remakeMarks } from '../../../frontend/crew_pay/tab/panel/remake';
import { remakeMoney, remakeProductCell, withRemakes } from '../../../frontend/crew_pay/tab/panel/remake-line';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import type { Drawing, Screen, Seen } from './panel-support';
import { bad, fixToday, good } from './support';
import { day, person } from './table-support';

fixToday();

const REMAKE_API = '/api/installer-pay/remake-line';
const INPUT = '.s-ipp-rmk-in input';
const BUTTON = '.s-ipp-rmk-btn';
interface OldDay { day: string; lines: object[]; remake_lines?: object[] }

const remake = (extra: object = {}): object => ({
  order_id: 31, cycle_id: 'rm-1', day: '2026-11-20', worker: '가람', payer: '가람', amount: 0, decided: false, items: ['붙박이장 문짝'], refs: ['a'], ...extra,
});
const line = (extra: object = {}): object => ({ order_id: 31, item_ref: 'a', item_name: '붙박이장', ...extra });

/** 처음 시공한 줄의 표시, 재시공 줄, 창 머리, 표의 이름 옆을 모두 그린다. */
const drawing: Drawing = {
  old: (functions, tab, who, _panel, body) => {
    add(body, ...functions.panelState?.(tab, who) as Node[]);
    for (const one of (who as { days: OldDay[] }).days) {
      for (const first of one.lines) {
        add(body, ...functions.pickMarks?.(tab, who, one.day, first) as Node[]);
        functions.remakeKeep?.(body, who, one.day, first);
      }
      for (const { kind, l } of functions.withRemake?.(one, []) as { kind: string; l: { total: unknown } }[]) {
        const row = document.createElement('tr');
        add(row, functions.remakeProd?.(tab, l) as Node, functions.remakeMoney?.(tab, who, one, l) as Node);
        add(body, `${kind} ${String(l.total)}`, row);
      }
    }
    const row = document.createElement('tr');
    const name = row.appendChild(document.createElement('td'));
    functions.decoratePerson?.(tab, who, row, name);
    add(body, row);
  },
  now: (tab, who, body) => {
    add(body, ...panelState(tab, who));
    for (const one of who.days ?? []) {
      for (const first of one.lines ?? []) add(body, remakeMarks(who, one.day, first), firstPayNote(who, one.day, first));
      for (const { kind, line: again } of withRemakes(one, [])) {
        const row = add(document.createElement('tr'), remakeProductCell(again as RemakeLine), remakeMoney(tab, one.day, again as RemakeLine));
        add(body, `${kind} ${String((again as { total?: unknown }).total)}`, row);
      }
    }
    const row = document.createElement('tr');
    const name = row.appendChild(document.createElement('td'));
    decoratePerson(tab, who, row, name);
    add(body, row);
  },
};

interface Case { first?: object; again?: object[]; closed?: boolean; reply?: () => Reply; month?: object; who?: object }

function draw({ first = {}, again = [remake()], closed = false, reply, month = {}, who = {} }: Case, act?: (screen: Screen) => Promise<unknown> | void): Promise<Seen> {
  const days = [day('2026-11-05', { lines: [line(first)] }), day('2026-11-20', { remake_lines: again })];
  return seenSame(drawing, () => ({
    data: monthOf(person('가람', { days, ...who }), { closed, ...month }),
    replies: { [`POST ${REMAKE_API}`]: reply?.() ?? (() => good({})) },
  }), act);
}

describe('재시공 줄', () => {
  it.each<[string, Case, string]>([
    ['금액을 정하기 전', {}, '금액 정하기 전'],
    ['금액을 정했다', { again: [remake({ decided: true, amount: 45000 })] }, 'value:45,000'],
    ['0원으로 정했다', { again: [remake({ decided: true, amount: 0 })] }, '"remake 0"'],
    ['다른 기사님 줄에서 정한다', { again: [remake({ payer: '하늘', decided: true, amount: 45000 })] }, '금액은 하늘 님 줄에서 정합니다'],
    ['받는 분이 비었다', { again: [remake({ payer: '' })] }, '"정하기"'],
    ['마감한 달에 정한 금액', { closed: true, again: [remake({ decided: true, amount: 45000 })] }, '"45,000"'],
    ['마감한 달에 정하지 않은 금액', { closed: true }, '"—"'],
    ['품목 이름이 없다', { again: [remake({ items: ['', null] })] }, '"장 다시 만듦"'],
    ['처음 시공과 까닭', { again: [remake({ first_day: '2026-11-05', first_workers: ['가람', '하늘'], reason: '<i>긁힘</i>' })] }, '처음 시공 11/05 · 가람, 하늘'],
    ['처음 시공한 날을 모른다', { again: [remake({ first_day: '', first_workers: ['하늘'] })] }, '"하늘"'],
  ])('%s', async (_name, setup, text) => {
    expect(textOfScreen(await draw(setup))).toContain(text);
  });

  it('재시공이 없으면 아무 표시도 없다', async () => {
    const text = textOfScreen(await draw({ again: [] }));
    expect(text).not.toContain('재시공');
    expect(text).not.toContain('처음 시공비 그대로');
  });
});

describe('처음 시공한 줄의 표시', () => {
  it.each<[string, Case, string | null]>([
    ['뒤에 다시 갔다', {}, '11/20 재시공 · 문짝 장만'],
    ['고친 품목이 비면 모든 품목이다', { again: [remake({ refs: [], items: [] })] }, '11/20 재시공 · 이 장만'],
    ['이름이 품목 이름과 똑같다', { again: [remake({ items: ['붙박이장', '서랍', null] })] }, '재시공 · 붙박이장, 서랍 장만'],
    ['다른 품목을 고쳤다', { again: [remake({ refs: ['b'] })] }, null],
    ['다른 주문이다', { again: [remake({ order_id: 32 })] }, null],
    ['같은 날이면 달지 않는다', { again: [remake({ day: '2026-11-05' })] }, null],
    ['다시 갈 날을 잡지 않았다', { again: [], first: { remake_open: [{ refs: ['a'], items: ['붙박이장 선반'] }] } }, '재시공 접수 · 선반 장만'],
    ['접수한 품목이 다르다', { again: [], first: { remake_open: [{ refs: ['b'], items: ['선반'] }] } }, null],
    ['다시 간 것이 접수한 것보다 앞이다', { first: { remake_open: [{ items: [] }] } }, '재시공 접수 · 이 장만'],
  ])('%s', async (_name, setup, text) => {
    const shown = textOfScreen(await draw(setup));
    expect(shown.includes('처음 시공비 그대로')).toBe(text !== null);
    if (text) expect(shown).toContain(text);
  });
});

describe('창 머리와 이름 옆', () => {
  it('정할 것만 세고, 누르거나 글쇠를 치면 첫 줄로 내려간다', async () => {
    const scrolled: unknown[] = [];
    vi.spyOn(HTMLElement.prototype, 'scrollIntoView').mockImplementation(function scroll(this: HTMLElement, options) {
      scrolled.push([this.tagName, this.querySelector('.s-ipp-rmk-what')?.textContent, options]);
    });
    const jump = '.s-ipp-chg[role=button]';
    const again = [remake({ decided: true, items: ['서랍'] }), remake({ payer: '하늘', items: ['거울'] }), remake({ items: ['문짝'] }), remake({ items: ['선반'] })];
    const handled: boolean[] = [];
    const seen = await draw({ again }, async ({ press, key }) => {
      await press(jump);
      for (const name of ['Enter', ' ', 'Tab']) handled.push(!key(jump, { key: name }));
    });
    expect(textOfScreen(seen)).toContain('재시공 금액 정하기 2건');
    expect(textOfScreen(seen)).toContain('"재시공 4건"');
    expect(scrolled).toEqual(Array(6).fill(['TR', '문짝 장만 다시 만듦', { block: 'center', behavior: 'smooth' }]));
    expect(handled).toEqual([true, true, false, true, true, false]);
  });

  it('마감한 달에도 돈 드림과 알림 뒤에 붙는다', async () => {
    const notices = [{ code: 'NEGATIVE_TOTAL', worker: '가람', month: '2026-11', amount: -30000 }];
    const text = textOfScreen(await draw({ closed: true, month: { closing: { notices } }, who: { statement_id: 7, adjustments: [{ kind: 'item', amount: 1 }] } }));
    expect(text).toContain('재시공 금액 정하기 1건');
    expect(text.indexOf('"재시공 1건"')).toBeGreaterThan(text.indexOf('"알림 1건"'));
  });
});

describe('금액 정하기', () => {
  it.each([['1234567', 1234567], ['0', 0], ['-5000', 5000], ['0012원', 12]])('%s 을 넣고 누르면 %s 을 보낸다', async (typed, amount) => {
    const seen = await draw({}, async ({ type, press, look }) => { type(INPUT, typed); look('친 뒤'); await press(BUTTON); });
    expect(postsOf(seen)).toEqual([{ method: 'POST', path: REMAKE_API, body: { order_id: 31, cycle_id: 'rm-1', amount } }]);
    expect(textOfScreen(seen)).toContain('재시공 금액을 정했습니다');
  });

  it.each(['', '원'])('숫자가 없으면(%s) 보내지 않고 칸으로 돌아간다', async (typed) => {
    const seen = await draw({}, async ({ type, press }) => { type(INPUT, typed); await press(BUTTON); });
    expect(seen.requests).toEqual([]);
    expect(textOfScreen(seen)).toContain('금액을 넣어 주세요');
    expect(textOfScreen(seen)).toContain('초점 INPUT');
  });

  it('엔터로도 정한다', async () => {
    const seen = await draw({}, ({ type, key }) => { type(INPUT, '5000'); key(INPUT, { key: 'a' }); key(INPUT, { key: 'Enter' }); });
    expect(postsOf(seen)).toHaveLength(1);
  });

  it.each<[string, () => Reply]>([
    ['400', () => () => bad(400, '금액이 너무 큽니다.')], ['403', () => () => bad(403, null)], ['409', () => () => bad(409, '이미 마감했습니다.')],
    ['오류 화면', () => () => page(500)], ['끊김', () => () => cut],
  ])('%s 이면 친 금액을 두고 단추를 푼다', async (_name, reply) => {
    const seen = await draw({ reply }, async ({ type, press }) => { type(INPUT, '5000'); await press(BUTTON); });
    expect(seen.requests).toHaveLength(1);
    expect(textOfScreen(seen)).toContain('value:5,000');
    expect(textOfScreen(seen)).not.toContain('disabled:true');
  });

  it('답을 기다리는 동안 단추는 잠기고, 엔터는 또 보낸다', async () => {
    const waits: ReturnType<typeof delayed>[] = [];
    const seen = await draw({ reply: () => { const wait = delayed(); waits.push(wait); return () => wait.reply; } }, async ({ type, press, key, look }) => {
      type(INPUT, '5000');
      await press(BUTTON);
      await press(BUTTON);
      look('기다림');
      key(INPUT, { key: 'Enter' });
      waits[waits.length - 1]?.send(good({}));
    });
    expect(textOfScreen(seen, '기다림')).toContain('disabled:true');
    expect(postsOf(seen)).toHaveLength(2);
  });
});
