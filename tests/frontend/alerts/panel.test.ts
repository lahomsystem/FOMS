import { expect, test } from 'vitest';
import { answer, cut, done, list, loadNew, loadOld, noted, play, same, type Notice } from './panel_old_and_new';

const DESK = 'https://desk.channel.io/#/channels/12-ab/user_chats/34_cd';
const API = '/erp/api/notifications';

const plain: Notice = { id: 1, title: '도면이 왔습니다', message: '3층 <b>붙박이장</b> & "선반"', created_at: '2026-12-16T14:00:12' };
const read: Notice = { ...plain, id: 2, is_read: true, deep_link_url: '/erp/orders/7?a=1&b="2"' };
const urgent: Notice = { ...plain, id: 3, is_urgent: true, is_read: true, title: '급합니다' };
const acked: Notice = { ...urgent, id: 4, ack_at: '2026-12-16T15:00:00' };

test.each<[string, unknown]>([
  ['여러 꼴', [plain, read, urgent, acked]],
  ['번호가 없는 것', [{ title: '번호 없음' }, { title: '급한데 번호 없음', is_urgent: true }]],
  ['번호가 0', [{ ...plain, id: 0 }]],
  ['글이 빈 것', [{ id: 5, title: null, message: '', created_at: null }, { id: 6, message: ' ' }]],
  ['급한 것만', [urgent]],
  ['하나도 없음', []],
  ['목록이 아님', null],
  ['목록 대신 다른 것', { a: 1 }],
])('목록을 똑같이 그린다: %s', async (_, notices) => {
  const now = await same((player) => player.open(notices));
  expect(noted(now, '다 그렸다는 신호')).toHaveLength(1);
});

test.each([
  `약속이 지났습니다 상담 열기 ${DESK} 확인`,
  `상담 A1-b_2 ${DESK}\n상담 열기 ${DESK}/x <끝>`,
  `${DESK}`,
  '주소 없는 글 & <b>',
])('상담 알림의 주소를 링크로 바꾼다: %s', async (message) => {
  const notices = ['CS_PROMISE_OVERDUE', 'CS_MORNING_REPORT', 'CS_INBOUND_MISSING', 'ORDER', undefined]
    .map((notification_type, id) => ({ id: id + 1, title: '상담', message, notification_type }));
  await same((player) => player.open(notices));
});

test('상담 링크는 새 창으로만 열고 읽음도 옮겨 가기도 하지 않는다', async () => {
  const now = await same(async (player) => {
    await player.open([{ ...plain, message: `상담 열기 ${DESK}`, notification_type: 'CS_MORNING_REPORT' }]);
    await player.click('[data-foms-notif-consult]');
    player.answers.push(done);
    await player.click('.erp-mobile-notif-item__title');
  });
  // 브라우저가 링크를 새 창으로 여는 것까지 막으면 안 된다.
  expect(noted(now, '[data-foms-notif-consult] 누른 바로 뒤 · 막음 false')).toHaveLength(1);
  expect(noted(now, '옮겨 감')).toEqual([['옮겨 감', '/erp/notifications/1/open']]);
  expect(noted(now, '보냄')).toHaveLength(2);
});

test('안 읽은 줄은 읽음을 남긴 뒤에 옮겨 간다', async () => {
  let isLeft = false;
  const now = await same(async (player) => {
    let reply: (response: Response) => void = () => undefined;
    await player.open([plain]);
    player.answers.push(() => new Promise((resolve) => { reply = resolve; }));
    await player.click('.erp-mobile-notif-item__title');
    isLeft = noted(player, '옮겨 감').length > 0;
    reply(new Response('{"success":true}'));
    await player.settle('답이 온 뒤');
  });
  expect(isLeft).toBe(false);
  expect(noted(now, '옮겨 감')).toHaveLength(1);
  expect(noted(now, '셸이 받음')).toHaveLength(1); // 종을 누른 것뿐이다.
});

test('읽음을 남기지 못해도 옮겨 간다', async () => {
  for (const reply of [cut, answer({}, 500), answer({ success: false, message: '안 됩니다' }), answer(null)]) {
    const now = await same(async (player) => {
      await player.open([plain]);
      player.answers.push(reply);
      await player.click('[data-foms-notif-item]');
    });
    expect(noted(now, '옮겨 감')).toHaveLength(1);
    expect(noted(now, '배지 다시 묻기')).toHaveLength(0);
  }
});

test('읽은 줄은 바로 옮겨 가고, 갈 곳이 없는 줄은 창만 닫는다', async () => {
  const now = await same(async (player) => {
    await player.open([read]);
    await player.click('[data-foms-notif-item]');
    await player.open([{ title: '갈 곳 없음' }]);
    await player.click('[data-foms-notif-item]');
  });
  expect(noted(now, '옮겨 감')).toEqual([['옮겨 감', read.deep_link_url]]);
  expect(noted(now, '보냄')).toHaveLength(2);
});

const ROW_BUTTONS: [string, string][] = [
  ['[data-foms-notif-read-item]', 'read'],
  ['[data-foms-notif-archive-item]', 'archive'],
  ['[data-foms-notif-ack]', 'ack'],
];

test.each(ROW_BUTTONS)('줄 단추를 누르면 남기고 배지를 맞춘다: %s', async (button, verb) => {
  const now = await same(async (player) => {
    await player.open([plain, urgent]);
    player.answers.push(done, list([plain, acked]));
    await player.click(button);
  });
  const id = verb === 'archive' || verb === 'ack' ? 3 : 1;
  expect((noted(now, '보냄')[1] as unknown[]).slice(1, 3)).toEqual([`${API}/${id}/${verb}`, 'POST']);
  expect(noted(now, '배지 다시 묻기')).toEqual([['배지 다시 묻기', { force: true }]]);
});

test.each(ROW_BUTTONS)('줄 단추가 실패하면 알리고 다시 누를 수 있다: %s', async (button) => {
  for (const reply of [cut, answer({}, 403), answer({ success: false })]) {
    const now = await same(async (player) => {
      await player.open([plain, urgent]);
      player.answers.push(reply, reply);
      await player.click(button);
      await player.click(button);
    });
    expect(noted(now, '알림 글')).toHaveLength(2);
  }
});

test.each(['[data-foms-notif-read-item]', '[data-foms-notif-read-all]', '[data-foms-notif-archive-all]'])(
  '답을 기다리는 동안 또 눌러도 한 번만 보낸다: %s',
  async (button) => {
    const now = await same(async (player) => {
      await player.open([plain]);
      player.answers.push(() => new Promise(() => undefined));
      const node = player.find(button);
      await player.click(button);
      // 막힌 단추 자체의 누름은 브라우저가 버린다. 안쪽에서 올라온 누름으로 코드의 조건까지 본다.
      const inner = node.appendChild(document.createElement('i'));
      inner.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      await player.settle('또 누름');
    });
    expect(noted(now, '보냄')).toHaveLength(2);
    expect(noted(now, '물음').length).toBeLessThanOrEqual(1);
  },
);

test.each([['[data-foms-notif-read-all]', 'read-all'], ['[data-foms-notif-archive-all]', 'archive-all']])(
  '모두 읽음과 모두 삭제: %s',
  async (button, verb) => {
    const now = await same(async (player) => {
      await player.open([plain]);
      player.answers.push(done, list([]), cut, answer({ success: false }));
      await player.click(button);
      await player.click(button);
      await player.click(button);
    });
    expect((noted(now, '보냄')[1] as unknown[])[1]).toBe(`${API}/${verb}`);
    expect(noted(now, '알림 글')).toHaveLength(2);
  },
);

test('모두 삭제를 물었을 때 그만두면 보내지 않는다', async () => {
  const now = await same(async (player) => {
    await player.open([plain]);
    window.confirm = () => false;
    await player.click('[data-foms-notif-archive-all]');
  });
  expect(noted(now, '보냄')).toHaveLength(1);
});

test('목록을 못 받으면 그렇다고 적고, 다시 열면 또 받는다', async () => {
  for (const reply of [cut, answer({}, 500), answer({ success: false }), answer(null), () => new Response('<html>')]) {
    const now = await same(async (player) => {
      player.answers.push(reply);
      await player.click('#bell');
      await player.click('#bell');
      await player.open([plain]);
    });
    expect(noted(now, '보냄')).toHaveLength(2);
  }
});

test('목록을 받는 동안에는 또 묻지 않고, 그사이 화면이 바뀌어도 새 자리에 적는다', async () => {
  const now = await same(async (player) => {
    let reply: (response: Response) => void = () => undefined;
    player.answers.push(() => new Promise((resolve) => { reply = resolve; }));
    await player.click('#bell');
    (window as any).FOMSNotificationCenter.refreshIfOpen();
    const seat = player.find('[data-foms-notif-list]');
    seat.replaceWith(seat.cloneNode(false));
    reply(new Response('', { status: 500 }));
    await player.settle('답이 온 뒤');
  });
  expect(noted(now, '보냄')).toHaveLength(1);
  expect(document.querySelector('.erp-mobile-notif-error')).not.toBeNull();
});

test('종으로 열고 닫고, 다른 곳을 누르면 그대로 둔다', async () => {
  await same(async (player) => {
    await player.open([plain]);
    await player.click('#elsewhere');
    player.find('#erp-mobile-notification-sheet').dispatchEvent(new Event('hidden.bs.offcanvas'));
    player.note('바깥을 눌러 닫음');
    await player.click('#rail-bell');
    await player.open([read]);
  });
});

test('밖에서 부르는 이름으로 열고, 열려 있을 때만 다시 받는다', async () => {
  const now = await same(async (player) => {
    const center = (window as any).FOMSNotificationCenter;
    player.log.push(Object.keys(center).sort());
    center.refreshIfOpen();
    await player.settle('닫힌 채 새로 고침');
    player.answers.push(list([plain]), list([]));
    center.open();
    await player.settle('열기');
    center.refreshIfOpen();
    await player.settle('열린 채 새로 고침');
  });
  expect(noted(now, '보냄')).toHaveLength(2);
});

test('안 읽은 수를 종마다 적고, 화면을 갈아 끼우면 다시 적는다', async () => {
  await same(async (player) => {
    const listener = player.listeners.get('mobile-shell-notify-badge')!;
    for (const count of [0, 1, 99, 100, -1, Number.NaN, '7' as unknown as number]) {
      listener(count);
      player.note(`수 ${count}`);
    }
    player.count = 12;
    player.find('#bell').innerHTML = '<span data-foms-notif-badge hidden>0</span>';
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    player.note('갈아 끼움');
  });
});

test.each<[string, (page: Record<string, any>) => void]>([
  ['배지가 없음', (page) => { delete page.FOMSNotificationBadge; }],
  ['배지에 아무 함수도 없음', (page) => { page.FOMSNotificationBadge = {}; }],
  ['배지가 오류를 냄', (page) => {
    const fail = (): never => { throw new Error('배지 오류'); };
    page.FOMSNotificationBadge = { getCount: fail, refresh: fail };
  }],
  ['부트스트랩이 없음', (page) => { delete page.bootstrap; }],
  ['짧은 알림 글을 띄울 곳이 없음', (page) => { delete page.fomsShowToast; }],
])('다른 스크립트가 없어도 하던 만큼 한다: %s', async (_, before) => {
  await same(async (player) => {
    player.answers.push(list([plain, urgent]));
    await player.click('#bell');
    player.answers.push(done, cut);
    if (!document.querySelector('[data-foms-notif-read-item]')) return;
    await player.click('[data-foms-notif-read-item]');
    await player.click('[data-foms-notif-ack]');
  }, before);
});

test('보내는 스크립트가 없으면 실패로 알린다', async () => {
  const now = await same(async (player) => {
    await player.open([plain]);
    delete (window as any).FOMSNotificationWrite;
    await player.click('[data-foms-notif-read-item]');
  });
  expect(noted(now, '알림 글')).toEqual([['알림 글', '알림 확인에 실패했습니다.']]);
});

test('두 번 싣거나 옛것 뒤에 실어도 한 번만 돈다', async () => {
  const script = (player: Parameters<Parameters<typeof same>[0]>[0]): Promise<void> => player.open([plain]);
  const now = await same(script);
  for (const load of [
    async () => { await loadNew(); await loadNew(); },
    async () => { await loadOld(); await loadNew(); },
    async () => { await loadNew(); await loadOld(); },
  ]) expect((await play(script, { load })).log).toEqual(now.log);
});
