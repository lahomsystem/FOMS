/** '도면 칸에 따로 올라온 파일' 카드. 옛 스크립트와 새 엔트리를 같은 화면에서 눌러 견준다. */
import { describe, expect, it } from 'vitest';
import { need, textOf } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { BUNDLE, type Screen, sameScreen } from './card-screen';
import { calm } from './document';

const SCRIPT = 'foms/drawing-stray-files';
const STATUS = '[data-dw-stray-status]';
const FIRST = '[data-attachment-id="11"]';
const SECOND = '[data-attachment-id="1/2"]';
const DONE = json({ success: true });

const row = (id: string): string => `<li data-dw-stray-item><button type="button" data-dw-stray-delete data-attachment-id="${id}"><i>지우기</i></button></li>`;
const card = (orderId = '7'): string => `<div id="dw-stray-drawing-card" data-order-id="${orderId}"><span data-dw-stray-count>2</span>
  <ul class="dw-stray-list">${row('11')}${row('1/2')}</ul><div class="d-none" data-dw-stray-status></div></div>`;

const stray = <T>(scene: (screen: Screen) => Promise<T>, html = card()): Promise<T> => sameScreen(async (screen) => {
  document.body.innerHTML = html;
  await screen.run(SCRIPT);
  return scene(screen);
});

describe('따로 올라온 파일 지우기', () => {
  it('물어본 뒤 지우고, 다 지워도 카드와 안내를 남긴다', async () => {
    await stray(async (screen) => {
      screen.replies.push(DONE, DONE);
      await screen.press(`${FIRST} i`);
      expect(textOf(document, '[data-dw-stray-count]')).toBe('1');
      expect(need(document, '.dw-stray-list').className).toBe('dw-stray-list');
      await screen.press(SECOND);
      expect(screen.sent().map(([url]) => url)).toEqual(['/api/orders/7/attachments/11', '/api/orders/7/attachments/1%2F2']);
      expect(textOf(document, STATUS)).toBe('지웠습니다. 최종 도면은 그대로입니다.');
      expect(need(document, STATUS).className).toBe('text-success');
      expect(need(document, '.dw-stray-list').className).toBe('dw-stray-list d-none');
    });
  });

  it('그만두면 보내지 않는다', async () => {
    await stray(async (screen) => {
      screen.agrees = false;
      await screen.press(FIRST);
      expect(screen.sent()).toEqual([]);
      expect(need<HTMLButtonElement>(document, FIRST).disabled).toBe(false);
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, message: '이미 전달한 도면이에요', error: 'conflict' }, 409), '이미 전달한 도면이에요'],
    ['까닭이 묶음', json({ success: false, message: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 error 칸에만', json({ success: false, error: '권한 없음' }, 403), '지우지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['빈 답', json(null), '지우지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['점검 화면', page(502), '지우지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['끊김', null, '인터넷 연결을 확인해 주세요.'],
  ])('지우지 못하면 까닭을 적고 다시 누를 수 있다: %s', async (_, answer, text) => {
    await stray(async (screen) => {
      if (answer) screen.replies.push(answer);
      await screen.press(FIRST);
      expect(textOf(document, STATUS)).toBe(text);
      expect(need(document, STATUS).className).toBe('text-danger');
      screen.replies.push(DONE);
      await screen.press(FIRST);
      expect(document.querySelector(FIRST)).toBeNull();
    });
  });

  it('기다리는 동안 앞의 안내를 감추고 단추를 잠근다', async () => {
    await stray(async (screen) => {
      await screen.press(FIRST);
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await screen.press(FIRST);
      expect(need(document, STATUS).className).toBe('d-none text-success');
      expect(need<HTMLButtonElement>(document, FIRST).disabled).toBe(true);
      send(DONE);
      await calm();
    });
  });

  it.each([
    ['주문 번호가 비었다', card('')],
    ['파일 번호가 비었다', card().replace('data-attachment-id="11"', 'data-attachment-id="" id="first"')],
    ['줄 밖에 있다', card().replace(/data-dw-stray-item/g, '')],
    ['카드 밖에 있다', card().replace('dw-stray-drawing-card', 'other')],
  ])('지울 파일을 알 수 없으면 묻지 않는다: %s', async (_, html) => {
    await stray(async (screen) => {
      await screen.press('[data-dw-stray-delete]');
      expect([screen.count('묻는다'), screen.sent()]).toEqual([0, []]);
    }, html);
  });

  it('안내 · 개수 · 목록 자리가 없어도 지운다', async () => {
    await stray(async (screen) => {
      screen.replies.push(DONE);
      await screen.press(FIRST);
      expect(document.querySelector('[data-dw-stray-item]')).toBeNull();
    }, `<div id="dw-stray-drawing-card" data-order-id="7">${row('11')}</div>`);
  });

  it('지우는 사이 다른 화면에 갔다 와도 새 카드는 그대로고, 한 번 누르면 한 번만 지운다', async () => {
    await stray(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply, DONE);
      await screen.press(FIRST);
      document.body.innerHTML = '';
      document.body.innerHTML = card();
      await screen.run(SCRIPT);
      send(DONE);
      await calm();
      expect(textOf(document, '[data-dw-stray-count]')).toBe('2');
      await screen.press(SECOND);
      expect(screen.sent()).toHaveLength(2);
    });
  });
});
