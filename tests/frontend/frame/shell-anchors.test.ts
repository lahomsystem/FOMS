/** 링크와 검색 폼, 뒤로 가기를 셸이 가로채는 일이 옛 셸과 같은지 본다. */
import { expect, test } from 'vitest';
import { count, press, sameTrip, scroll, settle, type Trip } from './travel_old';

const HOME = '/erp/dashboard';
const SHIP = '/erp/shipment';

/** 셸이 맡지 않은 링크를 가짜 브라우저가 정말 열지 않게 막는다. */
const stopBrowser = (): void => document.addEventListener('click', (event) => event.preventDefault());

const putMenu = (html: string): HTMLElement => {
  const menu = document.getElementById('menu')!;
  menu.innerHTML = html;
  return (menu.querySelector('[data-hit]') ?? menu.firstElementChild) as HTMLElement;
};

/** 셸이 클릭을 가로챘는지 적는다. 문서에 맡기는 클릭은 여기까지 막히지 않은 채 온다. */
const noteTaken = ({ note }: Trip): void =>
  document.getElementById('menu')!.addEventListener('click', (event) => note('가로챔', event.defaultPrevented));

const LINKS: [string, string, MouseEventInit, boolean][] = [
  ['메뉴', `<a href="${HOME}?view=fragment&a=1#t">x</a>`, {}, true],
  ['안쪽 아이콘', `<a href="${HOME}"><i data-hit>x</i></a>`, {}, true],
  ['하위 화면', '<a href="/erp/drawing-workbench/7">x</a>', {}, true],
  ['옆으로 여는 이름', `<a target="_self" href="${HOME}">x</a>`, {}, true],
  ['이름 없는 내려받기', `<a download href="${HOME}">x</a>`, {}, true],
  ['내려받기', `<a download="a.csv" href="${HOME}">x</a>`, {}, false],
  ['새 탭', `<a target="_blank" href="${HOME}">x</a>`, {}, false],
  ['ctrl', `<a href="${HOME}">x</a>`, { ctrlKey: true }, false],
  ['meta', `<a href="${HOME}">x</a>`, { metaKey: true }, false],
  ['shift', `<a href="${HOME}">x</a>`, { shiftKey: true }, false],
  ['alt', `<a href="${HOME}">x</a>`, { altKey: true }, true],
  ['셸로 열지 않기', `<a data-foms-erp-no-shell href="${HOME}">x</a>`, {}, false],
  ['화면 안 자리', '<a href="#list">x</a>', {}, false],
  ['빈 주소', '<a href="">x</a>', {}, false],
  ['스크립트', '<a href="javascript:void(0)">x</a>', {}, false],
  ['읽을 수 없는 주소', '<a href="http://[">x</a>', {}, false],
  ['다른 사이트', '<a href="https://example.com/erp/as">x</a>', {}, false],
  ['주문', '<a href="/orders/3">x</a>', {}, false],
  ['링크가 아님', '<b>x</b>', {}, false],
];

test.each(LINKS)('클릭: %s', async (_, html, keys, taken) => {
  const log = await sameTrip(async (trip) => {
    stopBrowser();
    const target = putMenu(html);
    noteTaken(trip);
    press(target, 'click', keys);
    trip.look('뒤');
  });
  expect(log).toContainEqual(['가로챔', taken]);
  expect(count(log, '요청')).toBe(taken ? 1 : 0);
});

test.each(LINKS)('누르기 시작할 때와 머물 때: %s', async (_, html, keys) => {
  await sameTrip(async ({ shell, look }) => {
    const target = putMenu(html);
    shell.prefetchShellFragment(SHIP, { background: true });
    press(target, 'mouseover', keys);
    await settle(179);
    look('아직');
    await settle(1);
    look('머묾');
    press(target, 'pointerdown', keys);
    look('누름');
    target.dispatchEvent(new Event('focusin', { bubbles: true }));
    await settle(200);
    look('뒤');
  });
});

test('여러 링크를 스쳐 지나가면 마지막에 머문 것만 받는다', async () => {
  const log = await sameTrip(async () => {
    putMenu(`<a href="${HOME}">1</a><a href="/erp/completion">2</a><a data-foms-erp-no-shell href="${SHIP}">3</a><b>4</b>`);
    for (const link of document.querySelectorAll('#menu > *')) {
      press(link, 'mouseover');
      await settle(100);
    }
    await settle(200);
  });
  expect(count(log, '요청')).toBe(1);
  expect(log[0]![1]).toContain('/erp/completion');
});

test('누를 때 받기 시작한 것을 클릭이 그대로 쓰고, 화면은 한 번만 그린다', async () => {
  const log = await sameTrip(async ({ requests, look }) => {
    stopBrowser();
    const link = putMenu(`<a href="${HOME}">x</a>`);
    press(link, 'pointerdown');
    press(link, 'click');
    press(link, 'click');
    await requests[0]!.reply({ html: '홈', etag: 'h' });
    look('홈');
    await settle(300);
    press(link, 'click', {}, 0);
    look('바뀌기 전에 눌러 둔 클릭');
    press(link, 'click');
    look('바뀐 뒤 클릭');
  });
  expect(count(log, '요청')).toBe(1);
  expect(count(log, 'foms:main-content-swapped')).toBe(1);
  expect(count(log, '스크롤')).toBe(2);
});

const FORMS: [string, string, boolean][] = [
  ['검색', `<form action="${HOME}?old=1#t"><input name="q" value="장 롱"><input name="q" value="2"><input name="view" value="queue"></form>`, true],
  ['주소 없음', '<form><input name="q" value="a"></form>', true],
  ['빈 주소', '<form action="  " method="GET"><input name="q" value="a"></form>', true],
  ['저장', `<form method="post" action="${HOME}"></form>`, false],
  ['셸로 열지 않기', `<form data-foms-erp-no-shell action="${HOME}"></form>`, false],
  ['다른 사이트', '<form action="https://example.com/erp/as"></form>', false],
  ['다른 화면', '<form action="/orders"></form>', false],
  ['폼이 아님', '<div></div>', false],
];

test.each(FORMS)('폼 보내기: %s', async (_, html, taken) => {
  const log = await sameTrip(async ({ note, look }) => {
    const event = new Event('submit', { bubbles: true, cancelable: true });
    putMenu(html).dispatchEvent(event);
    note('가로챔', event.defaultPrevented);
    look('뒤');
  });
  expect(log).toContainEqual(['가로챔', taken]);
  expect(count(log, '요청')).toBe(taken ? 1 : 0);
});

test('누른 단추의 이름과 값도 함께 보낸다', async () => {
  const log = await sameTrip(() => {
    const form = putMenu(`<form action="${HOME}"><input name="q" value="a"><button name="sort" value="new">x</button></form>`);
    const submitter = form.querySelector('button');
    form.dispatchEvent(new SubmitEvent('submit', { bubbles: true, cancelable: true, submitter }));
  });
  expect(log[0]![1]).toBe(`${HOME}?q=a&sort=new&foms_shell=fragment`);
});

/** 브라우저가 기록을 옮긴 것처럼 주소를 바꾸고 알린다. */
function goBack(url: string, state: unknown = null): void {
  History.prototype.replaceState.call(window.history, state, '', url);
  window.dispatchEvent(new PopStateEvent('popstate', { state }));
}

test('뒤로 가면 기록을 쌓지 않고 떠날 때 보던 자리로 돌아간다', async () => {
  const log = await sameTrip(async ({ shell, to, requests, look }) => {
    scroll.y = 640;
    shell.navigateByShell(HOME);
    await to(HOME).reply({ html: '홈', etag: 'h' });
    scroll.y = 30;
    goBack('/erp/as');
    await requests[1]!.reply({ html: 'AS', etag: 'a' });
    look('뒤로');
    await settle(20);
    goBack(HOME, { fomsErpShell: true });
    await settle(20);
    look('앞으로');
    goBack('/erp/as');
    shell.navigateByShell(SHIP);
    await settle(20);
    look('뒤로 가다 출고');
  });
  expect(count(log, 'pushState')).toBe(1);
  expect(log.filter(([what]) => what === '스크롤').map((line) => line[2])).toEqual([0, 640, 0]);
});

test('자리를 되돌리기 전에 다른 화면을 누르면 스크롤을 건드리지 않는다', async () => {
  const log = await sameTrip(async ({ shell }) => {
    shell.cachePut('/erp/as', 'AS', 'a');
    goBack('/erp/as');
    await settle();
    shell.navigateByShell(SHIP);
    await settle(100);
  });
  expect(count(log, '스크롤')).toBe(0);
});

test('화면 안에서 연 창을 닫는 뒤로 가기는 같은 화면일 때만 다시 받지 않는다', async () => {
  const log = await sameTrip(async ({ requests }) => {
    goBack('/erp/as', { fomsShellKeep: true });
    goBack(HOME, { fomsShellKeep: true });
    await requests.slice(-1)[0]!.reply({ html: '홈' });
    goBack(HOME, { fomsShellKeep: true });
    goBack(HOME, { fomsShellKeep: false });
    goBack('/orders/3');
  });
  expect(count(log, '요청')).toBeGreaterThan(0);
});

test('주소가 바뀌는 이벤트에 상태가 없어도 괜찮다', async () => {
  await sameTrip(async ({ look }) => {
    window.dispatchEvent(new Event('popstate'));
    await settle();
    look('뒤');
  });
});
