/** 공장 요청의 [반영 완료] · [완료 해제] · [요청 반려]. 옛 스크립트와 새 엔트리를 같은 칸에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm } from './document';
import { type CardScreen, piece, sameCards } from './transfer-screen';

const REQUEST = 'drawing/workbench-factory-request';
const CHECK = '#factory-request-1 [data-dfr-act="check"]';
const UNCHECK = '#factory-request-2 [data-dfr-act="check"]';
const REJECT = '#factory-request-1 [data-dfr-act="reject"]';
const GO = 'dialog button:last-child';
const CANCEL = 'dialog button:first-child';
const DIALOG_ERROR = 'dialog [role="alert"]';
const ERROR = '[data-dfr-error]';
const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const QUESTION = '반려 사유를 적어 주세요. <b>알림</b>이 가요.';
const OPTIONS = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' } };

const REFUSALS = [
  ['까닭이 글', json({ success: false, error: '이미 닫힌 요청이에요' }, 409), '이미 닫힌 요청이에요'],
  ['까닭이 묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
  ['까닭이 다른 칸에만', json({ success: false, message: '막혔어요' }, 400), FAIL],
  ['됐다는 말이 참이 아님', json({ success: 1 }), FAIL],
  ['빈 답', json(null), FAIL],
  ['인터넷 끊김', () => cut(), FAIL],
  ['JSON 이 아님', page(502), FAIL],
] as const;

/** 템플릿의 공장 요청 두 줄. 앞 요청은 아직 반영하지 않았고 뒤 요청은 반영했다. */
function panel(orderId = '7/가'): string {
  const holder = piece('workbench_fix_requests', '<div class="dfr"', '{%- if factory_requests | selectattr');
  need(holder, '[data-dfr]').setAttribute('data-order-id', orderId);
  const first = need(holder, '[data-dfr-row]');
  first.after(first.cloneNode(true));
  holder.querySelectorAll('[data-dfr-row]').forEach((row, index) => {
    row.id = `factory-request-${index + 1}`;
    row.setAttribute('data-request-id', ['r/1', 'r2'][index] ?? '');
    need(row, '[data-dfr-act="check"]').setAttribute('data-next-checked', String(index === 0));
    need(row, '[data-dfr-act="reject"]').setAttribute('data-confirm', QUESTION);
  });
  return holder.innerHTML;
}

const requests = <T>(scene: (screen: CardScreen) => Promise<T>): Promise<T> => sameCards(async (screen) => {
  const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  document.body.innerHTML = panel();
  await screen.run(REQUEST);
  const read = await scene(screen);
  warn.mockRestore();
  return read;
});

const button = (selector: string): HTMLButtonElement => need<HTMLButtonElement>(document, selector);
const isDisabled = (...selectors: string[]): boolean[] => selectors.map((selector) => button(selector).disabled);

async function write(screen: CardScreen, text: string): Promise<void> {
  need<HTMLTextAreaElement>(document, 'dialog textarea').value = text;
  await screen.fire('dialog textarea', 'input');
}

describe('반영 완료 · 완료 해제', () => {
  it.each([[CHECK, 'r%2F1', true], [UNCHECK, 'r2', false]])('바로 저장하고 새로 읽는다: %s', async (selector, requestId, isChecked) => {
    await requests(async (screen) => {
      screen.replies.push(json({ success: true }));
      await screen.press(selector);
      expect(screen.sent()).toEqual([[`/api/orders/7%2F%EA%B0%80/drawing/fix/requests/${requestId}/check`, { ...OPTIONS, body: `{"checked":${isChecked}}` }]]);
      expect([screen.count('새로 읽는다'), button(selector).disabled]).toEqual([1, true]);
      await screen.press(REJECT);
      expect(document.querySelector('dialog')).toBeNull();
    });
  });

  it.each(REFUSALS)('저장하지 못하면 칸 아래에 까닭을 적고, 다시 누르면 지운다: %s', async (_, answer, text) => {
    await requests(async (screen) => {
      screen.replies.push(answer);
      await screen.press(CHECK);
      expect([textOf(document, ERROR), need(document, ERROR).hidden, button(CHECK).disabled, screen.count('새로 읽는다')]).toEqual([text, false, false, 0]);
      await screen.press(REJECT);
      expect([textOf(document, ERROR), need(document, ERROR).hidden]).toEqual(['', true]);
    });
  });

  it('까닭을 적을 자리가 없어도 다시 누를 수 있다', async () => {
    await requests(async (screen) => {
      need(document, ERROR).remove();
      screen.replies.push(json({ success: false }));
      await screen.press(CHECK);
      expect(button(CHECK).disabled).toBe(false);
    });
  });

  it('칸 밖의 단추나 다른 자리를 누르면 아무 일도 하지 않는다', async () => {
    await requests(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<button data-dfr-act="check" id="outside"></button>');
      await screen.press('#outside');
      await screen.press('.dfr-src');
      expect(screen.sent()).toEqual([]);
      expect((screen.log as unknown[][]).filter(([what]) => what === '누른다').map((line) => line[2])).toEqual([false, false]);
    });
  });
});

describe('요청 반려', () => {
  it('사유를 묻고, 저장하고, 새로 읽는다', async () => {
    await requests(async (screen) => {
      await screen.press(REJECT);
      expect(document.body.lastElementChild?.outerHTML).toBe('<dialog class="dfx-dialog dwp-dialog dfr-dialog" aria-label="요청 반려" open=""><div class="dfx-dialog__head">요청 반려</div>'
        + '<div class="dfx-dialog__body"><p class="dwp-dialog__text" id="dfr-reject-text">반려 사유를 적어 주세요. &lt;b&gt;알림&lt;/b&gt;이 가요.</p>'
        + '<textarea class="dfr-note-input" rows="3" aria-labelledby="dfr-reject-text"></textarea><p class="dfx-error dfr-dialog-error" role="alert" hidden=""></p></div>'
        + '<div class="dfx-dialog__foot"><button class="dfx-btn dfx-btn--cancel" type="button">취소</button><button class="dfx-btn dwp-btn--stop" type="button">요청 반려</button></div></dialog>');
      expect(document.activeElement).toBe(need(document, 'dialog textarea'));
      await write(screen, '  실측과 같아요\n그대로 만들어 주세요 ');
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      expect(screen.sent()).toEqual([['/api/orders/7%2F%EA%B0%80/drawing/fix/requests/r%2F1/reject', { ...OPTIONS, body: '{"note":"실측과 같아요\\n그대로 만들어 주세요"}' }]]);
      expect([screen.count('새로 읽는다'), ...isDisabled(GO, CANCEL)]).toEqual([1, true, true]);
    });
  });

  it('사유를 비우면 보내지 않고, 적기 시작하면 까닭을 지운다', async () => {
    await requests(async (screen) => {
      await screen.press(REJECT);
      await write(screen, ' \n ');
      button(GO).focus();
      await screen.press(GO);
      expect([textOf(document, DIALOG_ERROR), need(document, DIALOG_ERROR).hidden, screen.sent().length]).toEqual(['반려 사유를 적어 주세요.', false, 0]);
      expect(document.activeElement).toBe(need(document, 'dialog textarea'));
      await write(screen, '  ');
      expect(need(document, DIALOG_ERROR).hidden).toBe(false);
      await write(screen, '실');
      expect([textOf(document, DIALOG_ERROR), need(document, DIALOG_ERROR).hidden]).toEqual(['', true]);
    });
  });

  it('물을 글이 없어도 묻는다', async () => {
    await requests(async (screen) => {
      button(REJECT).removeAttribute('data-confirm');
      await screen.press(REJECT);
      expect(textOf(document, '.dwp-dialog__text')).toBe('');
    });
  });

  it.each([
    ['단추', (screen: CardScreen) => screen.press(CANCEL)],
    ['Esc', async () => { need<HTMLDialogElement>(document, 'dialog').close(); await calm(); }],
  ])('그만두면 보내지 않고, 다시 누르면 빈 창이 뜬다: %s', async (_, leave) => {
    await requests(async (screen) => {
      await screen.press(REJECT);
      await write(screen, '적다 만 사유');
      await leave(screen);
      expect([screen.sent().length, document.querySelector('dialog')]).toEqual([0, null]);
      await screen.press(REJECT);
      expect([document.querySelectorAll('dialog').length, need<HTMLTextAreaElement>(document, 'dialog textarea').value]).toEqual([1, '']);
    });
  });

  it.each(REFUSALS)('저장하지 못하면 창 안에 까닭을 적고, 적은 사유로 다시 보낼 수 있다: %s', async (_, answer, text) => {
    await requests(async (screen) => {
      await screen.press(REJECT);
      await write(screen, '사유');
      screen.replies.push(answer, json({ success: true }));
      await screen.press(GO);
      expect([textOf(document, DIALOG_ERROR), textOf(document, ERROR), ...isDisabled(GO, CANCEL), screen.count('새로 읽는다')]).toEqual([text, '', false, false, 0]);
      const late = delayed();
      screen.replies.unshift(late.reply);
      await screen.press(GO);
      expect([need(document, DIALOG_ERROR).hidden, ...isDisabled(GO, CANCEL)]).toEqual([true, true, true]);
      late.send(json({ success: true }));
      await calm();
      expect([screen.sent().length, screen.count('새로 읽는다')]).toEqual([2, 1]);
    });
  });

  it('창을 모르는 브라우저에서는 화면에 펼쳐 놓는다', async () => {
    const { showModal } = HTMLDialogElement.prototype;
    Object.assign(HTMLDialogElement.prototype, { showModal: undefined });
    try {
      await requests(async (screen) => {
        await screen.press(REJECT);
        expect(need(document, 'dialog').getAttribute('open')).toBe('');
      });
    } finally {
      Object.assign(HTMLDialogElement.prototype, { showModal });
    }
  });
});

describe('저장하는 사이', () => {
  it('다른 단추를 눌러도 듣지 않고, 실패하면 다시 누를 수 있다', async () => {
    await requests(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(CHECK);
      expect(button(CHECK).disabled).toBe(true);
      await screen.press(UNCHECK);
      await screen.press(REJECT);
      expect([screen.sent().length, document.querySelector('dialog')]).toEqual([1, null]);
      late.send(json({ success: false, error: '바빠요' }));
      await calm();
      await screen.press(UNCHECK);
      expect(screen.sent()).toHaveLength(2);
    });
  });

  it('다른 화면에 갔다 와도 저장이 끝나기 전에는 듣지 않고, 끝나면 새로 읽는다', async () => {
    await requests(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(CHECK);
      document.body.innerHTML = panel('8');
      await screen.run(REQUEST);
      await screen.press(CHECK);
      late.send(json({ success: true }));
      await calm();
      expect([screen.sent().length, screen.count('새로 읽는다')]).toEqual([1, 1]);
    });
  });

  it('반려 창을 띄운 채 화면이 바뀌어도 창이 남고, 물은 요청으로 저장한다', async () => {
    await requests(async (screen) => {
      await screen.press(REJECT);
      await write(screen, '적던 사유');
      const dialog = need(document, 'dialog');
      need(document, '[data-dfr]').outerHTML = panel('8');
      await screen.run(REQUEST);
      expect(document.contains(dialog)).toBe(true);
      screen.replies.push(json({ success: false, error: '바빠요' }));
      await screen.press(GO);
      expect(screen.sent()[0]?.[0]).toBe('/api/orders/7%2F%EA%B0%80/drawing/fix/requests/r%2F1/reject');
      expect([textOf(document, DIALOG_ERROR), textOf(document, ERROR)]).toEqual(['바빠요', '']);
    });
  });
});

it.each([['옛', '새'], ['새', '옛'], ['새', '새']] as const)('화면을 갈아 끼워도 한 번만 묻고 한 번만 보낸다: %s → %s', async (...sides) => {
  await sameCards(async (screen) => {
    for (const side of sides) {
      document.body.innerHTML = panel();
      await screen.load(side, REQUEST);
    }
    await screen.press(REJECT);
    expect(document.querySelectorAll('dialog')).toHaveLength(1);
    screen.replies.push(json({ success: true }));
    await screen.press(CHECK);
    expect(screen.sent()).toHaveLength(1);
  });
});
