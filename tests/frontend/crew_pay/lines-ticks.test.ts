/** 품목 줄의 회계 체크를 옛것과 견준다. 이름은 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { add } from '../../../frontend/crew_pay/tab/dom';
import { addTickColumn, markItemLine, tickCount } from '../../../frontend/crew_pay/tab/panel/ticks';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import type { Drawing, Screen, Seen } from './panel-support';
import { bad, fixToday, good } from './support';
import { day, person } from './table-support';

fixToday();

const TICKS_API = '/api/installer-pay/ticks';
const BOX = '.s-ipt-box';
const HEAD = '<colgroup><col class="s-ipp-col1"><col class="s-ipp-col2"></colgroup><thead><tr><th>날짜</th><th>주문</th></tr></thead>';
/** 품목 줄 하나와 여러 가지 다른 줄. 품목 줄은 `item` 이다. */
const ROWS = '<tr class="item"><td>11/05</td><td>#31</td></tr><tr class="as"><td>11/05</td><td>AS</td></tr>'
  + '<tr class="ask"><td colspan="2">문의</td></tr><tr class="s-ipm-form"><td>날짜</td><td>칸</td></tr>';
const table = (head = HEAD, rows = ROWS, name = 's-ipp-det'): string => `<table class="${name}">${head}<tbody>${rows}</tbody></table>`;

/** 가짜 화면의 tbody 에는 진짜 브라우저가 주는 `rows` 가 없어 채워 준다. */
function fillRows(body: HTMLElement): void {
  for (const part of body.querySelectorAll('tbody')) Object.defineProperty(part, 'rows', { get: () => part.querySelectorAll('tr') });
}

const drawing: Drawing = {
  old: (functions, tab, who, panel, body) => {
    fillRows(body);
    const [first] = (who as { days: { lines: object[] }[] }).days;
    const row = body.querySelector('tr.item');
    if (row) Object.assign(row, { ipTick: { l: first?.lines[0], d: first } });
    const form = body.querySelector('tr.s-ipm-form');
    if (form) Object.assign(form, { ipWide: true });
    add(panel, functions.tickCount?.(who) as Node | null);
    functions.tickPanel?.(tab, who, panel);
    functions.tickPanel?.(tab, who, panel);
  },
  now: (tab, who, body) => {
    fillRows(body);
    const [first] = who.days ?? [];
    const row = body.querySelector<HTMLTableRowElement>('tr.item');
    const line = first?.lines?.[0];
    if (row && first && line) markItemLine(row, first.day, line);
    add(tab.boxes.panel, tickCount(who));
    addTickColumn(tab, who);
    addTickColumn(tab, who);
  },
};

const item = (extra: object = {}): object => ({ order_id: 31, item_ref: 'a', item_name: '붙박이장', units: '3.5', amount: 105000, tick: null, ...extra });
/** 보는 사람이 혼자 체크했다. */
const tick = (extra: object = {}): object => ({ id: 9, by: '나래', at: '2026-11-22 14:38', color: 2, mine: true, second: null, done: false, ...extra });
const both = (extra: object = {}): object => tick({ done: true, second: { by: '하늘', at: '2026-11-22 15:00', color: 3 }, ...extra });

interface Case { line?: object; others?: object[]; closed?: boolean; body?: string; reply?: () => Reply; route?: string }

function draw({ line = {}, others = [], closed = false, body = table(), reply, route = TICKS_API }: Case, act?: (screen: Screen) => Promise<unknown> | void): Promise<Seen> {
  return seenSame(drawing, () => ({
    data: monthOf(person('가람', { days: [day('2026-11-05', { lines: [item(line), ...others] })] }), { closed }),
    body, replies: { [`POST ${route}`]: reply?.() ?? (() => good({})) },
  }), act);
}

/** 체크 상자를 누른다. 누른 뒤 상자가 켜져 있는지 `kept` 에 적는다. */
const pressBox = (kept: boolean[]) => async ({ panel, press }: Screen): Promise<void> => {
  await press(BOX);
  kept.push(panel.querySelector<HTMLInputElement>(BOX)?.checked ?? false);
};

describe('체크 칸 모양', () => {
  it.each<[string, Case, string]>([
    ['체크하지 않았다', {}, 'aria-label=체크하기'],
    ['체크했다', { line: { tick: tick() } }, '"나래 · 11/22 14:38"'],
    ['누가 언제 했는지 모른다', { line: { tick: tick({ by: '', at: null }) } }, '"체크함"'],
    ['시각이 이상하다', { line: { tick: tick({ at: '어제' }) } }, '"나래"'],
    ['체크한 뒤 고쳤다', { line: { tick_stale: { id: 4, by: '하늘', at: '2026-11-23', what: '시공비 고침' } } }, '"체크 뒤 고침 · 하늘 · 11/23"'],
    ['누가 고쳤는지 모른다', { line: { tick_stale: { id: 4, by: '', at: '', what: '' } } }, '"체크 뒤 내용이 바뀌었습니다"'],
    ['다시 체크했으면 풀린 글은 없다', { line: { tick: tick(), tick_stale: { id: 4, by: '하늘' } } }, '"나래 · 11/22 14:38"'],
  ])('%s', async (_name, setup, text) => {
    expect(textOfScreen(await draw(setup))).toContain(text);
  });

  it.each<[unknown, number]>([[0, 0], [8, 8], [9, 8], [-1, 8], [2.7, 2], ['3', 3], ['빨강', 8], [undefined, 8], [null, 0]])('색 번호 %s 은 %s 번 색이다', async (color, shown) => {
    const text = textOfScreen(await draw({ line: { tick: tick({ color }) } }));
    expect(text).toContain(`s-ipt-badge s-ipt-b${shown}`);
  });

  it('마감한 달에는 보기만 한다', async () => {
    const marks: unknown[] = [];
    await draw({ closed: true, line: { tick: tick() } }, ({ panel }) => {
      const box = panel.querySelector<HTMLInputElement>(BOX);
      marks.push([box?.checked, box?.disabled]);
    });
    expect(marks).toEqual([[true, true], [true, true]]);
  });

  it.each<[string, string]>([
    ['머리 줄이 없다', table('')], ['줄이 없다', table(HEAD, '')], ['내역 표가 없다', '<p>내역이 없습니다</p>'],
    ['빈 표다', table(HEAD, ROWS, 's-ipp-det s-ipa-tbl')], ['지난달 조정 표뿐이다', table(HEAD, ROWS, 's-ipp-det s-ipp-adjtbl')],
  ])('%s', async (_name, body) => {
    expect((await draw({ body })).requests).toEqual([]);
  });

  it('다른 줄은 칸 수만 맞추고, 두 번 불러도 한 번만 넣는다', async () => {
    const text = textOfScreen(await draw({}));
    expect(text.match(/TH class=s-ipt-th/g)).toHaveLength(1);
    expect(text).toContain('colSpan:3');
    expect(text).toContain('colSpan:2');
  });

  it('머리에 체크한 줄 수를 적는다', async () => {
    expect(textOfScreen(await draw({ others: [item({ tick: both() })] }))).toContain('"체크 1/2줄"');
    expect(textOfScreen(await draw({ line: { tick: tick() } }))).toContain('"체크 0/1줄"');
    expect(textOfScreen(await draw({ line: { tick: both() } }))).toContain('is-all');
    const none = await seenSame(drawing, () => ({ data: monthOf(person('가람', { days: [day('2026-11-05')] })) }));
    expect(textOfScreen(none)).not.toContain('체크 0');
  });
});

describe('두 사람이 체크하면 잠긴다', () => {
  const BUTTONS = '<tr class="item"><td>11/05</td><td><span class="s-ipp-menu"><button>⋯</button></span><button class="s-ipp-amtlink">1,000</button>'
    + '<button class="s-ip-chip s-ip-chip--warn s-ipp-chipbtn">운임 보류</button><button class="s-ipp-addbtn">+ 추가</button></td></tr>';
  const locked = { line: { tick: both() }, body: table(HEAD, BUTTONS), route: `${TICKS_API}/9/void` };

  it('한 사람만 체크했으면 단추가 그대로 있다', async () => {
    const text = textOfScreen(await draw({ ...locked, line: { tick: tick() } }));
    expect(text).toContain('"1/2 체크"');
    expect(text).toContain('"+ 추가"');
  });

  it('고치는 단추는 없어지고 금액과 알약은 글로 남는다', async () => {
    const text = textOfScreen(await draw(locked));
    for (const word of ['"확인 완료"', '"나래 · 11/22 14:38"', '"하늘 · 11/22 15:00"', '"1,000"', '"운임 보류"', '"확인 풀기"', 's-ipt-locked']) expect(text).toContain(word);
    for (const word of ['"+ 추가"', '"⋯"', 's-ipp-amtlink', 's-ipp-chipbtn']) expect(text).not.toContain(word);
  });

  it('마감했으면 풀 수도 없다', async () => {
    expect(textOfScreen(await draw({ ...locked, closed: true }))).not.toContain('확인 풀기');
  });

  it.each<[string, () => Reply, number]>([['된다', () => () => good({}), 2], ['막힌다', () => () => bad(403, '권한이 없습니다.'), 1], ['남이 먼저 풀었다', () => () => bad(409, '이미 풀린 체크입니다.'), 2]])('확인 풀기: %s', async (_name, reply, count) => {
    const seen = await draw({ ...locked, reply }, ({ press }) => press('.s-ipt-cell button'));
    expect(postsOf(seen)).toEqual([{ method: 'POST', path: `${TICKS_API}/9/void`, body: {} }]);
    expect(seen.requests).toHaveLength(count);
  });

  it('남이 먼저 체크한 줄은 상자가 비어 있고, 누르면 두 번째 체크로 보낸다', async () => {
    const seen = await draw({ line: { tick: tick({ mine: false }) } }, pressBox([]));
    expect(textOfScreen(seen)).toContain('aria-label=두 번째로 체크하기');
    expect(postsOf(seen)).toMatchObject([{ path: TICKS_API, body: { order_id: 31, replaces: null } }]);
  });
});

describe('체크 저장', () => {
  it.each<[string, object, number | null]>([['처음', {}, null], ['풀린 체크를 바꾼다', { tick_stale: { id: 4 } }, 4]])('%s', async (_name, line, replaces) => {
    const seen = await draw({ line }, pressBox([]));
    expect(postsOf(seen)).toEqual([{
      method: 'POST', path: TICKS_API,
      body: { work_date: '2026-11-05', worker_name: '가람', order_id: 31, item_ref: 'a', snapshot: { item_name: '붙박이장', units: '3.5', amount: 105000 }, replaces },
    }]);
    expect(seen.requests).toHaveLength(2);
  });

  it('모르는 금액은 빈 값 그대로 보낸다', async () => {
    const seen = await draw({ line: { units: 0, amount: null, item_name: undefined } }, pressBox([]));
    expect(postsOf(seen)[0]?.body).toMatchObject({ snapshot: { units: 0, amount: null } });
  });

  it('풀면 그 체크 번호로 보낸다', async () => {
    const seen = await draw({ line: { tick: tick() }, route: `${TICKS_API}/9/void` }, pressBox([]));
    expect(postsOf(seen)).toEqual([{ method: 'POST', path: `${TICKS_API}/9/void`, body: {} }]);
  });

  it.each<[string, () => Reply, number]>([
    ['400', () => () => bad(400, '없는 줄입니다.'), 1], ['403', () => () => bad(403, null), 1], ['409', () => () => bad(409, '다른 분이 먼저 체크했습니다.'), 2],
    ['오류 화면', () => () => page(500), 1], ['끊김', () => () => cut, 1],
  ])('%s 이면 되돌리고 알린다. 겹쳤을 때만 다시 받는다', async (_name, reply, count) => {
    for (const [line, route, isOn] of [[{}, TICKS_API, false], [{ tick: tick() }, `${TICKS_API}/9/void`, true]] as const) {
      const kept: boolean[] = [];
      const seen = await draw({ line, route, reply }, pressBox(kept));
      expect(kept).toEqual([isOn, isOn]);
      expect(seen.requests).toHaveLength(count);
    }
  });

  it('답을 기다리는 동안 또 눌러도 한 번만 보낸다', async () => {
    const waits: ReturnType<typeof delayed>[] = [];
    const seen = await draw({ reply: () => { const wait = delayed(); waits.push(wait); return () => wait.reply; } }, async ({ press, look }) => {
      await press(BOX);
      await press(BOX);
      look('기다림');
      waits[waits.length - 1]?.send(good({}));
    });
    expect(postsOf(seen)).toHaveLength(1);
    expect(textOfScreen(seen, '기다림')).toContain('disabled:true');
  });
});
