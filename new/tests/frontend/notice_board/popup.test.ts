/** 공지 창. 옛 파일과 새 파일에 같은 일을 시키고 화면 · 요청 · 초점 · 막은 키가 같은지 본다. */
import { expect, it } from 'vitest';
import { cut, json, page } from '../support/server';
import { same, type Player } from './old_and_new';

const PHOTOS = [{ url: '/files/a.jpg', thumb_url: '/files/a_s.jpg', name: '거실.jpg' }, { url: '/files/b.jpg', name: '' }];
const notice = (id: number, more: object = {}) => ({
  id, title: `공지 ${id}`, body: '첫 줄\n<b>둘째 줄</b>', created_by_name: '홍길동', created_at: '2026-12-24 09:00', images: [], ...more,
});
const summary = (pending: unknown, unread: unknown = 3) => json({ success: true, data: { pending, unread }, error: null });

const MARKUP = `<a href="#" id="outside">메뉴</a><span data-foms-notice-unread hidden></span><span data-foms-notice-unread hidden></span>
  <div data-foms-notice-popup hidden data-list-url="/api/notices?view=popup" data-ack-url="/api/notices/0/ack">
    <div id="backdrop"></div><span data-foms-notice-count></span><h2 data-foms-notice-title></h2><div data-foms-notice-body></div>
    <div data-foms-notice-images hidden></div><p data-foms-notice-meta></p><p data-foms-notice-status></p>
    <button type="button" data-foms-notice-ok>확인</button></div>`;
const OK = '[data-foms-notice-ok]';

const isShown = (now: Player): boolean => !now.find('[data-foms-notice-popup]').hidden;
const text = (now: Player, part: string): string | null => now.find(`[data-foms-notice-${part}]`).textContent;

/** 공지를 띄운 데까지 한다. */
async function opened(player: Player, pending: unknown): Promise<void> {
  player.answers.push(summary(pending));
  player.focus('#outside');
  await player.ready();
}

it('확인하지 않은 공지를 띄우고 메뉴의 안 읽음 수를 채운다', async () => {
  const now = await same(MARKUP, (player) => opened(player, [notice(1, { images: PHOTOS })]));
  expect(isShown(now)).toBe(true);
  expect(text(now, 'body')).toBe('첫 줄\n<b>둘째 줄</b>');
  expect(text(now, 'meta')).toBe('홍길동 · 2026-12-24 09:00');
  expect(text(now, 'count')).toBe('');
  expect(text(now, 'unread')).toBe('3');
  expect(now.find('[data-foms-notice-images]').children).toHaveLength(2);
  expect(document.activeElement).toBe(now.find(OK));
});

it('빈 칸이 있는 공지도 그대로 띄운다', async () => {
  const now = await same(MARKUP, (player) => opened(player, [null, notice(1, { title: null, body: '', created_by_name: null, images: null })]));
  expect(text(now, 'meta')).toBe('2026-12-24 09:00');
});

it.each([[0, '0', true], [99, '99', false], [100, '99+', false], [null, '0', true]])('안 읽음 수 %s', async (unread, shown, isHidden) => {
  const now = await same(MARKUP, async (player) => {
    player.answers.push(summary([], unread));
    await player.ready();
  });
  expect(isShown(now)).toBe(false);
  expect(text(now, 'unread')).toBe(shown);
  expect(now.find('[data-foms-notice-unread]').hidden).toBe(isHidden);
});

it.each([
  ['서버 고장', page(500)], ['거절', json({ success: false, error: '로그인이 필요합니다.' }, 401)], ['내용 없음', json({ success: true, data: null })],
  ['끊김', cut], ['목록이 아님', summary('없음')],
])('공지를 받지 못하면(%s) 띄우지 않는다', async (_, answer) => {
  const now = await same(MARKUP, async (player) => {
    player.answers.push(answer);
    await player.ready();
  });
  expect(isShown(now)).toBe(false);
});

it('확인을 누르면 서버가 준 다음 공지로 넘어가고, 다 보면 닫는다', async () => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1, { images: PHOTOS }), notice(2)]);
    player.answers.push(summary([notice(2), notice(3)], 2), summary([notice(3)], 1), summary([], 0));
    for (let i = 0; i < 3; i += 1) await player.click(OK);
    player.focus('#outside');
    player.key('Escape');
  });
  expect(now.sent.slice(1)).toEqual([1, 2, 3].map((id) => `/api/notices/${id}/ack`));
  expect(JSON.stringify(now.log)).toContain('2 / 3');
  expect(isShown(now)).toBe(false);
  expect(document.documentElement.className).toBe('');
  expect(document.activeElement?.id).toBe('outside');
});

it('확인한 답에 수나 남은 공지가 없으면 수는 두고 창을 닫는다', async () => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1), notice(2)]);
    player.answers.push(json({ success: true, data: null }));
    await player.click(OK);
  });
  expect(text(now, 'unread')).toBe('3');
  expect(isShown(now)).toBe(false);
});

it('한 번에 다섯 장까지만 띄운다', async () => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [1, 2, 3, 4, 5, 6].map((id) => notice(id)));
    for (let i = 0; i < 5; i += 1) {
      player.answers.push(page(404));
      await player.click(OK);
    }
  });
  expect(JSON.stringify(now.log)).toContain('5 / 5');
  expect(JSON.stringify(now.log)).not.toContain('공지 6');
  expect(isShown(now)).toBe(false);
});

it.each([400, 401, 403, 404, 409, 499])('그새 끝난 공지는(%s) 건너뛴다', async (status) => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1), notice(2)]);
    player.answers.push(json({ success: false, error: '공지를 찾을 수 없습니다.' }, status));
    await player.click(OK);
  });
  expect(text(now, 'title')).toBe('공지 2');
  expect(text(now, 'status')).toBe('');
});

it.each([
  ['까닭이 있는 고장', json({ success: false, error: '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.' }, 500), '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ['까닭이 없는 고장', page(502), '저장하지 못했습니다. 다시 눌러 주세요.'],
  ['받아들이지 않은 200', json({ success: false }), '저장하지 못했습니다. 다시 눌러 주세요.'],
  ['끊김', cut, 'Failed to fetch'],
])('%s 이면 오류 글을 보이고, 다시 누르면 넘어간다', async (_, answer, shown) => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1), notice(2)]);
    player.answers.push(answer, summary([notice(2)]));
    await player.click(OK);
    player.log.push(text(player, 'status'));
    await player.click(OK);
  });
  expect(now.log).toContain(shown);
  expect(text(now, 'title')).toBe('공지 2');
  expect(now.find('[data-foms-notice-status]').className).toBe('');
});

it('보내는 동안에는 확인을 다시 누를 수 없다', async () => {
  await same(MARKUP, async (player) => {
    await opened(player, [notice(1)]);
    let send = (): void => undefined;
    player.answers.push(() => new Promise((resolve) => { send = () => resolve(summary([])()); }));
    await player.click(OK);
    expect((player.find(OK) as HTMLButtonElement).disabled).toBe(true);
    send();
    await player.settle('답을 받음');
    expect((player.find(OK) as HTMLButtonElement).disabled).toBe(false);
  });
});

it('Esc 와 바깥을 눌러도 닫히지 않고, 초점은 창 안에서만 돈다', async () => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1, { images: PHOTOS })]);
    await player.click('#backdrop');
    for (const isBackward of [false, false, false, false, true, true, true, true]) player.key('Tab', isBackward);
    for (const key of ['Escape', 'Esc']) {
      player.focus('[data-foms-notice-thumb]');
      expect(player.key(key)).toBe(false);
    }
    expect(player.key('Enter')).toBe(true);
    player.focus('#outside');
    (document.activeElement as HTMLElement).blur();
    for (const key of ['a', 'Tab', 'Escape']) {
      player.key(key);
      (document.activeElement as HTMLElement).blur();
    }
  });
  expect(isShown(now)).toBe(true);
});

it.each([
  ['<div id="foms-urgent-alert"></div>', true], ['<div class="foms-drawing-alert"></div>', true], ['<div class="foms-drawing-alert" hidden></div>', false],
])('더 급한 창이 있으면 키와 초점을 넘긴다 %s', async (higher, isYielded) => {
  await same(MARKUP, async (player) => {
    await opened(player, [notice(1)]);
    document.body.insertAdjacentHTML('beforeend', higher);
    player.focus('#outside');
    expect(document.activeElement?.id === 'outside').toBe(isYielded);
    expect(player.key('Escape')).toBe(isYielded);
  });
});

it('사진 창을 열었다 닫아도 공지 창은 그대로다', async () => {
  const now = await same(MARKUP, async (player) => {
    await opened(player, [notice(1, { images: PHOTOS })]);
    await player.click('[data-foms-notice-thumb]');
    player.key('Tab');
    player.key('Escape');
  });
  expect(isShown(now)).toBe(true);
  expect(document.activeElement).toBe(now.find('[data-foms-notice-thumb]'));
});

it('협력사 공지 창이 있거나 주소나 단추가 없으면 띄우지 않는다', async () => {
  const cases = [`${MARKUP}<div data-pp-notice></div>`, MARKUP.replace('data-list-url', 'data-no'), '<p>빈 화면</p>', MARKUP.replace('data-foms-notice-ok', 'data-no')];
  for (const markup of cases) {
    await same(markup, async (player) => {
      player.answers.push(summary([notice(1)]));
      await player.ready();
      expect(document.documentElement.className).toBe('');
    });
  }
});
