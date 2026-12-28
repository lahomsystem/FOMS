/** 읽지 않은 알림 수와, 옛 화면이 이름으로 부르는 것들이 옛것과 똑같은지 본다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page as notJson, startServer, type Reply, type Server } from '../support/server';
import { type Player, type Script, clear, page, put, same, tailPair, useFakeClock } from './tail_player';

const BADGE = 'GET /erp/api/notifications/badge';

beforeEach(useFakeClock);
afterEach(() => { clear(); vi.useRealTimers(); });

function answer(reply: Reply): Server {
  const server = startServer();
  server.on(BADGE, reply);
  return server;
}

const drawBell: Script = () => {
  document.body.innerHTML = '<button><i id="global-notification-icon"></i><span id="global-notification-badge" hidden></span></button>';
};
const signedOut: Script = (player) => { player.user.signedIn = false; };

function look(player: Player, when: string): void {
  const badge = need(document, '#global-notification-badge');
  const icon = need(document, '#global-notification-icon');
  player.note(when, badge.textContent, badge.style.display, badge.hidden, icon.className, icon.style.color);
}

const listen = (player: Player, key: string): (() => void) => page.FOMSNotificationBadge.subscribe(key, (count: number) => { player.note(key, count); });

describe('알림 수', () => {
  it.each([[0], [1], [99], [100], ['7'], [-3], [null], ['글']])('종에 숫자를 보여 준다 — %s', async (count) => {
    answer(() => json({ count }));
    await same(tailPair, drawBell, async (player) => {
      player.ready();
      look(player, '묻기 전');
      await player.pass();
      look(player, '물은 뒤');
      player.note('수', page.FOMSNotificationBadge.getCount());
    });
  });

  it('숫자가 다시 0 이 되면 종을 끈다', async () => {
    let count = 120;
    answer(() => json({ count }));
    const log = await same(tailPair, (player) => { count = 120; drawBell(player); }, async (player) => {
      player.ready();
      await player.pass();
      look(player, '많음');
      count = 0;
      await page.loadGlobalNotificationBadge(true);
      look(player, '없음');
    });
    expect(log[0]).toEqual(['많음', '99+', 'block', false, 'bell-active', '#6c757d']);
    expect(log[1]).toEqual(['없음', '99+', 'none', true, '', '#6c757d']);
  });

  it('60초마다 묻고, 두 번 켜도 한 번만 묻는다', async () => {
    const server = answer(() => json({ count: 2 }));
    await same(tailPair, drawBell, async (player) => {
      const before = server.requests.length;
      player.ready();
      page.FOMSNotificationBadge.startPolling();
      await player.pass(59999);
      player.note('물은 수', server.requests.length - before);
      await player.pass(1);
      player.note('물은 수', server.requests.length - before);
      await player.pass(120000);
      expect(server.requests.length - before).toBe(4);
    });
  });

  it('5초 안에는 다시 묻지 않고 아는 수를 알려 준다', async () => {
    const server = answer(() => json({ count: 3 }));
    await same(tailPair, () => undefined, async (player) => {
      const before = server.requests.length;
      const asked = async (when: string, act: () => unknown): Promise<void> => {
        player.note(when, await act(), server.requests.length - before);
      };
      listen(player, '듣는 화면');
      await asked('처음', () => page.FOMSNotificationBadge.refresh());
      await player.pass(4999);
      await asked('5초 전', () => page.FOMSNotificationBadge.refresh({}));
      await asked('꼭 묻기', () => page.loadGlobalNotificationBadge(true));
      await player.pass(5000);
      await asked('5초 뒤', () => page.loadGlobalNotificationBadge());
      expect(server.requests.length - before).toBe(3);
    });
  });

  it('한꺼번에 하나만 묻는다', async () => {
    let late = delayed();
    const server = answer(() => late.reply);
    await same(tailPair, () => { late = delayed(); }, async (player) => {
      const before = server.requests.length;
      const both = Promise.all([page.FOMSNotificationBadge.refresh(), page.FOMSNotificationBadge.refresh({ force: true })]);
      await player.pass();
      expect(server.requests.length - before).toBe(1);
      late.send(json({ count: 5 }));
      player.note('답', await both);
      await page.FOMSNotificationBadge.refresh({ force: true });
      expect(server.requests.length - before).toBe(2);
    });
  });

  it.each<[string, Reply]>([
    ['서버 오류', () => json({ count: 9 }, 500)],
    ['로그인 화면', () => notJson(200)],
    ['인터넷 끊김', () => cut],
  ])('못 받으면 앞 숫자를 그대로 두고 바로 다시 물을 수 있다 — %s', async (_name, reply) => {
    const server = startServer();
    const log = await same(tailPair, () => { server.on(BADGE, () => json({ count: 4 })); }, async (player) => {
      listen(player, '듣는 화면');
      await page.FOMSNotificationBadge.refresh();
      server.on(BADGE, reply);
      player.note('답', await page.FOMSNotificationBadge.refresh({ force: true }));
      await player.pass(5000);
      server.on(BADGE, () => json({ count: 6 }));
      player.note('답', await page.FOMSNotificationBadge.refresh());
    });
    expect(log.filter(([word]) => word === '답')).toEqual([['답', 4], ['답', 6]]);
    expect(log.filter(([word]) => word === '듣는 화면')).toEqual([['듣는 화면', 0], ['듣는 화면', 4], ['듣는 화면', 6]]);
  });

  it('듣겠다고 하면 바로 알려 주고, 같은 이름은 나중 것만 남는다', async () => {
    answer(() => json({ count: 8 }));
    const log = await same(tailPair, () => undefined, async (player) => {
      const { subscribe, refresh } = page.FOMSNotificationBadge;
      subscribe('가', () => { player.note('먼저 건 것'); });
      const stop = listen(player, '가');
      listen(player, '나');
      let calls = 0;
      subscribe('고장', () => { calls += 1; if (calls > 1) throw new Error('고장'); });
      listen(player, '다');
      player.note(typeof subscribe('', () => { player.note('이름 없음'); })(), typeof subscribe('라', '함수 아님')());
      await refresh();
      stop();
      await refresh({ force: true });
    });
    expect(log.filter(([word]) => word === '먼저 건 것')).toHaveLength(1);
    expect(log.filter(([word]) => word === '가')).toEqual([['가', 0], ['가', 8]]);
    expect(log.filter(([word]) => word === '오류')).toHaveLength(2);
  });

  it('로그인하지 않았으면 묻지 않는다', async () => {
    const server = answer(() => json({ count: 8 }));
    await same(tailPair, signedOut, async (player) => {
      listen(player, '듣는 화면');
      player.ready();
      page.FOMSNotificationBadge.startPolling();
      player.note('답', await page.FOMSNotificationBadge.refresh({ force: true }));
      await player.pass(60000);
    });
    expect(server.requests).toEqual([]);
  });

  it('먼저 걸린 것이 있으면 그것을 쓴다', async () => {
    const log = await same(tailPair, (player) => {
      put(window, 'FOMSNotificationBadge', {
        subscribe: (key: string) => { player.note('들음', key); },
        startPolling: () => { player.note('켬'); },
        refresh: (options: { force: boolean }) => { player.note('물음', options.force); return 11; },
      });
    }, async (player) => {
      player.ready();
      player.note('답', await page.loadGlobalNotificationBadge('1'));
    });
    expect(log.slice(0, 4)).toEqual([['들음', 'layout-global-badge'], ['켬'], ['물음', true], ['답', 11]]);
  });
});

describe('옛 화면이 부르는 이름', () => {
  it('알림 창은 단추를 누르거나, 단추가 없으면 바로 연다', async () => {
    const log = await same(tailPair, (player) => {
      signedOut(player);
      put(window, 'bootstrap', { Offcanvas: { getOrCreateInstance: (sheet: Element) => ({ show: () => { player.note('엶', sheet.id); } }) } });
    }, async (player) => {
      await page.loadGlobalNotifications();
      document.body.insertAdjacentHTML('beforeend', '<div id="erp-mobile-notification-sheet"></div>');
      await page.loadGlobalNotifications();
      document.body.insertAdjacentHTML('beforeend', '<button data-foms-notif-open></button>');
      need(document, '[data-foms-notif-open]').addEventListener('click', () => { player.note('누름'); });
      await page.loadGlobalNotifications();
      page.bootstrap = undefined;
      need(document, '[data-foms-notif-open]').remove();
      await page.loadGlobalNotifications();
    });
    expect(log.slice(0, -1)).toEqual([['엶', 'erp-mobile-notification-sheet'], ['누름']]);
  });

  it('내 것만 보기는 그 화면에서만 바꾼다', async () => {
    const log = await same(tailPair, signedOut, (player) => {
      page.toggleGlobalMineOnly();
      put(window, 'FOMS_ERP_MINE_ONLY', { toggle: () => { player.note('바꿈'); } });
      page.toggleGlobalMineOnly();
    });
    expect(log.slice(0, -1)).toEqual([['바꿈']]);
  });

  it('글을 화면에 넣어도 되게 바꾼다', async () => {
    await same(tailPair, signedOut, (player) => {
      player.note(['<a href="x">홍길동 & \'김철수\'</a>', '', null, undefined, 0].map((text) => page.escapeHtml(text)));
      expect(() => page.escapeHtml(5)).toThrow(TypeError);
    });
  });

  it('화면이 먼저 걸어 둔 escapeHtml 은 그대로 둔다', async () => {
    const own = (): string => '화면 것';
    page.escapeHtml = own;
    vi.resetModules();
    await tailPair.now();
    expect(page.escapeHtml).toBe(own);
  });

  it.each([[undefined, 'ADMIN'], ['', 'ADMIN'], ['MANAGER', 'MANAGER']])('역할은 화면이 먼저 적은 값(%s)을 따른다', async (before, role) => {
    const log = await same(tailPair, (player) => {
      Object.assign(player.user, { role: 'ADMIN', signedIn: false });
      if (before !== undefined) put(window, 'MY_ROLE', before);
    }, (player) => { player.note(page.MY_ROLE); });
    expect(log[0]).toEqual([role]);
  });
});
