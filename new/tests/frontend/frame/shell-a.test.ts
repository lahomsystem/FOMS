/** 셸의 주소 · 기억 · 저장 · 기다림이 옛 셸과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { put, type Page } from './head_old_and_new';
import { sameShell, setReadyState, type Note } from './shell_old';

const URLS = [
  '/erp/dashboard', '/erp/dashboard/', '/erp/history/', '/erp/history', '/erp/production/home?x=1#a', '/erp/shipment-settings', '/erp/as/3',
  '/erp/drawing-workbench/12', '/erp/drawing-workbench/12/a', '/erp/drawing-workbench/a', '/erp/map', '', '#a', 'http://[', '//[', 'https://other.example/erp/as',
  '/erp/dashboard?view=queue&foms_shell=fragment', '/erp/dashboard?view=fragment', '/erp/as?view=heavy&view=queue&view=critical&q=가 나',
  '/erp/as?b=2&a=1&b=1&c', '/erp/as?a=1&b=1&b=2&c=', '/erp/as?q=%EA%B0%80+b&q=%26', '/erp/as?',
];
const attempt = (act: () => unknown): unknown => {
  try {
    const value = act();
    return value instanceof URL ? value.href : value;
  } catch (error) { return `던짐 ${(error as Error).name}`; }
};
const go = (path: string): void => window.history.replaceState(null, '', path);
const seedsLeft = (): [string, string][] => Object.keys(sessionStorage).sort().map((key) => [key, sessionStorage.getItem(key)!]);
const signIn = (subject = '7'): void => { document.body.innerHTML = `<div id="foms-sw-config" data-foms-subject="${subject}"></div>`; };
const hasIdle = (left: number[]): void => {
  vi.stubGlobal('requestIdleCallback', (act: (deadline: unknown) => void) => { act({ timeRemaining: () => left.shift() ?? 0 }); return 1; });
};
const noIdle = (): void => { vi.stubGlobal('requestIdleCallback', undefined); };

test('주소 목록과 주소를 가리는 일이 같다', async () => {
  const log = await sameShell((shell, note) => {
    note(shell.PRIMARY_NAV_PATHS, shell.FRAGMENT_READY_PATHS, shell.FRESH_TTL_PATHS, shell.PRODUCTION_HOME_PATH, shell.SHELL_FRAGMENT_PARAM);
    for (const name of ['pathOnly', 'shellUrl', 'isFragmentReadyPath', 'isSubordinateShellFragmentPath', 'isShellFragmentSwapUrl',
      'isFragmentCacheable', 'getCacheKey', 'canonicalFromFetchResponse']) {
      for (const url of URLS) for (const full of [url, window.location.origin + url]) note(name, full, attempt(() => shell[name](full)));
    }
    note(shell.canonicalFromFetchResponse(null), shell.canonicalFromFetchResponse(undefined));
    const url = new URL('/erp/as?foms_shell=fragment&view=queue', window.location.origin);
    note(shell.stripShellMarkers(url) === url, url.href);
  });
  expect(log).toContainEqual(['getCacheKey', '/erp/as?b=2&a=1&b=1&c', '/erp/as?a=1&b=1&b=2&c=']);
  expect(log).toContainEqual(['isFragmentReadyPath', '/erp/history', false]);
});

const TAGS = ['', '<script data-foms-prefetch-allow=""></script>', '<script data-foms-prefetch-allow=" /erp/as  /erp/shipment "></script>',
  '<script data-foms-production-work="1"></script>', '<script data-foms-production-work="0"></script>'];
test.each(TAGS)('직원마다 미리 받을 화면을 똑같이 고른다: %s', async (tag) => {
  for (const rail of ['', 'hidden', 'shown']) {
    await sameShell((shell, note) => {
      note(shell.PREFETCH_ALLOW_PATHS);
      for (const path of ['/erp/as', '/erp/production/home', '/erp/production/home?foms_shell=fragment&view=fragment&tab=2']) {
        go(path);
        note(path, shell.productionIsWorkScreen(), shell.freshRefreshPaths(true), shell.freshRefreshPaths(false));
      }
    }, () => {
      document.head.innerHTML = tag;
      if (!rail) return;
      document.body.innerHTML = '<nav class="foms-tablet-rail"></nav>';
      put(document.querySelector('nav')!, 'getClientRects', () => () => (rail === 'shown' ? [{}] : []));
    });
  }
});

test('직원이 화면을 옮기는 동안과 옮긴 직후에는 미리 받기가 기다린다', async () => {
  const log = await sameShell((shell, note) => {
    const { traffic } = shell;
    const wait = (word: string): void => note(word, shell.backgroundWaitMs());
    wait('처음');
    traffic.pendingNav = { key: 'a', generation: 1, promise: null };
    wait('옮기는 중');
    traffic.pendingNav = null;
    shell.noteUserNav();
    wait('누른 직후');
    for (const ms of [1000, 199, 1, 299, 1]) { vi.advanceTimersByTime(ms); wait(`${ms} 뒤`); }
    traffic.lastSwapDoneAt = shell.nowTs();
    vi.advanceTimersByTime(100);
    wait('다 옮긴 뒤');
  });
  expect(log.map((line) => line[1])).toEqual([0, 300, 1500, 500, 301, 300, 300, 0, 1400]);
});

test('직원이 가려는 화면만 남기고 미리 받기를 끊는다', async () => {
  await sameShell((shell, note) => {
    const { traffic } = shell;
    const fill = (): void => {
      for (const key of ['/a', '/b', '/c']) {
        traffic.backgroundControllers[key] = { abort: () => { note('끊음', key); if (key === '/b') throw new TypeError('막힘'); } };
      }
    };
    fill();
    shell.abortBackgroundFetches('/a');
    note(Object.keys(traffic.backgroundControllers));
    fill();
    shell.noteUserNav();
    note(Object.keys(traffic.backgroundControllers), traffic.lastUserNavTs === shell.nowTs());
  });
});

const KEYS = ['/erp/dashboard', '/erp/as', '/erp/as?q=1', '/erp/measurement?d=1', '/erp/production/home', '/erp/completion'];
const lookAtCache = (shell: Page, note: Note, word: string, keys = KEYS): void => note(word, keys.map((key) => [key, shell.cacheGet(key), shell.cacheRow(key) ?? null]));

test('자주 바뀌는 화면은 1분, 나머지는 5분만 바로 쓰고 지난 줄도 남겨 둔다', async () => {
  const log = await sameShell((shell, note) => {
    KEYS.forEach((key, i) => shell.cachePut(key, `글${i}`, i % 2 ? '"e"' : [undefined, null, ''][i / 2]));
    for (const ms of [60_000, 1, 239_999, 1]) { vi.setSystemTime(Date.now() + ms); lookAtCache(shell, note, `${ms} 뒤`); }
  });
  const usable = log.map((line) => (line[1] as unknown[][]).filter((row) => row[1] !== null).length);
  expect(usable).toEqual([6, 3, 3, 0]);
  expect((log[3]![1] as unknown[][]).every((row) => row[2] !== null)).toBe(true);
});

test('28개까지 담고 먼저 넣은 것부터 버린다', async () => {
  const keys = Array.from({ length: 34 }, (_, i) => `/k${i}`);
  const left = (shell: Page): string[] => keys.filter((key) => shell.cacheRow(key));
  const log = await sameShell((shell, note) => {
    keys.slice(0, 28).forEach((key) => shell.cachePut(key, key));
    shell.cachePut('/k0', '다시 넣음');
    shell.cachePut('/k28', '새것');
    note(left(shell));
    shell.dropCacheRow('/k5');
    shell.cachePut('/k5', '버렸다가 다시 넣음');
    note(left(shell));
    keys.slice(29).forEach((key) => { shell.cachePut(key, key); note(left(shell)); });
  });
  expect(log[0]![0]).not.toContain('/k1');
  expect(log[0]![0]).toContain('/k0');
});

test('받아 둔 조각을 하나만, 메뉴만, 자주 바뀌는 것만, 모두 버린다', async () => {
  const acts: ((shell: Page) => void)[] = [
    (shell) => shell.invalidateFragmentCache('/erp/as?q=1'), (shell) => shell.invalidateFragmentCache('/없음'),
    (shell) => shell.invalidateFragmentCache(`${window.location.origin}/erp/as`), (shell) => shell.invalidateFragmentCache('http://['),
    (shell) => shell.invalidateFragmentCache(), (shell) => shell.invalidateFragmentCache(true), (shell) => shell.invalidateFragmentCache(false),
    (shell) => shell.invalidateFragmentCache(''), (shell) => shell.invalidatePrimaryNavFragmentCache(), (shell) => shell.invalidateFreshTtlSurfaces(),
  ];
  for (const act of acts) {
    await sameShell((shell, note) => {
      KEYS.forEach((key) => shell.cachePut(key, key, '"e"'));
      act(shell);
      lookAtCache(shell, note, '버린 뒤');
      for (let i = 0; i < 24; i += 1) shell.cachePut(`/n${i}`, '새것');
      lookAtCache(shell, note, '더 넣은 뒤');
    });
  }
});

test.each([[[]], [[50, 11, 10]], [[50, 50, 50, 50, 50, 50]], [null]])('조각을 한가할 때 한 줄씩 저장한다: %j', async (idle: number[] | null) => {
  const log = await sameShell((shell, note) => {
    if (idle) hasIdle([...idle]); else noIdle();
    ['/a', '/b', '/c', '/d'].forEach((key) => shell.cachePut(key, `글 ${key}`, `"${key}"`));
    shell.cachePut('/e', 'ETag 없음');
    for (const ms of [999, 1, 199, 1, 200, 200, 200]) { vi.advanceTimersByTime(ms); note(ms, seedsLeft()); }
    shell.cachePut('/b', '바뀐 글', '"새"');
    shell.cachePut('/a', '글 /a', '"/a"');
    shell.scheduleSeedPersist(5);
    vi.advanceTimersByTime(1500);
    note(seedsLeft(), ['/a', '/b', '/e', '/z'].map((key) => shell.readSeed(key)));
  }, signIn);
  expect((log[6]![1] as unknown[]).length).toBe(5);
  expect(log[7]![1]).toEqual([{ html: '글 /a', etag: '"/a"' }, { html: '바뀐 글', etag: '"새"' }, null, null]);
});

test('화면을 옮기는 동안에는 저장을 미룬다', async () => {
  const log = await sameShell((shell, note) => {
    noIdle();
    shell.cachePut('/a', '글', '"a"');
    shell.traffic.pendingNav = { key: '/a', generation: 1, promise: null };
    vi.advanceTimersByTime(1300);
    note(seedsLeft());
    shell.traffic.pendingNav = null;
    shell.noteUserNav();
    vi.advanceTimersByTime(300);
    note(seedsLeft());
    vi.advanceTimersByTime(1500);
    note(seedsLeft());
  }, signIn);
  expect(log.map((line) => (line[0] as unknown[]).length)).toEqual([0, 0, 2]);
});

test('저장은 10개 · 한 개 40만 자 · 모두 150만 자까지다', async () => {
  const log = await sameShell((shell, note) => {
    hasIdle(Array.from({ length: 200 }, () => 50));
    const put = (key: string, size: number): void => { shell.cachePut(key, 'x'.repeat(size), `"${key}${size}"`); };
    const save = (word: string): void => { vi.advanceTimersByTime(2500); note(word, seedsLeft().map(([key, text]) => [key, key.endsWith('index') ? text : text.length])); };
    for (let i = 0; i < 12; i += 1) put(`/s${i}`, 10 + i);
    save('열둘');
    put('/big', 400_000); put('/toobig', 400_001);
    save('큰 것');
    for (let i = 0; i < 3; i += 1) put(`/b${i}`, 390_000);
    save('모두 합쳐 넘침');
    put('/last', 5);
    shell.invalidateFragmentCache();
    put('/after', 5);
    save('비운 뒤');
  }, signIn);
  const names = log.map((line) => (line[1] as string[][]).map(([key]) => key));
  expect(names[0]).toHaveLength(11);
  expect(names[1]).toContain('foms_shell_seed:/big');
  expect(names[1]).not.toContain('foms_shell_seed:/toobig');
});

const INDEX = 'foms_shell_seed_index';
const ROW = '{"k":"/a","n":3,"e":"\\"a\\""}';
const STORED: [string, string, string][] = [
  ['내가 남긴 것', `{"s":"7","k":[${ROW}]}`, '{"e":"\\"a\\"","h":"옛글"}'], ['다른 직원이 남긴 것', `{"s":"8","k":[${ROW}]}`, '{"e":"x","h":"옛글"}'],
  ['깨진 목록', '{깨짐', '{"e":"x","h":"옛글"}'], ['목록이 아닌 것', '{"s":"7","k":3}', '{"e":"x","h":"옛글"}'], ['다른 직원의 이상한 목록', '{"s":"8","k":3}', ''],
  ['목록이 없는 다른 직원', '{"s":"8"}', ''], ['숫자', '5', ''], ['깨진 조각', `{"s":"7","k":[${ROW}]}`, '{깨짐'], ['HTML 없는 조각', `{"s":"7","k":[${ROW}]}`, '{"e":"x"}'],
  ['ETag 없는 조각', `{"s":"7","k":[${ROW}]}`, '{"h":"글"}'], ['사라진 조각', `{"s":"7","k":[${ROW}]}`, ''],
];
test.each(STORED)('전에 저장한 것을 똑같이 읽는다: %s', async (_name, index, seed) => {
  for (const subject of ['7', '']) {
    const log = await sameShell((shell, note) => {
      noIdle();
      note(shell.loadSeedIndex(), shell.readSeed('/a'), shell.readSeed('/b'), seedsLeft());
      shell.cachePut('/b', '새 글', '"b"');
      vi.advanceTimersByTime(2000);
      note(seedsLeft());
    }, () => { signIn(subject); sessionStorage.setItem(INDEX, index); if (seed) sessionStorage.setItem('foms_shell_seed:/a', seed); });
    expect(JSON.stringify(log[log.length - 1])).toMatch(subject ? /새 글/ : /^((?!새 글).)*$/);
  }
});

const refuse = (fails: (method: string, key: string) => boolean) => (): void => {
  const real = window.sessionStorage;
  signIn();
  put(window, 'sessionStorage', () => new Proxy({}, {
    get: (_target, method: string) => (...words: string[]) => {
      if (fails(method, words[0]!)) throw new DOMException('막힘', 'QuotaExceededError');
      return Reflect.get(real, method).apply(real, words);
    },
  }));
};
const realStore = window.sessionStorage;
test.each<[string, (method: string, key: string) => boolean]>([
  ['두 번째 조각', (method, key) => method === 'setItem' && key.endsWith('/a')], ['목록', (method, key) => method === 'setItem' && key === INDEX],
  ['쓰기와 지우기', (method) => method !== 'getItem'], ['모두', () => true],
])('저장소가 꽉 차면 저장한 것을 모두 지운다: %s', async (_name, fails) => {
  const log = await sameShell((shell, note) => {
    noIdle();
    for (const key of ['/a', '/b', '/c']) shell.cachePut(key, key, `"${key}"`);
    for (let i = 0; i < 8; i += 1) { vi.advanceTimersByTime(300); note(shell.loadSeedIndex(), Object.entries(realStore)); }
    note(shell.readSeed('/c'));
  }, refuse(fails));
  expect(log.some(([word]) => word === '경고')).toBe(true);
});

test('저장소를 쓸 수 없으면 한 번만 알린다', async () => {
  const log = await sameShell((shell, note) => {
    note(shell.loadSeedIndex(), shell.readSeed('/a'));
    shell.cachePut('/a', '글', '"a"');
    vi.advanceTimersByTime(3000);
    note(shell.cacheGet('/a'));
  }, () => { signIn(); put(window, 'sessionStorage', () => { throw new DOMException('막힘', 'SecurityError'); }); });
  expect(log.filter(([word]) => word === '경고')).toHaveLength(1);
});

test.each<[string, unknown]>([['없음', undefined], ['절약', { saveData: true }], ['2g', { effectiveType: '2g' }], ['slow-2g', { effectiveType: 'slow-2g' }],
  ['4g', { saveData: false, effectiveType: '4g' }], ['빈 것', {}]])('데이터를 아껴야 하는 기기를 똑같이 가린다: %s', async (name, connection) => {
  const log = await sameShell((shell, note) => note(shell.saveDataRequested()), () => put(navigator, 'connection', () => connection));
  expect(log).toEqual([[['절약', '2g', 'slow-2g'].includes(name)]]);
});

test('문서를 다 읽은 뒤에 한 번만 한다', async () => {
  for (const state of ['loading', 'interactive', 'complete'] as const) {
    for (const loads of [true, false]) {
      const log = await sameShell((shell, note) => {
        setReadyState(state);
        shell.afterLoad(() => note('함'));
        note('부른 뒤');
        vi.advanceTimersByTime(9_999);
        if (loads) window.dispatchEvent(new Event('load'));
        note('10초 앞');
        vi.advanceTimersByTime(1);
        note('10초');
      });
      expect(log.filter(([word]) => word === '함')).toHaveLength(1);
    }
  }
});

test('그린 뒤와 한가할 때를 똑같이 기다린다', async () => {
  for (const idle of [true, false]) {
    await sameShell((shell, note) => {
      vi.stubGlobal('requestIdleCallback', idle ? (act: (word: string) => void, options: unknown) => { note('한가함', options); act('남은 시간'); } : undefined);
      shell.afterNextPaint(() => note('그린 뒤'));
      shell.whenIdle((deadline: unknown) => note('일', deadline ?? null), 40);
      for (let i = 0; i < 60; i += 1) { note(i); vi.advanceTimersByTime(1); }
    });
  }
});

test('본문을 한 번만 감싸고 로딩 표시를 켜고 끈다', async () => {
  for (const body of ['', '<main><p>앞</p><div id="main-content">본문</div><p>뒤</p></main>',
    '<div id="main-content" data-foms-erp-shell-wrapped="1">로딩 표시가 없는 본문</div>']) {
    await sameShell((shell, note) => {
      const main = document.getElementById('main-content');
      for (const act of [() => shell.ensureShellMainWrap(), () => shell.setShellFragmentLoading(true), () => shell.beginShellNavigationPending(),
        () => shell.setShellFragmentLoading(false), () => shell.ensureShellMainWrap(), () => shell.beginShellNavigationPending()]) {
        const made = act();
        note(made === undefined || made === main, document.body.innerHTML);
      }
    }, () => { document.body.innerHTML = body; });
  }
});
