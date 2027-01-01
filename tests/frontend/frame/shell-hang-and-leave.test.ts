/** 통신이 멎었을 때와 저장하지 않은 것을 두고 뒤로 갈 때, 셸이 직원에게 묻는 일을 옛 셸과 견준다. */
import { expect, test } from 'vitest';
import { page, put } from './head_old_and_new';
import { count, sameTrip, settle, type Trip } from './travel_old';

const AS = '/erp/as';
const HOME = '/erp/dashboard';
const SHIP = '/erp/shipment';
const HANG = '응답이 없어요. 와이파이를 확인해 주세요.\n다시 시도할까요?';
const LEAVE = '쓰던 내용이 아직 저장되지 않았어요. 나갈까요?';

/** 10초 뒤 옛 셸이 스스로 미리 받지 않게 하고, 묻는 창에는 정해 둔 차례대로 답한다. */
const answer = (...answers: boolean[]) => (): void => {
  const left = [...answers];
  page.requestIdleCallback = () => 0;
  put(window, 'confirm', () => (question: string) => {
    page.asked.push(question);
    return left.shift() ?? false;
  });
  const asked: string[] = [];
  put(window, 'asked', () => asked);
};

const unsaved = (hooks: Record<string, () => unknown>, ...answers: boolean[]) => (): void => {
  answer(...answers)();
  put(window, 'fomsUnsaved', () => hooks);
};

/** 브라우저가 기록을 옮긴 것처럼 주소를 바꾸고 알린다. */
function goBack(url: string): void {
  History.prototype.replaceState.call(window.history, null, '', url);
  window.dispatchEvent(new PopStateEvent('popstate', { state: null }));
}

const noteAsked = ({ note }: Trip): void => note('물음', [...page.asked]);
const asked = (log: unknown[][]): unknown => log.filter(([what]) => what === '물음').pop()![1];

test('20초 동안 답이 없으면 흰 막을 걷고 묻고, 아니라고 하면 보던 화면에 그대로 있는다', async () => {
  const log = await sameTrip(async (trip) => {
    const { shell, to, look, requests } = trip;
    shell.navigateByShell(HOME);
    await settle(19_900);
    look('아직 기다림');
    noteAsked(trip);
    await settle(200);
    look('20초 지남');
    await requests[0]!.reply({ html: '늦은 홈' });
    look('늦은 답');
    shell.navigateByShell(HOME);
    await to(HOME).reply({ html: '홈' });
    look('다시 누름');
    noteAsked(trip);
  }, answer(false));
  expect(log.find(([what]) => what === '아직 기다림')![3]).toBe('true');
  expect(log.find(([what]) => what === '20초 지남')!.slice(1, 6)).toEqual(
    [expect.stringContaining(AS), '처음', null, expect.not.stringContaining('is-active'), null]);
  expect(log.find(([what]) => what === '다시 누름')![2]).toBe('홈');
  expect(asked(log)).toEqual([HANG]);
  expect(count(log, '문서 열기')).toBe(0);
  expect(count(log, '요청')).toBe(2);
});

test('다시 시도한다고 하면 같은 화면을 새로 받는다', async () => {
  const log = await sameTrip(async (trip) => {
    trip.shell.navigateByShell(HOME);
    await settle(20_100);
    trip.look('다시 받는 중');
    await trip.to(HOME).reply({ html: '홈' });
    await settle(25_000);
    trip.look('끝');
    noteAsked(trip);
  }, answer(true));
  expect(count(log, '요청')).toBe(2);
  expect(count(log, 'pushState')).toBe(1);
  expect(log.find(([what]) => what === '끝')![2]).toBe('홈');
  expect(asked(log)).toEqual([HANG]);
});

test('이어받은 미리 받기가 멎었어도 다시 시도하면 새로 받는다', async () => {
  const log = await sameTrip(async ({ shell, requests, look }) => {
    shell.prefetchShellFragment(HOME);
    shell.navigateByShell(HOME);
    await settle(20_100);
    // 멎었던 것이 뒤늦게 끝나도 새로 받는 것을 잊지 않는다.
    await requests[0]!.fail();
    shell.prefetchShellFragment(HOME);
    await requests[1]!.reply({ html: '홈' });
    look('끝');
  }, answer(true));
  expect(count(log, '요청')).toBe(2);
  expect(log.find(([what]) => what === '끝')![2]).toBe('홈');
});

test('뒤로 가다 멎으면 그만둘 때 주소를 보던 화면으로 되돌린다', async () => {
  const log = await sameTrip(async (trip) => {
    goBack(HOME);
    await settle(20_100);
    trip.look('그만둠');
    goBack(SHIP);
    await settle(20_100);
    await trip.to(SHIP).reply({ html: '출고' });
    trip.look('다시 시도');
  }, answer(false, true));
  expect(log.find(([what]) => what === '그만둠')![1]).toContain(AS);
  expect(log.find(([what]) => what === '다시 시도')!.slice(1, 3)).toEqual([expect.stringContaining(SHIP), '출고']);
  expect(count(log, 'pushState')).toBe(1);
});

test('다른 화면을 누르면 먼저 누른 화면 때문에 묻지 않는다', async () => {
  const log = await sameTrip(async (trip) => {
    trip.shell.navigateByShell(HOME);
    await settle(15_000);
    trip.shell.navigateByShell(SHIP);
    await settle(10_000);
    noteAsked(trip);
    await trip.to(SHIP).reply({ html: '출고' });
    await settle(20_000);
    noteAsked(trip);
  }, answer());
  expect(asked(log)).toEqual([]);
});

test('저장하지 않은 것이 있으면 뒤로 가기 전에 묻고, 아니라고 하면 그대로 둔다', async () => {
  const log = await sameTrip(async (trip) => {
    goBack(HOME);
    await settle();
    trip.look('남음');
    noteAsked(trip);
  }, unsaved({ broken: () => { throw new Error('x'); }, pen: () => true }, false));
  expect(log.find(([what]) => what === '남음')!.slice(1, 3)).toEqual([expect.stringContaining(AS), '처음']);
  expect(count(log, '요청')).toBe(0);
  expect(asked(log)).toEqual([LEAVE]);
});

test('나간다고 했거나 저장할 것이 없으면 그대로 간다', async () => {
  const leave = await sameTrip(async (trip) => {
    goBack(HOME);
    await trip.to(HOME).reply({ html: '홈' });
    trip.look('감');
    noteAsked(trip);
  }, unsaved({ pen: () => true }, true));
  expect(leave.find(([what]) => what === '감')![2]).toBe('홈');
  expect(asked(leave)).toEqual([LEAVE]);
  const clean = await sameTrip((trip) => { goBack(HOME); noteAsked(trip); }, unsaved({ pen: () => false }));
  expect(asked(clean)).toEqual([]);
  expect(count(clean, '요청')).toBe(1);
});

test('태블릿 앱이 방금 물었으면 또 묻지 않고, 오래됐으면 묻는다', async () => {
  const log = await sameTrip(async (trip) => {
    page.FomsTabletApp.leavingAt = Date.now();
    goBack(HOME);
    noteAsked(trip);
    await trip.to(HOME).reply({ html: '홈' });
    await settle(3_100);
    goBack(AS);
    trip.look('오래됨');
    noteAsked(trip);
  }, () => {
    unsaved({ pen: () => true }, false)();
    const app = {};
    put(window, 'FomsTabletApp', () => app);
  });
  expect(log.find(([what]) => what === '물음')![1]).toEqual([]);
  expect(asked(log)).toEqual([LEAVE]);
});

test('문서를 통째로 떠날 때도 저장하지 않은 것이 있을 때만 브라우저가 묻게 한다', async () => {
  let dirty = true;
  const log = await sameTrip(async ({ note }) => {
    const leave = (): boolean => !window.dispatchEvent(new Event('beforeunload', { cancelable: true }));
    dirty = true;
    note('막음', leave());
    goBack(HOME);
    note('막음', leave());
    await settle(3_100);
    dirty = false;
    note('막음', leave());
  }, unsaved({ pen: () => dirty }, true));
  expect(log.filter(([what]) => what === '막음').map((line) => line[1])).toEqual([true, false, false]);
});
