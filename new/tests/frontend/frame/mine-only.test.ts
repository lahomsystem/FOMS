import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import oldText from '../../../static/js/foms/erp-mine-only.js?raw';
import { clearPage, load, page, watchListeners, type Which } from './parts_player';

type Mine = { decorateShellUrl(href: string): string; toggle(): void; syncChrome(on: boolean): void; isActive(): boolean; COOKIE_NAME: string };
const mine = (): Mine => page.FOMS_ERP_MINE_ONLY as Mine;

let log: unknown[] = [];
let jar = '';
let at: URL;

const SCREEN = `
  <button id="global-mine-only-btn"><i id="global-mine-only-icon"></i></button>
  <a data-foms-mytasks-toggle href="#first"><span id="task-inner">내 할 일</span></a>
  <a id="mine-on" href="/erp/measurement?mine=1"><b id="mine-on-inner">내 것</b></a>
  <a id="tower-on" href="/erp/dashboard?tower_mine=1">내 것</a>
  <a id="mine-off" href="/erp/measurement?mine=0">전체</a>
  <a id="tower-off" href="/erp/dashboard?tower_mine=">전체</a>
  <a id="plain" href="/erp/measurement">실측</a>
  <a id="outside" href="/admin?mine=1">밖</a>
  <a id="hash" href="#?mine=1">같은 화면</a>
  <a id="no-shell" href="/erp/measurement?mine=1" data-foms-erp-no-shell>새로</a>
  <a id="broken" href="http://[">깨진 주소</a>`;

function visit(path: string): void {
  at = new URL(path, 'https://foms.test');
}

function start(path: string, on: boolean): void {
  visit(path);
  jar = on ? 'a=1; erp_mine_only=1' : 'a=1; erp_mine_only=';
  document.body.innerHTML = SCREEN;
  vi.stubGlobal('location', {
    get origin() { return at.origin; },
    get pathname() { return at.pathname; },
    get search() { return at.search; },
    get hash() { return at.hash; },
    set href(url: string) { log.push(['새로 읽기', url]); },
  });
  vi.spyOn(window.history, 'replaceState').mockImplementation((_state, _title, url) => {
    log.push(['주소 바꾸기', String(url)]);
    visit(String(url));
  });
  Object.defineProperty(document, 'cookie', {
    configurable: true,
    get: () => jar,
    set: (text: string) => {
      log.push(['쿠키', text]);
      jar = text.split(';')[0] ?? '';
    },
  });
  document.addEventListener('foms:erp-mine-only-changed', (event) => log.push(['알림', (event as CustomEvent).detail]));
}

function fakeShell(): void {
  page.FOMS_ERP_SHELL = {
    navigateByShell(url: string, options?: unknown) { log.push(['옮겨 가기', url, options ?? null]); return 'went'; },
    prefetchShellFragment(url: string) { log.push(['미리 받기', url]); return 'got'; },
    invalidatePrimaryNavFragmentCache() { log.push('주 화면 버림'); },
    invalidateFragmentCache(all: unknown) { log.push(['모두 버림', all]); },
  };
}

const shot = (): void => {
  log.push({ body: document.body.innerHTML, color: document.getElementById('global-mine-only-icon')?.style.color, jar, at: at.href });
};

async function both(scene: () => Promise<void> | void, path: string, on: boolean, withShell = true): Promise<unknown[]> {
  const run = async (which: Which): Promise<unknown[]> => {
    log = [];
    watchListeners();
    start(path, on);
    if (withShell) fakeShell();
    await load(which, oldText, () => import('../../../frontend/frame/pieces/mine-only'));
    shot();
    await scene();
    shot();
    delete (document as { cookie?: string }).cookie;
    clearPage();
    return log;
  };
  const old = await run('old');
  expect(await run('new')).toEqual(old);
  return old;
}

const PATHS = ['/erp/dashboard', '/erp/dashboard/', '/erp/dashboard?stage=A&tower_mine=1', '/erp/dashboard?mine=1', '/erp/dashboard?q=1&x=2#top',
  '/erp/measurement', '/erp/measurement?mine=1&tower_mine=1', '/erp/measurement?tower_mine=1', '/admin?mine=1', '/', '/erp/shipment?mine=0'];
const DRILLS = ['q=a', 'stage=a', 'urgent=1', 'has_alert=1', 'alert_type=a', 'team=a', 'mine=1', 'today=1', 'date=a', 'risk=a', 'view=queue', 'focus_order=1',
  'urgent=0', 'view=list'];
const HREFS = ['', '/erp/dashboard', '/erp/dashboard/', '/erp/measurement?a=1#b', '/erp/measurement?mine=0', '/erp/dashboard?tower_mine=2&q=1',
  '/erp/dashboard?tower_mine=1&stage=1', '/erp/shipment?tower_mine=1', '/admin?mine=1', 'https://other.test/erp/a', 'https://foms.test/erp/a', 'http://[',
  ...DRILLS.map((drill) => `/erp/dashboard?${drill}&tower_mine=1`)];

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  clearPage();
  vi.useRealTimers();
});

describe.each([true, false])('내 것만 보기가 옛것과 같다(켜짐 %s)', (on) => {
  test.each(PATHS)('%s 에서 처음 실릴 때', async (path) => {
    await both(() => {}, path, on);
  });

  test.each(PATHS)('%s 에서 단추로 바꾸면', async (path) => {
    await both(() => {
      (page.toggleGlobalMineOnly as () => void)();
    }, path, on);
  });

  test('셸이 없으면 주소를 바꿔 새로 읽는다', async () => {
    const seen = await both(() => {
      mine().toggle();
    }, '/erp/measurement', on, false);
    expect(seen.some((line) => Array.isArray(line) && line[0] === '새로 읽기')).toBe(true);
  });

  test('옮겨 갈 주소를 고친다', async () => {
    await both(() => {
      for (const href of HREFS) log.push([href, mine().decorateShellUrl(href)]);
    }, '/erp/dashboard', on);
  });

  test('링크와 내 할 일 단추를 누르면', async () => {
    await both(() => {
      const ids = ['mine-off', 'mine-on-inner', 'tower-off', 'tower-on', 'plain', 'outside', 'hash', 'no-shell', 'broken', 'mine-on', 'task-inner', 'task-inner'];
      for (const id of ids) {
        const click = new MouseEvent('click', { bubbles: true, cancelable: true });
        // 진짜 화면 이동은 막고, 스크립트가 막았는지만 본다.
        document.getElementById('global-mine-only-btn')?.blur();
        let stopped = false;
        document.addEventListener('click', (event) => { stopped = event.defaultPrevented; event.preventDefault(); }, { once: true });
        document.getElementById(id)?.dispatchEvent(click);
        log.push([id, stopped, jar]);
      }
    }, '/erp/dashboard', on);
  });

  test('셸이 옮겨 가고 미리 받는 주소에도 붙고, 두 번 걸지 않는다', async () => {
    await both(() => {
      const shell = page.FOMS_ERP_SHELL as { navigateByShell(url: string, options?: unknown): unknown; prefetchShellFragment(url: string): unknown };
      const hooked = shell.navigateByShell;
      vi.advanceTimersByTime(1);
      log.push(shell.navigateByShell === hooked);
      log.push(shell.navigateByShell('/erp/measurement', { a: 1 }), shell.prefetchShellFragment('/erp/dashboard'));
    }, '/erp/measurement', on);
  });

  test('늦게 실린 셸에도 건다', async () => {
    await both(() => {
      fakeShell();
      vi.advanceTimersByTime(1);
      (page.FOMS_ERP_SHELL as { navigateByShell(url: string): void }).navigateByShell('/erp/measurement');
    }, '/erp/measurement', on, false);
  });

  test('눌린 곳이 번짐을 막아도 먼저 듣는다', async () => {
    await both(() => {
      for (const id of ['mine-off', 'task-inner']) {
        const node = document.getElementById(id);
        node?.addEventListener('click', (event) => { event.preventDefault(); event.stopPropagation(); });
        node?.click();
        log.push([id, jar]);
      }
    }, '/erp/measurement', on);
  });

  test('옛 스크립트가 이미 듣고 있으면 또 달지 않는다', async () => {
    await both(() => {
      document.getElementById('task-inner')?.click();
      log.push(Object.keys(mine()), mine().COOKIE_NAME, (page.getErpMineOnlyCookie as () => string)());
      (page.setErpMineOnlyCookie as (value: boolean) => void)(!on);
      mine().syncChrome(mine().isActive());
    }, '/erp/measurement', on);
  });
});

test.each(['old', 'new'] as const)('이미 켜졌다는 표시가 있으면 누름을 듣지 않는다(%s)', async (which) => {
  log = [];
  watchListeners();
  start('/erp/measurement', false);
  page.__FOMS_ERP_MINE_ONLY_BOOTED = true;
  await load(which, oldText, () => import('../../../frontend/frame/pieces/mine-only'));
  document.getElementById('task-inner')?.click();
  expect(jar).toContain('erp_mine_only=');
  expect(log.filter((line) => Array.isArray(line) && line[0] === '쿠키')).toEqual([]);
  delete (document as { cookie?: string }).cookie;
});
