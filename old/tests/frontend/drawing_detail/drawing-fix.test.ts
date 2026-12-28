/** '공장 진행' 칸의 [수정 시작] · [수정 취소]. 옛 스크립트와 새 엔트리를 같은 칸에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm } from './document';
import { type CardScreen, piece, sameCards } from './transfer-screen';

const FIX = 'drawing/workbench-drawing-fix';
const START = '[data-dwp-act="start"]';
const STOP = '[data-dwp-act="stop"]';
const GO = 'dialog button:last-child';
const CANCEL = 'dialog button:first-child';
const ERROR = '[data-dwp-error]';
const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const QUESTION = '도면 1 <수정>을 시작할까요?';

/** 템플릿의 '공장 진행' 칸. 앞 단추는 시트로, 뒤 단추는 도면 key 로 가리킨다. */
function panel(orderId = '7/가'): string {
  const holder = piece('workbench_fix_progress', '<details', '{%- if fix_progress.can_fix %}');
  need(holder, '[data-dwp]').setAttribute('data-order-id', orderId);
  const [stop, start] = [need(holder, STOP), need(holder, START)];
  start.setAttribute('data-confirm', QUESTION);
  start.setAttribute('data-sheet-id', 's1');
  start.setAttribute('data-key', 'k/1.png');
  start.innerHTML = '<i>수정 시작</i>';
  stop.setAttribute('data-confirm', '수정을 취소할까요?');
  stop.setAttribute('data-key', 'k/2.png');
  return holder.innerHTML;
}

const factory = <T>(scene: (screen: CardScreen) => Promise<T>, html = panel()): Promise<T> => sameCards(async (screen) => {
  document.body.innerHTML = html;
  await screen.run(FIX);
  return scene(screen);
});

const bodies = (screen: CardScreen): unknown[] => screen.sent().map(([url, options]) => [url, JSON.parse((options as { body: string }).body)]);
const button = (selector: string): HTMLButtonElement => need<HTMLButtonElement>(document, selector);

describe('수정 시작 · 취소', () => {
  it('묻고, 저장하고, 새로 읽는다', async () => {
    await factory(async (screen) => {
      await screen.press(`${START} i`);
      expect(document.body.lastElementChild?.outerHTML).toBe('<dialog class="dfx-dialog dwp-dialog" aria-label="수정 시작" open=""><div class="dfx-dialog__head">수정 시작</div>'
        + '<div class="dfx-dialog__body"><p class="dwp-dialog__text">도면 1 &lt;수정&gt;을 시작할까요?</p></div><div class="dfx-dialog__foot">'
        + '<button class="dfx-btn dfx-btn--cancel" type="button">취소</button><button class="dfx-btn dfx-btn--go" type="button">수정 시작</button></div></dialog>');
      expect(document.activeElement).toBe(button(GO));
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      expect(screen.sent()).toEqual([['/api/orders/7%2F%EA%B0%80/drawing/fix/start', {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: '{"targets":[{"sheet_id":"s1"}]}',
      }]]);
      expect([screen.count('새로 읽는다'), button(START).disabled, document.querySelector('dialog')]).toEqual([1, true, null]);
      await screen.press(STOP);
      expect(document.querySelector('dialog')).toBeNull();
    });
  });

  it('시트가 없는 도면은 도면 key 로 취소한다', async () => {
    await factory(async (screen) => {
      await screen.press(STOP);
      expect(textOf(document, 'dialog')).toBe('수정 취소수정을 취소할까요?닫기수정 취소');
      expect(button(GO).className).toBe('dfx-btn dwp-btn--stop');
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      expect(bodies(screen)).toEqual([['/api/orders/7%2F%EA%B0%80/drawing/fix/stop', { targets: [{ key: 'k/2.png' }] }]]);
    });
  });

  it('물을 글과 도면 값이 없어도 묻고 보낸다', async () => {
    await factory(async (screen) => {
      ['data-confirm', 'data-key', 'data-sheet-id'].forEach((name) => button(STOP).removeAttribute(name));
      button(STOP).setAttribute('data-dwp-act', '모름');
      await screen.press('[data-dwp-act="모름"]');
      expect(textOf(document, '.dwp-dialog__text')).toBe('');
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      expect((bodies(screen)[0] as unknown[])[1]).toEqual({ targets: [{ key: '' }] });
    });
  });

  it.each([['단추', (screen: CardScreen) => screen.press(CANCEL)], ['Esc', async () => { need<HTMLDialogElement>(document, 'dialog').close(); await calm(); }]])('그만두면 보내지 않고, 다시 누를 수 있다: %s', async (_, leave) => {
    await factory(async (screen) => {
      await screen.press(START);
      await leave(screen);
      expect([screen.sent().length, button(START).disabled, document.querySelector('dialog')]).toEqual([0, false, null]);
      await screen.press(START);
      expect(document.querySelectorAll('dialog')).toHaveLength(1);
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, error: '이미 고치는 중이에요' }, 409), '이미 고치는 중이에요'],
    ['까닭이 묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 다른 칸에만', json({ success: false, message: '막혔어요' }, 400), FAIL],
    ['됐다는 말이 참이 아님', json({ success: 1 }), FAIL],
    ['빈 답', json(null), FAIL],
    ['인터넷 끊김', () => cut(), FAIL],
    ['JSON 이 아님', page(502), FAIL],
  ])('저장하지 못하면 칸 아래에 까닭을 적고, 다시 누르면 지운다: %s', async (_, answer, text) => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    await factory(async (screen) => {
      await screen.press(START);
      screen.replies.push(answer);
      await screen.press(GO);
      expect([textOf(document, ERROR), need(document, ERROR).hidden, button(START).disabled, screen.count('새로 읽는다')]).toEqual([text, false, false, 0]);
      await screen.press(START);
      expect([textOf(document, ERROR), need(document, ERROR).hidden]).toEqual(['', true]);
    });
    warn.mockRestore();
  });

  it('까닭을 적을 자리가 없어도 다시 누를 수 있다', async () => {
    await factory(async (screen) => {
      need(document, ERROR).remove();
      await screen.press(START);
      screen.replies.push(json({ success: false }));
      await screen.press(GO);
      expect(button(START).disabled).toBe(false);
    });
  });

  it.each([true, false])('창을 모르는 브라우저에서는 확인 창으로 묻는다: %s', async (agrees) => {
    const { showModal } = HTMLDialogElement.prototype;
    Object.assign(HTMLDialogElement.prototype, { showModal: undefined });
    try {
      await factory(async (screen) => {
        screen.agrees = agrees;
        screen.replies.push(json({ success: true }));
        await screen.press(START);
        expect(screen.log).toContainEqual(['묻는다', QUESTION]);
        expect([screen.sent().length, document.querySelector('dialog')]).toEqual([agrees ? 1 : 0, null]);
      });
    } finally {
      Object.assign(HTMLDialogElement.prototype, { showModal });
    }
  });

  it('칸 밖의 단추나 다른 자리를 누르면 묻지 않는다', async () => {
    await factory(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<button data-dwp-act="start" id="outside"></button>');
      await screen.press('#outside');
      await screen.press('summary span');
      expect(document.querySelector('dialog')).toBeNull();
      expect((screen.log as unknown[][]).filter(([what]) => what === '누른다').map((line) => line[2])).toEqual([false, false]);
    });
  });
});

describe('저장하는 사이', () => {
  it('다른 단추를 눌러도 묻지 않고, 실패하면 다시 누를 수 있다', async () => {
    await factory(async (screen) => {
      const late = delayed();
      await screen.press(START);
      screen.replies.push(late.reply);
      await screen.press(GO);
      await screen.press(STOP);
      expect(document.querySelector('dialog')).toBeNull();
      late.send(json({ success: false, error: '바빠요' }));
      await calm();
      await screen.press(STOP);
      expect(document.querySelectorAll('dialog')).toHaveLength(1);
    });
  });

  it('다른 화면에 갔다 와도 저장이 끝나기 전에는 묻지 않고, 끝나면 새로 읽는다', async () => {
    await factory(async (screen) => {
      const late = delayed();
      await screen.press(START);
      screen.replies.push(late.reply);
      await screen.press(GO);
      document.body.innerHTML = panel('8');
      await screen.run(FIX);
      await screen.press(START);
      expect(document.querySelector('dialog')).toBeNull();
      late.send(json({ success: true }));
      await calm();
      expect([screen.sent().length, screen.count('새로 읽는다')]).toEqual([1, 1]);
    });
  });

  it('묻는 창을 띄운 채 화면이 바뀌어도 물은 주문으로 저장한다', async () => {
    await factory(async (screen) => {
      await screen.press(START);
      const dialog = need(document, 'dialog');
      document.body.innerHTML = panel('8');
      document.body.append(dialog);
      await screen.run(FIX);
      screen.replies.push(json({ success: false, error: '바빠요' }));
      await screen.press(GO);
      expect((bodies(screen)[0] as unknown[])[0]).toBe('/api/orders/7%2F%EA%B0%80/drawing/fix/start');
      expect(textOf(document, ERROR)).toBe('');
    });
  });
});

it.each([['옛', '새'], ['새', '옛'], ['새', '새']] as const)('화면을 갈아 끼워도 한 번만 묻는다: %s → %s', async (...sides) => {
  await sameCards(async (screen) => {
    for (const side of sides) {
      document.body.innerHTML = panel();
      await screen.load(side, FIX);
    }
    await screen.press(START);
    expect(document.querySelectorAll('dialog')).toHaveLength(1);
  });
});
