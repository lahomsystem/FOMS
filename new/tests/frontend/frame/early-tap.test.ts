/** 스크립트가 다 실리기 전에 누른 단추를 옛 화면과 새 화면이 똑같이 다루는지 본다. */
import { expect, test, vi } from 'vitest';
import oldHtml from '../../../templates/partials/shared/erp_mobile_early_tap.html?raw';
import newHtml from '../../../templates/frame/shell/early_tap.html?raw';
import { page, put, run, same, type Note, type Pair } from './head_old_and_new';

/** 템플릿의 줄 안 스크립트에서 Jinja 주석을 뺀 글. */
const script = (html: string): string => /<script[^>]*>([\s\S]*)<\/script>/.exec(html)![1]!.replace(/\{#[\s\S]*?#\}/g, '');

const BODY = `
  <button id="back" data-foms-shell-back data-foms-shell-back-href="/erp/as"><i id="icon"></i></button>
  <button id="menu" data-bs-toggle="offcanvas" data-bs-target="#erp-mobile-menu-drawer"></button>
  <div id="tower" data-foms-tower><button id="day" data-foms-day-tile></button></div>
  <button id="more" data-foms-more-open></button>
  <button id="open" data-foms-search-open></button><p id="else"></p>
  <div id="erp-mobile-menu-drawer"></div>
  <dialog id="foms-search-overlay"><input id="foms-search-input" value="홍길동">
    <button id="close" data-foms-search-close></button><button id="clear" data-foms-search-clear></button></dialog>`;

let time = 0;

const pair: Pair = {
  old: () => run(script(oldHtml)),
  now: () => run(script(newHtml)),
  names: ['__FOMS_EARLY_TAP_BOUND', '__FOMS_SEARCH_OVERLAY_BOUND', 'bootstrap'],
  prepare: (note) => {
    time = 1000;
    vi.spyOn(Date, 'now').mockImplementation(() => time);
    window.history.replaceState(null, '', '/erp/as');
    vi.spyOn(window.history, 'back').mockImplementation(() => note('뒤로'));
    document.body.innerHTML = BODY;
    for (const id of ['day', 'more']) byId(id).addEventListener('click', () => note('눌림', id));
  },
};

const byId = (id: string): HTMLElement => document.getElementById(id)!;
const tap = (id: string): void => byId(id).click();
/** 스크립트 파일 하나가 다 돈 때. */
const loaded = (): void => { document.body.dispatchEvent(new Event('load')); };
const domReady = (): void => { document.dispatchEvent(new Event('DOMContentLoaded')); vi.advanceTimersByTime(0); };
const allLoaded = (): void => { window.dispatchEvent(new Event('load')); };

function giveDrawer(note: Note, broken = false): void {
  const show = (button: Element): void => {
    note('서랍 열림', button.id);
    if (broken) throw new Error('고장');
  };
  page.bootstrap = { Offcanvas: { getOrCreateInstance: () => ({ show }) } };
}

const look = (note: Note): void => {
  const dialog = byId('foms-search-overlay') as HTMLDialogElement;
  const input = byId('foms-search-input') as HTMLInputElement;
  note('검색', dialog.open, dialog.getAttribute('data-foms-early-open'), input.value, document.activeElement?.id);
};

test.each([[2, '/erp/as', ''], [1, '/erp/as', ''], [1, '', 'https://x.test/'], [1, '', '']])('뒤로: 기록 %i · 주소 %j · 온 곳 %j', async (length, href, referrer) => {
  const log = await same(pair, ({ note }) => {
    const real = window.location;
    put(window, 'location', () => new Proxy(real, {
      get: (_, name) => Reflect.get(real, name),
      set: (_, name, value) => { note('문서 열기', name, value); return true; },
    }));
    put(window.history, 'length', () => length);
    put(document, 'referrer', () => referrer);
    byId('back').setAttribute('data-foms-shell-back-href', href);
    tap('icon');
  });
  expect(log).toEqual([length > 1 ? ['뒤로'] : ['문서 열기', 'href', href || referrer || '/erp/dashboard']]);
});

test('서랍 도구가 실리는 순간 한 번만 연다', async () => {
  const log = await same(pair, ({ note }) => {
    tap('menu');
    loaded();
    giveDrawer(note);
    loaded();
    loaded();
    tap('menu');
    loaded();
  });
  expect(log).toEqual([['서랍 열림', 'menu']]);
});

test('달력 날은 타워가 준비되면, 더보기는 문서를 다 읽으면 다시 누른다', async () => {
  const log = await same(pair, ({ note }) => {
    tap('day');
    note('준비');
    byId('tower').setAttribute('data-foms-tower-bound', '1');
    loaded();
    tap('more');
    loaded();
    note('다 읽음');
    domReady();
    tap('more');
  });
  expect(log).toEqual([['눌림', 'day'], ['준비'], ['눌림', 'day'], ['눌림', 'more'], ['다 읽음'], ['눌림', 'more'], ['눌림', 'more']]);
});

test.each<[string, () => void, boolean]>([
  ['4초가 지나면', () => { time += 4001; }, false],
  ['4초까지는', () => { time += 4000; }, true],
  ['주소가 바뀌면', () => window.history.replaceState(null, '', '/erp/history'), false],
  ['단추가 사라지면', () => byId('menu').remove(), false],
  ['서랍이 사라지면', () => byId('erp-mobile-menu-drawer').remove(), false],
  ['다른 곳을 누르면', () => tap('else'), false],
  ['뒤로를 누르면', () => tap('back'), false],
  ['검색을 열면', () => tap('open'), false],
  ['화면을 떠나면', () => { window.dispatchEvent(new Event('pagehide')); }, false],
  ['문서 자체를 누르면', () => { document.dispatchEvent(new Event('click')); }, true],
])('%s 다시 누를지', async (_name, meanwhile, opens) => {
  const log = await same(pair, ({ note }) => {
    tap('menu');
    meanwhile();
    giveDrawer(note);
    loaded();
    time = 1000;
    window.history.replaceState(null, '', '/erp/as');
    loaded();
  });
  expect(log.some(([name]) => name === '서랍 열림')).toBe(opens);
});

test('다시 누르다 고장 나면 알리기만 한다', async () => {
  const log = await same(pair, ({ note }) => {
    tap('menu');
    giveDrawer(note, true);
    loaded();
    loaded();
  });
  expect(log.map(([name]) => name)).toEqual(['서랍 열림', 'warn']);
});

test('모두 실린 뒤에는 마지막으로 한 번 보고 그만 듣는다', async () => {
  const log = await same(pair, ({ note }) => {
    tap('menu');
    giveDrawer(note);
    allLoaded();
    delete page.bootstrap;
    tap('menu');
    giveDrawer(note);
    loaded();
  });
  expect(log).toHaveLength(1);
});

test('검색 창을 바로 열고 지우고 닫는다', async () => {
  const log = await same(pair, ({ note }) => {
    tap('clear');
    look(note);
    for (const id of ['open', 'open', 'clear', 'else', 'close']) {
      tap(id);
      look(note);
      (byId('foms-search-input') as HTMLInputElement).value = '이영희';
    }
  });
  expect(log.map((line) => line.slice(1, 4))).toEqual([
    [false, null, '홍길동'], [true, '1', ''], [true, '1', '이영희'], [true, '1', ''], [true, '1', '이영희'], [false, null, '이영희'],
  ]);
});

test.each<[string, () => void]>([
  ['검색 스크립트가 맡았으면', () => { page.__FOMS_SEARCH_OVERLAY_BOUND = true; }],
  ['검색 창이 없으면', () => byId('foms-search-overlay').remove()],
  ['dialog 를 모르는 브라우저면', () => put(byId('foms-search-overlay'), 'showModal', () => undefined)],
])('%s 검색을 건드리지 않는다', async (_name, change) => {
  const log = await same(pair, ({ note }) => {
    change();
    tap('open');
    note('열림', (document.getElementById('foms-search-overlay') as HTMLDialogElement | null)?.open);
  });
  expect(log[0]![1]).toBeFalsy();
});

test('적는 칸이 없어도 연다', async () => {
  await same(pair, ({ note }) => {
    byId('foms-search-input').remove();
    ['open', 'clear', 'close'].forEach(tap);
    note('열림', (byId('foms-search-overlay') as HTMLDialogElement).open);
  });
});

test('두 번 실어도 한 번만 듣는다', async () => {
  const log = await same(pair, async ({ note, again }) => {
    note('표시', page.__FOMS_EARLY_TAP_BOUND);
    await again();
    put(window.history, 'length', () => 2);
    tap('back');
  });
  expect(log).toEqual([['표시', true], ['뒤로']]);
});
