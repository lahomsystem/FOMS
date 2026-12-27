/** 셸로 화면을 옮겨 가는 일이 옛 셸과 같은지 본다. */
import { expect, test } from 'vitest';
import newHead from '../../../templates/frame/head.html?raw';
import oldHead from '../../../templates/partials/shared/layout_head.html?raw';
import { page } from './head_old_and_new';
import { count, later, sameTrip, scroll, settle } from './travel_old';

const SWAP = 'foms:main-content-swapped';
const AS = '/erp/as';
const HOME = '/erp/dashboard';
const SHIP = '/erp/shipment';

test('받아서 끼우고, 다시 가면 받아 둔 것으로 바로 끼운다', async () => {
  const log = await sameTrip(async ({ shell, to, look }) => {
    scroll.y = 120;
    const going = shell.navigateByShell(`${HOME}?view=queue&view=fragment&b=2#here`);
    look('가는 중');
    await to(`${HOME}?b=2&view=queue`).reply({ html: '<b>홈</b>', etag: 'h1' });
    await going;
    look('홈');
    await settle(2000);
    shell.cachePut(SHIP, '<i>출고</i>', 's1');
    await settle(700);
    await shell.navigateByShell(`${SHIP}#row`);
    look('출고');
  });
  expect(count(log, '요청')).toBe(1);
  expect(count(log, SWAP)).toBe(2);
  expect(count(log, 'pushState')).toBe(2);
});

test('빠르게 다른 화면을 누르면 먼저 누른 화면의 늦은 답은 아무것도 바꾸지 않는다', async () => {
  const log = await sameTrip(async ({ shell, requests, look }) => {
    shell.navigateByShell(HOME);
    shell.navigateByShell(SHIP);
    look('둘 다 누름');
    await requests[0]!.reply({ html: '홈' });
    look('첫 답');
    await requests[1]!.reply({ html: '출고' });
    look('둘째 답');
  });
  expect(count(log, SWAP)).toBe(1);
  expect(count(log, 'pushState')).toBe(1);
  expect(count(log, '문서 열기')).toBe(0);
});

test('미리 받던 것을 이어받은 뒤 다른 화면을 누르면 늦게 온 답을 버린다', async () => {
  const log = await sameTrip(async ({ shell, to, note, look }) => {
    shell.prefetchShellFragment(HOME);
    shell.navigateByShell(HOME);
    shell.navigateByShell(SHIP);
    await to(HOME).reply({ html: '<link rel="stylesheet" href="/late.css">홈' });
    look('홈 답');
    note(document.head.innerHTML);
    await to(SHIP).reply({ html: '출고' });
    look('출고 답');
    await shell.navigateByShell(HOME);
    look('받아 둔 홈');
  });
  expect(count(log, '끊김')).toBe(0);
  expect(count(log, SWAP)).toBe(2);
});

/** CSS 가 왔다는 것을 셸이 듣지 못하게 해 1.5초를 꽉 채워 기다리게 한다. */
const holdStyles = (): void => document.head.addEventListener('load', (event) => event.stopImmediatePropagation(), true);

test('CSS 를 기다리는 사이 다른 화면을 누르면 앞 화면은 끼우지 않는다', async () => {
  const log = await sameTrip(async ({ shell, to, look }) => {
    holdStyles();
    shell.cachePut('/erp/completion', '<link rel="stylesheet" href="/c.css">완료', 'c1');
    shell.navigateByShell(HOME);
    await to(HOME).reply({ html: '<link rel="stylesheet" href="/a.css">홈' });
    await settle(1000);
    look('홈 CSS 기다림');
    shell.navigateByShell('/erp/completion');
    await settle(1000);
    look('완료 CSS 기다림');
    shell.navigateByShell(SHIP);
    await settle(2000);
    look('출고 받는 중');
    await to(SHIP).reply({ html: '출고' });
    look('출고');
  });
  expect(count(log, SWAP)).toBe(1);
});

test('CSS 를 기다리는 사이 새 조각이 와도 끼우는 조각의 값을 적는다', async () => {
  await sameTrip(async ({ shell, note }) => {
    holdStyles();
    shell.cachePut(SHIP, '<link rel="stylesheet" href="/s.css">출고', 's1');
    await settle(300);
    shell.navigateByShell(SHIP);
    await settle(500);
    shell.cachePut(SHIP, '새 출고', 's2');
    await settle(1000);
    note(document.getElementById('main-content')!.outerHTML);
  });
});

test('같은 곳을 또 누르면 가던 것을 함께 기다린다', async () => {
  const log = await sameTrip(async ({ shell, to, note, look }) => {
    const first = shell.navigateByShell(`${HOME}?a=1&b=2`);
    note(first === shell.navigateByShell(`${HOME}?a=1&b=2#x`), first === shell.navigateByShell(HOME));
    await to(HOME).reply({ html: '홈' });
    look('홈');
  });
  expect(count(log, SWAP)).toBe(1);
});

// 방금 끊은 요청을 도로 이어받아 문서를 새로 여는 것까지 옛것과 같다.
test.each([{ fromPopState: true }, { bypassCache: true }, { replaceHistory: true }])('가는 중에 %o 로 또 가면 새로 시작한다', async (options) => {
  const log = await sameTrip(async ({ shell, note, look }) => {
    const first = shell.navigateByShell(HOME);
    note(first === shell.navigateByShell(HOME, options));
    await settle();
    look('뒤');
  });
  expect(count(log, '문서 열기')).toBe(1);
});

test.each([[-1, 0], [0, 0], [1, 1], [999, 1], [1000, 2], [5000, 2]])('화면이 바뀌고 %i ms 에 같은 탭을 또 누른다', async (after, kind) => {
  const log = await sameTrip(async ({ shell, to, look }) => {
    await settle(50);
    shell.navigateByShell(HOME, { inputTs: 40 });
    await to(HOME).reply({ html: '홈', etag: 'h1' });
    const done = shell.traffic.lastSwapDoneAt as number;
    await settle(5000);
    await shell.navigateByShell(HOME, { inputTs: done + after });
    look('또 누름');
  });
  expect(count(log, SWAP)).toBe(kind === 2 ? 2 : 1);
  expect(count(log, '스크롤')).toBe(kind === 0 ? 1 : 2);
});

test('다른 화면으로 가는 중에 보던 화면을 누르면 돌아온다', async () => {
  const log = await sameTrip(async ({ shell, to, look }) => {
    shell.navigateByShell(HOME, { inputTs: 0 });
    await to(HOME).reply({ html: '홈' });
    shell.navigateByShell(SHIP, { inputTs: performance.now() });
    await shell.navigateByShell(HOME, { inputTs: performance.now() });
    look('돌아옴');
  });
  expect(count(log, SWAP)).toBe(2);
  expect(count(log, '끊김')).toBe(1);
});

test('한 번도 바뀌지 않은 화면을 누르면 새로 받는다', async () => {
  const log = await sameTrip(async ({ shell, to }) => {
    shell.navigateByShell(AS, { inputTs: 0 });
    await to(AS).reply({ html: 'AS' });
  });
  expect(count(log, SWAP)).toBe(1);
});

const REPLIES: [string, object | null][] = [
  ['망이 끊김', null], ['서버 오류', { status: 500 }], ['로그인 화면', { whole: true, html: '로그인' }],
  ['다른 사이트', { canonical: 'https://example.com/erp/as' }], ['셸이 못 여는 화면', { canonical: '/login' }],
  ['가진 것이 없는데 304', { status: 304 }],
  ['돌려보낸 화면', { canonical: '/erp/shipment?foms_shell=fragment&view=fragment&view=queue', html: '출고', etag: 's9' }],
  ['주소를 브라우저가 알려 줌', { url: 'http://localhost:3000/erp/as?q=1', html: 'AS' }], ['빈 본문', { html: '' }],
];

test.each(REPLIES)('서버 답: %s', async (_, answer) => {
  await sameTrip(async ({ shell, requests, note, look }) => {
    page.FOMS_RELEASE_WATCH = { observe: (release: unknown) => note('배포 번호', release) };
    // 돌려보낸 주소도 같은 사이트가 되게, 문서의 주소로 바꿔 적는다.
    const here = answer && 'url' in answer ? { ...answer, url: `${window.location.origin}/erp/as?q=1` } : answer;
    shell.navigateByShell(`${HOME}?m=3#x`);
    if (here) await requests[0]!.reply({ release: 'r7', ...here });
    else await requests[0]!.fail();
    look('뒤');
    note(shell.cacheRow(HOME), shell.cacheRow(`${HOME}?m=3`), shell.cacheRow(SHIP), shell.cacheRow(`${SHIP}?view=queue`), shell.cacheRow('/erp/as?q=1'));
  });
});

test('배포 번호를 듣는 쪽이 없거나 오류를 내도 옛것과 같다', async () => {
  await sameTrip(async ({ shell, requests, look }) => {
    for (const watch of [{}, { observe: () => { throw new Error('x'); } }]) {
      page.FOMS_RELEASE_WATCH = watch;
      shell.navigateByShell(HOME, { bypassCache: true });
      await requests.slice(-1)[0]!.reply({ html: '홈', release: 'r1' });
      look('뒤');
    }
  });
});

test('오래된 조각은 바뀌었는지만 묻고, 받는 사이에 버려져도 304 로 그린다', async () => {
  const log = await sameTrip(async ({ shell, requests, note, look }) => {
    shell.cachePut(HOME, '홈', 'h1');
    later(61_000);
    shell.navigateByShell(HOME);
    for (let i = 0; i < 28; i += 1) shell.cachePut(`/erp/as?p=${i}`, 'x');
    note(shell.cacheRow(HOME));
    await requests[0]!.reply({ status: 304 });
    note(shell.cacheRow(HOME));
    look('홈');
  });
  expect(log.find(([what]) => what === '요청')![3]).toHaveProperty('If-None-Match', 'h1');
  expect(count(log, SWAP)).toBe(1);
});

const leaveSeed = (): void => {
  document.body.insertAdjacentHTML('beforeend', '<i id="foms-sw-config" data-foms-subject="7"></i>');
  sessionStorage.setItem('foms_shell_seed_index', JSON.stringify({ s: '7', k: [{ k: HOME, n: 1, e: 'old' }] }));
  sessionStorage.setItem(`foms_shell_seed:${HOME}`, JSON.stringify({ e: 'old', h: '남긴 홈' }));
};

test('문서를 새로 연 뒤에는 저장소에 남긴 조각으로 묻는다', async () => {
  const log = await sameTrip(async ({ shell, requests, look }) => {
    shell.navigateByShell(HOME);
    await requests[0]!.reply({ status: 304 });
    look('홈');
  }, leaveSeed);
  expect(log.find(([what]) => what === '요청')![3]).toHaveProperty('If-None-Match', 'old');
});

test('본문이 없는 화면이면 문서를 새로 연다', async () => {
  const log = await sameTrip(async ({ shell, requests, look }) => {
    document.getElementById('main-content')!.remove();
    shell.cachePut(SHIP, '출고', 's1');
    await shell.navigateByShell(`${SHIP}#a`);
    look('받아 둔 것');
    shell.navigateByShell(`${HOME}#b`);
    await requests[0]!.reply({ html: '홈' });
    look('받은 것');
  });
  expect(log.filter(([what]) => what === '문서 열기').map((line) => line[2])).toEqual([`${SHIP}#a`, `${HOME}#b`]);
});

test('셸로 못 여는 주소는 받은 글자 그대로 연다', async () => {
  const log = await sameTrip(async ({ shell }) => { await shell.navigateByShell('/orders/3?view=fragment'); });
  expect(log).toEqual([['문서 열기', 'href', '/orders/3?view=fragment']]);
});

test('같은 화면을 다시 받을 때는 지금 기록을 바꾼다', async () => {
  const log = await sameTrip(async ({ shell, requests }) => {
    window.history.replaceState({ mine: 1 }, '', AS);
    shell.navigateByShell(AS, { bypassCache: true, replaceHistory: true });
    await requests[0]!.reply({ html: 'AS', canonical: `${AS}?x=1` });
  });
  expect(log).toContainEqual(['replaceState', { mine: 1 }, '', `${AS}?x=1`]);
  expect(count(log, 'pushState')).toBe(0);
});

test('다른 화면으로 돌려보내면 부탁한 주소로 받아 둔 것은 버린다', async () => {
  const log = await sameTrip(async ({ shell, to, note }) => {
    shell.cachePut(HOME, '홈', 'h1');
    shell.navigateByShell(HOME, { bypassCache: true });
    await to(HOME).reply({ html: '출고', canonical: SHIP });
    note('남은 것', shell.cacheRow(HOME), shell.cacheRow(SHIP).html);
  });
  expect(log.slice(-1)[0]).toEqual(['남은 것', undefined, '출고']);
});

test('보고 있는 화면이 그대로라는 답이 오면 확인한 때를 새로 알린다', async () => {
  const log = await sameTrip(async ({ shell, to }) => {
    shell.navigateByShell(HOME);
    await to(HOME).reply({ html: '홈', etag: 'h1' });
    later(5000);
    shell.prefetchShellFragment(HOME, { force: true });
    await to(HOME).reply({ status: 304 });
  });
  expect(count(log, 'foms:shell-fragment-checked')).toBe(1);
});

/** 이 문서는 `mine` 스위치로 그렸다. */
const drawnBy = (mine: string): void => { page.FOMS_RELEASE_WATCH = { observe: () => undefined, sameSwitches: (release: string) => !release || release === mine }; };

test('다른 스위치로 그린 조각이 오면 끼우지 않고, 서버가 마지막에 내준 주소를 통째로 연다', async () => {
  const log = await sameTrip(async ({ shell, to, look }) => {
    drawnBy('old');
    const going = shell.navigateByShell(`${HOME}?m=3#x`);
    await to(`${HOME}?m=3`).reply({ html: '<link rel="stylesheet" href="/late.css">출고', canonical: `${SHIP}?tab=day`, release: 'new' });
    await going;
    look('뒤');
  });
  expect(log).toContainEqual(['문서 열기', 'href', `${SHIP}?tab=day`]);
  expect(count(log, SWAP) + count(log, 'pushState')).toBe(0);
});

test('같은 스위치이거나 서버가 값을 주지 않으면 그대로 끼운다', async () => {
  const log = await sameTrip(async ({ shell, requests, look }) => {
    drawnBy('old');
    for (const [url, release] of [[HOME, 'old'], [SHIP, undefined]] as const) {
      shell.navigateByShell(url);
      await requests.slice(-1)[0]!.reply({ html: url, release });
      look(url);
    }
  });
  expect(count(log, SWAP)).toBe(2);
});

test.each([['new', undefined, 0], ['old', 'new', 0], ['old', undefined, 1], ['new', 'old', 1]])(
  '%s 로 받아 둔 조각에 바뀌지 않았다는 답(%s)이 온 뒤 누른다', async (first, second, swaps) => {
    const log = await sameTrip(async ({ shell, to, note, look }) => {
      drawnBy('old');
      shell.prefetchShellFragment(HOME);
      await to(HOME).reply({ html: '홈', etag: 'h1', release: first });
      later(61_000);
      shell.prefetchShellFragment(HOME, { force: true });
      await to(HOME).reply({ status: 304, release: second });
      note(shell.cacheRow(HOME));
      await shell.navigateByShell(`${HOME}#row`);
      look('누름');
    });
    expect(count(log, '요청')).toBe(2);
    expect(count(log, SWAP)).toBe(swaps);
    expect(count(log, '문서 열기')).toBe(1 - swaps);
  });

test('저장소에 남긴 조각은 그린 스위치를 몰라, 서버도 말하지 않으면 그대로 끼운다', async () => {
  const log = await sameTrip(async ({ shell, to, note }) => {
    drawnBy('old');
    shell.navigateByShell(HOME);
    await to(HOME).reply({ status: 304 });
    note(shell.cacheRow(HOME));
  }, leaveSeed);
  expect(count(log, SWAP)).toBe(1);
});

test('뒤로 가기로 온 주소는 새로 읽는다', async () => {
  const log = await sameTrip(async ({ shell, to }) => {
    drawnBy('old');
    window.history.replaceState(null, '', `${SHIP}#row-3`);
    shell.navigateByShell(`${SHIP}#row-3`, { fromPopState: true });
    await to(SHIP).reply({ html: '출고', release: 'new' });
  });
  expect(count(log, '새로 읽음')).toBe(1);
  expect(count(log, '문서 열기') + count(log, SWAP)).toBe(0);
});

test('못 받은 모듈이 있으면 받아 둔 조각이 있어도 묻지 않고 통째로 연다', async () => {
  const log = await sameTrip(async ({ shell, look }) => {
    shell.cachePut(HOME, '홈', 'h1');
    page.FOMS_LOST_MODULE = true;
    for (const [url, options] of [[`${HOME}#a`, {}], [SHIP, {}], [AS, { fromPopState: true }]] as const) await shell.navigateByShell(url, options);
    look('뒤');
  });
  expect(count(log, '요청') + count(log, SWAP)).toBe(0);
  expect(count(log, '문서 열기')).toBe(2);
  expect(count(log, '새로 읽음')).toBe(1);
});

test.each([
  ['모듈', { tagName: 'SCRIPT', type: 'module' }, true], ['보통 스크립트', { tagName: 'SCRIPT', type: '' }, false],
  ['그림', { tagName: 'IMG' }, false], ['없음', null, false],
])('문서 머리는 못 받은 것이 모듈일 때만 표시한다: %s', (_, target, marked) => {
  for (const head of [oldHead, newHead]) {
    const code = /<script>([^]*?)<\/script>/.exec(head)![1]!.replace(/\{#[^]*?#\}/g, '').replace(/\{\{[^}]*\}\}/g, 'false');
    const seen: { FOMS_LOST_MODULE?: boolean } = {};
    let hear: (event: object) => void = () => { throw new Error('듣지 않는다'); };
    const document = { addEventListener: (name: string, told: typeof hear, capture: boolean) => { if (name === 'error' && capture) hear = told; } };
    new Function('window', 'document', code)(seen, document);
    hear({ target });
    expect(seen.FOMS_LOST_MODULE === true).toBe(marked);
  }
});
