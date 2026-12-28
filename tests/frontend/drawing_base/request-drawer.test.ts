/** 요청 서랍을 여닫고, 거르고, 그리고, 누르는 일. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import type { Item } from '../../../frontend/drawing_base/request_drawer/item';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import {
  answer, api, BOTH, choose, DISMISS_URL, isOpen, LIST_URL, row, setGlobal, showDrawer, shownIds, useWidth,
} from './drawer-screen';

const as = (id: number, more: Partial<Item> = {}): Item => row(id, { src: 'as', ...more });
const readUrl = (id: number): string => `POST /erp/api/notifications/${id}/read`;
const ok = json({ success: true });
const OPEN = '[data-dwrd-open]';
const OK = '[data-dwrd-dismiss]';

/** 갈래마다 한 줄씩. 글에는 HTML 로 읽히면 안 되는 글자도 넣는다. */
const EVERY: Item[] = [
  row(1, { due: '2026-03-12', order_id: 7, customer: 'CLAUDE-TEST-<가>', unseen: true, text: '폭 "600" & 높이\'', target: '<b>붙박이장</b>' }),
  row(2, { src: 'factory', due: '2026-03-10', order_id: 0, sub: ['ok', '반영 <완료>'], mine: true }),
  row(3, { src: 'partner', due: '2026-03-20', dday: 5, urgent: true, unseen: true, sub: ['note', '단계 바뀜'] }),
  row(4, { src: 'remake', due: '2026-03-01', late: true, status: 'new', unseen: true }),
  row(5, { due: '2026-03-01', late: true, status: 'seen' }),
  row(6, { status: 'done', unseen: true, due: '2026-03-12' }),
  row(7, { status: 'cancel' }),
  row(8, { status: '', src: 'factory', unseen: true }),
  row(9, { src: 'deadline', who: '', at_text: null, sub: ['note', ''], unseen: true }),
  row(10, { due: '2026-03-12', pen: { url: '/p/"1".png', thumb: '/t/1.png', by: '<펜>' } }),
  row(11, { src: 'urgent', urgent: true, pen: { url: '/p/2.png' }, unseen: true }),
  row(12, { src: 'sales', pen: { url: '' }, order_id: 9 }),
  row(13, { due: '2026-03-12', at: '2026-03-02T09:00' }),
  as(21, { visit: '2026-03-14', unseen: true }), as(22, { visit: '2026-03-12' }), as(23), as(24, { status: 'seen', visit: '2026-03-01' }),
  as(25, { status: 'done', as_box: true, sent_at: '2026-03-08' }), as(26, { status: 'done', as_box: true, sent_at: '2026-03-09' }),
  as(27, { status: 'done', sent_at: '2026-03-01' }), as(28, { status: 'done', visit: '2026-03-05' }), as(29, { status: 'new', visit: '틀린 날짜' }),
  as(30, { visit: 'a-b-c' }), as(31, { visit: '2026-03-14', at: '2026-03-04T09:00' }), as(32, { urgent: true, late: true, visit: '2026-03-14' }),
  as(36, { visit: '' }),
  row(41, { src: 'date', status: 'new', title: '시공일 변경', due: '2026-03-20', order_id: 11, text: '8/5 → 8/12', unseen: true }),
  row(42, { src: 'date', status: 'new', title: '시공일 변경', due: '2026-03-11', order_id: 12, mine: true }),
];

describe('칩과 스위치를 어떻게 골라도', () => {
  const views: Record<string, string[]> = {};

  it.each(BOTH)('%s 화면을 모두 적어 둔다', async (name, run) => {
    const { root } = await showDrawer(run, EVERY);
    const seen = [root.innerHTML];
    api().open();
    for (const chip of ['all', 'urgent', 'factory', 'sales', 'partner', 'as', 'remake', 'done']) {
      await press(root, `[data-dwrd-src="${chip}"]`);
      seen.push(root.innerHTML);
      for (const option of ['unseen', 'open', 'mine']) {
        choose(root, option);
        seen.push(root.innerHTML);
        choose(root, option, false);
      }
    }
    views[name] = seen;
    expect(new Set(seen).size).toBeGreaterThan(20);
  });

  it('새 화면은 옛 화면과 글자 하나까지 같다', () => {
    expect(views['옛']).toHaveLength(33);
    expect(views['새']).toEqual(views['옛']);
  });
});

describe.each(BOTH)('%s 요청 서랍 화면', (_, run) => {
  it('닫힌 채로 떠서 탭에 숫자만 적는다', async () => {
    const { root } = await showDrawer(run, EVERY);
    expect(isOpen()).toBe(false);
    expect(textOf(root, '[data-dwrd-cnt]')).toBe('7');
    expect(textOf(root, '[data-dwrd-urg]')).toBe('긴급2');
    expect(textOf(root, '[data-dwrd-sum]')).toBe('안 본 것 7 · 미완료 19');
    expect(need(root, '[data-dwrd-body]').innerHTML).toBe('');
  });

  it('셀 것이 없으면 숫자를 감추고 빈 글을 보인다', async () => {
    const { root } = await showDrawer(run, []);
    await press(root, '[data-dwrd-tab]');
    expect(need(root, '[data-dwrd-cnt]').hidden).toBe(true);
    expect(need(root, '[data-dwrd-urg]').hidden).toBe(true);
    expect(textOf(root, '[data-dwrd-body]')).toBe('볼 요청 · 알림이 없어요.');
  });

  it('탭 · 닫기 · 바깥을 눌러 여닫는다', async () => {
    const { root } = await showDrawer(run, EVERY);
    const tab = need(root, '[data-dwrd-tab]');
    await press(root, '[data-dwrd-tab]');
    expect([isOpen(), tab.getAttribute('aria-expanded'), tab.classList.contains('is-open')]).toEqual([true, 'true', true]);
    await press(root, '[data-dwrd-tab]');
    expect([isOpen(), tab.getAttribute('aria-expanded')]).toEqual([false, 'false']);
    api().open();
    await press(root, '[data-dwrd-close]');
    expect(api().isOpen()).toBe(false);
    api().open();
    await press(document, '#outside');
    expect(isOpen()).toBe(false);
    api().open();
    api().close();
    expect(isOpen()).toBe(false);
  });

  it('칩을 누르며 다시 그려도 서랍이 닫히지 않는다', async () => {
    const { root } = await showDrawer(run, EVERY);
    api().open();
    await press(root, '[data-dwrd-src="factory"]');
    await press(root, '[data-dwrd-src="factory"] i, [data-dwrd-src="partner"] i');
    expect(isOpen()).toBe(true);
  });

  it('누르는 사이에 떨어져 나간 요소는 바깥으로 치지 않는다', async () => {
    await showDrawer(run, EVERY);
    api().open();
    const gone = need(document, '#outside');
    gone.addEventListener('click', () => { gone.remove(); });
    gone.click();
    expect(isOpen()).toBe(true);
  });

  it('긴급 · AS · 시공일 지남 · 시공일별 · 미정 차례로 놓는다', async () => {
    const { root } = await showDrawer(run, [
      row(1), row(2, { due: '2026-03-12' }), row(3, { due: '2026-03-10' }), row(4, { due: '2026-03-01', late: true }),
      as(5), row(6, { urgent: true }), row(7, { due: '2026-03-01', late: true, status: 'seen' }),
    ]);
    api().open();
    expect(shownIds(root)).toEqual([6, 5, 4, 3, 2, 1]);
    expect(textsOf(root, '.dwrd-sec')).toEqual(['시공일 지남', '시공 3/10(화) · 오늘', '시공 3/12(목) · D-2', '시공일 미정']);
    expect(textOf(root, '.dwrd-ub-head')).toBe('⚠ 긴급 1건 — 먼저 봐 주세요');
    expect(textOf(root, '.dwrd-due')).toBe('시공 3/1(일) · 9일 지남');
  });

  it('끝난 요청은 끝남 칩에서만 보인다', async () => {
    const { root } = await showDrawer(run, [row(1), row(2, { status: 'done' }), row(3, { status: 'cancel' }), row(4, { status: '' })]);
    api().open();
    expect(shownIds(root)).toEqual([1]);
    await press(root, '[data-dwrd-src="done"]');
    expect(shownIds(root).sort()).toEqual([2, 3, 4]);
  });

  it('안 본 것만 · 미완료만 · 내 주문만 거른다', async () => {
    const { root } = await showDrawer(run, [row(1, { unseen: true, status: 'seen' }), row(2), row(3, { mine: true, status: 'seen' })]);
    api().open();
    for (const [name, id] of [['unseen', 1], ['open', 2], ['mine', 3]] as const) {
      choose(root, name);
      expect(shownIds(root)).toEqual([id]);
      choose(root, name, false);
    }
    expect(shownIds(root)).toHaveLength(3);
  });

  it('AS 는 미완료 · 확인함 · 완료 차례이고, 방문일이 가까운 것과 최근에 보낸 것이 먼저다', async () => {
    const { root } = await showDrawer(run, EVERY);
    api().open();
    await press(root, '[data-dwrd-src="as"]');
    expect(shownIds(root)).toEqual([22, 32, 31, 21, 30, 29, 23, 36, 24, 26, 25]);
    expect(textOf(root, '.dwrd-as-head')).toBe('AS 요청 9건완료 2건');
    expect(textOf(root, '[data-dwrd-item="22"] .dwrd-visit')).toBe('방문 3/12(목)');
    expect(textOf(root, '[data-dwrd-item="23"] .dwrd-visit')).toBe('방문일 미정');
    await press(root, '[data-dwrd-src="done"]');
    expect(root.querySelector('.dwrd-as-box')).toBeNull();
    expect(shownIds(root).slice(0, 2)).toEqual([28, 27]);
  });

  it('[확인]은 시공일이 지난 줄과 치울 수 있는 AS 줄에만 단다', async () => {
    const { root } = await showDrawer(run, [
      row(1), row(2, { late: true }), as(3), as(4, { status: 'new' }), as(5, { status: 'seen' }), as(6, { status: 'done', as_box: true }),
    ]);
    api().open();
    expect(Array.from(root.querySelectorAll(OK), (button) => [button.getAttribute('data-dwrd-dismiss'), button.getAttribute('title')])
      .sort()).toEqual([['2', '내 목록에서 없앱니다'], ['4', '내 목록에서 없앱니다'], ['5', '내 목록에서 없앱니다'], ['6', '끝남으로 옮깁니다']]);
  });

  it('알림 전체 보기는 서랍을 닫고 위쪽 종을 연다', async () => {
    const open = vi.fn();
    const { root } = await showDrawer(run, EVERY, () => { setGlobal('FOMSNotificationCenter', { open }); });
    api().open();
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(root, '[data-dwrd-bell]').dispatchEvent(click);
    expect([click.defaultPrevented, isOpen(), open.mock.calls.length]).toEqual([true, false, 1]);
  });

  it('다른 화면 조각으로 바뀌면 닫고, 거르기를 처음으로 돌리고, 다시 받아 온다', async () => {
    const { root, server } = await showDrawer(run, EVERY);
    api().open();
    await press(root, '[data-dwrd-src="factory"]');
    choose(root, 'mine');
    document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
    await settled();
    expect([isOpen(), server.sentTo(LIST_URL).length]).toEqual([false, 2]);
    api().open();
    expect(need(root, '[data-dwrd-src="all"]').getAttribute('aria-pressed')).toBe('true');
    expect(shownIds(root).length).toBeGreaterThan(5);
  });
});

describe.each(BOTH)('%s 시공일 변경 칸', (_, run) => {
  it('긴급보다도 위에 파란 칸을 따로 두고, 줄마다 [확인]이 있다', async () => {
    const { root } = await showDrawer(run, [
      row(1, { urgent: true, due: '2026-03-10' }), as(2, { visit: '2026-03-12' }),
      row(3, { src: 'date', status: 'new', due: '2026-03-20' }), row(4, { src: 'date', status: 'new', due: '2026-03-11' }),
    ]);
    api().open();
    expect(shownIds(root).slice(0, 3)).toEqual([4, 3, 1]);
    const box = need(root, '.dwrd-date-box');
    expect(textOf(box, '.dwrd-date-head')).toBe('시공일 변경 2건');
    expect(shownIds(box)).toEqual([4, 3]);
    expect(box.querySelectorAll(OK)).toHaveLength(2);
  });

  it('바뀐 것이 없으면 칸도 없다', async () => {
    const { root } = await showDrawer(run, [row(1)]);
    api().open();
    expect(root.querySelector('.dwrd-date-box')).toBeNull();
  });
});

describe.each(BOTH)('%s 받아 오기', (_, run) => {
  it.each([403, 404])('볼 수 없는 사람이면(%i) 서랍을 감춘다', async (status) => {
    const { root } = await showDrawer(run, () => json({ success: false }, status));
    expect(root.hidden).toBe(true);
  });

  it('끊기거나 답이 이상하면 보던 목록을 그대로 둔다', async () => {
    const { root, server } = await showDrawer(run, [row(1)]);
    for (const reply of [cut, page(500), json({ success: false }), json(null), json({ success: true })]) {
      server.on(LIST_URL, () => reply);
      expect(await api().reload()).toBeNull();
    }
    expect(api().items()).toHaveLength(1);
    expect(root.hidden).toBe(false);
  });

  it('휴대폰 폭이면 받아 오지 않고, 넓어지면 받아 온다', async () => {
    let width = { turn: (_now: boolean): void => undefined };
    const { server } = await showDrawer(run, [row(1)], () => { width = useWidth(true); });
    expect(await api().reload()).toBeNull();
    expect(server.requests).toHaveLength(0);
    width.turn(false);
    await settled();
    expect(api().items()).toHaveLength(1);
  });

  it('도는 중에 또 부르면 한 번만 더 돌고, 소켓 신호는 덮이지 않는다', async () => {
    const { server } = await showDrawer(run, [row(1)]);
    const reasons: string[] = [];
    document.addEventListener('foms:dwrd-loaded', (event) => { reasons.push((event as CustomEvent<{ reason: string }>).detail.reason); });
    const late = delayed();
    server.on(LIST_URL, () => late.reply);
    const first = api().reload('visible');
    void api().reload('socket');
    void api().reload('badge');
    late.send(answer([row(1)]));
    await first;
    await settled();
    expect(reasons).toEqual(['visible', 'socket']);
    expect(server.sentTo(LIST_URL)).toHaveLength(3);
  });
});

describe.each(BOTH)('%s 작업실에서 열기', (_, run) => {
  const unseen = row(1, { unseen: true, open_url: '/erp/drawing/7', note_ids: [1, 4] });

  it('합쳐진 알림을 모두 읽었다고 적은 뒤 주문으로 간다', async () => {
    const { root, server, assign } = await showDrawer(run, [unseen]);
    [1, 4].forEach((id) => { server.on(readUrl(id), () => ok); });
    api().open();
    await press(root, OPEN);
    expect(server.requests.slice(1).map((sent) => sent.path)).toEqual([1, 4].map((id) => `/erp/api/notifications/${id}/read`));
    expect(api().items()[0]!.unseen).toBe(false);
    expect(assign.mock.calls).toEqual([['/erp/drawing/7']]);
  });

  it('하나라도 못 적으면 안 본 것으로 두지만 주문은 연다', async () => {
    const { root, server, assign } = await showDrawer(run, [{ ...unseen }]);
    server.on(readUrl(1), () => cut);
    server.on(readUrl(4), () => ok);
    api().open();
    await press(root, OPEN);
    expect(server.sentTo(readUrl(4))).toHaveLength(1);
    expect(api().items()[0]!.unseen).toBe(true);
    expect(assign).toHaveBeenCalledTimes(1);
  });

  it('관리자가 남의 알림을 볼 때는 읽었다고 적지 않는다', async () => {
    const { root, server, assign } = await showDrawer(run, () => answer([{ ...unseen }], { watch: true }));
    api().open();
    await press(root, OPEN);
    expect([server.requests.length, assign.mock.calls.length]).toEqual([1, 1]);
  });

  it('이미 본 줄은 다시 적지 않고, 갈 곳이 없으면 그대로 있는다', async () => {
    const { root, server, assign } = await showDrawer(run, [row(2, { open_url: '' })]);
    api().open();
    await press(root, OPEN);
    expect([server.requests.length, assign.mock.calls.length]).toEqual([1, 0]);
  });

  it('공용 알림 코드가 있으면 그것으로 적는다', async () => {
    const send = vi.fn(() => Promise.resolve(ok()));
    const { root, server } = await showDrawer(run, [{ ...unseen, note_ids: null }], () => { setGlobal('FOMSNotificationWrite', { fetch: send }); });
    api().open();
    await press(root, OPEN);
    expect(send.mock.calls).toEqual([['/erp/api/notifications/1/read', { method: 'POST' }]]);
    expect(server.requests).toHaveLength(1);
  });
});

describe.each(BOTH)('%s [확인]', (_, run) => {
  const late = row(3, { late: true, note_ids: [3, 5] });
  async function openLate(item = late, before?: () => void) {
    const drawer = await showDrawer(run, [item], before);
    api().open();
    return { ...drawer, button: need<HTMLButtonElement>(drawer.root, OK) };
  }

  it('합쳐진 알림 번호를 보내고 다시 받아 온다', async () => {
    const { server, button, root, alert } = await openLate();
    server.on(DISMISS_URL, () => ok);
    server.on(LIST_URL, () => answer([]));
    const init: RequestInit[] = [];
    const send = window.fetch;
    vi.stubGlobal('fetch', (url: string, options: RequestInit) => { init.push(options); return send(url, options); });
    button.click();
    button.click();
    await settled();
    expect(server.sentTo(DISMISS_URL).map((sent) => sent.body)).toEqual([{ note_ids: [3, 5] }]);
    expect(init[0]).toMatchObject({ credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-FOMS-Notification-Write': '1' } });
    expect(shownIds(root)).toEqual([]);
    expect([button.disabled, alert.mock.calls.length]).toEqual([true, 0]);
  });

  it('합쳐진 번호가 없으면 제 번호를 공용 알림 코드로 보낸다', async () => {
    const send = vi.fn((_url: string, _options: RequestInit) => Promise.resolve(ok()));
    const { button } = await openLate(row(3, { late: true }), () => { setGlobal('FOMSNotificationWrite', { fetch: send }); });
    button.click();
    await settled();
    expect(send.mock.calls[0]![0]).toBe('/erp/api/drawing-workbench/request-drawer/dismiss');
    expect(send.mock.calls[0]![1].body).toBe('{"note_ids":[3]}');
  });

  it('그사이 새 요청이 왔으면 까닭을 보여 주고 다시 받아 온다', async () => {
    const { server, button, alert } = await openLate();
    server.on(DISMISS_URL, () => json({ success: false, error: '새 요청이 왔습니다.' }, 409));
    button.click();
    await settled();
    expect(alert.mock.calls).toEqual([['새 요청이 왔습니다.']]);
    expect([button.disabled, server.sentTo(LIST_URL).length]).toEqual([false, 2]);
  });

  it.each([['거절', json({ success: false, error: '안 됩니다.' }, 400)], ['까닭 없는 409', json({ success: false }, 409)], ['오류 화면', page(500)], ['끊김', cut]])(
    '%s이면 단추를 다시 켜고 알린다', async (_name, reply) => {
      const { server, button, alert } = await openLate();
      server.on(DISMISS_URL, () => reply);
      button.click();
      await settled();
      expect(alert.mock.calls).toEqual([['확인하지 못했습니다. 잠시 뒤 다시 눌러 주세요.']]);
      expect([button.disabled, server.sentTo(LIST_URL).length]).toEqual([false, 1]);
    },
  );
});
