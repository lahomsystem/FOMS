/** 공지 목록. 펼친 공지를 읽음으로 남기는 일이 옛 파일과 같은지 본다. */
import { expect, it } from 'vitest';
import { cut, json, page } from '../support/server';
import { same, type Player } from './old_and_new';

const item = (id: number, read = '0') => `<details class="foms-notice-item${read === '0' ? ' is-unread' : ''}" data-foms-notice-item data-notice-id="${id}" data-read="${read}">
  <summary>공지 ${id}${read === '0' ? '<span data-foms-notice-unread-label>안 읽음</span>' : ''}</summary><details id="inner${id}"></details></details>`;
const COUNT = '<strong data-foms-notice-unread-count>2</strong>';
const MARKUP = `<span data-foms-notice-unread>2</span><section data-foms-notice-list data-read-url="/api/notices/0/read">
  ${COUNT}${item(1)}${item(2)}${item(3, '1')}</section>`;
const read = (unread?: number | null) => json({ success: true, data: { id: 1, read: true, unread } });

/** 펼치거나 접는다. 브라우저가 스스로 보낸 신호와 섞이지 않게 신호는 한 번만 보낸다. */
async function toggle(player: Player, selector: string, isOpen: boolean): Promise<void> {
  const node = player.find(selector);
  const swallow = (ev: Event): void => ev.stopImmediatePropagation();
  window.addEventListener('toggle', swallow, true);
  node.toggleAttribute('open', isOpen);
  await player.settle('펼침 신호를 거름');
  window.removeEventListener('toggle', swallow, true);
  node.dispatchEvent(new Event('toggle'));
  player.note(`${selector} ${isOpen} 바로 뒤`);
  await player.settle(`${selector} ${isOpen}`);
}

const first = '[data-notice-id="1"]';
const counts = (now: Player) => ['[data-foms-notice-unread]', '[data-foms-notice-unread-count]'].map((name) => now.find(name).textContent);

it('안 읽은 공지를 펼치면 한 번만 남기고 점과 수를 고친다', async () => {
  const now = await same(MARKUP, async (player) => {
    await player.ready();
    player.answers.push(read(1));
    await toggle(player, first, true);
    await toggle(player, first, false);
    await toggle(player, first, true);
  });
  expect(now.sent).toEqual(['/api/notices/1/read']);
  expect(now.find(first).classList.contains('is-unread')).toBe(false);
  expect(now.find(first).querySelector('[data-foms-notice-unread-label]')).toBeNull();
  expect(counts(now)).toEqual(['1', '1']);
});

it('접을 때, 읽은 공지, 공지 안의 다른 접는 칸에는 보내지 않는다', async () => {
  const now = await same(MARKUP, async (player) => {
    await player.ready();
    await toggle(player, first, false);
    await toggle(player, '[data-notice-id="3"]', true);
    await toggle(player, '#inner1', true);
  });
  expect(now.sent).toEqual([]);
});

it.each([
  ['수가 없으면 하나 뺀다', MARKUP, read(null), '1'], ['0 이면 0', MARKUP, read(0), '0'], ['내용이 없어도 하나 뺀다', MARKUP, json({ success: true, data: null }), '1'],
  ['보이던 수가 0', MARKUP.replace('>2</strong>', '>0</strong>'), read(), '0'], ['보이던 수가 글자', MARKUP.replace('>2</strong>', '>-</strong>'), read(), '0'],
  ['수 자리가 없음', MARKUP.replace(COUNT, ''), read(), '0'],
])('%s', async (_, markup, answer, shown) => {
  const now = await same(markup, async (player) => {
    await player.ready();
    player.answers.push(answer);
    await toggle(player, first, true);
  });
  expect(now.find('[data-foms-notice-unread]').textContent).toBe(shown);
});

it.each([['그새 끝난 공지', page(404), 1], ['서버 고장', page(500), 2], ['끊김', cut, 2]])('%s: 다시 펼치면 보낸 횟수', async (_, answer, times) => {
  const now = await same(MARKUP, async (player) => {
    await player.ready();
    player.answers.push(answer, answer);
    await toggle(player, first, true);
    await toggle(player, first, false);
    await toggle(player, first, true);
  });
  expect(now.sent).toHaveLength(times);
  expect(now.find(first).classList.contains('is-unread')).toBe(true);
  expect(counts(now)).toEqual(['2', '2']);
});
