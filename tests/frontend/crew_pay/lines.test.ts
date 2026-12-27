/** 내역 표의 AS 줄과 자수를 못 읽은 줄을 옛것과 견준다. 이름은 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { add } from '../../../frontend/crew_pay/tab/dom';
import type { AsLine, DetailRow, PendingLine } from '../../../frontend/crew_pay/tab/line-types';
import { asProductCell } from '../../../frontend/crew_pay/tab/panel/as-cell';
import { pendingProductCell, pendingUnitsCell, withPending } from '../../../frontend/crew_pay/tab/panel/pending';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { drawnSame, monthOf, postsOf, seenSame, textOfScreen } from './panel-support';
import type { Drawing, Screen, Seen } from './panel-support';
import { bad, fixToday, good } from './support';
import { day, person } from './table-support';

fixToday();

const FAULT_API = '/api/orders/31/as/fault';
const BUTTON = '.s-ipp-undo';
type OldDay = { day: string; as_lines: object[]; pending: object[] };
const oldDays = (who: unknown): OldDay[] => (who as { days: OldDay[] }).days;

const asLine = (extra: object = {}): object => ({ order_id: 31, cycle_id: 'c-1', billing: 'free', confirmed: true, checks: [], ...extra });

const asDrawing: Drawing = {
  old: (functions, tab, who, _panel, body) => {
    for (const one of oldDays(who)) for (const line of one.as_lines) body.append(functions.asProdCell?.(tab, line, one.day) as Node);
  },
  now: (tab, who, body) => {
    for (const one of who.days ?? []) for (const line of (one.as_lines ?? []) as AsLine[]) body.append(asProductCell(tab, one.day, line));
  },
};

function drawAs(line: object, act?: (screen: Screen) => Promise<unknown>, more: { closed?: boolean; reply?: () => Reply } = {}): Promise<Seen> {
  return seenSame(asDrawing, () => ({
    data: monthOf(person('가람', { days: [day('2026-11-05', { as_lines: [asLine(line)] })] }), { closed: !!more.closed }),
    replies: { [`POST ${FAULT_API}`]: more.reply?.() ?? (() => good({})) },
  }), act);
}

describe('AS 줄', () => {
  it.each<[string, object, string]>([
    ['확인했다', {}, '"확인함"'],
    ['확인 전', { confirmed: false }, '"기사님 확인 전"'],
    ['월급 기사님', { salaried: true }, '월급 기사님 · 0원'],
    ['월급 기사님이지만 확인 전', { salaried: true, confirmed: false }, '"기사님 확인 전"'],
    ['안 갔다', { absent: true, salaried: true }, '안 갔음 · 0원'],
    ['시공 잘못이 안 갔음보다 먼저다', { absent: true, fault_own: true, installer_fault: true }, '시공자 직접 처리 · 0원'],
    ['다른 기사님이 대신 간 시공 잘못', { installer_fault: true }, '"시공자 직접 처리 건"'],
    ['유상', { billing: 'paid', customer_amount: '55000' }, '고객 금액 55,000원'],
    ['유상인데 금액이 0', { billing: 'paid', customer_amount: 0 }, '"유상 AS"'],
    ['무상이면 고객 금액을 적지 않는다', { customer_amount: 55000 }, '"무상 AS"'],
    ['무상인지 정하지 않았다', { billing: 'undecided' }, '무상/유상 미정'],
    ['모르는 갈래', { billing: 'odd' }, 'AS 방문'],
    ['갈래가 비었다', { billing: null, checks: undefined }, 'AS 방문'],
    ['확인할 까닭', { checks: ['거리 모름', '금액 모름'] }, 's-ip-chip--warn'],
    ['월급 기사님의 확인할 까닭', { checks: ['거리 모름'], salaried: true }, 's-ip-chip--vio'],
    ['글이 모두 있다', { as_content: '<b>문짝</b> 처짐', slot_worker: '하늘', record: { created_by: '나래', created_at: '2026-11-06 09:10' } }, 'AS 확정'],
    ['글이 모두 비었다', { as_content: '', slot_worker: '', cycle_id: '', installer_fault: true, checks: [] }, '"시공자 직접 처리 건"'],
    ['안 갔음을 확정했다', { absent: true, record: { created_by: '나래', created_at: '2026-11-06', reason: '고객 취소' } }, '안 갔음 확정'],
  ])('%s', async (_name, line, text) => {
    expect(textOfScreen(await drawAs(line))).toContain(text);
  });

  it('AS 건을 모르거나 마감한 달이면 단추가 없다', async () => {
    expect(textOfScreen(await drawAs({ cycle_id: '' }))).not.toContain('BUTTON class=s-ipp-addbtn');
    expect(textOfScreen(await drawAs({ installer_fault: true }, undefined, { closed: true }))).not.toContain('s-ipp-undo');
  });
});

describe('시공자 직접 처리 표시', () => {
  it.each([[false, true], [true, false]])('지금 %s 이면 %s 를 보내고 다시 받는다', async (isFault, value) => {
    const seen = await drawAs({ installer_fault: isFault }, ({ press }) => press(BUTTON));
    expect(postsOf(seen)).toEqual([{ method: 'POST', path: FAULT_API, body: { cycle_id: 'c-1', value } }]);
    expect(seen.requests.filter(({ path }) => path.endsWith('/month'))).toHaveLength(1);
  });

  it.each<[string, () => Reply]>([
    ['400', () => () => bad(400, '이미 닫힌 건입니다.')], ['403', () => () => bad(403, null)], ['409', () => () => bad(409, '다른 분이 먼저 고쳤습니다.')],
    ['오류 화면', () => () => page(500)], ['끊김', () => () => cut],
  ])('%s 이면 단추를 풀고 알린다', async (_name, reply) => {
    const seen = await drawAs({}, async ({ press, look }) => { await press(BUTTON); look('실패'); await press(BUTTON); }, { reply });
    expect(postsOf(seen)).toHaveLength(2);
    expect(textOfScreen(seen, '실패')).toContain('disabled:false');
    expect(seen.requests).toHaveLength(2);
  });

  it('답을 기다리는 동안 또 눌러도 한 번만 보낸다', async () => {
    const waits: ReturnType<typeof delayed>[] = [];
    const seen = await drawAs({}, async ({ press, look }) => {
      await press(BUTTON);
      await press(BUTTON);
      look('기다림');
      waits[waits.length - 1]?.send(good({}));
    }, { reply: () => { const wait = delayed(); waits.push(wait); return () => wait.reply; } });
    expect(postsOf(seen)).toHaveLength(1);
    expect(textOfScreen(seen, '기다림')).toContain('disabled:true');
  });
});

describe('자수를 못 읽은 줄', () => {
  const pending = (orderId: number, extra: object = {}): object => ({ order_id: orderId, item_ref: `r-${orderId}`, item_name: `붙박이장 ${orderId}`, ...extra });
  let calls: unknown[] = [];
  const drawing: Drawing = {
    old: (functions, tab, who, _panel, body) => {
      functions.closePanel = () => { calls.push('닫기'); };
      functions.showIssues = (_tab, target) => { calls.push(Object.values(target as object)); };
      for (const one of oldDays(who)) {
        const rows = functions.withPending?.(one, one.as_lines.map((line) => ({ kind: 'as', l: line }))) as { kind: string; l: { order_id: number } }[];
        for (const { kind, l } of rows) {
          add(body, `${kind} ${l.order_id}`);
          if (kind === 'pending') add(body, functions.pendingProd?.(l) as Node, functions.pendingUnits?.(tab, who, one, l) as Node);
        }
      }
    },
    now: (tab, who, body) => {
      tab.parts.detail.close = () => { calls.push('닫기'); };
      tab.parts.issues.show = (target) => { calls.push([target?.orderId, target?.itemRef]); };
      for (const one of who.days ?? []) {
        const rows = withPending(one, (one.as_lines ?? []).map((line): DetailRow => ({ kind: 'as', line })));
        for (const { kind, line } of rows) {
          add(body, `${kind} ${line.order_id}`);
          if (kind === 'pending') add(body, pendingProductCell(line as PendingLine), pendingUnitsCell(tab, one.day, line as PendingLine));
        }
      }
    },
  };
  const setup = (extra: object, closed = false) => () => ({ data: monthOf(person('가람', { days: [day('2026-11-05', extra)] }), { closed }) });

  it('같은 주문의 마지막 줄 바로 뒤에 끼우고, 없으면 맨 끝에 둔다', async () => {
    const lines = [31, 32, 31, 33].map((orderId) => asLine({ order_id: orderId }));
    const seen = await seenSame(drawing, setup({ as_lines: lines, pending: [pending(31), pending(99), pending(31), pending(33)] }));
    const kinds = [...textOfScreen(seen).matchAll(/"((?:as|pending) \d+)"/g)].map((found) => found[1]);
    expect(kinds).toEqual(['as 31', 'as 32', 'as 31', 'pending 31', 'pending 31', 'as 33', 'pending 33', 'pending 99']);
  });

  it('이름이 없거나 칸이 아예 없는 옛 자료도 그린다', async () => {
    expect(textOfScreen(await seenSame(drawing, setup({ pending: [pending(31, { item_name: '' })] })))).toContain('(이름 없음)');
    await drawnSame(drawing, setup({ as_lines: [asLine()], pending: undefined }));
  });

  it('자수 넣기는 창을 닫고 그 품목 카드를 연다', async () => {
    calls = [];
    await seenSame(drawing, setup({ pending: [pending(31), pending(32)] }), ({ press }) => press('.s-ipp-pend-go', 1));
    expect(calls).toEqual(['닫기', [32, 'r-32'], '닫기', [32, 'r-32']]);
  });

  it('마감한 달에는 자수 넣기가 없다', async () => {
    expect(textOfScreen(await seenSame(drawing, setup({ pending: [pending(31)] }, true)))).not.toContain('자수 넣기');
  });
});
