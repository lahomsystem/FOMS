/** 태블릿 가로 AS 전후 대조 카드. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { cut, expectSame, json, late, page, type Options } from './support';

const OLD = 'static/js/foms/tablet-as-compare.js';
const SAVE = 'POST /api/update_order_field';
const DONE = '.foms-as-compare-complete';
const AGAIN = '.foms-as-compare-reschedule';
const DATE = '.foms-as-compare-visit__date';

const visit = `<span class="foms-as-compare-visit__datewrap"><span class="foms-as-compare-visit__datetext-value">2026-12-16</span>
  <input type="date" class="editable-date-as foms-as-compare-visit__date" value="2026-12-16" data-order-id="7" data-field="as_visit_date"></span>`;
const card = ({ input = visit, id = 'data-order-id="7"' } = {}) => `<article class="foms-as-compare-card is-pending" data-order-id="7">
  <span class="foms-as-compare-card__status foms-stage-badge foms-stage-badge--cs">접수</span>${input}
  <div><button type="button" class="foms-as-compare-btn foms-as-compare-reschedule"><span>일정 변경</span></button>
  <button type="button" class="foms-as-compare-btn foms-as-compare-complete" ${id}><i></i><span>AS 완료</span></button></div></article>`;
const SCREEN = board(card());
const ok = { [SAVE]: json({ success: true }) };

let note: Note = () => undefined;
function setup(more: Partial<Options> = {}): Options {
  return {
    html: SCREEN,
    answers: ok,
    scripts: [OLD],
    ...more,
    tools: (given) => { note = given; return more.tools?.(given) ?? {}; },
    before: () => {
      vi.spyOn(console, 'warn').mockImplementation((...parts) => { note('콘솔', parts); });
      Object.defineProperty(HTMLInputElement.prototype, 'showPicker', {
        configurable: true, writable: true, value(this: HTMLInputElement) { note('달력', this.dataset.field); },
      });
      more.before?.();
    },
  };
}
const count = (log: unknown[], what: string) => log.filter((one) => (one as unknown[])[0] === what).length;

describe('AS 완료', () => {
  it('오늘 날짜로 저장하고 카드를 완료로 바꾼다', async () => {
    const { log, screens } = await expectSame(setup(), async ({ press }) => { await press(`${DONE} span`); });
    expect(JSON.stringify(log)).toContain('"new_value":"2026-12-15"');
    expect(screens[0]).toContain('완료됨');
  });

  it('한국 시각으로 날이 바뀌었으면 다음 날이다', async () => {
    const { log } = await expectSame(setup(), async ({ press }) => {
      vi.setSystemTime(new Date('2027-01-08T16:00:00Z'));
      await press(DONE);
    });
    expect(JSON.stringify(log)).toContain('"new_value":"2027-01-09"');
  });

  it.each([['까닭이 있는 거절', json({ success: false, message: '이미 끝났습니다.' })], ['까닭 없는 거절', json({ success: false })],
    ['빈 답', json(null)], ['끊김', cut], ['답이 글', page(200)]])('%s이면 단추를 되살린다', async (_name, answer) => {
    const { log, screens } = await expectSame(setup({ answers: { [SAVE]: answer } }), async ({ press }) => { await press(DONE); });
    expect(count(log, '알림')).toBe(1);
    expect(screens[0]).not.toContain('완료됨');
  });

  it('두 번 눌러도 한 번 보낸다', async () => {
    const { log } = await expectSame(setup({ answers: { [SAVE]: late(500, json({ success: true })) } }), async ({ press, pass }) => {
      await press(DONE);
      await press(DONE);
      await press(`${DONE} span`);
      await pass(500);
    });
    expect(count(log, SAVE)).toBe(1);
  });

  it('주문 번호가 없으면 보내지 않는다', async () => {
    const { log } = await expectSame(setup({ html: board(card({ id: '' })) }), async ({ press }) => { await press(DONE); });
    expect(count(log, SAVE)).toBe(0);
  });

  it('띠가 없으면 실패만 콘솔에 남긴다', async () => {
    const answers = { [SAVE]: [json({ success: true }), json({ success: false })] };
    const html = `<div class="erp-as-dashboard">${card()}</div>`;
    const { log } = await expectSame(setup({ html, answers }), async ({ press, swap }) => {
      await press(DONE);
      await swap(html);
      await press(DONE);
    });
    expect(count(log, '콘솔')).toBe(1);
  });

  it('알림 도구가 없어도 실패를 콘솔에 남기고 멈추지 않는다', async () => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    vi.stubGlobal('fetch', async () => json({ success: false, message: '거절' })());
    document.body.innerHTML = SCREEN;
    vi.resetModules();
    await import('../../../frontend/as_board/main');
    document.querySelector<HTMLElement>(DONE)?.click();
    await vi.waitFor(() => { expect(warned).toHaveBeenCalledWith('[tablet-as-compare]', '저장 실패: 거절'); });
  });

  it('저장하는 사이 화면을 옮기면 새 화면의 띠에 알린다', async () => {
    const { log, screens } = await expectSame(setup({ answers: { [SAVE]: late(500, json({ success: true })) } }), async ({ press, swap, pass }) => {
      await press(DONE);
      await swap(SCREEN);
      await pass(500);
    });
    expect(count(log, '알림')).toBe(1);
    expect(screens[0]).toContain('AS 완료로 처리했습니다.');
    expect(screens[0]).not.toContain('완료됨');
  });

  it('카드 밖의 같은 단추도 보낸다', async () => {
    await expectSame(setup({ html: board('<button type="button" class="foms-as-compare-complete" data-order-id="7">AS 완료</button>') }),
      async ({ press }) => { await press(DONE); });
  });
});

describe('일정 변경과 방문일 글', () => {
  it('방문일 칸으로 가서 달력을 연다', async () => {
    const { log, screens } = await expectSame(setup(), async ({ press }) => { await press(`${AGAIN} span`); });
    expect(count(log, '달력')).toBe(1);
    expect(screens[0]).toContain('focused=""');
  });

  it.each([['못 열', () => { throw new Error('막힘'); }], ['여는 함수가 없', undefined]])('달력을 %s어도 칸으로 간다', async (_name, value) => {
    const before = (): void => { Object.defineProperty(HTMLInputElement.prototype, 'showPicker', { configurable: true, value }); };
    const { screens } = await expectSame(setup({ before }), async ({ press }) => { await press(AGAIN); });
    expect(screens[0]).toContain('focused=""');
  });

  it('방문일 칸이 없으면 알리고, 카드 밖 단추는 지나친다', async () => {
    const { log } = await expectSame(setup({ html: board(`${card({ input: '' })}<button type="button" class="foms-as-compare-reschedule" id="loose">x</button>`) }),
      async ({ press }) => {
        await press('#loose');
        await press(`.foms-as-compare-card ${AGAIN}`);
      });
    expect(count(log, '알림')).toBe(1);
  });

  it.each(['2026-12-20', ''])('날짜를 %s 로 고치면 겹쳐 보이는 글도 바뀐다', async (value) => {
    const { screens } = await expectSame(setup(), async ({ put }) => { await put(DATE, value, 'change'); });
    expect(screens[0]).toContain(value || '미정');
  });

  it('다른 칸의 change 와 감싼 자리가 없는 칸은 지나친다', async () => {
    await expectSame(setup({ html: board('<input id="a"><input id="b" class="foms-as-compare-visit__date">') }), async ({ put }) => {
      await put('#a', '1', 'change');
      await put('#b', '2', 'change');
    });
  });
});

describe('옛 스크립트와 한 문서에 있을 때', () => {
  const act = async (press: (selector: string) => Promise<void>): Promise<void> => {
    await press(AGAIN);
    await press(DONE);
  };

  it('옛것이 먼저 켜져 있으면 한 번만 움직인다', async () => {
    let drop = (): void => undefined;
    const { log } = await expectSame(setup({ scripts: [], before: () => { drop = runOld(OLD); } }), async ({ press }) => {
      await act(press);
      drop();
    });
    expect([count(log, '달력'), count(log, SAVE)]).toEqual([1, 1]);
  });

  it('새 화면을 본 뒤 옛것이 켜져도 한 번만 움직인다', async () => {
    const { log } = await expectSame(setup({ scripts: [] }), async ({ press }) => {
      const drop = runOld(OLD);
      await act(press);
      drop();
    });
    expect([count(log, '달력'), count(log, SAVE)]).toEqual([1, 1]);
  });
});
