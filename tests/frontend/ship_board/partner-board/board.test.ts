import { describe, expect, it } from 'vitest';
import { startPartnerBoard } from '../../../../frontend/ship_board/partner-board/board';
import type { Server } from '../../support/server';
import { cut, json, page } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

useHandClock();

const CONFIRM = '/api/erp/shipment/partner-requests/36/confirm';
const REVERT = '/api/erp/shipment/partner-requests/42/revert';

const chip = (id: number, more: string): string => `<a class="prb-chip" href="/edit/${id}" draggable="true" data-prb-chip="${id}" ${more}><span>손님 ${id}</span></a>`;

const cell = (day: string, remaining: number, inside = '', more = ''): string => (
  `<div class="prb-cell${more.includes('off') ? ' is-off' : ''}" data-prb-cell="${day}" data-remaining="${remaining}" data-holiday="${more.includes('holiday') ? 1 : 0}">
    <div class="prb-cell__head">${day}</div>${inside}</div>`
);

const FIRST = chip(36, 'data-name="김 &quot;하나&quot;" data-hope="2026-12-17" data-time="오전" data-units="12.4" data-product="붙박이장" data-address="서울 &lt;강남&gt;" data-partner="가나"');
const SECOND = chip(37, 'data-name="둘" data-hope="" data-time="" data-units="" data-product="" data-address="" data-partner=""');

const markup = ({ canSet = 1, partner = '다라' } = {}): string => `<div class="erp-dashboard-shipment">
  <div data-prb data-can-set="${canSet}" data-partner="${partner}" data-tight="15">
    <div data-prb-fold role="button" tabindex="0" aria-expanded="true"><b id="head">희망</b></div>
    ${cell('2026-12-16', 10.6)}${cell('2026-12-17', 40, FIRST)}${cell('2026-12-18', 20)}
    ${cell('2026-12-19', 80, '', 'off')}${cell('2026-12-21', 27.4)}${cell('2026-12-25', 80, SECOND, 'off holiday')}
    <div data-prb-log><button data-prb-log-toggle aria-expanded="false">2건 보기</button>
      <button data-prb-revert="42" data-name="넷" data-when="12-20 (일)">되돌리기</button></div>
    <div class="d-none" data-prb-more-row>더</div><button data-prb-more>더 보기</button>
  </div>
  <p id="blank">빈 자리</p>
</div>`;

const GOOD = json({ success: true, data: { date: '2026-12-18', time: '오후' } });

function run(act: (watch: Watch) => Promise<void>, more: { markup?: string; answers?: (server: Server) => void; confirms?: boolean } = {}): Promise<Seen> {
  return sameAsOld({ markup: markup(), oldScripts: ['static/js/shipment/partner-request-board.js'], start: startPartnerBoard, act, ...more });
}

const FIRST_CHIP = '[data-prb-chip="36"]';
const SECOND_CHIP = '[data-prb-chip="37"]';
const day = (date: string): string => `[data-prb-cell="${date}"] .prb-cell__head`;
const load = (html = ''): string => /data-prb-pop-load="">([^<]*)/.exec(html)?.[1] ?? '';

describe('고르기 창', () => {
  it('누르면 협력사가 바란 날과 시간으로 열리고, 다른 날 칸을 누르면 날짜가 바뀐다', async () => {
    const seen = await run(async (watch) => {
      await watch.press(FIRST_CHIP);
      for (const date of ['2026-12-16', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-25']) await watch.press(day(date));
    });
    expect(seen.steps.slice(1).map(load)).toEqual([
      '12-17 (목) 남은 자수 40',
      '12-16 (수) 자수 넘침 2 — 자리가 없어요',
      '12-18 (금) 남은 자수 8 — 거의 찼어요',
      '12-19 (토) 남은 자수 68 · 토요일이에요',
      '12-21 (월) 남은 자수 15',
      '12-25 (금) 남은 자수 68 · 휴일이에요',
    ]);
    expect(seen.html).toContain('확정하면 가나에 시공일 안내가 가요.');
  });

  it('바란 날이 없으면 날짜를 골라야 확정할 수 있다', async () => {
    const seen = await run(async (watch) => {
      await watch.press(SECOND_CHIP);
      watch.note('막힘', watch.find<HTMLButtonElement>('[data-prb-pop-ok]').disabled);
      const input = watch.find<HTMLInputElement>('[data-prb-pop-date]');
      await watch.step(() => { input.value = '2027-01-03'; input.dispatchEvent(new Event('input')); });
      watch.note('막힘', watch.find<HTMLButtonElement>('[data-prb-pop-ok]').disabled);
      await watch.step(() => { input.value = '2027-01-04'; input.dispatchEvent(new Event('change')); });
    });
    expect(seen.calls).toEqual([['막힘', true], ['막힘', false]]);
    expect(seen.steps.slice(1).map(load)).toEqual(['날짜를 골라 주세요.', '01-03 (일) · 일요일이에요', '01-04 (월)']);
    expect(seen.html).toContain('확정하면 다라에');
  });

  it('회사 이름이 어디에도 없으면 협력사라고 부른다', async () => {
    const seen = await run((watch) => watch.press(SECOND_CHIP), { markup: markup({ partner: '' }) });
    expect(seen.html).toContain('확정하면 협력사에');
  });

  it('시간 단추는 하나만 켜지고, 켜진 것을 다시 누르면 꺼진다', async () => {
    const seen = await run(async (watch) => {
      await watch.press(FIRST_CHIP);
      await watch.press('[data-prb-pop-time] button:nth-child(3)');
      await watch.press('[data-prb-pop-time] button:nth-child(3)');
      await watch.press('[data-prb-pop-time]');
    });
    expect(seen.steps.map((step) => /class="is-on">([^<]*)/.exec(step)?.[1])).toEqual([undefined, '오전', '종일', undefined, undefined]);
  });

  it('닫기 · Esc · 빈 자리로 닫히고, 창 안을 누르면 그대로다', async () => {
    const seen = await run(async (watch) => {
      await watch.press(FIRST_CHIP);
      await watch.press('.prb-pop__title');
      await watch.press('[data-prb-pop-close]');
      await watch.press(FIRST_CHIP);
      await watch.step(() => document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })));
      await watch.press(FIRST_CHIP);
      await watch.press('#blank');
    });
    expect(seen.steps.map((step) => step.includes('id="prb-pop"'))).toEqual([false, true, true, false, true, false, true, false]);
  });

  it('시공일을 못 정하는 사람에게는 링크가 그대로 듣는다', async () => {
    const seen = await run(async (watch) => {
      const press = new MouseEvent('click', { bubbles: true, cancelable: true });
      await watch.step(() => watch.find(FIRST_CHIP).dispatchEvent(press));
      watch.note('막음', press.defaultPrevented);
    }, { markup: markup({ canSet: 0 }) });
    expect(seen.calls).toEqual([['막음', false]]);
    expect(seen.html).not.toContain('prb-pop');
  });
});

/** 고르기 창을 열어 금요일 오전으로 확정한다. */
async function decide(watch: Watch, selector = FIRST_CHIP, date = '2026-12-18'): Promise<void> {
  await watch.press(selector);
  await watch.press(day(date));
  await watch.press('[data-prb-pop-ok]');
}

const reloads = (seen: Seen): number => seen.calls.filter(([name]) => name === 'reload').length;

describe('확정', () => {
  it('5초 뒤에 보내고, 정해지면 알린 뒤 새로 연다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.wait(4500);
      watch.note('아직');
      await watch.wait(700);
      await watch.wait(1600);
    }, { answers: (server) => server.on(`POST ${CONFIRM}`, () => GOOD) });
    expect(seen.calls.map(([name]) => name)).toEqual(['아직', 'fetch', 'reload']);
    expect(seen.requests).toMatchObject([{ path: CONFIRM, body: { date: '2026-12-18', time: '오전' } }]);
    expect(seen.steps[3]).toContain('시공일을 12-18 (금) 오전으로 정해요 · 5초 뒤 저장');
    expect(seen.html).toContain('시공일을 12-18 (금) 오후로 정했어요. 가나에 알림이 갔어요.');
  });

  it('5초 안에 되돌리면 보내지 않는다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.press('[data-prb-undo]');
      await watch.wait(2600);
      await watch.wait(4000);
    });
    expect(seen.requests).toEqual([]);
    expect(seen.steps[4]).toContain('되돌렸어요. 저장하지 않았어요.');
    expect(seen.html).not.toMatch(/prb-toast|is-saving/);
  });

  it('기다리는 주문은 다시 눌러도 창이 안 열린다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.press(FIRST_CHIP);
      await watch.press('[data-prb-undo]');
    });
    expect(seen.steps[4]).toContain('is-saving');
    expect(seen.steps[4]).not.toContain('id="prb-pop"');
  });

  it('다른 주문을 이어 정하면 앞의 것은 바로 보낸다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.wait(3000);
      await decide(watch, SECOND_CHIP, '2026-12-21');
      await watch.wait(3000);
      watch.note('둘째는 아직');
      await watch.wait(2100);
      await watch.wait(1600);
    }, {
      answers: (server) => {
        server.on(`POST ${CONFIRM}`, () => json({ success: false, message: '늦었어요' }));
        server.on('POST /api/erp/shipment/partner-requests/37/confirm', () => GOOD);
      },
    });
    expect(seen.requests.map(({ body }) => body)).toEqual([{ date: '2026-12-18', time: '오전' }, { date: '2026-12-21', time: '' }]);
    expect(seen.calls.map(([name]) => name)).toEqual(['fetch', '둘째는 아직', 'fetch', 'reload']);
  });

  it('요일의 받침에 맞춰 "로" 를 붙인다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch, SECOND_CHIP, '2026-12-21');
      await watch.wait(5100);
      await watch.wait(1600);
    }, { answers: (server) => server.on('POST /api/erp/shipment/partner-requests/37/confirm', () => GOOD) });
    expect(seen.steps.join('')).toContain('시공일을 12-21 (월)로 정해요');
  });

  it('페이지를 닫으면 바로 보내고, 두 번 보내지 않는다', async () => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.step(() => window.dispatchEvent(new Event('pagehide')));
      await watch.step(() => window.dispatchEvent(new Event('pagehide')));
      await watch.wait(5500);
    }, { answers: (server) => server.on(`POST ${CONFIRM}`, () => GOOD) });
    expect(seen.requests).toHaveLength(1);
    expect(reloads(seen)).toBe(0);
  });

  it.each([
    ['까닭이 있는 거절', () => json({ success: false, error: '권한이 없어요' }, 403), '권한이 없어요', 0],
    ['안내 글만 있는 거절', () => json({ success: false, message: '잠겼어요' }, 400), '잠겼어요', 0],
    ['까닭이 없는 거절', () => json({ success: false }, 400), '시공일을 저장하지 못했어요.', 0],
    ['빈 답', () => json(null), '시공일을 저장하지 못했어요.', 0],
    ['그새 바뀜', () => json({ success: false, error: '이미 정했어요' }, 409), '이미 정했어요', 1],
    ['오류 화면', () => page(500), '인터넷 연결을 확인해 주세요.', 0],
    ['끊김', () => cut, '인터넷 연결을 확인해 주세요.', 0],
  ])('못 정하면 까닭을 알린다: %s', async (_, reply, text, times) => {
    const seen = await run(async (watch) => {
      await decide(watch);
      await watch.wait(5100);
      await watch.wait(1600);
      await watch.wait(5000);
    }, { answers: (server) => server.on(`POST ${CONFIRM}`, reply) });
    expect(seen.steps[4]).toContain(text);
    expect(seen.html).not.toMatch(/prb-toast|is-saving/);
    expect(reloads(seen)).toBe(times);
  });
});

describe('확정 대기로 되돌리기', () => {
  const BUTTON = '[data-prb-revert]';

  it('묻고 보낸 뒤 새로 연다', async () => {
    const seen = await run(async (watch) => {
      await watch.press(BUTTON);
      await watch.press(BUTTON);
      await watch.wait(1600);
    }, { answers: (server) => server.on(`POST ${REVERT}`, () => json({ success: true })) });
    expect(seen.calls.map(([name]) => name)).toEqual(['confirm', 'fetch', 'reload']);
    expect(seen.html).toContain('#42 넷 시공일을 지웠어요. 다시 확정 대기예요.');
  });

  it('아니라고 하면 보내지 않는다', async () => {
    const seen = await run((watch) => watch.press(BUTTON), { confirms: false });
    expect(seen.calls.map(([name]) => name)).toEqual(['confirm']);
  });

  it.each([
    ['거절', () => json({ success: false, error: '권한이 없어요' }, 403), '권한이 없어요'],
    ['안내 글', () => json({ message: '잠겼어요' }, 409), '잠겼어요'],
    ['까닭 없음', () => json({}, 400), '되돌리지 못했어요.'],
    ['오류 화면', () => page(502), '되돌리지 못했어요. 인터넷'],
    ['끊김', () => cut, '되돌리지 못했어요. 인터넷'],
  ])('못 하면 까닭을 알리고 다시 누를 수 있다: %s', async (_, reply, text) => {
    const seen = await run(async (watch) => { await watch.press(BUTTON); await watch.wait(1600); }, { answers: (server) => server.on(`POST ${REVERT}`, reply) });
    expect(seen.html).toContain(text);
    expect(seen.html).not.toContain('disabled');
    expect(reloads(seen)).toBe(0);
  });
});

describe('판', () => {
  it('접고 펴며, 접은 것을 기억한다', async () => {
    const seen = await run(async (watch) => {
      const key = (name: string) => (): void => {
        const press = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
        watch.find('#head').dispatchEvent(press);
        watch.note(name, press.defaultPrevented, localStorage.getItem('foms.partnerRequestBoard.folded'));
      };
      await watch.press('#head');
      await watch.step(key('Enter'));
      await watch.step(key(' '));
      await watch.step(key('a'));
    });
    expect(seen.calls).toEqual([['Enter', true, '0'], [' ', true, '1'], ['a', false, '1']]);
    expect(seen.steps.map((step) => step.includes('is-folded'))).toEqual([false, true, false, true, true]);
  });

  it('지난 기록과 나머지 줄을 편다', async () => {
    const seen = await run(async (watch) => {
      await watch.press('[data-prb-log-toggle]');
      await watch.press('[data-prb-log-toggle]');
      await watch.press('[data-prb-more]');
    });
    expect(seen.steps.map((step) => step.includes('is-open'))).toEqual([false, true, false, false]);
    expect(seen.html).not.toMatch(/d-none|더 보기/);
  });
});

/** 끌기 한 번. 시험 문서에는 DataTransfer 가 없어 넣어 준다. */
function drag(watch: Watch, name: string, selector: string): Promise<void> {
  const event = new Event(name, { bubbles: true, cancelable: true });
  const transfer = { effectAllowed: '', setData: (kind: string, text: string): void => watch.note('끌기', kind, text) };
  Object.defineProperty(event, 'dataTransfer', { value: transfer });
  return watch.step(() => {
    watch.find(selector).dispatchEvent(event);
    watch.note(name, event.defaultPrevented, transfer.effectAllowed);
  });
}

describe('끌어 놓기', () => {
  it('다른 날에 놓으면 그 날로 고르기 창이 열린다', async () => {
    const seen = await run(async (watch) => {
      await drag(watch, 'dragstart', FIRST_CHIP);
      await drag(watch, 'dragover', day('2026-12-16'));
      await drag(watch, 'dragleave', day('2026-12-16'));
      await drag(watch, 'dragover', day('2026-12-21'));
      await drag(watch, 'drop', day('2026-12-21'));
      await drag(watch, 'dragover', day('2026-12-16'));
    });
    expect(load(seen.html)).toBe('12-21 (월) 남은 자수 15');
    expect(seen.steps.map((step) => step.includes('is-over'))).toEqual([false, false, true, false, true, false, false]);
    expect(seen.requests).toEqual([]);
  });

  it.each([
    ['판 밖에서 끌기를 마침', markup(), 'dragend'],
    ['시공일을 못 정하는 사람', markup({ canSet: 0 }), 'dragleave'],
  ])('아무 일도 없다: %s', async (_, scene, middle) => {
    const seen = await run(async (watch) => {
      await drag(watch, 'dragstart', FIRST_CHIP);
      await drag(watch, middle, '#blank');
      await drag(watch, 'dragover', day('2026-12-21'));
      await drag(watch, 'drop', day('2026-12-21'));
    }, { markup: scene });
    expect(seen.html).not.toMatch(/prb-pop|is-over/);
  });
});
