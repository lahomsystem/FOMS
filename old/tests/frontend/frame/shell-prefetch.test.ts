/** 직원이 곧 열 화면을 미리 받는 일이 옛 셸과 같은지 본다. */
import { expect, test } from 'vitest';
import { page, put } from './head_old_and_new';
import { count, later, sameTrip, settle } from './travel_old';

const HOME = '/erp/dashboard';
const SHIP = '/erp/shipment';

const asked = (log: unknown[][]): string[] =>
  log.filter(([what]) => what === '요청').map(([, path]) => String(path).replace(/[?&]foms_shell=fragment|#.*/g, ''));

const show = (selector: string, rects = 1): void => {
  document.querySelector(selector)!.getClientRects = () => Array.from({ length: rects }) as unknown as DOMRectList;
};

const links = (...hrefs: string[]): string => hrefs.map((href) => `<a href="${href}">x</a>`).join('');

/** 폰 아래 탭. 지금 보는 화면은 `/erp/as` 다. */
function putTabs(html: string, rects = 1): void {
  document.getElementById('menu')!.innerHTML = `<div class="erp-mobile-bottom-nav">${html}</div>`;
  show('.erp-mobile-bottom-nav', rects);
}

test('미리 받을지 가리는 일과 돌려주는 값이 같다', async () => {
  const log = await sameTrip(async ({ shell, to, note, look }) => {
    const ask = (url: string, options?: object): void => {
      const running = shell.prefetchShellFragment(url, options);
      note(url, running && 'then' in running);
      running?.then((result: unknown) => note('끝', url, result));
    };
    ask('/orders/3');
    ask(HOME);
    ask(`${HOME}#x`, { force: true });
    look('받는 중');
    await to(HOME).reply({ html: '<link rel="stylesheet" href="/h.css">홈', etag: 'h1' });
    note(document.head.innerHTML);
    await settle(50);
    note(document.head.innerHTML);
    ask(HOME);
    ask(HOME, { force: true });
    look('다시 받는 중');
    await to(HOME).reply({ status: 304 });
    ask(SHIP, { background: true });
    await to(SHIP).fail();
    look('뒤');
    later(61_000);
    ask(HOME);
  });
  expect(asked(log)).toEqual([HOME, HOME, SHIP, HOME]);
});

test.each([['', []], [' /erp/as  /erp/shipment ', [SHIP]]])('서버가 정해 준 화면만 미리 받는다: "%s"', async (allow, want) => {
  const log = await sameTrip(({ shell }) => {
    [HOME, SHIP, '/erp/completion'].forEach((path) => shell.prefetchShellFragment(path));
  }, () => { document.head.innerHTML = `<script data-foms-prefetch-allow="${allow}"></script>`; });
  expect(asked(log)).toEqual(want);
});

test('직원이 화면을 옮기면 미리 받던 것을 끊고, 가려는 화면의 것은 이어받는다', async () => {
  const log = await sameTrip(async ({ shell, to, note, look }) => {
    shell.prefetchShellFragment(HOME, { background: true }).then((result: unknown) => note('홈', result));
    shell.prefetchShellFragment(SHIP, { force: true }).then((result: unknown) => note('출고', result));
    shell.prefetchShellFragment('/erp/completion').then((result: unknown) => note('완료', result));
    look('셋');
    shell.navigateByShell(SHIP);
    look('출고로');
    await settle();
    await to(SHIP).reply({ html: '출고' });
    await to('/erp/completion').reply({ html: '완료' });
    look('뒤');
  });
  expect(asked(log)).toHaveLength(3);
  expect(log.filter(([what]) => what === '끊김').map(([, path]) => path)).toEqual([`${HOME}?foms_shell=fragment`]);
});

test('끊긴 것을 곧바로 다시 받아도 먼저 것이 끝나며 새 표시를 지우지 않는다', async () => {
  await sameTrip(async ({ shell, look }) => {
    shell.prefetchShellFragment(HOME, { background: true });
    shell.navigateByShell(SHIP);
    shell.prefetchShellFragment(HOME, { background: true });
    look('바로');
    await settle();
    shell.prefetchShellFragment(HOME, { background: true });
    await settle();
    look('뒤');
  });
});

const TABS = links('/erp/as', `${HOME}?view=fragment`, '/erp/measurement?a=1', HOME, '/orders/1', 'https://example.com/erp/as', 'http://[', SHIP,
  '/erp/completion', '/erp/history/', '/erp/production/home').replace('<a href="/erp/completion"', '<a data-foms-erp-no-shell href="/erp/completion"');

test.each([['아래 탭이 보임', TABS, 1], ['아래 탭이 숨음', TABS, 0], ['아래 탭이 없음', null, 0], ['탭이 비었음', '', 1]] as const)(
  '문서를 연 뒤 한가할 때 미리 받는 차례: %s', async (_, tabs, rects) => {
    const log = await sameTrip(async ({ shell, requests, note }) => {
      if (tabs !== null) putTabs(tabs, rects);
      shell.scheduleIdlePrimaryPrefetch();
      for (let i = 0; i < 9 && requests[i]; i += 1) {
        note('답', i);
        if (i === 1) await requests[i]!.fail();
        else await requests[i]!.reply({ html: 'x' });
        await settle(399);
        note('아직', requests.length);
        await settle(1);
      }
    });
    expect(asked(log).slice(0, 2)).toEqual([HOME, rects && tabs ? '/erp/measurement?a=1' : '/erp/measurement']);
  });

test('이미 받아 둔 화면은 건너뛰고, 남의 조각은 지운다', async () => {
  const log = await sameTrip(async ({ shell, note }) => {
    shell.cachePut(HOME, '홈', 'h');
    shell.scheduleIdlePrimaryPrefetch();
    note(sessionStorage.length);
    await settle(400);
  }, () => {
    document.body.insertAdjacentHTML('beforeend', '<i id="foms-sw-config" data-foms-subject="7"></i>');
    sessionStorage.setItem('foms_shell_seed_index', JSON.stringify({ s: '8', k: [{ k: HOME, n: 1, e: 'old' }] }));
    sessionStorage.setItem(`foms_shell_seed:${HOME}`, JSON.stringify({ e: 'old', h: '남의 홈' }));
  });
  expect(asked(log)).toEqual(['/erp/measurement']);
});

test('화면을 옮기는 동안에는 쉬고, 끊긴 것은 세 번까지 다시 받는다', async () => {
  const log = await sameTrip(async ({ shell, requests, note, to }) => {
    shell.scheduleIdlePrimaryPrefetch();
    for (let i = 0; i < 4; i += 1) {
      shell.navigateByShell(SHIP, { bypassCache: true });
      await settle(400);
      await to(SHIP).reply({ html: '출고' });
      note('옮김', requests.length);
      await settle(1799);
      note('쉼', requests.length);
      await settle(300);
      note('다시', requests.length);
    }
  });
  expect(asked(log).filter((path) => path === HOME)).toHaveLength(4);
  expect(asked(log).slice(-1)[0]).toBe('/erp/measurement');
});

const DRAWER = '<div id="erp-mobile-menu-drawer"><i></i></div>';
const MENU = links('/erp/as', HOME, '/orders/1', 'http://[', '/erp/measurement?view=fragment', SHIP, '/erp/completion', '/erp/completion', '/erp/history/', '/erp/production/home');

const openDrawer = (target = '#erp-mobile-menu-drawer'): void => {
  document.querySelector(target)!.dispatchEvent(new Event('show.bs.offcanvas', { bubbles: true }));
};

test.each<[string, string[], () => void]>([
  ['폰', ['/erp/measurement', '/erp/completion', '/erp/history/'], () => {}],
  ['데이터 절약', [], () => put(navigator, 'connection', () => ({ saveData: true }))],
  ['2G', [], () => put(navigator, 'connection', () => ({ effectiveType: '2g' }))],
  ['아래 탭이 안 보이는 태블릿', [], () => show('.erp-mobile-bottom-nav', 0)],
  ['서랍 안에서 다른 것이 열림', [], () => {}],
])('메뉴 서랍을 열면 그 안의 화면을 미리 받는다: %s', async (name, want, change) => {
  const log = await sameTrip(async ({ shell, note }) => {
    document.body.insertAdjacentHTML('beforeend', DRAWER);
    document.querySelector('#erp-mobile-menu-drawer')!.insertAdjacentHTML('beforeend', MENU);
    putTabs(TABS);
    change();
    shell.cachePut(HOME, '홈');
    shell.prefetchShellFragment(SHIP);
    openDrawer(name === '서랍 안에서 다른 것이 열림' ? '#erp-mobile-menu-drawer i' : undefined);
    note('바로');
    await settle(100);
  });
  expect(asked(log)).toEqual([SHIP, ...want]);
});

test('서랍을 그리는 사이 화면을 옮기면 미리 받지 않고, 서랍이 없는 화면에서는 아무 일도 없다', async () => {
  const log = await sameTrip(async ({ shell }) => {
    putTabs(TABS);
    document.getElementById('menu')!.dispatchEvent(new Event('show.bs.offcanvas', { bubbles: true }));
    document.body.insertAdjacentHTML('beforeend', DRAWER);
    document.querySelector('#erp-mobile-menu-drawer')!.innerHTML = MENU;
    await settle(5);
    openDrawer();
    shell.navigateByShell(SHIP);
    await settle(100);
  });
  expect(asked(log)).toEqual([SHIP]);
});

test('미리 받은 조각도 배포 번호를 알린다', async () => {
  const log = await sameTrip(async ({ shell, to, note }) => {
    page.FOMS_RELEASE_WATCH = { observe: (release: unknown) => note('배포 번호', release) };
    shell.prefetchShellFragment(HOME);
    await to(HOME).reply({ html: '홈', release: 'r2' });
    shell.prefetchShellFragment(SHIP);
    await to(SHIP).reply({ status: 304 });
  });
  expect(count(log, '배포 번호')).toBe(2);
});
