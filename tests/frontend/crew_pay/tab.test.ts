/** 설치 시공비 탭의 뼈대: 옛 스크립트와 새 스크립트에 같은 일을 시키고, 화면과 요청과 조각을 부른 차례가 같은지 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { need, press, setShell, settled } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { MONTH_API, YEAR_API, addressWritten, bad, fixToday, good, monthData, openNew, openOld, outcomeOf } from './support';
import type { Opened, Setup } from './support';

type Act = (opened: Opened) => Promise<unknown> | void;
const nothing: Act = () => undefined;

/** 옛것과 새것을 차례로 열어 같은 일을 시킨다. */
async function expectSame(setup: Setup, act: Act = nothing): Promise<object> {
  const results: object[] = [];
  for (const open of [openOld, openNew]) {
    const opened = await open(setup);
    const seen = await act(opened);
    await settled();
    results.push({ ...outcomeOf(opened), seen });
    opened.shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  }
  expect(results[1]).toEqual(results[0]);
  return results[1] as object;
}

fixToday();

const month = (extra: object): Record<string, Reply> => ({ [`GET ${MONTH_API}`]: () => good(monthData(extra)) });

describe('조회', () => {
  it('달을 받아 조각을 차례대로 그린다', async () => {
    const { calls } = await expectSame({ watchParts: true }) as { calls: unknown[][] };
    expect(calls.map(([name]) => name)).toEqual(['filters.sync', 'totals.draw', 'table.drawMonth', 'closing.draw', 'issues.load', 'detail.askWithoutPanel']);
  });
  it('조각을 모두 돌려도 뼈대가 그린 자리는 같다', () => expectSame({}));
  it('마감한 달은 안내를 보인다', async () => {
    await expectSame({ watchParts: true, replies: month({ closed: true }) });
    await expectSame({ replies: month({ closed: true }) });
  });
  it('일한 사람이 없는 달', async () => {
    for (const extra of [{ people: [] }, { people: [], settings_version: 0 }, { people: null, settings_version: null }]) {
      await expectSame({ watchParts: true, replies: month(extra) });
    }
    await expectSame({ watchParts: true, search: '?ip_status=done', replies: month({ people: [] }) });
    await expectSame({ watchParts: true, replies: { [`GET ${MONTH_API}`]: () => good(null) } });
  });
  it('못 받으면 까닭을 보인다', async () => {
    for (const reply of [() => bad(403, null), () => bad(403, '볼 수 없습니다.'), () => bad(400, '달이 틀렸습니다.'), () => page(502), () => cut,
      () => json({ success: false, message: '막혔습니다.' }), () => json({ data: {} })]) {
      await expectSame({ watchParts: true, replies: { [`GET ${MONTH_API}`]: reply } });
    }
    await expectSame({ watchParts: true, search: '?ip_mode=year', replies: { [`GET ${YEAR_API}`]: () => bad(500, null) } });
  });
  it('못 받은 뒤 탭을 다시 열면 한 번 더 받는다', () => {
    const reply = vi.fn<Reply>(() => bad(500, null));
    return expectSame({ watchParts: true, replies: { [`GET ${MONTH_API}`]: reply } }, async ({ shell, server }) => {
      setShell(shell, { tab: 'other' });
      await settled();
      server.on(`GET ${MONTH_API}`, () => good(monthData()));
      setShell(shell, { tab: 'installer-pay' });
    });
  });
  it('다른 탭에 있으면 받지 않다가 탭을 열 때 한 번만 받는다', () => expectSame({ watchParts: true, tab: 'other' }, async ({ shell }) => {
    for (const tab of ['installer-pay', 'other', 'installer-pay']) {
      setShell(shell, { tab });
      await settled();
    }
  }));
  it('답이 오는 동안 불러오는 중이라고 보인다', () => {
    const waiting = [delayed(), delayed()];
    let turn = 0;
    return expectSame({ replies: { [`GET ${MONTH_API}`]: () => (waiting[turn] ?? delayed()).reply } }, async (opened) => {
      const before = outcomeOf(opened);
      waiting[turn]?.send(good(monthData()));
      turn += 1;
      await settled();
      return before;
    });
  });
});

describe('주소', () => {
  const searches = [
    '?ip_month=2026-10&ip_q=%EA%B0%80%EB%82%98&ip_view=unchecked&ip_status=done',
    '?ip_month=2026-11&keep=1',
    '?ip_month=2026-13&ip_year=1999&ip_status=odd&ip_view=odd&ip_mode=odd',
    '?ip_mode=day&ip_month=2026-10&ip_day=2026-10-07',
    '?ip_mode=day&ip_month=2026-10&ip_day=2026-11-07',
    '?ip_mode=year&ip_year=2025&ip_open=key-%EA%B0%80%EB%82%98%EB%8B%A4&ip_ask=7',
    '?ip_w=%EA%B0%80%EB%82%98%EB%8B%A4&ip_w=%EC%97%86%EB%8A%94%EC%9D%B4%EB%A6%84',
    '?ip_w=%EC%97%86%EB%8A%94%EC%9D%B4%EB%A6%84',
    '?ip_w=%EA%B0%80%EB%82%98%EB%8B%A4&ip_w=%EB%9D%BC%EB%A7%88%EB%B0%94',
    '?ip_open=key-%EA%B0%80%EB%82%98%EB%8B%A4&ip_ask=12',
    '?ip_open=none&ip_ask=12x',
    `?ip_q=${'a'.repeat(80)}`,
  ];
  it.each(searches)('%s', async (search) => { await expectSame({ watchParts: true, search: `${search}#here` }, async ({ root }) => {
    await addressWritten();
    return [window.location.search, window.location.hash, window.history.state, need<HTMLInputElement>(root, '[data-settlement-ip-q]').value];
  }); });
  it('조회하는 동안에도 열 내역 창을 주소에 남긴다', () => expectSame(
    { watchParts: true, search: '?ip_open=key-a&ip_ask=3', replies: { [`GET ${MONTH_API}`]: () => delayed().reply } },
    async () => {
      await addressWritten();
      return window.location.search;
    },
  ));
  it('다른 화면으로 옮겨 갔으면 주소를 건드리지 않는다', () => expectSame({ watchParts: true, search: '?ip_view=unchecked' }, async () => {
    window.history.replaceState(null, '', '/erp?x=1&ip_view=odd');
    await addressWritten();
    return window.location.href;
  }));
});

describe('누르기', () => {
  const ROWS = `<tr data-settlement-ip-row="key-a"><td class="s-ip-ckcell"><i data-settlement-ip-open="key-a">확인</i></td>
    <td><b data-settlement-ip-open="key-b">이름</b></td><td class="plain">1</td><td><button type="button">단추</button><a>링크</a></td>
    <td><em data-settlement-ip-issues-for="key-a">확인 필요</em></td></tr>`;
  const TARGETS = ['i', 'b', 'td.plain', 'button', 'a', 'em'];
  const clickAll: Act = async ({ root }) => {
    need(root, '[data-settlement-ip-rows]').innerHTML = ROWS;
    need(root, '[data-settlement-ip-kpis]').innerHTML = '<p data-settlement-ip-checks><span>2건</span></p><p data-settlement-ip-open="key-c">밖</p>';
    for (const target of TARGETS) await press(root, `[data-settlement-ip-rows] ${target}`);
    for (const node of root.querySelectorAll<HTMLElement>('[data-settlement-ip-kpis] p, [data-settlement-ip-kpis] span')) node.click();
  };
  it('줄과 숫자 칸', async () => {
    const { calls } = await expectSame({ watchParts: true }, clickAll) as { calls: unknown[][] };
    expect(calls.slice(6)).toEqual([
      ['detail.open', 'key-b'], ['detail.open', 'key-a'], ['issues.show', { worker: 'key-a' }], ['issues.show'], ['issues.show'],
    ]);
  });
  it('한 해를 볼 때는 확인 필요만 열린다', () => expectSame({ watchParts: true, search: '?ip_mode=year' }, clickAll));
});

it('화면을 떠나면 탭을 더 지켜보지 않는다', async () => {
  const { server, shell } = await openNew({ tab: 'other' });
  shell.remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  setShell(shell, { tab: 'installer-pay' });
  await settled();
  expect(server.requests).toEqual([]);
});
