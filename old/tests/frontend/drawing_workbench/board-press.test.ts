/** 날짜 판을 여닫고, 거르고, 누르는 일. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import type { ServerRow } from '../../../frontend/drawing_workbench/list/board-row';
import { need, textOf, textsOf } from '../support/screen';
import {
  BOTH, chosenDay, click, columns, META, row, runNew, runOld, showBoard, stored, SWAPPED, swapBoard, tileCount, type,
} from './board-screen';

const PANE = '[data-b4-pane]';
const MESSAGE = '[data-b4-dmsg]';
const BLANK = { key: 'cd', hide: {}, mine: false, b3mine: false, day: '', sel: null };

function setAssign(open: unknown): void { (window as unknown as Record<string, unknown>).openSingleAssignModal = open; }

describe.each(BOTH)('%s 날짜 판', (_, run) => {
  const open = (rows: unknown, options?: Parameters<typeof showBoard>[2]): ReturnType<typeof showBoard> => showBoard(run, rows, options);

  it('단계마다 칸에 서고, 넘길 준비가 된 주문은 최종 도면 칸 맨 위에 선다', async () => {
    const { root } = await open([
      row(1, 'WAITING'), row(2, 'IN_PROGRESS'), row(3, 'RETURNED'), row(4, 'TRANSFERRED'), row(5, 'FINAL_WAIT', { mine: true }),
      row(6, 'READY', { dl: '' }), row(7, 'PRODUCTION'), { ...row(8, 'WAITING'), st: 'CANCELED' }, null,
    ]);
    expect(columns(root)).toEqual({ wait: [1], prog: [2], ret: [3], tra: [4], fin: [6, 5], pro: [7] });
    expect(tileCount(root, '2026-03-12')).toBe(7);
    expect(textsOf(root, '[data-b4-n]')).toEqual(['1', '1', '1', '1', '2', '12']);
  });

  it('칸 안에서는 내 일이 먼저고, 그다음은 마감이 빠른 차례다', async () => {
    const { root } = await open([
      row(1, 'RETURNED', { dl: '' }), row(2, 'RETURNED', { dl: '2026-03-12' }), row(3, 'RETURNED', { dl: '2026-03-09' }),
      row(4, 'RETURNED', { dl: '2026-03-20', mine: true }),
    ]);
    expect(columns(root).ret).toEqual([4, 3, 2, 1]);
    expect(need(root, '[data-o4="4"]').getAttribute('aria-pressed')).toBe('true');
  });

  it('보내지 않은 도면이 있는 확정 대기는 작업중으로 보되, AS 는 그대로 둔다', async () => {
    const { root } = await open([row(1, 'TRANSFERRED', { pend: 2, mine: true }), row(2, 'TRANSFERRED', { pend: 2, as: 1 })]);
    expect(columns(root)).toMatchObject({ prog: [1], tra: [2] });
    expect(textOf(root, `${PANE} .next`)).toBe('다음 할 일 · 저장해 둔 도면 2장을 영업에게 보내 주세요');
  });

  it('날짜마다 나누고, 토 · 일과 쉬는 날은 주말 칸에 모은다', async () => {
    const days = ['2026-03-10', '2026-03-11', '2026-03-13', '2026-03-14', '2026-03-15', '2026-03-18', '2026-03-22', '2026-03-23', ''];
    const { root } = await open(days.map((day, i) => row(i + 1, 'TRANSFERRED', { day })).concat(row(20, 'PRODUCTION', { day: '2026-03-10' })));
    const counts = ['late', '2026-03-10', '2026-03-11', '2026-03-13', 'we0', 'we1', 'later', 'none'].map((day) => tileCount(root, day));
    // 다음 주 일요일은 '다음 주 뒤' 칸에서도 센다.
    expect(counts).toEqual([1, 1, 1, 1, 2, 2, 2, 1]);
    expect(textsOf(root, '.b3-tile.off')).toEqual(['3/18(수)쉬는 날']);
    expect(root.querySelector('[data-day="2026-03-18"]')).toBeNull();
  });

  it('도면 마감일로 보면 마감으로 나누고, 빈 주말 칸은 감춘다', async () => {
    const { root } = await open([row(1, 'WAITING', { dl: '2026-03-10' }), row(2, 'WAITING', { dl: '2026-03-14' })]);
    expect(root.querySelectorAll('[data-day="we0"], [data-day="we1"]')).toHaveLength(2);
    click(root, '[data-k="dl"]');
    expect([tileCount(root, 'late'), tileCount(root, 'we0')]).toEqual([1, 1]);
    expect(root.querySelector('[data-day="we1"]')).toBeNull();
    expect(textOf(root, '[data-day="late"] .b3-th')).toBe('마감 지남');
  });

  it.each<[string, ServerRow[], string]>([
    ['지난 칸에 도면팀이 할 일이 있으면 그 칸', [row(1, 'WAITING', { day: '2026-03-02' }), row(2, 'WAITING')], 'late'],
    ['지난 칸에 영업이 할 일만 있으면 오늘부터 일이 있는 첫 칸', [row(1, 'TRANSFERRED', { day: '2026-03-02' }), row(2, 'WAITING')], '2026-03-12'],
    ['생산으로 넘긴 주문만 있는 날은 건너뛴다', [row(1, 'PRODUCTION'), row(2, 'WAITING', { day: '2026-03-14' })], 'we0'],
    ['지난 날만 차 있으면 오늘', [row(1, 'PRODUCTION', { day: '2026-03-10' })], '2026-03-11'],
    ['모두 비었으면 오늘', [], '2026-03-11'],
  ])('처음에 고르는 칸: %s', async (_name, rows, day) => {
    const { root } = await open(rows);
    expect(chosenDay(root)).toBe(day);
  });

  it('두 주가 모두 쉬는 날이면 지난 칸을 고른다', async () => {
    const { root } = await open([], { meta: { ...META, off_days: META.weekdays } });
    expect(chosenDay(root)).toBe('late');
  });

  it('내 할 일만 켜면 담당이 없는 대기중도 남는다', async () => {
    const rows = [row(1, 'RETURNED', { mine: true }), row(2, 'RETURNED'), row(3, 'WAITING', { dr: '' }), row(4, 'TRANSFERRED', { mine: true })];
    const { root } = await open(rows);
    click(root, '[data-b4-mine]');
    expect(columns(root)).toMatchObject({ wait: [3], ret: [1], tra: [] });
    expect(textsOf(root, '[data-b4-n]').slice(0, 5)).toEqual(['1', '0', '1', '0', '0']);
    click(root, '[data-b4-mine]');
    expect(columns(root)).toMatchObject({ ret: [1, 2], tra: [4] });
  });

  it('영업에게는 확정 대기도 내 일이고, 담당이 없는 대기중은 내 일이 아니다', async () => {
    const { root } = await open([row(1, 'TRANSFERRED', { mine: true }), row(2, 'WAITING', { dr: '' })], { meta: { ...META, role: 'SALES' } });
    expect(textOf(root, '[data-b4-mine-n]')).toBe('1');
    click(root, '[data-b3mine]');
    expect(columns(root)).toMatchObject({ wait: [], tra: [1] });
    expect(textOf(root, '[data-b4-title]')).toBe('3/12(목) 시공 · 2건');
    expect(textOf(root, `${PANE} .act`)).toBe('상세 보기');
  });

  it('단계를 끄면 칸이 사라지고 숫자는 남는다', async () => {
    const { root } = await open([row(1, 'WAITING'), row(2, 'READY')]);
    click(root, '[data-st2="FINAL_WAIT"]');
    expect(Object.keys(columns(root))).not.toContain('fin');
    expect(need(root, '[data-st2="FINAL_WAIT"]').getAttribute('aria-pressed')).toBe('false');
    expect(textOf(root, '[data-b4-n="FINAL_WAIT"]')).toBe('1');
    expect(tileCount(root, '2026-03-12')).toBe(1);
    click(root, '[data-st2="FINAL_WAIT"]');
    expect(columns(root).fin).toEqual([2]);
  });

  it('생산 중 주문만 보기를 누르면 생산 칸만 남는다', async () => {
    const { root } = await open([row(1, 'PRODUCTION', { ho: '2026-03-09' }), row(2, 'WAITING')]);
    click(root, '[data-o4="1"]');
    expect(textsOf(root, `${PANE} dd`)).toContain('3/9(월)');
    click(root, '[data-b4-prodonly]');
    expect(columns(root)).toEqual({ pro: [1] });
    expect(stored()).toMatchObject({ hide: { WAITING: true, READY: true, PRODUCTION: false } });
  });

  it('카드를 누르면 오른쪽에 펼치고, 다시 그린 카드에 포커스를 준다', async () => {
    const { root } = await open([row(1, 'RETURNED', { mine: true }), row(2, 'RETURNED', { mine: true, u: 3 })]);
    click(root, '[data-o4="2"]');
    expect(textOf(root, `${PANE} h3`)).toBe('CLAUDE-TEST-2 #2');
    expect(need(root, PANE).getAttribute('aria-label')).toBe('주문 2');
    expect(document.activeElement).toBe(need(root, '[data-o4="2"]'));
    expect(textOf(root, `${PANE} .act`)).toBe('수정 요청 보기');
    click(root, '[data-o4="1"]');
    expect(textOf(root, `${PANE} .act`)).toBe('도면 전달');
  });

  it('고를 주문이 없는 날이면 안내 글을 적고 이름표를 뗀다', async () => {
    const { root } = await open([row(1, 'WAITING')]);
    click(root, '[data-day="2026-03-13"]');
    expect(need(root, PANE).className).toBe('b4-pane');
    expect(need(root, PANE).hasAttribute('aria-label')).toBe(false);
    expect(textOf(root, PANE)).toContain('고를 주문이 없어요');
    expect(stored()).toEqual({ ...BLANK, day: '2026-03-13' });
  });

  it('고객 · 번호 · 담당으로 찾고, 찾은 글은 저장하지 않는다', async () => {
    const { root } = await open([row(11, 'WAITING', { c: 'CLAUDE-TEST-Kim' }), row(12, 'WAITING', { dr: '이영희' }), row(13, 'WAITING', { sales: '' })]);
    type(root, ' kIM ');
    expect(columns(root).wait).toEqual([11]);
    type(root, '이영희');
    expect(columns(root).wait).toEqual([12]);
    type(root, '13');
    expect(columns(root).wait).toEqual([13]);
    expect(stored()).not.toHaveProperty('q');
    expect(need<HTMLInputElement>(root, '[data-b4-q]').value).toBe('13');
  });

  it('Enter 는 자판만 내리고, 한글을 짜 맞추는 중이거나 다른 칸이면 두고 본다', async () => {
    const { root } = await open([]);
    const input = need(root, '[data-b4-q]');
    const send = (target: HTMLElement, more: KeyboardEventInit): boolean => target.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true, ...more }),
    );
    input.focus();
    expect(send(input, { isComposing: true })).toBe(true);
    expect(send(input, { key: 'a' })).toBe(true);
    expect(send(need(root, '[data-b4-mine]'), {})).toBe(true);
    expect(document.activeElement).toBe(input);
    expect(send(input, {})).toBe(false);
    expect(document.activeElement).not.toBe(input);
  });

  it('담당 지정을 누르면 담당을 정하는 창을 연다', async () => {
    const asked: number[] = [];
    const { root, moves } = await open([row(5, 'WAITING', { dr: '' })]);
    setAssign((id: number) => { asked.push(id); });
    click(root, '[data-assign]');
    expect(asked).toEqual([5]);
    expect(textOf(root, MESSAGE)).toBe('도면 담당자 지정 창을 엽니다.');
    expect(moves).toEqual([]);
  });

  it('담당을 정하는 창이 없으면 상세 화면으로 간다', async () => {
    const { root, moves } = await open([row(5, 'WAITING', { dr: '' }), row(6, 'WAITING', { dr: '', url: '//evil.test' })]);
    click(root, '[data-assign]');
    click(root, '[data-o4="6"]');
    click(root, '[data-assign]');
    expect(moves).toEqual(['/erp/drawing-workbench/5', '#']);
    expect(textOf(root, MESSAGE)).toBe('');
  });

  it('할 일 단추는 링크를 그대로 열며 무엇을 할지 적는다', async () => {
    const { root, opened } = await open([row(5, 'READY', { act: true })]);
    click(root, '[data-a]');
    expect(opened).toEqual(['/erp/drawing-workbench/5']);
    expect(textOf(root, MESSAGE)).toContain('거기서 [생산으로 넘기기]를 누르면');
    expect(textOf(root, '[data-fix-final]')).toBe('최종 도면 고치기');
  });

  it('영업이 상세 보기를 누르면 글을 적지 않는다', async () => {
    const { root, opened } = await open([row(5, 'RETURNED')], { meta: { ...META, role: 'SALES' } });
    click(root, '[data-a]');
    expect([opened.length, textOf(root, MESSAGE)]).toEqual([1, '']);
  });

  it('재시공 접수 링크처럼 판이 모르는 것을 누르면 아무것도 하지 않는다', async () => {
    const { root, opened } = await open([row(5, 'RETURNED')]);
    const html = root.outerHTML;
    click(root, 'a[data-b4-remake]');
    click(root, '[data-b4-title]');
    expect([root.outerHTML === html, opened.length]).toEqual([true, 1]);
  });

  it('골라 둔 것을 되살리고, 믿을 수 없는 값은 버린다', async () => {
    const rows = [row(1, 'WAITING'), row(2, 'RETURNED', { day: '2026-03-13' })];
    const kept = { key: 'dl', hide: { WAITING: true }, mine: true, b3mine: true, day: '2026-03-13', sel: 2 };
    await open(rows, { stored: kept });
    expect(stored()).toEqual({ ...kept, sel: null });
    await open(rows, { stored: { key: 'x', hide: 3, mine: 0, b3mine: '', day: 5, sel: '2' } });
    expect(stored()).toEqual({ ...BLANK, day: '2026-03-12', sel: 1 });
    await open(rows, { stored: '{깨짐' });
    expect(stored()).toEqual({ ...BLANK, day: '2026-03-12', sel: 1 });
    for (const day of ['2026-01-01', '2026-03-18']) {
      await open(rows, { stored: { ...BLANK, day } });
      expect(stored()).toEqual({ ...BLANK, day: '2026-03-12', sel: 1 });
    }
  });

  it('골라 둔 주문이 그 날에 있으면 그대로 펼친다', async () => {
    const { root } = await open([row(1, 'WAITING'), row(2, 'WAITING')], { stored: { ...BLANK, day: '2026-03-12', sel: 2 } });
    expect(textOf(root, `${PANE} h3`)).toBe('CLAUDE-TEST-2 #2');
  });

  it('저장소를 쓰지 못해도 판을 그린다', async () => {
    const { root } = await open([row(1, 'WAITING')], {
      before: () => { vi.spyOn(window, 'sessionStorage', 'get').mockImplementation(() => { throw new Error('막힘'); }); },
    });
    expect(columns(root).wait).toEqual([1]);
    click(root, '[data-b4-mine]');
    expect(columns(root).wait).toEqual([]);
  });

  it.each(['{깨짐', '{"id":1}', '"글"', '', 'null'])('줄이 깨져 와도(%s) 빈 판을 그린다', async (rows) => {
    const { root } = await open(rows);
    expect(root.querySelectorAll('[data-o4]')).toHaveLength(0);
    expect(root.querySelectorAll('.b4-col')).toHaveLength(6);
  });

  it('판을 그리다 넘어지면 새로 고쳐 달라고 적는다', async () => {
    const log = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const { root } = await open([row(1, 'WAITING')], { meta: { ...META, weekdays: 7 } });
    expect(textOf(root, '[data-b4-toast]')).toBe('판을 그리지 못했어요. 화면을 새로 고쳐 주세요.');
    expect(log).toHaveBeenCalledWith('[drawing-board-b4]', expect.any(Error));
  });

  it('창 바닥에 닿게 높이를 재고, 창 크기가 바뀌면 다시 잰다', async () => {
    let top = 100.4;
    const { root } = await open([], {
      before: (board) => {
        vi.spyOn(need(board, '.b4-main'), 'getBoundingClientRect').mockImplementation(() => ({ top, bottom: 700 }) as DOMRect);
        vi.spyOn(board, 'getBoundingClientRect').mockImplementation(() => ({ bottom: 730 }) as DOMRect);
      },
    });
    expect(root.style.getPropertyValue('--b4-main-top')).toBe('130px');
    top = 200;
    vi.stubGlobal('scrollY', 15);
    window.dispatchEvent(new Event('resize'));
    vi.unstubAllGlobals();
    expect(root.style.getPropertyValue('--b4-main-top')).toBe('245px');
  });

  it('화면을 갈아 끼우면 새 판을 켜고, 고른 것을 이어받는다', async () => {
    const { root } = await open([row(1, 'WAITING')]);
    click(root, '[data-day="2026-03-13"]');
    click(root, '[data-st2="WAITING"]');
    const next = swapBoard([row(1, 'WAITING'), row(2, 'RETURNED', { day: '2026-03-13' })]);
    expect([chosenDay(next), columns(next).ret]).toEqual(['2026-03-13', [2]]);
    expect(columns(next)).not.toHaveProperty('wait');
  });

  it('스크립트가 다시 돌고 신호가 거듭 와도 한 번 누르면 한 번만 바뀐다', async () => {
    const { root } = await open([row(1, 'WAITING')]);
    const marks = (): unknown[] => ['FomsB4Actions', 'FomsB4AsSearch'].map((name) => (window as unknown as Record<string, unknown>)[name]);
    const first = marks();
    await run();
    marks().forEach((mark, i) => { expect(mark).toBe(first[i]); });
    document.dispatchEvent(new Event(SWAPPED));
    click(root, '[data-b4-mine]');
    expect(stored()).toMatchObject({ mine: true });
    const next = swapBoard([row(1, 'WAITING')]);
    click(next, '[data-b4-mine]');
    expect(stored()).toMatchObject({ mine: false });
  });

  it('잇달아 눌러도 누른 만큼 바뀐다', async () => {
    const { root } = await open([row(1, 'WAITING'), row(2, 'WAITING')]);
    for (let i = 0; i < 5; i += 1) click(root, '[data-st2="WAITING"]');
    for (const id of [1, 2, 1, 2]) root.querySelector<HTMLElement>(`[data-o4="${id}"]`)?.click();
    expect(stored()).toMatchObject({ hide: { WAITING: true }, sel: null });
    click(root, '[data-st2="WAITING"]');
    for (const id of [1, 2, 1, 2]) click(root, `[data-o4="${id}"]`);
    expect(stored()).toMatchObject({ hide: { WAITING: false }, sel: 2 });
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 켠다', async () => {
    const state = vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
    const { root } = await open([row(1, 'WAITING')], { before: () => state.mockReturnValue('loading') });
    expect(root.querySelectorAll('[data-day]')).toHaveLength(0);
    document.dispatchEvent(new Event('DOMContentLoaded'));
    expect(columns(root).wait).toEqual([1]);
  });
});

describe('스위치를 바꾼 탭', () => {
  it.each([['옛 스크립트가 남은 탭에 새 화면', runOld, runNew], ['새 스크립트가 남은 탭에 옛 화면', runNew, runOld]])(
    '%s이 와도 한 번 누르면 한 번만 바뀐다',
    async (_, first, second) => {
      await showBoard(first, [row(1, 'WAITING')]);
      const root = swapBoard([row(1, 'WAITING')]);
      await second();
      document.dispatchEvent(new Event(SWAPPED));
      click(root, '[data-b4-mine]');
      expect(stored()).toMatchObject({ mine: true });
    },
  );
});
