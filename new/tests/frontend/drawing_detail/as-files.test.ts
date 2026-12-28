/** AS 도면 카드의 파일 올리기와 빼기. 옛 스크립트와 새 엔트리를 같은 카드에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { asCard, BUNDLE, choose, file, type Screen, sameScreen } from './card-screen';
import { calm } from './document';

const CARD_SCRIPT = 'drawing/workbench-as';
const SCRIPT = 'drawing/workbench-as-files';
const STATUS = '[data-dw-as-status]';
const INPUT = '[data-dw-as-file-input]';
const FILES = '/api/orders/7%2F%EA%B0%80/drawing/as/files';
const DONE = json({ success: true });
const MB = 1024 * 1024;

const dropButton = (id: string): string => `[data-dw-as-file-drop="${id}"]`;
const keys = (screen: Screen): unknown[] => screen.sent().map(([, options]) => (options as { headers: Record<string, string> }).headers['Idempotency-Key']);
const lockedCount = (): number => document.querySelectorAll('[data-dw-as-locked]').length;

const filesScreen = <T>(scene: (screen: Screen) => Promise<T>): Promise<T> => sameScreen(async (screen) => {
  document.body.innerHTML = asCard();
  await screen.run(CARD_SCRIPT, SCRIPT);
  return scene(screen);
});

async function pick(screen: Screen, ...files: File[]): Promise<void> {
  choose(INPUT, files);
  need(document, INPUT).dispatchEvent(new Event('change', { bubbles: true }));
  await calm();
  screen.look('고른 뒤');
}

async function swap(screen: Screen, html: string): Promise<void> {
  document.body.innerHTML = html;
  await screen.run(CARD_SCRIPT, SCRIPT);
}

/** 파일 고르는 창을 연 횟수를 센다. */
function countOpens(): () => number {
  const opened = vi.spyOn(need<HTMLInputElement>(document, INPUT), 'click').mockImplementation(() => undefined);
  return () => opened.mock.calls.length;
}

describe('도면 파일 올리기', () => {
  it('단추를 누르면 파일 고르는 창을 연다', async () => {
    await filesScreen(async (screen) => {
      const opens = countOpens();
      await screen.press('[data-dw-as-file-pick]');
      expect(opens()).toBe(1);
      need(document, INPUT).remove();
      await screen.press('[data-dw-as-file-pick]');
    });
  });

  it('고른 파일을 원본 그대로 한꺼번에 올리고 새로 읽는다', async () => {
    await filesScreen(async (screen) => {
      screen.replies.push(DONE);
      await pick(screen, file('가.PNG'), file('나.pdf'));
      expect(screen.sent()).toEqual([[FILES, {
        method: 'POST', credentials: 'same-origin', headers: { Accept: 'application/json', 'Idempotency-Key': '열쇠-1' },
        body: [['file', '가.PNG'], ['file', '나.pdf']],
      }]]);
      expect(textOf(document, STATUS)).toBe('파일을 올렸습니다.');
      expect(need<HTMLInputElement>(document, INPUT).value).toBe('');
      expect(lockedCount()).toBeGreaterThan(0);
      screen.wait(299);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it.each([
    ['그림이나 PDF 가 아니다', [file('a.png'), file('나.dwg')], '‘나.dwg’ 파일은 올릴 수 없습니다. 그림과 PDF만 올려 주세요.'],
    ['점 뒤에 글이 더 있다', [file('a.png.zip')], '‘a.png.zip’ 파일은 올릴 수 없습니다. 그림과 PDF만 올려 주세요.'],
    ['빈 파일', [file('a.jpeg', 0), file('나.dwg')], '‘a.jpeg’ 파일은 내용이 비어 있습니다.'],
    ['50MB 를 넘는다', [file('a.webp', 50 * MB), file('b.gif', 1)], '한 번에 50MB까지 올릴 수 있습니다. 나누어 올려 주세요.'],
    ['스물한 개', Array.from({ length: 21 }, (_, at) => file(`${at}.jpg`)), '한 번에 20개까지 올릴 수 있습니다.'],
  ])('올릴 수 없으면 까닭만 적는다: %s', async (_, files, text) => {
    await filesScreen(async (screen) => {
      await pick(screen, ...files);
      expect(textOf(document, STATUS)).toBe(text);
      expect(screen.sent()).toEqual([]);
      expect(lockedCount()).toBe(0);
    });
  });

  it.each([
    ['꼭 50MB', [file('a.webp', 50 * MB)]],
    ['꼭 스무 개', Array.from({ length: 20 }, (_, at) => file(`${at}.jpg`))],
  ])('한도에 꼭 맞으면 올린다: %s', async (_, files) => {
    await filesScreen(async (screen) => {
      screen.replies.push(DONE);
      await pick(screen, ...files);
      expect(screen.sent()).toHaveLength(1);
    });
  });

  it.each([
    ['글', json({ success: false, error: '이미 보낸 도면이에요', message: '뒤의 글' }, 409), '이미 보낸 도면이에요'],
    ['message 칸', json({ success: false, message: '권한이 없어요' }, 403), '권한이 없어요'],
    ['묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
    ['점검 화면', page(502), '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['끊김', null, '인터넷 연결을 확인하고 다시 해 주세요.'],
  ])('못 올리면 까닭을 적고 풀어 준다. 같은 파일을 다시 올리면 같은 열쇠를 쓴다: %s', async (_, answer, text) => {
    await filesScreen(async (screen) => {
      if (answer) screen.replies.push(answer);
      await pick(screen, file('a.png'), file('b.png'));
      expect(textOf(document, STATUS)).toBe(text);
      expect(lockedCount()).toBe(0);
      await pick(screen, file('a.png'), file('b.png'));
      await pick(screen, file('a.png', 3, 6), file('b.png'));
      await pick(screen, file('a.png', 4, 6), file('b.png'));
      await pick(screen, file('c.png', 4, 6), file('b.png'));
      expect(keys(screen)).toEqual(['열쇠-1', '열쇠-1', '열쇠-2', '열쇠-3', '열쇠-4']);
    });
  });

  it('올리는 동안에는 더 고르거나 뺄 수 없고, 고른 칸만 비운다', async () => {
    await filesScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      const opens = countOpens();
      await pick(screen, file('a.png'));
      expect(textOf(document, STATUS)).toBe('파일 1개를 올리고 있습니다…');
      await pick(screen, file('b.png'));
      await screen.press('[data-dw-as-file-pick]');
      await screen.press(dropButton('a'));
      send(DONE);
      await calm();
      expect([screen.sent().length, opens(), need<HTMLInputElement>(document, INPUT).value]).toEqual([1, 0, '']);
    });
  });

  it('고른 것이 없으면 아무것도 하지 않는다', async () => {
    await filesScreen(async (screen) => {
      await pick(screen);
      need(document, '#dw-as-photos').dispatchEvent(new Event('change', { bubbles: true }));
      need(document, STATUS).dispatchEvent(new Event('change', { bubbles: true }));
      await calm();
      expect(screen.sent()).toEqual([]);
    });
  });

  it.each([['끝나면 옮긴 화면도 새로 읽는다', '<p>다른 화면</p>'], ['돌아온 카드에는 잠금 없이 안내만 뜬다', null]])('올리는 사이 다른 화면으로 옮겼을 때 %s', async (_, html) => {
    await filesScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await pick(screen, file('a.png'));
      await swap(screen, html ?? asCard());
      if (html === null) await screen.press(dropButton('a'));
      expect(lockedCount()).toBe(0);
      send(DONE);
      await calm();
      screen.look('답이 온 뒤');
      screen.wait(300);
      expect([screen.sent().length, screen.count('새로 읽는다')]).toEqual([1, 1]);
    });
  });
});

describe('올린 파일 빼기', () => {
  it('하나를 빼면 남은 장수를 맞추고 다시 누를 수 있다', async () => {
    await filesScreen(async (screen) => {
      screen.replies.push(DONE, DONE);
      await screen.press(dropButton('b/2'));
      expect(screen.sent()).toEqual([[`${FILES}/b%2F2`, { method: 'DELETE', credentials: 'same-origin', headers: { Accept: 'application/json', 'Idempotency-Key': '열쇠-1' } }]]);
      expect(Array.from(document.querySelectorAll('[data-dw-as-send-count]'), (place) => place.textContent)).toEqual(['3', '3']);
      expect(need(document, '[data-dw-as-act="transfer"]').getAttribute('data-count')).toBe('3');
      expect(need(document, STATUS).className).toContain('d-none');
      expect(lockedCount()).toBe(0);
      await screen.press(dropButton('a'));
      expect(keys(screen)).toEqual(['열쇠-1', '열쇠-2']);
      screen.wait(9000);
      expect(screen.count('새로 읽는다')).toBe(0);
    });
  });

  it('마지막 하나를 빼면 잠근 채 바로 새로 읽는다', async () => {
    await filesScreen(async (screen) => {
      need(document, '[data-dw-as-send] ul').innerHTML = '<li><button type="button" data-dw-as-file-drop="a">빼기</button></li>';
      need(document, '[data-dw-as-act="transfer"]').remove();
      const opens = countOpens();
      screen.replies.push(DONE);
      await screen.press(dropButton('a'));
      expect(lockedCount()).toBeGreaterThan(0);
      await screen.press('[data-dw-as-file-pick]');
      expect(opens()).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it.each([
    ['거절', json({ success: false, message: '이미 보낸 파일이에요' }, 409), '이미 보낸 파일이에요'],
    ['끊김', null, '인터넷 연결을 확인하고 다시 해 주세요.'],
  ])('못 빼면 까닭을 적고 그대로 둔다: %s', async (_, answer, text) => {
    await filesScreen(async (screen) => {
      if (answer) screen.replies.push(answer);
      await screen.press(dropButton('a'));
      expect(textOf(document, STATUS)).toBe(text);
      expect(document.querySelectorAll('[data-dw-as-send] li')).toHaveLength(4);
      screen.replies.push(DONE);
      await screen.press(dropButton('a'));
      expect(document.querySelector(dropButton('a'))).toBeNull();
    });
  });

  it('빼는 동안 또 누르면 보내지 않는다', async () => {
    await filesScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await screen.press(dropButton('a'));
      await screen.press(dropButton('c'));
      expect(screen.sent()).toHaveLength(1);
      send(DONE);
      await calm();
    });
  });

  it('빼는 사이 카드가 없는 화면으로 옮겼으면, 돌아와도 새로 읽기 전에는 다시 뺄 수 없다', async () => {
    await filesScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await screen.press(dropButton('a'));
      await swap(screen, '<p>다른 화면</p>');
      send(DONE);
      await calm();
      await swap(screen, asCard());
      await screen.press(dropButton('c'));
      screen.wait(9000);
      expect([screen.sent().length, screen.count('새로 읽는다'), lockedCount()]).toEqual([1, 0, 0]);
    });
  });

  it('카드 밖의 단추는 맡지 않는다', async () => {
    await filesScreen(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<ul><li><button data-dw-as-file-drop="z"></button></li></ul>');
      await screen.press(dropButton('z'));
      expect(screen.sent()).toEqual([]);
    });
  });
});

describe('스위치를 바꾼 탭과 옛 브라우저', () => {
  it('새 카드 스크립트가 먼저 있던 탭에서도 옛 파일 스크립트가 그대로 움직인다', async () => {
    await sameScreen(async (screen) => {
      document.body.innerHTML = asCard();
      await screen.load('새', CARD_SCRIPT);
      await screen.load('옛', CARD_SCRIPT);
      await screen.load('옛', SCRIPT);
      await screen.load('새', SCRIPT);
      screen.replies.push(DONE);
      await pick(screen, file('a.png'));
      screen.wait(300);
      expect([screen.sent().length, screen.count('새로 읽는다'), textOf(document, STATUS)]).toEqual([1, 1, '파일을 올렸습니다.']);
    });
  });

  it('randomUUID 가 없으면 시각과 난수로 열쇠를 만든다', async () => {
    await filesScreen(async (screen) => {
      Object.defineProperty(window.crypto, 'randomUUID', { value: undefined, configurable: true, writable: true });
      vi.spyOn(Date, 'now').mockReturnValue(1_700_000_000_000);
      vi.spyOn(Math, 'random').mockReturnValue(0.123456789);
      await pick(screen, file('a.png'));
      expect(keys(screen)).toEqual([`asf-${(1_700_000_000_000).toString(36)}-${(0.123456789).toString(36).slice(2, 12)}`]);
    });
  });
});
