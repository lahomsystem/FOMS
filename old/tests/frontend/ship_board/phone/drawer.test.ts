import { expect, test, vi } from 'vitest';
import { cut, delayed, page } from '../../support/server';
import type { Watch } from '../watched';
import { useHandClock } from '../watched';
import { answerSheets, look, part, play, press, sheetOf, swap, tellSwapped } from './scenes';

useHandClock();

const isOpen = (): boolean => document.querySelector('[data-ship-ph]')?.classList.contains('is-drawer') ?? false;

test('줄을 누르면 세부를 받아 열고, 닫으면 그 줄로 돌아온다', async () => {
  const seen = await play(async (watch) => {
    await press(watch, '#name-1');
    expect(watch.find('#text').textContent).toBe('주문 1');
    expect(watch.find('#row-1').className).toBe('is-open');
    await press(watch, '#close-1');
    expect(isOpen()).toBe(false);
    await press(watch, '#row-2');
    await press(watch, '#dim');
    await press(watch, '#dim');
    await press(watch, '#outside');
    await press(watch, '#text');
  });
  expect(seen.calls).toContainEqual(['look', 'close-1', 'ship-ph-lock', 242]);
  expect(seen.calls).toContainEqual(['look', 'row-1', '', 242]);
});

test.each([['서버 오류', page(500)], ['끊긴 인터넷', cut]])('%s면 까닭을 보이고 다시 받는다', async (_, failure) => {
  await play(async (watch) => {
    await press(watch, '#row-1');
    expect(watch.find('[data-ship-ph-body]').textContent).toBe('세부를 못 불러왔어요.다시 불러오기');
    await press(watch, '.ship-ph-btn');
    await press(watch, '.ship-ph-btn');
    expect(watch.find('#text').textContent).toBe('주문 1');
    await press(watch, '#dim');
  }, { answers: (server) => {
    let tries = 0;
    server.on('GET /sheet/1', () => { tries += 1; return tries < 3 ? failure : part(sheetOf(1)); });
  } });
});

test('실패한 창을 닫은 뒤 남은 단추를 눌러도 다시 받지 않는다', async () => {
  const seen = await play(async (watch) => {
    await press(watch, '#row-1');
    await press(watch, '#dim');
    await press(watch, '.ship-ph-btn');
  }, { answers: (server) => server.on('GET /sheet/1', () => page(500)) });
  expect(seen.requests).toHaveLength(1);
});

type Slow = ReturnType<typeof delayed>;

test.each<[string, (watch: Watch) => Promise<void>]>([
  ['닫은 뒤', (watch) => press(watch, '#dim')],
  ['다른 줄을 연 뒤', (watch) => press(watch, '#row-2')],
  ['조각이 바뀐 뒤', (watch) => watch.step(() => tellSwapped({ source: 'tablet-sheet' }))],
  ['화면을 다시 연 뒤', (watch) => watch.step(() => swap())],
  ['다른 화면으로 떠난 뒤', (watch) => watch.step(() => swap(true))],
])('%s에 늦게 온 답은 버린다', async (_, act) => {
  for (const late of [part(sheetOf(1)), page(500)]) {
    let slow: Slow | undefined;
    await play(async (watch) => {
      await press(watch, '#row-1');
      await act(watch);
      look(watch);
      await watch.step(() => slow?.send(late));
      look(watch);
      expect(document.body.textContent).not.toContain('주문 1');
      expect(document.body.textContent).not.toContain('못 불러왔어요');
    }, { answers: (server) => {
      answerSheets(server);
      slow = delayed();
      const { reply } = slow;
      server.on('GET /sheet/1', () => reply);
    } });
  }
});

test('조각만 바뀌면 열린 창은 그대로 두고, 닫을 때 줄로 돌아가지 않는다', async () => {
  const seen = await play(async (watch) => {
    await press(watch, '#row-1');
    await watch.step(() => tellSwapped({ source: 'tablet-sheet' }));
    look(watch);
    expect(isOpen()).toBe(true);
    await press(watch, '#close-1');
  });
  expect(seen.calls[seen.calls.length - 1]).toEqual(['look', 'close-1', '', 242]);
});

test('화면을 다시 열거나 떠나면 뒤 화면 잠금을 풀고, 다시 연 화면에서도 한 번만 받는다', async () => {
  const seen = await play(async (watch) => {
    await press(watch, '#row-1');
    await watch.step(() => swap());
    look(watch);
    expect(document.documentElement.className).toBe('');
    await press(watch, '#row-1');
    await watch.step(() => swap(true));
    expect(document.documentElement.className).toBe('');
    await watch.step(() => swap());
    await press(watch, '#row-2');
  });
  expect(seen.requests).toHaveLength(3);
});

test('고른 날짜 칩이 보이게 칩 줄을 민다', async () => {
  const seen = await play(async (watch) => {
    await watch.step(() => swap());
    look(watch);
    watch.find('[data-ship-ph-chips]').scrollLeft = 0;
    watch.find('#chip-2').className = '';
    watch.find('#chip-1').className = 'is-sel';
    await watch.step(() => tellSwapped());
    look(watch);
  });
  expect(seen.calls[seen.calls.length - 2]).toEqual(['look', '', '', 242]);
  expect(seen.calls[seen.calls.length - 1]).toEqual(['look', '', '', 0]);
});

test('도면은 처음 펼칠 때 한 번만 받아 큰 그림 보기에 묶는다', async () => {
  const seen = await play(async (watch) => {
    Object.assign(window, { fomsMountErpAttachmentPreviewGalleries: (box: Element) => watch.note('mount', box.innerHTML) });
    await press(watch, '#row-1');
    await press(watch, '#drawings-icon');
    await press(watch, '#drawings');
    await press(watch, '#drawings');
    expect(watch.find('[data-ship-ph-drawings-box]').hidden).toBe(false);
  });
  expect(seen.requests.map(({ path }) => path)).toEqual(['/sheet/1', '/drawings/1']);
  expect(seen.calls.filter(([name]) => name === 'mount')).toHaveLength(1);
});

test('도면을 못 받으면 알리고, 다시 누르면 다시 받는다', async () => {
  await play(async (watch) => {
    await press(watch, '#row-1');
    await press(watch, '#drawings');
    expect(watch.find('[data-ship-ph-drawings-box]').textContent).toBe('도면을 못 불러왔어요. 다시 눌러 보세요.');
    await press(watch, '#drawings');
    expect(watch.find('#drawing').id).toBe('drawing');
  }, { answers: (server) => {
    answerSheets(server);
    let tries = 0;
    server.on('GET /drawings/1', () => { tries += 1; return tries < 2 ? page(500) : part('<img id="drawing" alt="도면">'); });
  } });
});

test.each([true, false])('다른 날을 고르면 바로 보낸다 (requestSubmit 있음: %s)', async (hasRequest) => {
  const seen = await play(async (watch) => {
    const form = watch.find<HTMLFormElement>('#days');
    const note = (event: Event): void => { event.preventDefault(); watch.note('submit', event.type, form.innerHTML); };
    // 흉내 브라우저는 단추를 누를 때도 requestSubmit 을 불러, 없는 척할 때는 단추를 눌렀는지까지만 본다.
    if (!hasRequest) Object.defineProperty(form, 'requestSubmit', { value: undefined });
    form.addEventListener(hasRequest ? 'submit' : 'click', note);
    const day = watch.find<HTMLInputElement>('#day');
    await watch.step(() => day.dispatchEvent(new Event('change', { bubbles: true })));
    day.value = '2026-12-16';
    await watch.step(() => day.dispatchEvent(new Event('change', { bubbles: true })));
    await watch.step(() => form.dispatchEvent(new Event('change', { bubbles: true })));
  });
  expect(seen.calls.filter(([name]) => name === 'submit')).toHaveLength(1);
});

const typeKey = async (watch: Watch, key: string, shiftKey = false): Promise<void> => {
  const event = new KeyboardEvent('keydown', { key, shiftKey, bubbles: true, cancelable: true });
  await watch.step(() => document.body.dispatchEvent(event));
  watch.note('key', key, event.defaultPrevented);
  look(watch);
};

test('Tab 은 창 안에서 돌고 Esc 는 창을 닫는다', async () => {
  const seen = await play(async (watch) => {
    await typeKey(watch, 'Escape');
    await press(watch, '#row-1');
    for (const [from, isBack] of [['close-1', true], ['edit', false], ['memo', false], ['memo', true], ['edit', true], ['close-1', false], ['outside', true], ['outside', false]] as const) {
      watch.find(`#${from}`).focus();
      await typeKey(watch, 'Tab', isBack);
    }
    await typeKey(watch, 'a');
    await typeKey(watch, 'Escape');
    expect(isOpen()).toBe(false);
  });
  expect(seen.calls.filter(([name]) => name === 'look').slice(2, 5).map(([, focus]) => focus)).toEqual(['close-1', 'edit', 'close-1']);
});

test('보이지 않는 칸은 Tab 차례에서 빼고, 갈 곳이 없으면 그냥 둔다', async () => {
  await play(async (watch) => {
    await press(watch, '#row-1');
    vi.mocked(Element.prototype.getClientRects).mockImplementation(function rects(this: Element) {
      return (this.id === 'edit' ? [] : [{}]) as unknown as DOMRectList;
    });
    watch.find('#call').focus();
    await typeKey(watch, 'Tab');
    expect(document.activeElement?.id).toBe('close-1');
    vi.mocked(Element.prototype.getClientRects).mockReturnValue([] as unknown as DOMRectList);
    await typeKey(watch, 'Tab');
    vi.mocked(Element.prototype.getClientRects).mockReturnValue([{}] as unknown as DOMRectList);
  });
});

test.each(['offcanvas show', 'modal show'])('위에 다른 창(%s)이 떠 있으면 키를 넘긴다', async (name) => {
  await play(async (watch) => {
    await press(watch, '#row-1');
    const cover = document.createElement('div');
    cover.className = name;
    document.body.append(cover);
    await typeKey(watch, 'Escape');
    await typeKey(watch, 'Tab');
    expect(isOpen()).toBe(true);
    cover.remove();
    await typeKey(watch, 'Escape');
    expect(isOpen()).toBe(false);
  });
});
