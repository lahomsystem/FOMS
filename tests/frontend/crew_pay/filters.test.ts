/** 거르기 줄의 칸과 단추가 옛것과 같은 화면을 만들고 같은 것을 묻는지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { filtersPart } from '../../../frontend/crew_pay/tab/filters/part';
import { need, press, settled } from '../support/screen';
import { cut, delayed, page } from '../support/server';
import type { Reply } from '../support/server';
import { MONTH_API, YEAR_API, addressWritten, bad, fixToday, good, monthData, openBoth, openNew } from './support';
import type { Opened, Setup } from './support';
import { PEOPLE, SUMMARY, day, expectSame, monthReply, person } from './table-support';

fixToday();

const slot = (name: string, value?: string): string => `[data-settlement-ip-${name}${value === undefined ? '' : `="${value}"`}]`;
const worker = (name: string): string => `input[data-settlement-ip-worker-cb="${name}"]`;
const FIVE = PEOPLE.slice(0, 5);

/** 거르기 줄에 보이는 것. 고른 값은 HTML 에 남지 않아 따로 적는다. */
function filters({ root }: Opened): unknown {
  const select = (name: string): unknown => {
    const box = need<HTMLSelectElement>(root, slot(name));
    return [box.value, box.hidden, box.disabled, Array.from(box.options, (option) => `${option.value}=${option.text}`)];
  };
  const checks = Array.from(root.querySelectorAll<HTMLInputElement>(slot('worker-cb')), (check) => [check.parentElement?.textContent, check.checked]);
  return { boxes: ['year', 'month', 'day', 'status'].map(select), checks, workers: need(root, slot('workers-text')).textContent };
}

async function choose({ root }: Opened, name: string, value: string): Promise<void> {
  const box = need<HTMLSelectElement>(root, slot(name));
  box.value = value;
  box.dispatchEvent(new Event('change', { bubbles: true }));
  await settled();
}

async function tick({ root }: Opened, name: string): Promise<void> {
  need<HTMLInputElement>(root, worker(name)).click();
  await settled();
}

async function type({ root }: Opened, text: string): Promise<void> {
  const box = need<HTMLInputElement>(root, slot('q'));
  box.value = text;
  box.dispatchEvent(new Event('input', { bubbles: true }));
  await settled();
}

/** 하나씩 하고 그때마다 거르기 줄을 적는다. */
const steps = (...works: ((opened: Opened) => Promise<unknown>)[]) => async (opened: Opened): Promise<unknown[]> => {
  const seen = [filters(opened)];
  for (const work of works) {
    await work(opened);
    seen.push(filters(opened));
  }
  return seen;
};

const click = (selector: string) => (opened: Opened): Promise<void> => press(opened.root, selector);
const mode = (name: string) => click(slot('mode', name));
const quick = (name: string) => click(slot('quick', name));
const pick = (name: string, value: string) => (opened: Opened): Promise<void> => choose(opened, name, value);
const people = (extra: object = {}) => (): Setup => ({ replies: monthReply({ people: FIVE, summary: SUMMARY, ...extra }) });

describe('기간', () => {
  it.each([
    ['처음', '', []],
    ['연 · 월 · 일을 오간다', '', [mode('year'), mode('day'), mode('month'), mode('day'), mode('year'), mode('month')]],
    ['같은 단추를 두 번 누른다', '', [mode('day'), mode('day'), mode('month'), mode('month')]],
    ['이번 달과 지난달', '', [quick('this'), quick('prev'), quick('prev')]],
    ['연으로 보다가 이번 달', '', [mode('year'), quick('this')]],
    ['이번 달을 날짜로 보면 오늘', '', [quick('this'), mode('day'), quick('prev'), mode('day')]],
    ['월을 고른다', '', [pick('month', '2026-02'), pick('month', '2025-01'), pick('month', '2025-01')]],
    ['날짜로 보며 월을 고른다', '', [mode('day'), pick('month', '2026-10')]],
    ['고를 것이 없는 월', '', [pick('month', '2020-01')]],
    ['해와 날과 상태를 고른다', '', [mode('year'), pick('year', '2025'), mode('day'), pick('day', '2026-11-05'), pick('status', 'done'), pick('status', 'all')]],
    ['목록에 없는 옛 달', '?ip_month=2021-03', [mode('day'), mode('year'), mode('month'), quick('this')]],
    ['앞날의 달', '?ip_month=2027-02', [mode('day'), mode('year')]],
    ['첫 해보다 앞선 해', '?ip_mode=year&ip_year=2021', [pick('year', '2023')]],
    ['올해보다 뒤의 해', '?ip_mode=year&ip_year=2028', [mode('month')]],
    ['일한 날이 아닌 날', '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-29', [pick('day', '2026-11-05')]],
  ] as [string, string, ((opened: Opened) => Promise<unknown>)[]][])('%s', async (_name, search, works) => {
    await expectSame(() => ({ ...people()(), search }), async (opened) => {
      const seen = await steps(...works)(opened);
      await addressWritten();
      return [seen, window.location.search];
    });
  });

  it('일한 날이 없으면 그 달의 모든 날을, 오늘이 아니면 1일을 고른다', async () => {
    const { seen } = await expectSame(people({ people: [] }), steps(pick('month', '2026-02'), mode('day')));
    const last = (seen as { boxes: unknown[][] }[])[2];
    expect(last?.boxes[2]?.[0]).toBe('2026-02-01');
    expect(last?.boxes[2]?.[3]).toHaveLength(28);
  });

  it('오늘 일한 사람이 없으면 마지막으로 일한 날을 고른다', async () => {
    const worked = [person('하늘', { days: [day('2026-12-03'), day('2026-12-11')] })];
    const { seen } = await expectSame(people({ people: worked }), steps(quick('this'), mode('day')));
    expect((seen as { boxes: unknown[][] }[])[2]?.boxes[2]?.[0]).toBe('2026-12-11');
  });

  it('섣달그믐과 새해 첫날에도 지난달을 바로 센다', async () => {
    for (const today of ['2026-12-31T23:00:00+09:00', '2027-01-01T10:00:00+09:00', '2027-03-31T10:00:00+09:00']) {
      vi.setSystemTime(new Date(today));
      await expectSame(people(), steps(quick('this'), quick('prev')));
    }
  });
});

describe('못 받거나 늦게 받을 때', () => {
  const failures: [string, Reply][] = [['400', () => bad(400, '달이 틀렸습니다.')], ['끊김', () => cut], ['오류 화면', () => page(502)]];
  it.each(failures)('%s', async (_name, reply) => {
    await expectSame(people(), async (opened) => {
      opened.server.on(`GET ${MONTH_API}`, reply);
      opened.server.on(`GET ${YEAR_API}`, reply);
      return steps(pick('month', '2026-10'), mode('year'), mode('month'))(opened);
    });
  });

  it('달을 잇달아 바꾸면 늦게 온 앞 달의 답을 버린다', async () => {
    await expectSame(people(), async (opened) => {
      const [first, second] = [delayed(), delayed()];
      opened.server.on(`GET ${MONTH_API}`, ({ query }) => (query.month === '2026-10' ? first.reply : second.reply));
      await choose(opened, 'month', '2026-10');
      await choose(opened, 'month', '2026-09');
      second.send(good(monthData({ month: '2026-09', people: [person('나루')] })));
      await settled();
      first.send(good(monthData({ month: '2026-10', people: [person('하늘')] })));
      await settled();
      return filters(opened);
    });
  });

  it('조회하는 동안 단추를 겹쳐 누른다', async () => {
    await expectSame(people(), async (opened) => {
      for (const name of ['day', 'year', 'day', 'month']) need(opened.root, slot('mode', name)).click();
      await settled();
      return filters(opened);
    });
  });
});

describe('시공자', () => {
  const names = ['하늘', '가람', '나루', '바다', '산들'];
  it('하나씩 끄고 다시 켠다', async () => {
    const all = names.map((name) => (opened: Opened) => tick(opened, name));
    const { seen } = await expectSame(people(), steps(...all, ...all));
    const texts = (seen as { workers: string }[]).map(({ workers }) => workers);
    expect(texts[1]).toBe('4명');
    expect(texts[5]).toBe('고른 사람 없음');
    expect(texts[10]).toBe('5명 모두');
  });

  it('고른 채로 달과 보기를 바꾼다', async () => {
    await expectSame(people(), steps((opened) => tick(opened, '하늘'), pick('month', '2026-10'), mode('year'), mode('month')));
  });

  it('일한 사람이 없다', async () => {
    await expectSame(people({ people: [] }), steps());
  });

  it('이름이 그대로면 누르던 칸을 그대로 둔다', async () => {
    const { seen } = await expectSame(people(), async (opened) => {
      const before = need(opened.root, worker('하늘'));
      await choose(opened, 'status', 'done');
      return before === opened.root.querySelector(worker('하늘'));
    });
    expect(seen).toBe(true);
  });
});

describe('찾기와 보기', () => {
  it('이름을 찾고 확인 안 한 사람만 본다', async () => {
    const { requests } = await expectSame(people(), async (opened) => {
      const seen = [];
      for (const text of ['하', '손님', '없는 이름', '']) {
        await type(opened, text);
        seen.push(need(opened.root, slot('rows')).textContent);
      }
      await press(opened.root, slot('view', 'unchecked'));
      seen.push(filters(opened));
      await press(opened.root, slot('view', 'all'));
      return seen;
    });
    expect(requests.map(({ path }) => path).sort()).toEqual(['/api/installer-pay/inquiries', MONTH_API]);
  });
});

describe('다른 조각을 부르는 자리', () => {
  const watched = (search = '') => openNew({ ...people()(), search, watchParts: true });
  const named = (opened: Opened, name: string): number => opened.calls.filter(([call]) => call === name).length;

  it('내역 창을 열어 둔 채 해로 보거나 달을 바꾸면 창을 닫는다', async () => {
    const works = [[mode('year'), 1], [pick('month', '2026-10'), 1], [pick('month', '2026-11'), 0], [mode('day'), 0], [pick('status', 'done'), 0]] as const;
    for (const [work, closed] of works) {
      const { old, now } = await openBoth();
      const close = vi.fn();
      now.tab.parts.detail.close = close;
      for (const { state } of [old.tab, now.tab]) Object.assign(state, { panelKey: 'key-하늘' });
      filtersPart(now.tab);
      // 서버의 답이 오면 다른 까닭으로도 닫으니 누른 바로 뒤에 본다.
      const waits = [old, now].map(({ opened }) => work(opened));
      expect([old.tab.state.panelKey === null, close.mock.calls.length]).toEqual([closed === 1, closed]);
      await Promise.all(waits);
      for (const { opened } of [old, now]) opened.shell.remove();
    }
  });

  it('해로 보면 확인 필요를 닫는다', async () => {
    const opened = await watched();
    const before = named(opened, 'issues.hide');
    await press(opened.root, slot('mode', 'year'));
    expect(named(opened, 'issues.hide')).toBeGreaterThan(before);
  });

  it('설정 단추는 설정 창을 연다', async () => {
    const opened = await watched();
    await press(opened.root, slot('settings-open'));
    expect(opened.calls.slice(-1)).toEqual([['settings.open']]);
  });
});
