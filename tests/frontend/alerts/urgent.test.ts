import { expect, test, vi } from 'vitest';
import { answer, cut, done, loadNew, loadOld, none, noted, page, play, same, titleNow, waiting, type Player } from './urgent_old_and_new';

const first = { notification_id: 7, urgent: true, title: '현장에서 급히 찾습니다', message: '지금 <b>전화</b> 주세요', created_by_name: '홍길동', order_id: 3, notification_type: 'URGENT_MENTION' };
const second = { notification_id: '8', urgent: true, title: '둘째' };
const third = { notification_id: 9, urgent: true, title: '셋째' };
const WINDOW = '#foms-urgent-alert';
const OPEN = '.foms-urgent-alert__open';
const SOUND = '.foms-urgent-alert__sound';

const isShown = (): boolean => !!document.querySelector(WINDOW);

test.each<[string, Record<string, unknown>]>([
  ['주문이 딸린 것', first],
  ['주문 번호 이름이 다른 것', { ...second, orderId: 4 }],
  ['빈칸뿐인 것', { notification_id: 1, title: '', message: null, created_by_name: '' }],
  ['번호 없는 경고', { title: '번호 없음', order_id: 3 }],
  ['번호가 0', { notification_id: 0, order_id: 3 }],
  ['번호가 빈 글', { notification_id: '', order_id: 3 }],
  ['네이버 클레임', { notification_id: 2, notification_type: 'NAVER_ORDER_CLAIMED' }],
  ['생산 알람', { ...first, notification_type: 'PRODUCTION_FLOOR_STOP' }],
  ['시공일 변경', { ...first, notification_type: 'DRAWING_DATE_CHANGED' }],
  ['글이 아닌 값', { notification_id: 3, title: 12, message: 34, created_by_name: 5, notification_type: 6 }],
])('창을 똑같이 그린다: %s', async (_, item) => {
  const now = await same((player) => { expect(player.alert.show(item)).toBe(true); player.note('띄움'); });
  expect(noted(now, 'foms:urgent-shown')).toEqual([['foms:urgent-shown', item]]);
});

test('시공일 변경은 누가 바꿨는지 적는다', async () => {
  const seen: unknown[] = [];
  await same((player) => {
    player.alert.show({ ...first, notification_type: 'DRAWING_DATE_CHANGED' });
    seen.push(document.querySelector('.foms-urgent-alert__sender')?.textContent, document.querySelector(WINDOW)?.getAttribute('data-ntype'));
  });
  expect(seen).toEqual(['바꾼 사람: 홍길동', 'DRAWING_DATE_CHANGED', '바꾼 사람: 홍길동', 'DRAWING_DATE_CHANGED']);
});

test('주문 열기는 열 곳이 있을 때만 보인다', async () => {
  const seen: boolean[] = [];
  await same((player) => {
    for (const item of [first, second, { ...first, notification_id: 20, notification_type: 'PRODUCTION_FLOOR_NEW' }]) {
      player.alert.show(item);
      seen.push(!document.querySelector<HTMLElement>(OPEN)!.hidden);
      player.alert.dismiss(item.notification_id);
    }
  });
  expect(seen).toEqual([true, false, false, true, false, false]);
});

test('여러 건은 줄을 세워 하나씩 띄우고, 확인해야 다음 것이 나온다', async () => {
  const titles: unknown[] = [];
  const now = await same(async (player) => {
    document.getElementById('behind')!.focus();
    for (const item of [first, second, third, first]) player.note(`넣음 ${player.alert.show(item)}`);
    for (let left = 3; left > 0; left -= 1) { titles.push(titleNow()); await player.confirm(done); }
    player.note(`다시 온 것 ${player.alert.show(first)}`);
  });
  expect(titles.slice(3)).toEqual([first.title, '둘째', '셋째']);
  expect(noted(now, '넣음 false')).toHaveLength(1);
  expect(noted(now, '다시 온 것 false')).toHaveLength(1);
  expect(noted(now, '다른 탭에 알림').map((line) => line[1])).toEqual(['7', '8', '9'].map((id) => ({ type: 'ack', notification_id: id })));
  expect(noted(now, '배지')).toHaveLength(3);
  expect(isShown()).toBe(false);
  expect(document.activeElement?.id).toBe('behind');
});

test('바깥을 누르거나 Esc 를 눌러도 닫히지 않는다', async () => {
  const now = await same(async (player) => {
    player.alert.show(first);
    await player.click(WINDOW);
    await player.click('.foms-urgent-alert__box');
    player.press('body', 'Escape');
  });
  expect(isShown()).toBe(true);
  expect(noted(now, '뒤 화면이 받음')).toEqual([]);
});

test.each<[string, () => Response | Promise<Response>, boolean]>([
  ['지워진 알림', answer({ success: false }, 404), false],
  ['글이 아닌 404', () => new Response('<html>', { status: 404 }), false],
  ['까닭이 있는 거절', answer({ success: false, error: '권한이 없습니다' }, 403), true],
  ['까닭이 message 에 있는 거절', answer({ success: false, message: '잠시 뒤에' }, 500), true],
  ['까닭 없는 거절', answer({ success: false }, 500), true],
  ['빈 답', answer(null), true],
  ['깨진 답', () => new Response('<html>', { status: 502 }), true],
  ['끊김', cut, true],
])('확인에 온 답대로 닫거나 오류 글을 보인다: %s', async (_, reply, stays) => {
  const shown: boolean[] = [];
  await same(async (player) => {
    player.alert.show(first);
    await player.confirm(reply);
    shown.push(isShown());
    if (isShown()) await player.confirm(done);
  });
  expect(shown).toEqual([stays, stays]);
  expect(isShown()).toBe(false);
});

test('확인을 보내는 동안은 다시 눌러도 한 번만 보내고, 뒤에 하나가 더 와도 풀리지 않는다', async () => {
  const now = await same(async (player) => {
    let finish = (_: Response): void => undefined;
    player.alert.show(first);
    await player.confirm(() => new Promise((resolve) => { finish = resolve; }));
    player.alert.show(second);
    player.note('하나 더 옴');
    await player.click('.foms-urgent-alert__btn');
    await player.click(OPEN);
    finish(new Response('{"success":true}'));
    await player.settle('답이 옴');
  });
  expect(noted(now, '보냄').filter((line) => String(line[1]).endsWith('/ack'))).toHaveLength(1);
  expect(titleNow()).toBe('둘째');
});

test('보내는 사이 다른 탭이 먼저 확인하면 다음 알림을 닫지 않는다', async () => {
  await same(async (player) => {
    let finish = (_: Response): void => undefined;
    player.alert.show(first);
    player.alert.show(second);
    await player.confirm(() => new Promise((resolve) => { finish = resolve; }));
    player.channels[0]!.onmessage!({ data: { type: 'ack', notification_id: 7 } });
    finish(new Response('{"success":true}'));
    await player.settle('답이 옴');
  });
  expect(titleNow()).toBe('둘째');
});

test('번호 없는 경고는 요청 없이 닫는다', async () => {
  const now = await same(async (player) => {
    player.alert.show({ title: '하나' });
    player.alert.show({ title: '둘' });
    await player.click('.foms-urgent-alert__btn');
    await player.click('.foms-urgent-alert__btn');
  });
  expect(noted(now, '보냄')).toHaveLength(1);
  expect(isShown()).toBe(false);
});

test('주문 열기는 확인을 남긴 뒤에 옮겨 가고, 거절되면 옮겨 가지 않는다', async () => {
  const now = await same(async (player) => {
    player.alert.show({ ...first, notification_id: 'a/b' });
    player.answers.push(answer({ success: false }, 500), done);
    await player.click(OPEN);
    player.note('거절됨');
    await player.click(OPEN);
  });
  expect(noted(now, '옮겨 감')).toEqual([['옮겨 감', '/erp/notifications/a%2Fb/open']]);
  const order = now.log.map((line) => (line as unknown[])[0]);
  expect(order.indexOf('거절됨')).toBeLessThan(order.indexOf('옮겨 감'));
});

test.each<[string, (page: Record<string, any>, player: Player) => void]>([
  ['보내기 도우미', (window_, player) => { window_.FOMSNotificationWrite = { fetch: (url: string, init: RequestInit) => { player.log.push(['도우미가 보냄']); return player.fetch(url, init); } }; }],
  ['도우미 없이 토큰만', (window_) => { window_.fomsCsrfToken = () => '토큰'; }],
  ['배지 없음', (window_) => { delete window_.FOMSNotificationBadge; }],
])('확인 요청을 똑같이 보낸다: %s', async (_, before) => {
  const now = await same(async (player) => { player.alert.show(first); await player.confirm(done); }, before);
  expect(noted(now, '보냄')[1]![1]).toBe('/erp/api/notifications/7/ack');
  expect(isShown()).toBe(false);
});

test('다른 탭에서 확인하면 여기서도 닫히고 나중에 와도 뜨지 않는다', async () => {
  await same((player) => {
    const tell = player.channels[0]!.onmessage!;
    player.alert.show(first);
    for (const data of [null, 'x', { type: 'other', notification_id: 7 }, { type: 'ack' }]) tell({ data });
    player.note('상관없는 말');
    expect(isShown()).toBe(true);
    tell({ data: { type: 'ack', notification_id: '7' } });
    tell({ data: { type: 'ack', notification_id: 8 } });
    player.note(`확인됨 ${player.alert.show(second)}`);
  });
  expect(isShown()).toBe(false);
});

test.each<[string, unknown]>([
  ['통로가 없음', undefined],
  ['통로를 못 엶', function refuse() { throw new Error('막힘'); }],
  ['통로로 못 보냄', function broken() { return { postMessage() { throw new Error('닫힘'); } }; }],
])('탭 사이 통로가 말썽이어도 확인은 된다: %s', async (_, channel) => {
  await same(async (player) => { player.alert.show(first); await player.confirm(done); }, (window_) => { window_.BroadcastChannel = channel; });
  expect(isShown()).toBe(false);
});

test('dismiss 는 줄에서 빼고, handle 과 옛 이름은 급한 것만 띄운다', async () => {
  await same((player) => {
    const { alert } = player;
    player.log.push([null, undefined, 'x', { ...first, urgent: false }, { ...first, urgent: 1 }].map((item) => alert.handle(item)));
    player.log.push([null, undefined, 'x', 0].map((item) => alert.show(item)));
    expect(isShown()).toBe(false);
    player.log.push([alert.handle(first), alert.handle(first), page.triggerUrgentBriefingAlert({ title: '옛 이름' }), page.triggerUrgentBriefingAlert()]);
    player.note('셋이 줄 섬');
    for (const id of [null, undefined, '', 99, 7]) { alert.dismiss(id); player.note(`뺌 ${id}`); }
  });
  expect(titleNow()).toBe('옛 이름');
});

test('놓친 알림은 30초에 한 번만 받아 오고, 소켓이 붙으면 바로 받는다', async () => {
  const now = await same(async (player) => {
    const ask = async (reason?: string): Promise<void> => { player.log.push(['돌려준 값', player.alert.resync(reason)]); await player.settle(`받음 ${reason}`); };
    await ask('visible');
    player.answers.push(none, none, none);
    await player.wait(29_999);
    await ask('visible');
    await player.wait(1);
    await ask();
    await ask('socket-connect');
    await ask('sw-click');
    let finish = (_: Response): void => undefined;
    player.answers.push(() => new Promise((resolve) => { finish = resolve; }));
    await ask('socket-connect');
    await ask('sw-click');
    finish(new Response('{}'));
    await player.settle('늦은 답');
  });
  expect(noted(now, '보냄')).toHaveLength(5);
});

test.each<[string, () => Response | Promise<Response>, unknown]>([
  ['둘', waiting(first, null, 'x', { ...second, urgent: false }), first.title],
  ['거절', answer({ success: false, data: { items: [first] } }), undefined],
  ['목록이 아님', answer({ success: true, data: { items: 'x' } }), undefined],
  ['data 없음', answer({ success: true }), undefined],
  ['빈 답', answer(null), undefined],
  ['깨진 답', () => new Response('<html>'), undefined],
  ['끊김', cut, undefined],
])('들어오자마자 받아 온 것을 띄운다: %s', async (_, reply, title) => {
  await same(async (player) => {
    player.answers.push(none);
    await player.wait(30_000);
    player.alert.resync('visible');
    await player.settle('다시 받음');
  }, (window_, player) => { window_.FOMS_DEBUG = true; player.answers.splice(0, 1, reply); });
  expect(titleNow()).toBe(title);
});

test('문서를 읽는 중이면 다 읽은 뒤에 받고, 화면이 다시 보이면 또 받는다', async () => {
  let loading = 'loading';
  let visible = 'hidden';
  const now = await same(async (player) => {
    expect(noted(player, '보냄')).toEqual([]);
    loading = 'complete';
    for (let i = 0; i < 2; i += 1) document.dispatchEvent(new Event('DOMContentLoaded'));
    await player.settle('다 읽음');
    player.answers.push(none);
    await player.wait(30_000);
    document.dispatchEvent(new Event('visibilitychange'));
    await player.settle('가려짐');
    visible = 'visible';
    document.dispatchEvent(new Event('visibilitychange'));
    await player.settle('보임');
    loading = 'loading';
    visible = 'hidden';
  }, () => {
    Object.defineProperty(document, 'readyState', { get: () => loading, configurable: true });
    Object.defineProperty(document, 'visibilityState', { get: () => visible, configurable: true });
  });
  delete (document as any).readyState;
  delete (document as any).visibilityState;
  expect(noted(now, '보냄')).toHaveLength(2);
});

test('기기 알림을 누르면 그 알림이 맨 앞에 오고, 없으면 받아 온다', async () => {
  const titles: unknown[] = [];
  const now = await same(async (player) => {
    const tell = async (data: unknown): Promise<void> => {
      player.worker.dispatchEvent(new MessageEvent('message', { data }));
      await player.settle('서비스 워커가 알림');
      titles.push(titleNow());
    };
    for (const item of [first, second, third]) player.alert.show(item);
    await tell(null);
    await tell({ type: 'other', notification_id: 9 });
    await tell({ type: 'foms-urgent-open', notification_id: 9 });
    await tell({ type: 'foms-urgent-open', notification_id: '9' });
    player.answers.push(none, none);
    await tell({ type: 'foms-urgent-open', notification_id: 50 });
    player.alert.openFromPush();
    await player.settle('번호 없이');
    await player.confirm(done);
  });
  expect(titles.slice(5)).toEqual([first.title, first.title, '셋째', '셋째', '셋째']);
  expect(titleNow()).toBe(first.title);
  expect(noted(now, '보냄')).toHaveLength(4);
});

test.each<[string, unknown]>([
  ['서비스 워커가 없음', undefined],
  ['들을 수 없음', {}],
  ['듣다가 오류', { addEventListener() { throw new Error('막힘'); } }],
])('서비스 워커가 없어도 움직인다: %s', async (_, worker) => {
  await same((player) => { player.alert.show(first); }, () => {
    Object.defineProperty(navigator, 'serviceWorker', { value: worker, configurable: true });
  });
  expect(isShown()).toBe(true);
});

test('소켓에는 한 번만 걸고, 온 것 가운데 급한 것만 띄운다', async () => {
  const now = await same(async (player) => {
    const heard: [string, (data?: unknown) => void][] = [];
    const socket = { on: (name: string, listener: () => void) => { heard.push([name, listener]); } };
    for (const each of [null, {}, socket, socket]) player.alert.bindSocket(each);
    player.log.push(heard.map(([name]) => name));
    player.answers.push(waiting(second));
    heard[0]![1]({ ...third, urgent: false });
    heard[0]![1](first);
    player.note('소켓으로 옴');
    heard[1]![1]();
    await player.settle('소켓이 붙음');
  });
  expect(now.log).toContainEqual(['erp_notification', 'connect']);
  expect(document.querySelector('.foms-urgent-alert__count')!.textContent).toBe('긴급 2건 중 1');
});

test('창이 떠 있는 동안 키는 뒤 화면으로 가지 않고 Tab 은 창 안에서 돈다', async () => {
  const stops: string[] = [];
  const now = await same(async (player) => {
    player.press('#behind', 'a');
    for (const item of [first, second]) {
      player.alert.show(item);
      for (const type of ['keydown', 'keypress', 'keyup']) for (const key of ['a', 'Escape', 'Tab', 'Enter']) player.press('#behind', key, type);
      for (const from of ['.foms-urgent-alert__btn', OPEN, SOUND]) {
        for (const key of ['Enter', ' ', 'Spacebar', 'x', 'Tab']) {
          player.press(from, key);
          if (key === 'Tab') stops.push(document.activeElement!.className);
        }
      }
      document.getElementById('behind')!.focus();
      player.note('초점이 밖으로');
      await player.confirm(done);
    }
    player.press('#behind', 'a');
  });
  expect(noted(now, '뒤 화면이 받음').filter((line) => line[1] === 'keydown')).toHaveLength(2);
  const [ok, open, sound] = ['btn', 'btn foms-urgent-alert__open', 'sound'].map((name) => `foms-urgent-alert__${name}`);
  expect(stops.slice(6)).toEqual([open, sound, ok, sound, ok, ok]);
});

test('확인을 보내는 동안 누른 키는 막기만 한다', async () => {
  await same(async (player) => {
    player.alert.show(first);
    await player.confirm(() => new Promise(() => undefined));
    document.querySelector<HTMLElement>(SOUND)!.focus();
    player.press(SOUND, 'x');
  });
  expect(document.activeElement?.className).toBe('foms-urgent-alert__sound');
});

test('먼저 떠 있던 단추가 사라졌어도 닫힌다', async () => {
  await same(async (player) => {
    document.getElementById('behind')!.focus();
    player.alert.show(first);
    document.getElementById('behind')!.remove();
    await player.confirm(done);
  });
  expect(isShown()).toBe(false);
});

test('소리는 다른 스크립트가 걸어 둔 것이 있으면 그것을 쓴다', async () => {
  const now = await same(async (player) => {
    player.alert.show(first);
    await player.click(SOUND);
    await player.confirm(done);
  }, (window_, player) => {
    const tell = (name: string) => (...values: unknown[]) => { player.log.push(['소리', name, ...values]); };
    window_.FOMSUrgentSound = { start: tell('start'), stop: tell('stop'), test: tell('test'), state: () => '남의 것' };
  });
  expect(noted(now, '소리').map((line) => line[1])).toEqual(['start', 'test', 'stop', 'stop']);
});

test.each([[loadOld, loadNew], [loadNew, loadOld]])('옛것과 새것이 한 문서에 겹쳐 실려도 한 번만 듣는다', async (before, after) => {
  const now = await same((player) => {
    expect(player.channels).toHaveLength(1);
    expect(noted(player, '보냄')).toHaveLength(1);
  });
  const both = await play(async () => {
    const kept = [page.FOMSUrgentAlert, page.FOMSUrgentKeyTrap, page.FOMSUrgentSound, page.triggerUrgentBriefingAlert];
    await after();
    expect([page.FOMSUrgentAlert, page.FOMSUrgentKeyTrap, page.FOMSUrgentSound, page.triggerUrgentBriefingAlert]).toEqual(kept);
  }, before);
  expect(both.log).toEqual(now.log);
});

test('밖에 내놓은 이름과 함수가 옛것과 같다', async () => {
  const now = await same((player) => {
    player.log.push(['FOMSUrgentAlert', 'FOMSUrgentKeyTrap', 'FOMSUrgentSound'].map((name) => Object.keys(page[name]).sort()));
    player.log.push(typeof page.triggerUrgentBriefingAlert);
  });
  expect(now.log).toContainEqual([['bindSocket', 'dismiss', 'handle', 'openFromPush', 'resync', 'show'], ['create'],
    ['kind', 'plan', 'play', 'start', 'state', 'stop', 'sync', 'test', 'toggle']]);
});

test.each(['401', '로그인 화면으로 넘어감'])('로그인이 풀렸으면 말하고 화면을 새로 읽는다: %s', async (how) => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
  await same(async (player) => {
    player.alert.show(first);
    await player.confirm(() => {
      const reply = new Response('<html>로그인</html>', { status: how === '401' ? 401 : 200 });
      if (how !== '401') Object.defineProperty(reply, 'redirected', { value: true });
      return reply;
    });
    expect(document.body.textContent).toContain('로그인이 풀렸습니다. 다시 로그인해 주세요.');
  });
  expect(reload).toHaveBeenCalledTimes(2);
  reload.mockRestore();
});
