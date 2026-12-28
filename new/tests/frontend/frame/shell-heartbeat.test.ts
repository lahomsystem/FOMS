/** 받아 둔 화면을 때맞춰 다시 받는 일이 옛 셸과 같은 초에 같은 주소로 나가는지 본다. */
import { afterAll, beforeEach, expect, test } from 'vitest';
import { clear, MINUTE, page, SECOND, type Player } from './runtime_player';
import { requests, sameShellDay, server, useShellClock } from './whole_shell';

beforeEach(useShellClock);
afterAll(clear);

const touch = (player: Player, type = 'pointerdown'): void => player.fire(document.body, type);
/** 문서가 읽는 중이면 첫 화면을 미리 받는 일이 10초 넘게 미뤄진다. */
const reading = (player: Player): void => { player.readyState = 'loading'; };

function show(player: Player, visible: boolean): void {
  player.visible = visible ? 'visible' : 'hidden';
  player.fire(document, 'visibilitychange');
}

test('문서를 연 뒤 한 번 미리 받고, 손대지 않은 지 10분이 되면 쉰다', async () => {
  const log = await sameShellDay((player) => player.pass(15 * MINUTE));
  const times = requests(log).map((line) => (line as number[])[0]!);
  expect(times[0]).toBeLessThan(20);
  expect(times.length).toBeGreaterThan(15);
  expect(Math.max(...times)).toBeLessThan(605);
});

test.each(['/erp/dashboard', '/erp/production', '/erp/shipment?date=2026-12-16'])('%s 를 보고 있으면 받을 화면이 달라진다', async (address) => {
  const log = await sameShellDay((player) => player.pass(5 * MINUTE), reading, address);
  expect(requests(log).length).toBeGreaterThan(0);
});

test('생산에서 일하는 직원은 생산 첫 화면도 자주 받는다', async () => {
  const log = await sameShellDay((player) => player.pass(2 * MINUTE), (player) => {
    reading(player);
    document.head.innerHTML = '<script type="application/json" data-foms-production-work="1"></script>';
  });
  expect(requests(log)).toContainEqual([51, '/erp/production/home']);
});

test('숨은 창은 때가 되어도 받지 않고, 돌아오면 바로 받되 15초 안에는 되풀이하지 않는다', async () => {
  const log = await sameShellDay(async (player) => {
    show(player, false);
    await player.pass(4 * MINUTE + SECOND);
    player.note('돌아옴');
    show(player, true);
    show(player, true);
    await player.pass(14 * SECOND);
    show(player, true);
    await player.pass(SECOND);
    show(player, true);
    await player.pass(SECOND);
  }, reading);
  // 250초 것은 50초마다 오는 때다.
  const times = requests(log.slice(log.findIndex((line) => line[1] === '돌아옴'))).map((line) => (line as number[])[0]);
  expect(new Set(times)).toEqual(new Set([241, 250, 256]));
});

test('뒤로 가기로 되살아난 문서만 다시 받는다', async () => {
  const log = await sameShellDay(async (player) => {
    player.fire(window, 'pageshow', { persisted: false });
    player.note('되살아남');
    player.fire(window, 'pageshow', { persisted: true });
    await player.pass(SECOND);
  }, reading);
  expect(log[0]![1]).toBe('되살아남');
  expect(requests(log).length).toBeGreaterThan(0);
});

test.each(['pointerdown', 'keydown', 'wheel', 'touchstart'])('10분 넘게 두었다가 %s 하면 때를 기다리지 않고 받는다', async (type) => {
  const log = await sameShellDay(async (player) => {
    await player.pass(10 * MINUTE + 5 * SECOND);
    player.note('다시 만짐');
    touch(player, type);
    touch(player, type);
    await player.pass(9 * SECOND);
  }, reading);
  const at = log.findIndex((line) => line[1] === '다시 만짐');
  expect(requests(log.slice(at)).length).toBeGreaterThan(1);
});

test('숨은 창에서 만지거나 10분이 안 되어 만지면 때를 기다린다', async () => {
  const log = await sameShellDay(async (player) => {
    await player.pass(9 * MINUTE + 55 * SECOND);
    touch(player);
    player.visible = 'hidden';
    await player.pass(11 * MINUTE);
    player.note('숨은 창');
    touch(player);
    await player.pass(SECOND);
  }, reading);
  expect(log[log.length - 2]![1]).toBe('숨은 창');
});

test.each([48, 49.9, 239, 240.2])('%s초에 화면을 옮기면 비켜섰다가 같은 화면부터 잇는다', async (at) => {
  server.ms = 1500;
  const log = await sameShellDay(async (player) => {
    await player.pass(at * SECOND);
    page.FOMS_ERP_SHELL.navigateByShell(`${window.location.origin}/erp/construction/dashboard`);
    await player.pass(20 * SECOND);
  }, reading);
  expect(requests(log).length).toBeGreaterThan(2);
});

test('답이 늦어도 앞 차례가 끝나기 전에는 새 차례를 시작하지 않는다', async () => {
  server.ms = 70 * SECOND;
  await sameShellDay(async (player) => {
    for (let n = 0; n < 9; n += 1) {
      await player.pass(MINUTE);
      touch(player);
    }
  }, reading);
});

test('옛 코드가 부르는 이름을 있던 객체에 같은 차례로 더한다', async () => {
  const log = await sameShellDay((player) => {
    const shell = page.FOMS_ERP_SHELL;
    player.note('이름', Object.keys(shell), shell === page.__before, shell.PRIMARY_NAV_PATHS, shell.FRAGMENT_READY_PATHS);
    shell.refreshFreshTtlSurfaces();
  }, (player) => {
    reading(player);
    page.__before = page.FOMS_ERP_SHELL = { mine: 1 };
  });
  expect(log[0]![2]).toHaveLength(14);
  expect(log[0]![3]).toBe(true);
});
