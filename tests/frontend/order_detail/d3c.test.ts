import { afterEach, describe, expect, it, vi } from 'vitest';
import { change, click, one, only, same, sent, settle, swap, trace } from './d3c-both';

afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

const root = (inside: string): string => `<div class="erp-dashboard" data-user-id="1" data-user-role="STAFF">${inside}</div>`;
const press = (selector: string, key: string): boolean =>
  one(selector).dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
const clock = (): void => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }); };

describe('주소로 온 주문', () => {
  const list = root('<table><tr class="erp-main-row" data-order-id="7"></tr></table><div id="quest-collapse-7"></div>');

  it('그 줄로 내려가 잠깐 색을 입히고 할 일을 펼친다', async () => {
    clock();
    const colors: boolean[][] = [];
    const end = await same(list, () => {
      const has = (): boolean => one('.erp-main-row').classList.contains('table-info');
      const seen: boolean[] = [];
      for (const ms of [499, 1, 2499, 1]) { vi.advanceTimersByTime(ms); seen.push(has()); }
      colors.push(seen);
    }, { at: '/erp/dashboard?focus_order=7&open_quest=true' });
    expect(colors).toEqual([[false, true, true, false], [false, true, true, false]]);
    expect(only(end, '줄로 옮김')).toEqual([['erp-main-row', { behavior: 'smooth', block: 'center' }]]);
    expect(only(end, '펼침')).toEqual(['quest-collapse-7']);
  });

  it('펼치라는 말이 없거나 줄이나 할 일이 없으면 있는 것만 한다', async () => {
    clock();
    const run = async (at: string, html = list) => same(html, () => { vi.advanceTimersByTime(500); }, { at });
    const quiet = await run('/erp/dashboard?focus_order=7&open_quest=1');
    expect([only(quiet, '줄로 옮김').length, only(quiet, '펼침').length]).toEqual([1, 0]);
    expect(only(await run('/erp/dashboard?focus_order=8&open_quest=true'), '줄로 옮김')).toEqual([]);
    expect((await run('/erp/dashboard?open_quest=true')).trace).toEqual([]);
    const noQuest = await run('/erp/dashboard?focus_order=7&open_quest=true', root('<p class="erp-main-row" data-order-id="7"></p>'));
    expect([only(noQuest, '줄로 옮김').length, only(noQuest, '펼침').length]).toEqual([1, 0]);
  });

  it('도면 창구로 오면 도면 작업실의 맞는 자리로 보낸다', async () => {
    const tabs = { request: 'requests', Requests: 'requests', file: 'compare', files: 'compare', compare: 'compare', timeline: 'timeline', constructor: 'timeline', '': 'timeline' };
    for (const [tab, to] of Object.entries(tabs)) {
      const end = await same(root(''), () => undefined, { at: `/erp/dashboard?focus=Drawing-Gateway&order_id=%2012%20&tab=${tab}` });
      expect(only(end, '이동')).toEqual([`/erp/drawing-workbench/12?tab=${to}`]);
    }
    for (const at of ['?focus=drawing-gateway', '?focus=drawing-gateway&order_id=%20', '?focus=other&order_id=12', '?order_id=12']) {
      expect(only(await same(root(''), () => undefined, { at: `/erp/dashboard${at}` }), '이동')).toEqual([]);
    }
  });
});

describe('골라 보기', () => {
  const form = root(`<form id="erp-filters-form"><input name="q"><select name="stage"><option value=""></option><option value="CS" selected></option></select>
    <select name="team"><option value=""></option><option value="SALES" selected></option></select></form>`);
  const submit = (words: string) => (): void => {
    one<HTMLInputElement>('[name="q"]').value = words;
    for (let i = 0; i < 2; i += 1) one('form').dispatchEvent(new Event('submit', { cancelable: true }));
  };

  it('글로 찾으면 단계와 팀을 풀고, 골라 둔 경보는 이어 준다', async () => {
    const found = await same(form, submit(' 홍길동 '), { at: '/erp/dashboard?alert_type=urgent' });
    expect(found.cells.map((cell) => cell[1])).toEqual([' 홍길동 ', '', '', 'urgent']);
    const blank = await same(form, submit('  '));
    expect(blank.cells.map((cell) => cell[1])).toEqual(['  ', 'CS', 'SALES']);
    const bare = await same(root('<form id="erp-filters-form"><input name="q"><input name="alert_type" value="옛것"></form>'), submit('가'), { at: '/erp/dashboard?alert_type=new' });
    expect(bare.cells.map((cell) => cell[1])).toEqual(['가', 'new']);
  });

  it('단계나 경보를 누르면 그것 하나만 골라 다시 연다', async () => {
    const tiles = root(`<b class="erp-pro-pipeline__stage" data-stage="DRAWING"></b><i class="erp-pro-pipeline__stage" data-stage=""></i><b class="erp-pro-alert" data-alert-type="urgent"></b>`);
    const at = '/erp/dashboard?stage=A&alert_type=B&urgent=1&has_alert=1&team=C&q=D&sort=date';
    const end = await same(tiles, () => {
      click('b.erp-pro-pipeline__stage');
      click('i');
      click('.erp-pro-alert');
      const kept = ['Enter', ' ', 'Tab'].map((key) => press('.erp-pro-alert', key));
      trace.push(['막지 않음', ...kept]);
      press('b.erp-pro-pipeline__stage', ' ');
    }, { at });
    const alertUrl = '/erp/dashboard?sort=date&alert_type=urgent';
    const stageUrl = '/erp/dashboard?sort=date&stage=DRAWING';
    expect(only(end, '이동')).toEqual([stageUrl, '/erp/dashboard?sort=date', alertUrl, alertUrl, alertUrl, stageUrl]);
    expect(only(end, '막지 않음')).toEqual([[false, false, true]]);
  });
});

describe('주문 펼치기', () => {
  const fold = (title = '<h5 class="erp-order-detail-title"></h5>'): string =>
    root(`<div class="collapse" id="order-detail-collapse-7">${title}<div id="order-detail-content-7"></div></div>`);
  const tell = (name: string): void => { one('.collapse').dispatchEvent(new Event(`${name}.bs.collapse`)); };

  it('펼치기 시작하면 상세를 받고, 이름이 바뀌어 있으면 바뀐 것을 부른다', async () => {
    const end = await same(fold(), async () => {
      tell('show');
      await settle();
      Object.assign(window, { loadOrderDetail: (id: unknown) => trace.push(['바뀐 것', id]) });
      tell('show');
    });
    expect(sent(end)).toEqual([['/api/orders/7/detail-payload', null]]);
    expect(only(end, '바뀐 것')).toEqual([7]);
  });

  it('다 펼치면 제목이 메뉴에 가리지 않게 두 번 맞춘다', async () => {
    clock();
    const align = (html: string, top: number, navHeight?: number) => same(html, () => {
      if (navHeight) {
        document.body.insertAdjacentHTML('afterbegin', '<nav class="navbar"></nav>');
        Object.defineProperty(one('nav'), 'offsetHeight', { value: navHeight });
      }
      const titled = document.querySelector('.erp-order-detail-title') ?? one('.collapse');
      titled.getBoundingClientRect = () => ({ top }) as DOMRect;
      tell('shown');
      vi.advanceTimersByTime(119);
      trace.push(['아직']);
      vi.advanceTimersByTime(1);
    });
    const at = (top: number) => ['화면 옮김', { top, behavior: 'auto' }];
    expect((await align(fold(), 500)).trace).toEqual([at(436), ['아직'], at(436)]);
    expect((await align(fold(''), 500, 100)).trace).toEqual([at(392), ['아직'], at(392)]);
    expect((await align(fold(), 10)).trace).toEqual([at(0), ['아직'], at(0)]);
  });
});

describe('실측일과 시공일', () => {
  const URL = '/api/update_order_field';
  const dates = root(`<input type="date" class="erp-dashboard-date-input" data-order-id="7" data-field="measurement_date" value="2026-01-02">
    <input type="date" class="erp-dashboard-date-input" id="b" data-order-id="8" data-field="scheduled_date" value="">
    <input class="erp-dashboard-date-input" id="c" data-order-id="8" data-field="other" value="가">
    <input class="erp-dashboard-date-input" id="d" data-field="other" value="가"><input class="erp-dashboard-date-input" id="e" data-order-id="9" value="가">`);
  const first = '[data-field="measurement_date"]';

  it('물어보고 저장한 뒤 새 날짜를 기억한다', async () => {
    const end = await same(dates, async () => {
      change(first, '2026-02-03');
      await settle();
      change(first, '');
      change('#b', '2026-05-06');
      change('#c', ' 나 ');
      change('#d', '나');
      change('#e', '나');
    }, { server: { [URL]: { success: true } } });
    expect(only(end, '물음')).toEqual(['실측일을(를) 2026-02-03(으)로 변경하시겠습니까?', '실측일을(를) 비우시겠습니까?', '시공일을(를) 2026-05-06(으)로 변경하시겠습니까?', 'other을(를) 나(으)로 변경하시겠습니까?']);
    expect(sent(end)[0]).toEqual([URL, { order_id: 7, field: 'measurement_date', value: '2026-02-03' }]);
    expect(end.html).toContain('data-prev-value="2026-05-06"');
  });

  it('그만두거나 저장하지 못하면 앞의 날짜로 되돌린다', async () => {
    const stop = await same(dates, () => { change(first, '2026-02-03'); }, { yes: false });
    expect([stop.cells[0]?.[1], sent(stop)]).toEqual(['2026-01-02', []]);
    const cases: [unknown, string][] = [[{ success: false, message: '잠긴 주문' }, '잠긴 주문'], [{}, '저장에 실패했습니다.'], [new Error('끊김'), '요청 중 오류가 발생했습니다.'], [new Response('<html>'), '요청 중 오류가 발생했습니다.']];
    for (const [given, said] of cases) {
      const end = await same(dates, () => { change(first, '2026-02-03'); }, { server: { [URL]: given } });
      expect([end.cells[0]?.[1], only(end, '알림')]).toEqual(['2026-01-02', [said]]);
    }
  });
});

describe('화면을 갈아 끼울 때', () => {
  const screen = root(`<b class="erp-pro-alert" data-alert-type="urgent"></b><button class="erp-btn-approve-assignee" data-order-id="7"></button>
    <input class="erp-dashboard-date-input" data-order-id="7" data-field="scheduled_date" value="">`);

  it('새 화면의 단추에 다시 걸고 문서의 클릭 듣기는 한 번만 한다', async () => {
    const end = await same(screen, async () => {
      swap(screen);
      swap(screen);
      click('.erp-pro-alert');
      click('.erp-btn-approve-assignee');
      await settle();
    }, { server: { '/api/orders/7/quest/approve': { success: true } } });
    expect([only(end, '이동').length, sent(end).length]).toEqual([1, 1]);
  });

  it('대시보드가 없는 화면이면 아무것도 걸지 않는다', async () => {
    const end = await same(screen, () => { swap('<b class="erp-pro-alert" data-alert-type="urgent"></b>'); click('.erp-pro-alert'); });
    expect(end.trace).toEqual([]);
  });

  it('저장하는 동안 화면이 바뀌어도 저장은 끝나고 새 화면은 그대로다', async () => {
    let answer: (value: unknown) => void = () => undefined;
    const end = await same(screen, async () => {
      change('.erp-dashboard-date-input', '가');
      swap(screen);
      answer({ success: false, message: '늦은 답' });
      await settle();
    }, { server: { '/api/update_order_field': () => new Promise((resolve) => { answer = resolve; }) } });
    expect(only(end, '알림')).toEqual(['늦은 답']);
  });

  it('화면이 다 열리기 전이면 열린 뒤에 건다', async () => {
    const end = await same(screen, () => {
      click('.erp-pro-alert');
      trace.push(['열림']);
      document.dispatchEvent(new Event('DOMContentLoaded'));
      click('.erp-pro-alert');
    }, { early: true });
    expect(end.trace.map((step) => (step as unknown[])[0])).toEqual(['열림', '이동']);
  });

  it('로그인한 사람의 정보를 새 화면에서 다시 읽고 칸 너비 손잡이를 단다', async () => {
    const table = '<table id="erp-grid" class="erp-dashboard-grid-resizable"><thead><tr><th>가</th><th>나</th></tr></thead></table>';
    const end = await same(root(table), () => {
      const handles = (): number => document.querySelectorAll('.erp-col-resizer').length;
      trace.push(['처음', Reflect.get(window, 'MY_ID'), handles()]);
      swap(root(table).replace('data-user-id="1"', 'data-user-id="2"'));
      trace.push(['다음', Reflect.get(window, 'MY_ID'), handles()]);
    });
    expect([only(end, '처음'), only(end, '다음')]).toEqual([[['1', 1]], [['2', 1]]]);
  });

  it('너비 되돌리기를 누르면 기억해 둔 너비를 지운다', async () => {
    const key = 'foms:erp-dashboard:boundary-widths:v2';
    const end = await same(root('<button id="erp-grid-reset-column-widths"></button><table id="erp-grid" class="erp-dashboard-grid-resizable"><thead><tr><th>가</th><th>나</th></tr></thead></table>'), () => {
      trace.push(['기억', localStorage.getItem(key)]);
      click('#erp-grid-reset-column-widths');
      trace.push(['기억', localStorage.getItem(key)]);
    }, { before: () => { localStorage.setItem(key, '[60,40]'); return {}; } });
    expect(only(end, '기억')).toEqual(['[60,40]', null]);
  });

  it('문서의 클릭을 이미 듣고 있으면 또 듣지 않고, 다른 스크립트가 쓰는 이름을 내놓는다', async () => {
    const names = ['loadOrderDetail', 'safeJsonFetch'];
    const show = (): void => { trace.push(['표시', Reflect.get(window, '__fomsErpDashboardBodyClickBound'), names.map((name) => typeof Reflect.get(window, name))]); };
    expect(only(await same(screen, show), '표시')).toEqual([[true, ['function', 'function']]]);
    const heardBefore = await same(screen, () => { click('.erp-btn-approve-assignee'); }, { before: () => ({ __fomsErpDashboardBodyClickBound: true }) });
    expect(sent(heardBefore)).toEqual([]);
  });
});
