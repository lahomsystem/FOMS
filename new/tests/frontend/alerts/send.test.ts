/** 알림 보내기 화면: 옛 스크립트와 같은 요청을 보내고 같은 글을 보이는지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { SEND, answer, page, same, type Player } from './send_bell_support';

const SEND_URL = '/erp/api/notifications/send';
const USERS_URL = '/admin/api/users';
const STATUS_URL = '/erp/api/notifications/push/subscriptions-status?team=SALES';
const USERS = answer({ success: true, users: [
  { id: 1, name: '홍길동', team: 'SALES', role: 'STAFF' }, { id: 2, name: '김철수', team: null, role: 'ADMIN' },
  { id: 3, name: '<b>이영희</b>', team: 'CS', role: 'ADMIN' },
] });

const value = (id: string, text: string): void => { need<HTMLInputElement>(document, `#${id}`).value = text; };
const submit = (player: Player): Promise<void> => player.fire('#notifSendForm', new Event('submit', { bubbles: true, cancelable: true }));
const result = (): HTMLElement => need(document, '#send-result');
const sent = (player: Player): unknown[] => player.noted('적는 요청').map(([, init]) => JSON.parse((init as { body: string }).body));

async function pick(player: Player, id: string): Promise<void> {
  need<HTMLInputElement>(document, `#${id}`).checked = true;
  await player.fire(`#${id}`, new Event('change', { bubbles: true }));
}

const choose = (at: number): void => { need<HTMLSelectElement>(document, '#noti-users').options[at]!.selected = true; };

describe('보내기', () => {
  it('모두에게 보내면 적은 것을 비우고 서버가 준 글을 보인다', async () => {
    const player = await same(SEND, async (p) => {
      value('noti-title', ' 제목 ');
      value('noti-message', ' 내용 ');
      need<HTMLInputElement>(document, '#noti-urgent').checked = true;
      p.reply(SEND_URL, answer({ success: true, message: '3명에게 <보냄> "끝" \'예\'' }));
      await submit(p);
    });
    expect(sent(player)).toEqual([{ title: '제목', message: '내용', is_urgent: true, target_type: 'ALL', target_team: null, target_user_ids: null }]);
    expect(result().className).toBe('mt-3 alert alert-success');
    expect(result().textContent).toContain('3명에게 <보냄>');
    expect(need<HTMLInputElement>(document, '#noti-title').value).toBe('');
  });

  it.each([
    ['제목', 'tt-all', '', '제목을 입력해주세요.'],
    ['팀', 'tt-team', '제목', '팀을 선택해주세요.'],
    ['받을 사람', 'tt-user', '제목', '사용자를 선택해주세요.'],
  ])('보낼 때 빠진 것을 알리고 보내지 않는다: %s', async (_what, target, title, words) => {
    const player = await same(SEND, async (p) => {
      value('noti-title', title);
      await pick(p, target);
      await submit(p);
    });
    expect(player.noted('경고 창')).toEqual([[words]]);
    expect(sent(player)).toEqual([]);
  });

  it('대상을 바꿔도 앞서 고른 팀과 사람이 함께 실린다', async () => {
    const player = await same(SEND, async (p) => {
      p.reply(USERS_URL, USERS).reply(SEND_URL, answer({ success: true, message: '보냄' }));
      value('noti-title', '제목');
      await pick(p, 'tt-team');
      value('noti-team', 'SALES');
      await pick(p, 'tt-user');
      choose(0);
      choose(2);
      await pick(p, 'tt-all');
      await submit(p);
    });
    expect(sent(player)).toMatchObject([{ target_type: 'ALL', target_team: 'SALES', target_user_ids: [1, 3] }]);
  });

  it('서버가 거절하거나 답이 이상하거나 연결이 끊기면 까닭을 보이고 단추를 되돌린다', async () => {
    const player = await same(SEND, async (p) => {
      value('noti-title', '제목');
      p.reply(SEND_URL, answer({ success: false, message: '권한 <없음>' }, 403), answer({ success: false }), answer(null), () => new Response('아님'));
      for (let i = 0; i < 5; i += 1) await submit(p);
    });
    expect(player.noted('적는 요청')).toHaveLength(5);
    expect(result().textContent).toBe('발송 중 오류가 발생했습니다.');
    expect(need<HTMLButtonElement>(document, '#send-btn').disabled).toBe(false);
  });
});

describe('받을 사람 목록', () => {
  it('한 번 받으면 다시 묻지 않는다', async () => {
    const player = await same(SEND, async (p) => {
      p.reply(USERS_URL, USERS);
      for (const id of ['tt-user', 'tt-all', 'tt-user']) await pick(p, id);
    });
    expect(player.noted('요청').filter(([url]) => url === USERS_URL)).toHaveLength(1);
    expect([...need<HTMLSelectElement>(document, '#noti-users').options].map((o) => o.textContent))
      .toEqual(['홍길동 (SALES)', '김철수 [관리자]', '<b>이영희</b> (CS) [관리자]']);
  });

  it('못 받으면 다시 고를 때 또 묻는다', async () => {
    const player = await same(SEND, async (p) => {
      p.reply(USERS_URL, answer({ success: false }), answer({ success: true }), USERS);
      for (let i = 0; i < 4; i += 1) await pick(p, 'tt-user');
    });
    expect(player.noted('요청').filter(([url]) => url === USERS_URL)).toHaveLength(3);
  });
});

describe('휴대폰 알림 표', () => {
  const rows = [
    { name: '홍길동', username: 'hong', team: 'SALES', active_subscriptions: 2, platform: '<b>', permission_state: 'granted', last_seen_at: '2026-12-16', last_push_at: null },
    { name: '김철수', username: '', active_subscriptions: 0 },
  ];

  it('직원마다 한 줄씩 그리고, 못 받는 사람은 색으로 알린다', async () => {
    await same(SEND, () => undefined, (p) => { p.reply(STATUS_URL, answer({ success: true, data: { rows } })); });
    const lines = [...document.querySelectorAll('[data-push-status-table] tbody tr')];
    expect(lines.map((line) => line.className)).toEqual(['', 'table-warning']);
    expect([...lines[1]!.children].map((cell) => cell.textContent)).toEqual(['김철수', '-', '-', '0', '-', '-', '-', '-']);
  });

  it('새로고침을 누르면 다시 받고, 없거나 못 받으면 글로 알린다', async () => {
    const player = await same(SEND, async (p) => {
      p.reply(STATUS_URL, answer({ success: true, data: { rows } }), answer({ success: true, data: {} }), answer({ success: false, error: '막힘' }), answer({ success: true }, 500), answer(null));
      for (let i = 0; i < 6; i += 1) await p.click('[data-push-status-reload] i');
      await p.click('#noti-title');
    });
    expect(player.noted('오류 기록')).toHaveLength(5);
    expect(need(document, '[data-push-status-message]').textContent).toBe('구독 상태를 불러오지 못했습니다.');
  });

  it('이미 켜진 문서에서는 표를 또 켜지 않는다', async () => {
    const player = await same(SEND, (p) => p.click('[data-push-status-reload]'), () => { page.__FOMS_PUSH_STATUS_TABLE_BOUND = true; });
    expect(player.noted('요청')).toEqual([]);
  });
});
