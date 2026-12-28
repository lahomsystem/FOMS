/** 나눠 보기: 옛 스크립트와 새 스크립트가 같은 화면에서 같은 일을 하는가. */
import { readFileSync } from 'node:fs';
import { afterEach, expect, test, vi } from 'vitest';

type Side = 'old' | 'new';
interface Setup {
  cards?: string;
  search?: string;
  visible?: boolean;
  loading?: boolean;
  markup?: (html: string) => string;
}

const OLD = readFileSync('static/js/foms/split-shell.js', 'utf8');
const ORIGIN = 'http://foms.test';
const DASHBOARD = `${ORIGIN}/erp/dashboard`;
const PANE = (id: string): string => `/edit/${id}?open=erp-order&pane=1`;

function card(id: string, href = PANE(id), extra = ''): string {
  return `<a data-foms-master-card data-order-id="${id}" data-detail-href="${href}" data-customer="홍길동${id}" data-stage="실측"
    data-phone="" data-address="서울 ${id}" ${extra}><span>고객 ${id}</span></a>`;
}

const CARDS = card('7') + card('8') + card('9', '') + '<p class="between">사이</p>';

/** 새 화면 틀을 그대로 그린다. 옛 틀과 다른 곳은 맨 위 시험이 본다. */
function markup(cards: string): string {
  return readFileSync('templates/frame/split/shell.html', 'utf8')
    .replace(/\{#[\s\S]*?#\}/g, '')
    .replace("{% include 'frame/nav/side_tab.html' %}", '')
    .replace("{% include 'frame/pieces/master_list.html' %}", `<div data-foms-master-list>${cards}</div>`)
    .replace(/<script[\s\S]*?<\/script>/g, '');
}

const $ = (selector: string): HTMLElement => document.querySelector<HTMLElement>(selector) as HTMLElement;

const leftovers: (() => void)[] = [];
const forget = (): void => leftovers.splice(0).forEach((remove) => remove());

async function open(side: Side, setup: Setup = {}) {
  const { cards = CARDS, search = '', visible = true, loading = false } = setup;
  (window as unknown as { happyDOM: { setURL(url: string): void } }).happyDOM.setURL(DASHBOARD + search);
  document.body.innerHTML = (setup.markup ?? ((html) => html))(markup(cards));
  const moved: string[] = [];
  const inPane: string[] = [];
  const at = { href: 'about:blank', search: '', pathname: 'blank', replace: (_href: string) => {} };
  const go = (href: string): void => {
    const url = new URL(href, DASHBOARD);
    Object.assign(at, { href: url.href, search: url.search, pathname: url.pathname });
  };
  at.replace = (href) => { inPane.push(href); go(href); };
  const frame = document.querySelector('[data-foms-split-frame]');
  if (frame) Object.defineProperty(frame, 'contentWindow', { value: { location: at } });
  const root = document.querySelector('[data-foms-split-shell]');
  if (root) Object.defineProperty(root, 'offsetParent', { value: visible ? document.body : null });
  vi.spyOn(window.location, 'replace').mockImplementation((href) => { moved.push(String(href)); });
  const added = vi.spyOn(document, 'addEventListener');
  const ready = vi.spyOn(document, 'readyState', 'get').mockReturnValue(loading ? 'loading' : 'complete');
  if (side === 'old') new Function(OLD)();
  else { vi.resetModules(); await import('../../../frontend/frame/split/main'); }
  ready.mockRestore();
  // document 에 건 듣기는 다음 판까지 남으므로 적어 두었다가 뗀다.
  const waiting = added.mock.calls.map(([type, handler]) => () => document.removeEventListener(type, handler));
  leftovers.push(...waiting);
  added.mockRestore();

  const seen = () => ({
    inPane: [...inPane],
    moved: [...moved],
    address: window.location.href,
    said: $('[data-foms-split-detail-placeholder] p')?.textContent,
    loaded: $('[data-foms-split-detail]')?.classList.contains('is-loaded'),
    summaryHidden: $('[data-foms-split-detail-kv]')?.hidden,
    summary: [...document.querySelectorAll('[data-foms-split-kv]')].map((cell) => cell.textContent),
    active: [...document.querySelectorAll('.is-active')].map((one) => one.getAttribute('data-order-id')),
  });
  const click = (selector: string, keys: MouseEventInit = {}) => {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true, ...keys });
    // 눌린 고객 이름이 카드 안에 있어도 카드를 찾아야 한다.
    $(selector).dispatchEvent(event);
    return event.defaultPrevented;
  };
  const load = (href?: string) => {
    if (href) go(href);
    frame?.dispatchEvent(new Event('load'));
  };
  return { seen, click, load };
}

type Page = Awaited<ReturnType<typeof open>>;

async function same(setup: Setup, play: (page: Page) => void = () => {}) {
  const logs: unknown[][] = [];
  for (const side of ['old', 'new'] as const) {
    const page = await open(side, setup);
    const log: unknown[] = [page.seen()];
    play({ ...page, seen: () => { const now = page.seen(); log.push(now); return now; } });
    log.push(page.seen());
    logs.push(log);
    vi.restoreAllMocks();
    forget();
  }
  expect(logs[1]).toEqual(logs[0]);
  return logs[1] as ReturnType<Page['seen']>[];
}

afterEach(() => {
  vi.restoreAllMocks();
  document.body.innerHTML = '';
});

test('새 틀은 옛 틀과 주석 · 스크립트 줄 · 부르는 조각 둘의 자리만 다르다', () => {
  const bare = (path: string) => readFileSync(path, 'utf8')
    .replace(/\r\n/g, '\n')
    .replace(/\{#[\s\S]*?#\}|<script[\s\S]*?<\/script>/g, '')
    .replace(/^\{% if area_is_new\('frame'\) %\}.*?\{% else %\}|\{% endif %\}\s*$/g, '')
    .replace("'partials/shared/foms_side_tab.html'", "'frame/nav/side_tab.html'")
    .replace("'partials/shared/foms_master_list.html'", "'frame/pieces/master_list.html'")
    .trim();
  expect(bare('templates/frame/split/shell.html')).toBe(bare('templates/partials/shared/foms_split_shell.html'));
});

test('들어오면 첫 주문을 열고, 고르면 요약 · 주소 · 켜진 카드가 바뀐다', async () => {
  const log = await same({}, (page) => {
    page.load();
    page.seen();
    expect(page.click('[data-order-id="8"] span')).toBe(true);
    page.seen();
  });
  expect(log[0]).toMatchObject({ inPane: [PANE('7')], active: ['7'], address: `${DASHBOARD}?order=7` });
  expect(log[0]!.summary).toEqual(['홍길동7', '실측', '-', '서울 7', '-']);
  expect(log[1]!.loaded).toBe(true);
  expect(log[2]).toMatchObject({ inPane: [PANE('7'), PANE('8')], loaded: false, said: '주문 상세 로딩 중…', active: ['8'] });
});

test('새 탭 손짓과 카드 밖 클릭은 그대로 둔다', async () => {
  await same({}, (page) => {
    for (const keys of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }]) {
      expect(page.click('[data-order-id="8"]', keys)).toBe(false);
    }
    expect(page.click('.between')).toBe(false);
    page.seen();
  });
});

test('열 수 없는 사람에게는 까닭을 알리고 칸을 움직이지 않는다', async () => {
  const log = await same({}, (page) => { page.click('[data-order-id="9"]'); });
  expect(log[log.length - 1]).toMatchObject({ inPane: [PANE('7')], said: '주문 화면을 열 권한이 없어 요약만 보여 줍니다.', active: ['9'] });
});

test('주소에 적힌 주문을 열고, 없는 번호면 첫 주문을 연다', async () => {
  expect((await same({ search: '?order=8' }))[0]!.inPane).toEqual([PANE('8')]);
  expect((await same({ search: '?order=555&q=x' }))[0]!.address).toBe(`${DASHBOARD}?order=7&q=x`);
});

test.each([
  ['나눠 보기가 안 보임', { visible: false }],
  ['카드가 없음', { cards: '' }],
  ['틀이 없음', { markup: () => '<p>빈 화면</p>' }],
  ['옆 칸이 없음', { markup: (html: string) => html.replace('data-foms-split-frame', 'data-x') }],
])('아무것도 열지 않는다: %s', async (_name, setup: Setup) => {
  expect((await same(setup))[0]!.inPane).toEqual([]);
});

test('다 실리기 전이면 다 실린 뒤에 연다', async () => {
  const log = await same({ loading: true }, (page) => {
    page.seen();
    document.dispatchEvent(new Event('DOMContentLoaded'));
  });
  expect(log[0]!.inPane).toEqual([]);
  expect(log[log.length - 1]!.inPane).toEqual([PANE('7')]);
});

test('옆 칸이 다른 화면으로 가면 창 전체가 간다', async () => {
  const log = await same({}, (page) => {
    page.load();
    page.load(`${ORIGIN}/wdcalculator?order_id=7`);
  });
  expect(log[log.length - 1]!.moved).toEqual([`${ORIGIN}/wdcalculator?order_id=7`]);
});

test('열리지 않고 되돌려지면 알리기만 하고, 로그인이 풀렸으면 창이 간다', async () => {
  const log = await same({}, (page) => {
    page.load(`${ORIGIN}/`);
    page.seen();
    page.load(`${ORIGIN}/login?next=x`);
  });
  expect(log[1]).toMatchObject({ moved: [], said: '이 주문은 열 수 없습니다. 목록을 새로 고쳐 주세요.' });
  expect(log[log.length - 1]!.moved).toEqual([`${ORIGIN}/login?next=x`]);
});

test('about:blank 가 다 열려도 아무 일이 없다', async () => {
  const log = await same({ visible: false }, (page) => { page.load(); });
  expect(log[log.length - 1]).toMatchObject({ moved: [], loaded: false, said: '좌측에서 주문을 선택하세요.' });
});
