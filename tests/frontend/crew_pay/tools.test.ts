/** 설치 시공비 탭의 조각이 함께 쓰는 도우미: 옛 함수와 새 함수에 같은 값을 넣어 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { add, chip, make, orderLink } from '../../../frontend/crew_pay/tab/dom';
import * as fields from '../../../frontend/crew_pay/tab/fields';
import { groupDigits, numberIn, withCommas } from '../../../frontend/crew_pay/tab/number-box';
import { request } from '../../../frontend/crew_pay/tab/server';
import { canWrite, filtersOf, personOf, sayClosing } from '../../../frontend/crew_pay/tab/state';
import { toast } from '../../../frontend/crew_pay/tab/toast';
import * as words from '../../../frontend/crew_pay/tab/words';
import { need } from '../support/screen';
import { cut, page, startServer } from '../support/server';
import type { Reply } from '../support/server';
import { bad, fixToday, good, loadOld, monthData, openBoth } from './support';
import type { OldNames } from './support';

fixToday();

describe('도우미', () => {
  const SAMPLES = [null, undefined, '', 0, 5, -1200, 1234567.5, 4.25, 4.5, '12.50', 'x', NaN, '2026-11-05', '2026-11', '2026-13', '2026-11-05T16:30:00', '2026-11-05T16:30:00Z',
    '2026-11-05T01:00:00+09:00', '1,200원', ' 3 000 ', '3.75', '1.2.3', '007', '-5'];
  /** 옛 함수와 새 함수에 같은 값을 넣는다. */
  function sameFor(names: OldNames, pairs: Record<string, (value: never) => unknown>, samples: readonly unknown[]): void {
    for (const [old, now] of Object.entries(pairs)) {
      for (const sample of samples) expect([old, sample, now(sample as never)]).toEqual([old, sample, names.run(old, sample)]);
    }
  }
  it('숫자와 날짜 표기', () => {
    const names = loadOld();
    sameFor(names, { won: words.won, signed: words.signed, units: words.units, unitsExact: words.unitsExact, numFormat: withCommas }, SAMPLES);
    const texts = SAMPLES.filter((sample) => typeof sample !== 'number');
    sameFor(names, { shortDay: words.shortDay, weekday: words.weekday, monthLabel: words.monthLabel, kstDay: words.koreanDay, monthOk: words.isMonth }, texts);
    sameFor(names, { parseWon: words.readWon, parseNum: words.readDecimal }, texts.filter((sample) => typeof sample === 'string'));
    sameFor(names, { daysInMonth: words.daysInMonth }, ['2026-02', '2028-02', '2026-12']);
    sameFor(names, { netPay: words.netPay }, [null, {}, { pay: 5 }, { pay: 5, pay_after_advance: 0 }, { pay: 5, pay_after_advance: null }]);
    sameFor(names, { dayMinText: words.dayMinText }, [null, {}, { min_units: 0 }, { min_units: '4.5' }, { min_units: 6 }]);
    sameFor(names, { sitesText: words.sitesText }, [null, [], ['가', null, 7, '', { address: '주소' }, { name: '이름' }, { label: '이름표' }, { order_id: 3 }, {}]]);
    expect(words.lastMonth()).toBe(names.run('defaultMonth'));
    expect([words.TAX_LABELS, words.TAX_CHIPS, words.TAX_NOTES]).toEqual(['TAX_LABELS', 'TAX_CHIPS', 'TAX_NOTES'].map(names.value));
    for (const [today, month] of [['2027-01-31', '2026-12'], ['2027-03-31', '2027-02']]) {
      vi.setSystemTime(new Date(`${today}T10:00:00+09:00`));
      expect([words.lastMonth(), names.run('defaultMonth')]).toEqual([month, month]);
    }
  });
  it('요소와 입력 칸', () => {
    const names = loadOld();
    const html = (node: unknown): string => (node as HTMLElement).outerHTML.replace(/foms-settle-ip-f\d+/g, 'field');
    const pairs: [unknown, unknown][] = [
      [make('b', 'x', 0), names.run('el', 'b', 'x', 0)], [make('b'), names.run('el', 'b')],
      [chip('확인'), names.run('chip', '확인')], [chip('2건', 'bad', '설명'), names.run('chip', '2건', 'bad', '설명')],
      [orderLink(7), names.run('orderLink', 7)], [orderLink('a/b', 'k', '주문'), names.run('orderLink', 'a/b', 'k', '주문')],
      [add(make('p'), null, undefined, false, 0, '글', make('i')), names.run('add', names.run('el', 'p'), null, undefined, false, 0, '글', names.run('el', 'i'))],
      [fields.textInput(null, '이름'), names.run('input', 'text', null, '이름')], [fields.dateInput('2026-11-05'), names.run('input', 'date', '2026-11-05')],
      [fields.numberInput(1200, '금액'), names.run('input', 'num', 1200, '금액')], [fields.plainNumberInput(1200), names.run('input', 'num', 1200, '', true)],
      [fields.textArea('글', '메모'), names.run('textarea', '글', '메모')],
      [fields.field('금액', fields.textInput(1), '원'), names.run('field', '금액', names.run('input', 'text', 1), '원')],
      [fields.field('묶음', make('div')), names.run('field', '묶음', names.run('el', 'div'))],
      [fields.fieldHelp('안내'), names.run('fieldHelp', '안내')], [fields.fieldHelp('', true), names.run('fieldHelp', '', true)],
    ];
    for (const [now, old] of pairs) expect(html(now)).toBe(html(old));
    expect([fields.numberInput(1200).value, fields.plainNumberInput(1200).value, fields.textArea(null).value]).toEqual(['1,200', '1200', '']);
  });
  it('숫자 칸은 치던 자리를 지킨다', () => {
    const names = loadOld();
    const typed: [string, number][] = [['1234', 4], ['12345', 2], ['12a34', 3], ['0012', 4], ['1.2.3', 5], ['', 0], ['가나', 2], ['1,2345', 3]];
    const type = (bind: (box: HTMLInputElement) => unknown, read: (box: HTMLInputElement) => unknown) => typed.map(([text, place]) => {
      const box = document.createElement('input');
      box.value = '1000';
      bind(box);
      const first = box.value;
      box.value = text;
      box.setSelectionRange(place, place);
      box.dispatchEvent(new Event('input'));
      return [first, box.value, box.selectionStart, read(box)];
    });
    expect(type(groupDigits, numberIn)).toEqual(type((box) => names.run('numBind', box), (box) => names.run('numValue', box)));
  });
  it('요청과 오류', async () => {
    const names = loadOld();
    const server = startServer();
    const replies: Reply[] = [() => good({ a: 1 }), () => bad(409, '다른 사람이 먼저 고쳤습니다.'), () => bad(400, null), () => bad(403, null), () => page(200), () => cut];
    const run = async (send: (method: string, url: string, payload?: object) => unknown) => {
      const seen = [];
      for (const reply of replies) {
        server.on('POST /x', reply);
        seen.push(await Promise.resolve(send('POST', '/x', { b: 2 })).catch((error) => [error.message, error.status, error.body ?? null]));
      }
      return seen;
    };
    expect(await run(request)).toEqual(await run((...sent) => names.run('request', ...sent)));
    expect(server.requests.slice(0, 6)).toEqual(server.requests.slice(6));
  });
  it('요청의 머리글', async () => {
    const names = loadOld();
    const sent = vi.fn(async () => new Response('{"success":true}'));
    vi.stubGlobal('fetch', sent);
    const oldRequest = (...values: unknown[]) => names.run('request', ...values);
    for (const send of [oldRequest, request] as unknown as (typeof request)[]) {
      await send('GET', '/x');
      await send('DELETE', '/x', { a: 1 });
    }
    vi.unstubAllGlobals();
    expect(sent.mock.calls.slice(2)).toEqual(sent.mock.calls.slice(0, 2));
  });
  it('안내와 알림, 탭 상태를 묻는 것', async () => {
    const { old, now } = await openBoth();
    now.tab.state.data = old.tab.state.data = monthData() as never;
    now.tab.state.picked = old.tab.state.picked = ['가나다'] as never;
    expect(filtersOf(now.tab)).toEqual(old.names.run('filterState', old.tab));
    expect([canWrite(now.tab), now.tab.isAdmin]).toEqual([old.names.run('canWrite', old.tab), old.names.run('isAdmin', old.tab)]);
    for (const key of ['key-가나다', 'none']) expect(personOf(now.tab, key)).toEqual(old.names.run('findPerson', old.tab, key));
    vi.useFakeTimers();
    const look = (root: HTMLElement) => ['closemsg', 'toast'].map((name) => need(root, `[data-settlement-ip-${name}]`).outerHTML.replace(/ class=""/g, ''));
    for (const [text, isBad] of [['안내', false], ['틀림', true], ['', false]] as const) {
      old.names.run('closeSay', old.tab, text, isBad);
      sayClosing(now.tab, text, isBad);
      old.names.run('toast', old.tab, text);
      toast(now.tab.root, text);
      expect([look(now.opened.root), now.tab.state.closeMessage]).toEqual([look(old.opened.root), old.tab.state.closeMsg]);
    }
    old.names.run('toast', old.tab, '받았습니다.');
    toast(now.tab.root, '받았습니다.');
    for (const wait of [3000, 1300]) {
      vi.advanceTimersByTime(wait);
      expect(look(now.opened.root)).toEqual(look(old.opened.root));
    }
    expect(need(now.opened.root, '[data-settlement-ip-toast]').hidden).toBe(true);
  });
});
