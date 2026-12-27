import { afterEach, describe, expect, it, vi } from 'vitest';
import { change, click, one, only, same, sent, settle, swap, trace } from './d3c-both';

afterEach(() => { vi.restoreAllMocks(); });

const STATUS = '/api/bulk_update_order_status';
const COPY = '/api/orders/copy';
const row = (id: number, onCheck = true): string => `<tr data-order-id="${id}" data-stage="S${id}">
  <td data-label="경보"><input type="checkbox" class="erp-grid-order-check" id="c${id}" ${onCheck ? `data-order-id="${id}" data-stage="C${id}"` : ''}><i id="gap${id}"></i><a id="link${id}"></a></td><td><i id="far${id}"></i></td></tr>`;
const bar = `<div id="erp-grid-bulk-bar" class="d-none"><b id="erp-grid-selected-count">0</b>
  <select id="erp-grid-bulk-status"><option value=""></option><option value="CS">CS</option></select><button id="erp-grid-bulk-apply"></button>`;
const list = (extra = '<button id="erp-grid-copy-selected"></button>', all = '<input type="checkbox" id="erp-grid-select-all">'): string =>
  `<div class="erp-dashboard">${bar}${extra}</div><table id="erp-grid"><thead><tr><th>${all}</th></tr></thead><tbody>${row(7)}${row(8, false)}</tbody></table></div>`;

const note = (): void => {
  const checked = [...document.querySelectorAll<HTMLInputElement>('#erp-grid input:checked')].map((one) => one.id);
  trace.push(['고름', one('#erp-grid-selected-count').textContent, one('#erp-grid-bulk-bar').className, checked]);
};
const pick = (...ids: number[]): void => ids.forEach((id) => click(`#gap${id}`));

describe('주문 여럿 고르기', () => {
  it('칸의 빈 곳이나 체크를 누르면 고르고, 다 고르면 전체 체크가 켜진다', async () => {
    const end = await same(list(), () => {
      for (const where of ['#gap7', '#gap8', '#gap7', '#link7', '#far7', '#c7']) { click(where); note(); }
    });
    const on = 'd-flex';
    expect(only(end, '고름')).toEqual([
      ['1', on, ['c7']], ['2', on, ['erp-grid-select-all', 'c7', 'c8']], ['1', on, ['c8']],
      ['1', on, ['c8']], ['1', on, ['c8']], ['2', on, ['erp-grid-select-all', 'c7', 'c8']],
    ]);
  });

  it('전체 체크로 모두 고르고 모두 푼다', async () => {
    const end = await same(list(), () => { for (let i = 0; i < 2; i += 1) { click('#erp-grid-select-all'); note(); } });
    expect(only(end, '고름')).toEqual([['2', 'd-flex', ['erp-grid-select-all', 'c7', 'c8']], ['0', 'd-none', []]]);
  });

  it('주문이 하나도 없으면 전체 체크가 켜지지 않고, 경보 칸이 아니면 눌러도 고르지 않는다', async () => {
    const empty = await same(list().replace(/<tbody>.*<\/tbody>/s, ''), () => { click('#erp-grid-select-all'); note(); });
    expect(only(empty, '고름')).toEqual([['0', 'd-none', []]]);
    const other = await same(list().replace(/ data-label="경보"/g, ''), () => { pick(7); note(); });
    expect(only(other, '고름')).toEqual([['0', 'd-none', []]]);
  });

  it('전체 체크나 복사 단추가 없어도 되고, 막대가 없으면 고르지 않는다', async () => {
    const bare = await same(list('', ''), () => { pick(7, 8); note(); });
    expect(only(bare, '고름')).toEqual([['2', 'd-flex', ['c7', 'c8']]]);
    const none = await same(list().replace('id="erp-grid-bulk-apply"', ''), () => { pick(7); note(); });
    expect(only(none, '고름')).toEqual([['0', 'd-none', []]]);
  });
});

describe('한꺼번에 상태 바꾸기', () => {
  const apply = (server: unknown, before?: () => Record<string, unknown>) => same(list(), async () => {
    pick(7, 8);
    change('#erp-grid-bulk-status', 'CS');
    click('#erp-grid-bulk-apply');
    trace.push(['잠김', one<HTMLButtonElement>('#erp-grid-bulk-apply').disabled]);
    await settle();
    trace.push(['잠김', one<HTMLButtonElement>('#erp-grid-bulk-apply').disabled]);
  }, { server: { [STATUS]: server }, ...(before && { before }) });

  it('고른 상태와 주문을 보내고 다시 연다', async () => {
    const end = await apply({ success: true });
    expect(sent(end)).toEqual([[STATUS, { order_ids: ['7', '8'], status: 'CS' }]]);
    expect([only(end, '잠김'), only(end, '알림'), only(end, '새로고침').length]).toEqual([[true, false], [], 1]);
  });

  it('바꾸지 않은 주문을 까닭마다 알린다', async () => {
    const end = await apply({ success: true, message: '일부만', blocked_override_required: [1, 2], blocked_command_required: [3, 4], blocked_steps_incomplete: [5, 6], blocked_as_orders: [{ order_id: 8 }, { order_id: 9 }] });
    expect(only(end, '알림')).toEqual([
      '일부만\n차단 ID: 1, 2',
      '전용 버튼(고객컨펌 완료 / 생산으로 넘기기)으로만 넘길 수 있어 바꾸지 않은 주문 2건: #3, #4',
      '검수까지 끝나지 않아 바꾸지 않은 주문 2건: #5, #6\n공정(재단 · 조립 · 검수)을 먼저 체크해 주세요.',
      'AS 상태라 제외한 주문 2건: #8, #9\nAS 대시보드에서 사라지지 않도록 제외했습니다. 필요하면 주문별로 변경하세요.',
    ]);
    const empty = await apply({ success: true, blocked_override_required: [], blocked_command_required: [], blocked_steps_incomplete: [], blocked_as_orders: [] });
    expect(only(empty, '알림')).toEqual([]);
    expect(only(await apply({ success: true, blocked_override_required: [1] }), '알림')).toEqual(['\n차단 ID: 1']);
  });

  it('바꾸지 못했으면 알리고 단추를 푼다', async () => {
    const cases: [unknown, string][] = [[{ success: false, message: '권한 없음' }, '권한 없음'], [{}, '상태 변경에 실패했습니다.'], [new Error('끊김'), '요청 중 오류가 발생했습니다.'], [new Response('null'), '요청 중 오류가 발생했습니다.']];
    for (const [given, said] of cases) {
      const end = await apply(given);
      expect([only(end, '알림'), only(end, '잠김'), only(end, '새로고침').length]).toEqual([[said], [true, false], 0]);
    }
  });

  it('상태나 주문을 고르지 않았으면 묻기만 한다', async () => {
    const end = await same(list(), () => { click('#erp-grid-bulk-apply'); change('#erp-grid-bulk-status', 'CS'); click('#erp-grid-bulk-apply'); });
    expect(end.trace).toEqual([['알림', '변경할 상태를 선택하세요.'], ['알림', '주문을 선택하세요.']]);
  });

  it('까닭을 받는 창이 맡으면 비키고, 남은 주문만 늘 하던 대로 저장한다', async () => {
    type Handlers = { applyNormal(ids: string[]): void; onDone(): void };
    const override = (act: (handlers: Handlers) => boolean) => () => ({
      FOMS_STAGE_OVERRIDE: { interceptBulkStatusChange: (items: unknown, status: unknown, handlers: Handlers) => { trace.push(['창', items, status]); return act(handlers); } },
    });
    const waits = await apply({ success: true }, override(() => true));
    expect(only(waits, '창')).toEqual([[[{ orderId: '7', fromStage: 'C7' }, { orderId: '8', fromStage: 'S8' }], 'CS']]);
    expect([sent(waits), only(waits, '잠김')]).toEqual([[], [true, true]]);
    expect(only(await apply({ success: true }, override(({ onDone }) => { onDone(); return true; })), '잠김')).toEqual([false, false]);
    const rest = await apply({ success: true }, override(({ applyNormal }) => { applyNormal(['8']); return true; }));
    expect([sent(rest), only(rest, '잠김')]).toEqual([[[STATUS, { order_ids: ['8'], status: 'CS' }]], [true, false]]);
    expect(sent(await apply({ success: true }, override(() => false)))).toHaveLength(1);
    expect(sent(await apply({ success: true }, () => ({ FOMS_STAGE_OVERRIDE: {} })))).toHaveLength(1);
  });

  it('같은 단추가 남은 채 신호가 다시 와도 한 번만 보낸다', async () => {
    const html = list().replace('class="erp-dashboard"', 'class="erp-dashboard" id="kept"');
    const end = await same(html, async () => {
      document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
      one<HTMLInputElement>('#c7').checked = true;
      change('#erp-grid-bulk-status', 'CS');
      click('#erp-grid-bulk-apply');
      await settle();
      swap(html);
      one<HTMLInputElement>('#c7').checked = true;
      change('#erp-grid-bulk-status', 'CS');
      click('#erp-grid-bulk-apply');
    }, { server: { [STATUS]: { success: false } } });
    expect(sent(end)).toHaveLength(2);
  });
});

describe('고른 주문 복사', () => {
  const copy = (server: unknown, yes = true) => same(list(), async () => {
    pick(7, 8);
    click('#erp-grid-copy-selected');
    trace.push(['잠김', one<HTMLButtonElement>('#erp-grid-copy-selected').disabled]);
  }, { server: { [COPY]: server }, yes });
  const locked = (end: { cells: unknown[][] }): unknown => end.cells.find((cell) => cell[0] === 'erp-grid-copy-selected')?.[3];

  it('하나면 새 주문을 열고 여럿이면 번호를 알린 뒤 다시 연다', async () => {
    const single = await copy({ success: true, orders: [{ new_order_id: 31 }] });
    expect(sent(single)).toEqual([[COPY, { order_ids: ['7', '8'] }]]);
    expect([only(single, '물음'), only(single, '이동'), only(single, '잠김'), locked(single)]).toEqual([['선택한 2건을 새 주문번호로 복사하시겠습니까?'], ['/edit/31?open=erp-order'], [true], false]);
    const many = await copy({ success: true, orders: [{ new_order_id: 31 }, { new_order_id: 32 }] });
    expect([only(many, '알림'), only(many, '새로고침').length]).toEqual([['주문 복사 완료: #31, #32'], 1]);
    expect(only(await copy({ success: true }), '알림')).toEqual(['주문 복사 완료: ']);
  });

  it('고르지 않았거나 그만두면 보내지 않고, 못 하면 알린다', async () => {
    expect(only(await same(list(), () => { click('#erp-grid-copy-selected'); }), '알림')).toEqual(['복사할 주문을 선택하세요.']);
    const stop = await copy({ success: true }, false);
    expect([sent(stop), only(stop, '잠김')]).toEqual([[], [false]]);
    const cases: [unknown, string][] = [[{ success: false, message: '권한 없음' }, '권한 없음'], [new Response('{"success":true}', { status: 500 }), '주문 복사에 실패했습니다.'], [new Response('null'), '주문 복사에 실패했습니다.'], [new Error('끊김'), '요청 중 오류가 발생했습니다.']];
    for (const [given, said] of cases) {
      const end = await copy(given);
      expect([only(end, '알림'), locked(end)]).toEqual([[said], false]);
    }
  });
});
