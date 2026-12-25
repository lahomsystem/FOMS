import { expect, test } from 'vitest';
import { done, noted, page, same, type Player } from './urgent_old_and_new';

const KINDS = ['PRODUCTION_FLOOR_NEW', 'PRODUCTION_FLOOR_NEW_LATE', 'PRODUCTION_FLOOR_STOP', 'PRODUCTION_FLOOR_STOP_TAKEN', 'PRODUCTION_FLOOR_STOP_TAKEN_X',
  'PRODUCTION_FLOOR_NOTICE', 'PRODUCTION_FLOOR_', 'X_PRODUCTION_FLOOR_NEW', 'new', 'stop', 'band', 'URGENT_MENTION', '', null, undefined, 0];

/** 소리 단추가 없는 화면은 장치를 미리 만들지 않는다. */
const plain = (): void => { document.getElementById('floor')!.remove(); };
const awake = (_: unknown, player: Player): void => { player.audioState = 'running'; };
const started = (player: Player): number => noted(player, '시작').length;

test('종류마다 고르는 소리와 되풀이하는 때가 같다', async () => {
  const now = await same((player) => {
    player.log.push(KINDS.map((name) => player.sound.kind(name)));
    for (let elapsed = -1; elapsed < 320; elapsed += 0.5) player.log.push(player.sound.plan(elapsed));
  });
  expect(now.log).toContainEqual(['new', 'new', 'stop', 'new', 'stop', 'band', '', '', 'new', 'stop', 'band', '', '', '', '', '']);
});

test.each(['', 'PRODUCTION_FLOOR_NEW', 'PRODUCTION_FLOOR_STOP', 'PRODUCTION_FLOOR_NOTICE'])('다섯 분 동안 똑같이 울린다: %s', async (name) => {
  const now = await same(async (player) => {
    player.sound.start(name);
    await player.settle('울림');
    for (let minute = 0; minute < 6; minute += 1) {
      player.audio.finish();
      await player.wait(60_000);
    }
  }, awake);
  expect(started(now)).toBe(name.endsWith('NEW') || name.endsWith('STOP') ? 5 : 1);
});

test('확인하면 울리던 소리와 남은 되풀이가 그친다', async () => {
  const now = await same(async (player) => {
    player.alert.show({ notification_id: 1, notification_type: 'PRODUCTION_FLOOR_STOP' });
    await player.confirm(done);
    await player.wait(300_000);
  }, awake);
  expect(started(now)).toBe(1);
  expect(noted(now, '멈춤').pop()).toEqual(['멈춤', undefined]);
});

test('급한 알림은 누르기 전에는 소리가 나지 않고, 누르면 바로 울린다', async () => {
  const counts: number[] = [];
  const now = await same(async (player) => {
    player.sound.start('URGENT_MENTION');
    await player.settle('누르기 전');
    counts.push(started(player));
    player.press('#behind', 'a');
    await player.settle('다른 키');
    counts.push(started(player));
    player.press('#behind', 'Enter');
    await player.settle('Enter');
    await player.click('#behind');
    player.audio.finish();
    await player.click('#behind');
  }, plain);
  expect(counts).toEqual([0, 0, 0, 0]);
  expect(started(now)).toBe(1);
  expect(noted(now, '소리 장치 만듦')).toHaveLength(1);
});

test('장치가 깨어나기 전에 여러 번 눌러도 한 번만 울린다', async () => {
  const now = await same(async (player) => {
    const waking: (() => void)[] = [];
    player.resume = (audio) => new Promise((resolve) => { waking.push(() => { audio.become('running'); resolve(); }); });
    player.sound.start('URGENT_MENTION');
    await player.click('#behind');
    await player.click('#behind');
    waking.forEach((wake) => wake());
    await player.settle('깨어남');
  });
  expect(started(now)).toBe(1);
});

test('알림이 없을 때 누르면 준비만 한다', async () => {
  const now = await same(async (player) => { await player.click('#behind'); await player.click('#behind'); }, plain);
  expect(started(now)).toBe(0);
  expect(noted(now, '깨움')).toHaveLength(1);
});

test.each(['PRODUCTION_FLOOR_STOP', 'URGENT_MENTION'])('멈춰 있던 장치는 누르지 않아도 깨워 본다: %s', async (name) => {
  const now = await same(async (player) => {
    player.sound.start(name);
    await player.settle('깨어남');
    await player.wait(70_000);
  });
  expect(started(now)).toBe(name === 'URGENT_MENTION' ? 1 : 2);
});

test.each<[string, (player: Player) => void]>([
  ['그새 멈춤', (player) => player.sound.stop()],
  ['그새 다른 알람', (player) => { player.resume = () => new Promise(() => undefined); player.sound.start('PRODUCTION_FLOOR_NEW'); }],
  ['그새 끔', (player) => { player.audio.become('running'); player.sound.toggle(); }],
  ['그새 화면을 떠남', () => { window.dispatchEvent(new Event('pagehide')); }],
  ['그새 이미 울림', (player) => { player.audio.become('running'); player.sound.play('PRODUCTION_FLOOR_NOTICE'); }],
  ['깨어나지 않음', () => undefined],
])('깨어나는 사이 바뀐 일이 있으면 겹쳐 울리지 않는다: %s', async (word, change) => {
  await same(async (player) => {
    let finish = (): void => undefined;
    player.resume = () => new Promise((resolve) => { finish = resolve; });
    player.sound.start('PRODUCTION_FLOOR_STOP');
    const wake = finish;
    const { audio } = player;
    change(player);
    if (word !== '깨어나지 않음') audio.become('running');
    const before = started(player);
    wake();
    await player.settle('깨어남');
    expect(started(player)).toBe(before);
  });
});

test.each<[string, (page_: Record<string, any>, player: Player) => void]>([
  ['소리 장치가 없음', (page_) => { page_.AudioContext = undefined; }],
  ['옛 이름만 있음', (page_) => { page_.webkitAudioContext = page_.AudioContext; page_.AudioContext = undefined; }],
  ['만들다가 오류', (page_) => { page_.AudioContext = function refuse() { throw new Error('막힘'); }; }],
  ['깨우다가 오류', (_, player) => { player.resume = () => Promise.reject(new Error('막힘')); }],
  ['바로 던짐', (_, player) => { player.resume = () => { throw new Error('막힘'); }; }],
  ['깨워도 멈춰 있음', (_, player) => { player.resume = () => Promise.resolve(); }],
])('소리를 못 내는 화면에서도 같은 안내를 보인다: %s', async (word, before) => {
  await same(async (player) => {
    await player.click('#try');
    await player.click('#floor i');
    await player.click('#behind');
    if (word !== '바로 던짐') player.sound.start('PRODUCTION_FLOOR_NEW');
    player.sound.play('PRODUCTION_FLOOR_NOTICE');
    await player.settle('알람');
  }, before);
  delete page.webkitAudioContext;
});

test('시험 소리와 소리 단추', async () => {
  const states: string[] = [];
  const now = await same(async (player) => {
    const press = async (selector: string): Promise<void> => { await player.click(selector); states.push(player.sound.state()); };
    await press('#try');
    player.audio.finish();
    await press('#floor i');
    await press('#behind');
    player.sound.start('PRODUCTION_FLOOR_NEW');
    player.sound.start('URGENT_MENTION');
    player.sound.play('PRODUCTION_FLOOR_NOTICE');
    await player.settle('끈 채로 알람');
    await press('#floor i');
    player.audio.finish();
    await press('#floor i');
    await press('#try');
  });
  expect(states.slice(6)).toEqual(['on', 'off', 'off', 'on', 'off', 'on']);
  expect(started(now)).toBeGreaterThan(2);
});

test('끈 동안 온 생산 알람은 소리를 켜면 이어서 울린다', async () => {
  const now = await same(async (player) => {
    await player.click('#floor');
    player.audio.finish();
    await player.click('#floor');
    player.sound.start('PRODUCTION_FLOOR_STOP');
    await player.wait(301_000);
    await player.click('#floor');
    player.sound.stop();
    player.sound.start('PRODUCTION_FLOOR_STOP');
    await player.wait(30_000);
    await player.click('#floor');
    await player.click('#floor');
  });
  expect(noted(now, '뒤 화면이 받음')).toHaveLength(5);
});

test('한 번만 내는 소리는 울리는 중이면 끊지 않는다', async () => {
  const now = await same(async (player) => {
    player.sound.play('PRODUCTION_FLOOR_NOTICE');
    player.sound.play('PRODUCTION_FLOOR_NEW');
    player.audio.finish();
    player.sound.play('PRODUCTION_FLOOR_NEW');
    player.audio.finish();
    player.sound.play('URGENT_MENTION');
    player.sound.play();
    await player.settle('끝');
  }, awake);
  expect(started(now)).toBe(2);
});

test.each([['PRODUCTION_FLOOR_NEW', 1], ['URGENT_MENTION', 0]] as const)('알림 창을 누르면 생산 알람일 때만 장치를 깨운다: %s', async (notification_type, sounds) => {
  const now = await same(async (player) => {
    player.resume = () => Promise.reject(new Error('막힘'));
    player.alert.show({ notification_id: 1, notification_type });
    await player.settle('뜸');
    player.resume = async (audio) => { audio.become('running'); };
    await player.click('.foms-urgent-alert__box');
  });
  expect(started(now)).toBe(sounds);
});

test('화면을 떠나면 장치를 닫고, 돌아오거나 화면 조각이 바뀌면 소리 단추가 있을 때만 다시 만든다', async () => {
  const now = await same(async (player) => {
    window.dispatchEvent(new Event('pagehide'));
    window.dispatchEvent(new Event('pagehide'));
    await player.settle('떠남');
    window.dispatchEvent(new Event('pageshow'));
    await player.settle('돌아옴');
    document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
    window.dispatchEvent(new Event('pagehide'));
    document.getElementById('floor')!.remove();
    document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
    window.dispatchEvent(new Event('pageshow'));
    document.dispatchEvent(new Event('shown.bs.modal'));
    await player.settle('단추 없음');
  });
  expect(noted(now, '소리 장치 만듦')).toHaveLength(2);
  expect(noted(now, '소리 장치 닫음')).toHaveLength(2);
});

test('브라우저가 장치를 닫았으면 다음에 누를 때 새로 만들고, 옛 장치의 말은 듣지 않는다', async () => {
  const now = await same(async (player) => {
    const { audio } = player;
    audio.become('closed');
    await player.click('#behind');
    const count = noted(player, 'foms:urgent-sound-state').length;
    audio.become('running');
    expect(noted(player, 'foms:urgent-sound-state')).toHaveLength(count);
  });
  expect(noted(now, '소리 장치 만듦')).toHaveLength(2);
});
