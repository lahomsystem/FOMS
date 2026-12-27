/** PC 종: 옛 스크립트와 같은 목록을 그리고, 누르면 같은 요청을 보내고 같은 곳으로 가는지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { PC_BELL, answer, page, same, type Player } from './send_bell_support';

const LIST = '/erp/api/notifications?limit=20';
const READ_ALL = '/erp/api/notifications/read-all';
const list = (...notifications: unknown[]) => answer({ success: true, notifications });
const NOTICE = { id: 7, order_id: 31, notification_type: 'AS"<', title: '<b>제목</b>', message: "글 '하나'", created_at: '2026-12-16 13:59:30', is_read: false };
const times = (): (string | null)[] => [...document.querySelectorAll('.notification-item__time')].map((el) => el.textContent);
const item = '.notification-item__title';
const listText = (): string | null => need(document, '#notification-list').textContent;

const open = (player: Player): Promise<void> => player.call('toggleNotificationPanel');

describe('목록', () => {
  it('알림마다 제목 · 글 · 때 · 받는 곳을 그린다', async () => {
    await same(PC_BELL, async (p) => {
      p.reply(LIST, list(
        { ...NOTICE, target_manager_name: '홍길동', target_team: 'CS', deep_link_url: '/erp/orders/31?a=1&b=2' },
        { id: 8, title: null, message: null, created_at: null, is_read: true, target_team: 'SALES' },
        { ...NOTICE, order_id: 0, created_at: '2026-12-16T13:59:00' }, { ...NOTICE, created_at: '2026-12-16 13:00:00' },
        { ...NOTICE, created_at: '2026-12-15 14:00:00' }, { ...NOTICE, created_at: '2026-12-09 14:00:00' },
        { ...NOTICE, created_at: '2026-12-09 14:00:01' },
      ));
      await open(p);
    });
    expect(times()).toEqual(['방금', '', '1분 전', '1시간 전', '1일 전', '2026-12-09', '6일 전']);
    expect([...document.querySelectorAll('.notification-item__target')].slice(0, 3).map((el) => el.textContent)).toEqual(['담당: 홍길동', '팀: SALES', '']);
  });

  it('비었거나 받지 못하면 그에 맞는 글을 보이거나 그대로 둔다', async () => {
    const player = await same(PC_BELL, async (p) => {
      p.reply(LIST, list(), answer({ success: false }), answer({}, 429), answer({}, 500), () => new Response('<html>', { headers: { 'content-type': 'text/html' } }), answer(null));
      for (let i = 0; i < 7; i += 1) await p.call('loadNotifications');
    });
    expect(player.noted('loadNotifications')).toHaveLength(7);
    expect(player.noted('오류 기록')).toHaveLength(2);
    expect(listText()).toBe('알림을 불러올 수 없습니다.');
  });

  it('목록 자리가 없는 화면에서는 받았을 때만 기록을 남긴다', async () => {
    const player = await same(PC_BELL, async (p) => {
      need(document, '#notification-list').remove();
      p.reply(LIST, list(NOTICE), answer({}, 429), () => new Response('아님'));
      for (let i = 0; i < 3; i += 1) await p.call('loadNotifications');
    });
    expect(player.noted('오류 기록')).toEqual([['Load notifications error:', 'TypeError']]);
  });
});

describe('열고 닫기', () => {
  it('열 때만 목록을 받고, 바깥을 누르면 닫힌다', async () => {
    const player = await same(PC_BELL, async (p) => {
      p.reply(LIST, list(NOTICE));
      await p.click('#outside');
      await open(p);
      await p.click('#inside');
      await p.click('#bell-icon');
      await p.click('#outside');
    });
    expect(player.noted('요청')).toHaveLength(1);
    expect(page.notificationPanelOpen).toBe(false);
    expect(need(document, '#notification-panel').style.display).toBe('none');
  });

  it('종 단추나 목록이 없는 화면에서도 멈추지 않는다', async () => {
    await same(PC_BELL, async (p) => {
      await open(p);
      need(document, '#notification-btn').remove();
      await p.click('#outside');
      await open(p);
      need(document, '#notification-panel').remove();
      await p.click('#outside');
    });
    expect(page.notificationPanelOpen).toBe(true);
  });

  it('다른 화면이 같은 이름을 나중에 걸면 그쪽을 부른다', async () => {
    const player = await same(PC_BELL, async (p) => {
      p.reply(LIST, list(NOTICE));
      await open(p);
      page.handleNotificationClick = (...words: unknown[]) => { p.log.push(['나중 것이 받음', ...words]); };
      page.toggleNotificationPanel = () => { p.log.push(['나중 것이 닫음']); };
      await p.click(item);
      await p.click('#outside');
    });
    expect(player.noted('나중 것이 받음')).toEqual([[7, '']]);
    expect(player.noted('나중 것이 닫음')).toHaveLength(1);
    expect(player.noted('적는 요청')).toEqual([]);
  });
});

describe('읽음', () => {
  it('알림을 누르면 읽음을 남기고 서버가 정한 곳이나 여는 주소로 간다', async () => {
    const player = await same(PC_BELL, async (p) => {
      p.reply('/erp/api/notifications/7/read', answer({}), answer({}, 500));
      for (const deep_link_url of ['/erp/orders/31?a=1&b=2', null]) {
        p.reply(LIST, list({ ...NOTICE, deep_link_url }));
        await p.call('loadNotifications');
        await p.click(item);
      }
      await p.click(item);
    });
    expect(player.noted('옮겨 감').flat()).toEqual(['/erp/orders/31?a=1&b=2', '/erp/notifications/7/open']);
    expect(player.noted('배지 다시 묻기')).toEqual(Array(2).fill([{ force: true, reason: 'erp-dashboard' }]));
    expect(player.noted('오류 기록')).toHaveLength(1);
  });

  it('모두 읽음은 잘됐을 때만 배지와 목록을 다시 받는다', async () => {
    const player = await same(PC_BELL, async (p) => {
      p.reply(READ_ALL, answer({ success: true }), answer({ success: false })).reply(LIST, list());
      for (let i = 0; i < 3; i += 1) await p.call('markAllNotificationsRead');
    });
    expect(player.noted('배지 다시 묻기')).toHaveLength(1);
    expect(player.noted('요청')).toHaveLength(1);
  });
});

describe('배지', () => {
  it('문서를 다 읽으면 안 읽은 수를 듣고, 99 가 넘으면 99+ 로 보인다', async () => {
    const player = await same(PC_BELL, async (p) => {
      document.dispatchEvent(new Event('DOMContentLoaded'));
      for (const count of [3, 99, 100, 0]) { p.badgeListener(count); p.note(`${count}개`); }
      await p.call('loadNotificationBadge');
      need(document, '#notification-badge').remove();
      p.badgeListener(5);
    });
    expect(player.noted('배지 구독')).toEqual([['erp-dashboard-page-badge']]);
    expect(player.noted('배지 되풀이 묻기')).toHaveLength(1);
    expect(player.noted('배지 다시 묻기')).toEqual([[{ force: false, reason: 'erp-dashboard' }]]);
  });

  it('배지 도우미가 없으면 아무 일도 하지 않는다', async () => {
    const player = await same(PC_BELL, async (p) => {
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await p.call('loadNotificationBadge', true);
    }, () => { delete page.FOMSNotificationBadge; });
    expect(player.noted('배지 구독')).toEqual([]);
  });
});
