/** AS 기사 목록. 옛 스크립트와 똑같이 그리고 똑같이 움직이는지 본다. */
import { describe, expect, it, vi } from 'vitest';
import type { AsRow } from '../../../frontend/as_installer/board-state';
import { isShown, need, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BOARD, boardOf, both, openAs, quiet, row } from './as-screen';
import type { AsScreen } from './as-screen';

const ROWS: AsRow[] = [
  row(),
  row({ order_id: 8, customer_name: '이영희', visit_time: null, is_mine: true, round: 3 }),
  row({ order_id: 9, customer_name: '김철수', visit_date: '2026-12-14', region: '경기', worker_name: null }),
  row({ order_id: 10, customer_name: null, visit_date: null, visit_time: null, region: null, dong: null }),
  row({ order_id: 11, visit_date: '2026-12-08', visit_time: '14:00' }),
  row({ order_id: 12, visit_date: '2026-12-08', visit_time: '09:00', summary: '<b>문</b> & "틈"' }),
];

async function swipe(screen: AsScreen, from: number, to: number): Promise<void> {
  const week = need(screen.root, '[data-asi-week]');
  week.dispatchEvent(new MouseEvent('pointerdown', { clientX: from, bubbles: true }));
  week.dispatchEvent(new MouseEvent('pointerup', { clientX: to, bubbles: true }));
  await quiet();
  screen.note();
}

/** 늘 같은 차례로 나오는 수. 견주기가 틀렸을 때 같은 자료로 다시 볼 수 있다. */
function dice(seed: number): (count: number) => number {
  let now = seed;
  return (count) => {
    now = (now * 1103515245 + 12345) % 2147483648;
    return Math.floor(now / 65536) % count;
  };
}

function randomRows(roll: (count: number) => number): AsRow[] {
  const pick = <T>(...values: T[]): T => values[roll(values.length)] as T;
  return Array.from({ length: roll(9) }, (_, i) => row({
    order_id: i + 1,
    customer_name: pick('홍길동', '이영희', '', null, '<김철수>'),
    visit_date: pick('2026-12-13', '2026-12-16', '2026-12-19', '2026-12-20', '2026-12-05', '2026-11-30', '2025-4-1', '', null),
    visit_time: pick('09:00', '10:30', '오후', '', null),
    completed_date: pick(null, '', '2026-12-16'),
    round: pick(0, 1, 2, 5, null),
    region: pick('서울', '경기', '', null, '"부산" & 울산'),
    dong: pick('역삼동', '', null),
    summary: pick('경첩 교체', '', null, '<i>문</i>'),
    worker_name: pick('김철수', '', null),
    is_mine: pick(true, false),
  }));
}

describe('그리기', () => {
  it('어떤 목록이든 옛 화면과 똑같이 그린다', async () => {
    for (let seed = 1; seed <= 40; seed += 1) {
      const rows = randomRows(dice(seed));
      const week = seed % 3 ? {} : { week_start: '2026-12-20', week_end: '2026-12-26' };
      await both(boardOf(rows, week), async (screen) => {
        await screen.press('[data-asi-nodate]');
        for (let day = 0; day < 7; day += 1) await screen.press(`[data-asi-week] button:nth-child(${day + 1})`);
        await screen.press('[data-asi-view="region"]');
        const chips = screen.root.querySelectorAll('[data-asi-region]').length;
        for (let chip = 0; chip < chips; chip += 1) await screen.press(`[data-asi-regions] button:nth-child(${chip + 1})`);
      });
    }
  });

  it('오늘 갈 집을 시간 차례로 보이고, 날짜 미정과 지난 주 못 끝낸 AS 를 알린다', async () => {
    const { root } = await both(boardOf(ROWS), async () => undefined);
    expect(textsOf(root, '[data-asi-days] .asi-mday')).toEqual(['12월 16일 (수) · 오늘2건']);
    expect(textsOf(root, '[data-asi-days] .asi-mrow')).toEqual(['10:00홍길동서울 역삼동 · 경첩 교체김철수', '-이영희3회차서울 역삼동 · 경첩 교체나']);
    expect(textOf(root, '[data-asi-nodate-text]')).toBe('날짜 미정 AS 1건 · 지난 주 못 끝낸 AS 2건');
    expect(textsOf(root, '[data-asi-week] button')).toEqual(['일13', '월14', '화15', '수16', '목17', '금18', '토19']);
    expect(textOf(root, '.asi-wd.late')).toBe('월14');
  });

  it('날짜 미정을 누르면 지난 주 것까지 날마다 묶어 보인다', async () => {
    const { root } = await both(boardOf(ROWS), (screen) => screen.press('[data-asi-nodate]'));
    expect(textsOf(root, '[data-asi-days] .asi-mday')).toEqual(['날짜 미정1건', '12월 8일 (화) · 지남2건']);
    expect(textsOf(root, '[data-asi-days] .mt')).toEqual(['미정', '09:00', '14:00']);
    expect(root.querySelector('[data-asi-days] .m2 b')).toBeNull();
  });

  it('방문일에 0 이 빠져 있어도 날짜를 읽어 보인다', async () => {
    const { root } = await both(boardOf([row({ visit_date: '2025-4-1' })]), (screen) => screen.press('[data-asi-nodate]'));
    expect(textsOf(root, '[data-asi-days] .asi-mday')).toEqual(['4월 1일 (화) · 지남1건']);
  });

  it('지역을 고르면 그 지역만 날짜와 함께 보인다', async () => {
    const { root, did } = await both(boardOf(ROWS), async (screen) => {
      await screen.press('[data-asi-view="region"]');
      await screen.press('[data-asi-region="서울"]');
    });
    expect(textsOf(root, '[data-asi-region-list] .asi-mday')).toEqual(['서울4건']);
    expect(textsOf(root, '[data-asi-region-list] .mt')).toEqual(['12/08', '12/08', '오늘', '오늘']);
    expect(need(root, '[data-asi-panel="date"]').hidden).toBe(true);
    expect(did).toEqual([]);
  });

  it('AS 가 없으면 없다고 알린다', async () => {
    const { root } = await both(boardOf([]), (screen) => screen.press('[data-asi-week] button'));
    expect(need(root, '[data-asi-day-empty]').hidden).toBe(false);
    expect(need(root, '[data-asi-region-empty]').hidden).toBe(false);
    expect(need(root, '[data-asi-nodate]').hidden).toBe(true);
    expect(isShown(root, '[data-asi-week]')).toBe(true);
  });

  it('목록을 읽지 못하면 서버가 그린 그대로 두고 단추도 듣지 않는다', async () => {
    for (const boardText of ['{깨진 글', '{}', '', 'null']) {
      const { did } = await both(boardOf([]), async (screen) => {
        await screen.press('[data-asi-state="done"]');
        await screen.press('[data-asi-view="region"]');
      }, { boardText, breaks: true });
      expect(did).toEqual([]);
    }
  });

  it('지역 이름에 특별한 글자가 들어도 건수가 제자리에 나온다', async () => {
    const { root } = await openAs('new', boardOf([row({ region: '{n}' }), row({ region: '$&' })]));
    expect(textsOf(root, '[data-asi-region-list] .asi-mday')).toEqual(['{n}1건', '$&1건']);
  });
});

describe('다시 읽기', () => {
  it('끝낸 AS 를 누르면 그 주의 끝낸 것을 받아 온다. 같은 단추를 또 누르면 받지 않는다', async () => {
    const { root, did } = await both(boardOf(ROWS), async (screen) => {
      screen.server.on(BOARD, () => json({ success: true, data: boardOf([row({ completed_date: '2026-12-16' }), row({ visit_date: '2026-12-01' })]) }));
      await screen.press('[data-asi-state="done"]');
      await screen.press('[data-asi-state="done"]');
    });
    expect(did).toEqual(['GET /api/as/installer-board?view=date&state=done&week=2026-12-13 same-origin {"Accept":"application/json"}']);
    expect(textOf(root, '[data-asi-open-count]')).toBe('6');
    expect(need(root, '[data-asi-nodate]').hidden).toBe(true);
  });

  it('달력을 왼쪽으로 밀면 다음 주, 오른쪽으로 밀면 지난 주를 받는다. 조금 밀면 받지 않는다', async () => {
    const { did } = await both(boardOf(ROWS), async (screen) => {
      await swipe(screen, 200, 159);
      await swipe(screen, 100, 141);
      await swipe(screen, 100, 140);
      await swipe(screen, 100, 60);
      need(screen.root, '[data-asi-week]').dispatchEvent(new MouseEvent('pointerup', { clientX: 900 }));
      await quiet();
    });
    expect(did.map((line) => /week=(\S+)/.exec(line)?.[1])).toEqual(['2026-12-20', '2026-12-06']);
  });

  it('해가 바뀌는 주도 맞게 넘긴다', async () => {
    const { did } = await both(boardOf([], { today: '2026-12-30', week_start: '2026-12-27', week_end: '2027-01-02' }), (screen) => swipe(screen, 200, 100));
    expect(did[0]).toContain('week=2027-01-03');
  });

  it('밀고 난 바로 뒤의 누름 한 번은 날짜를 고르지 않는다', async () => {
    const { root } = await both(boardOf(ROWS), async (screen) => {
      await swipe(screen, 200, 100);
      await screen.press('[data-asi-day="2026-12-14"]');
      expect(need(screen.root, '.asi-wd.on').dataset.asiDay).toBe('2026-12-16');
      await screen.press('[data-asi-day="2026-12-14"]');
    });
    expect(need(root, '.asi-wd.on').dataset.asiDay).toBe('2026-12-14');
  });

  it('밀고 나서 누름이 오지 않았으면 조금 뒤의 누름은 받는다', async () => {
    const { root } = await both(boardOf(ROWS), async (screen) => {
      await swipe(screen, 200, 100);
      vi.advanceTimersByTime(399);
      await screen.press('[data-asi-view="date"]');
      vi.advanceTimersByTime(1);
      await screen.press('[data-asi-day="2026-12-15"]');
    });
    expect(need(root, '.asi-wd.on').dataset.asiDay).toBe('2026-12-15');
  });

  it('보던 날이 새 주에 없으면 오늘, AS 가 있는 첫날, 주의 첫날 차례로 고른다', async () => {
    const next = { week_start: '2026-12-20', week_end: '2026-12-26' };
    const weeks = [boardOf([row({ visit_date: '2026-12-24' }), row({ visit_date: '2026-12-22' })], next), boardOf([], next), boardOf(ROWS)];
    const picked = ['2026-12-22', '2026-12-20', '2026-12-16'];
    for (const [i, week] of weeks.entries()) {
      const { root } = await both(boardOf(ROWS), async (screen) => {
        screen.server.on(BOARD, () => json({ success: true, data: week }));
        await screen.press('[data-asi-nodate]');
        await swipe(screen, 200, 100);
      });
      expect(need(root, '.asi-wd.on').dataset.asiDay).toBe(picked[i]);
    }
  });

  it('고른 지역이 새 목록에 없으면 전체로 돌아간다', async () => {
    const { root } = await both(boardOf(ROWS), async (screen) => {
      await screen.press('[data-asi-region="경기"]');
      screen.server.on(BOARD, () => json({ success: true, data: boardOf([row()]) }));
      await screen.press('[data-asi-state="done"]');
    });
    expect(need(root, '.asi-rchip.on').dataset.asiRegion).toBe('all');
  });

  it('받지 못하면 보던 목록을 두고 알린다', async () => {
    const answers = [
      json({ success: false, error: '볼 수 없습니다.' }, 403), json({ success: false }, 400), json({ success: true, data: null }), page(500), page(200), cut,
    ];
    for (const answer of answers) {
      const { did, root } = await both(boardOf(ROWS), async (screen) => {
        screen.server.on(BOARD, () => answer);
        await swipe(screen, 200, 100);
      });
      expect(did.slice(1)).toEqual(['알림 error 목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.']);
      expect(textsOf(root, '[data-asi-days] .asi-mrow')).toHaveLength(2);
    }
  });

  it('받는 사이 화면을 나갔다 오면 새 화면은 서버가 준 목록 그대로다', async () => {
    const { root, did } = await both(boardOf(ROWS), async (screen) => {
      const late = delayed();
      screen.server.on(BOARD, () => late.reply);
      await screen.press('[data-asi-state="done"]');
      await screen.reopen();
      late.send(json({ success: true, data: boardOf([]) }));
      await quiet();
      screen.note();
      await screen.press('[data-asi-day="2026-12-14"]');
    });
    expect(textsOf(root, '[data-asi-days] .asi-mrow')).toHaveLength(1);
    expect(need(root, '[data-asi-state="open"]').classList.contains('on')).toBe(true);
    expect(did).toHaveLength(2);
  });
});
