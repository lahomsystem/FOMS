/** 휴대폰 전달 취소 경고 창. 옛 스크립트와 새 엔트리를 같은 창에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm, hung } from './document';
import { type CardScreen, piece, sameCards } from './transfer-screen';

const WARN = 'foms/drawing-cancel-warn-mobile';
const MODAL = '#dwCancelWarnMobileModal';
const URGENT = '[data-dw-cancel-warn-urgent]';
const CONFIRM = '[data-dw-cancel-warn-confirm]';
const ERROR = '[data-dw-cancel-warn-error]';
const FAILED = '전달 취소에 실패했어요.';
const BROKEN = '전달 취소 중 오류가 났어요. 잠시 뒤 다시 눌러 주세요.';
const NO_CALL = '긴급 호출 창을 열 수 없어요. 화면을 새로고침한 뒤 다시 눌러 주세요.';

function modalHtml(orderId = '7/가'): string {
  const holder = piece('workbench_mobile_handoff', '<div class="modal fade foms-drawing-cancel-warn"', '{% endif %}\n</div>');
  need(holder, MODAL).setAttribute('data-order-id', orderId);
  need(holder, URGENT).setAttribute('data-urgent-message', '고객에게 보낸 도면을 전달 취소하려고 해요.');
  return holder.innerHTML;
}

/** 창이 떠 있는 장면. 부트스트랩은 닫으라는 말만 적고, 다 닫혔다는 신호는 시험이 보낸다. */
const warned = <T>(scene: (screen: CardScreen) => Promise<T>, html = modalHtml()): Promise<T> => sameCards(async (screen) => {
  document.body.innerHTML = html;
  document.querySelector(MODAL)?.classList.add('show');
  hung.bootstrap = { Modal: { getOrCreateInstance: (modal: Element) => ({ hide: () => { screen.log.push(['닫는다', modal.id]); } }) } };
  hung.fomsUrgentCall = { open: (call: unknown) => { screen.log.push(['긴급 호출', call]); } };
  await screen.run(WARN);
  return scene(screen);
});

const calls = (screen: CardScreen): unknown[] => (screen.log as unknown[][]).filter(([what]) => what === '긴급 호출').map(([, call]) => call);
const isOff = (selector: string): boolean => need<HTMLButtonElement>(document, selector).disabled;

describe('영업에게 먼저 알리기', () => {
  it('경고 창이 닫힌 뒤에 긴급 호출 창을 한 번만 연다', async () => {
    await warned(async (screen) => {
      await screen.press(`${URGENT} i`);
      expect([screen.count('닫는다'), calls(screen).length, isOff(URGENT)]).toEqual([1, 0, true]);
      need<HTMLButtonElement>(document, URGENT).disabled = false;
      await screen.press(URGENT);
      expect(screen.count('닫는다')).toBe(1);
      await screen.fire(MODAL, 'hidden.bs.modal');
      expect(calls(screen)).toEqual([{ orderId: '7/가', team: 'SALES', message: '고객에게 보낸 도면을 전달 취소하려고 해요.' }]);
      expect(isOff(URGENT)).toBe(false);
      await screen.fire(MODAL, 'shown.bs.modal');
      await screen.fire(MODAL, 'hidden.bs.modal');
      expect([screen.count('닫는다'), calls(screen).length]).toEqual([1, 1]);
      await screen.press(URGENT);
      await screen.fire(MODAL, 'hidden.bs.modal');
      expect(calls(screen)).toHaveLength(2);
    });
  });

  it('창이 열리는 중이면 다 열린 뒤에 한 번 더 닫는다', async () => {
    await warned(async (screen) => {
      await screen.press(URGENT);
      await screen.fire(MODAL, 'shown.bs.modal');
      await screen.fire(MODAL, 'shown.bs.modal');
      expect(screen.count('닫는다')).toBe(2);
    });
  });

  it.each([
    ['창이 이미 닫혔다', () => need(document, MODAL).classList.remove('show')],
    ['부트스트랩이 없다', () => { delete hung.bootstrap; }],
    ['부트스트랩에 창이 없다', () => { hung.bootstrap = {}; }],
  ])('닫을 창이 없으면 바로 연다: %s', async (_, prepare) => {
    await warned(async (screen) => {
      prepare();
      await screen.press(URGENT);
      expect([screen.count('닫는다'), calls(screen).length, isOff(URGENT)]).toEqual([0, 1, false]);
    });
  });

  it.each([[600, 500], [500, 500], [0, 0]])('글이 %i 자면 %i 자만 넘긴다', async (length, kept) => {
    await warned(async (screen) => {
      need(document, URGENT).setAttribute('data-urgent-message', '가'.repeat(length));
      need(document, MODAL).classList.remove('show');
      await screen.press(URGENT);
      expect(calls(screen)).toEqual([{ orderId: '7/가', team: 'SALES', message: '가'.repeat(kept) }]);
    });
  });

  it.each([undefined, {}])('긴급 호출 창이 없으면 알린다: %j', async (call) => {
    await warned(async (screen) => {
      hung.fomsUrgentCall = call;
      need(document, MODAL).classList.remove('show');
      await screen.press(URGENT);
      expect(screen.log).toContainEqual(['알린다', NO_CALL, 'error']);
      delete hung.fomsShowToast;
      await screen.press(URGENT);
      expect(screen.log).toContainEqual(['경고 창', NO_CALL]);
    });
  });
});

describe('그래도 취소', () => {
  it('다시 묻지 않고 한 번만 취소하고 상세로 옮긴다', async () => {
    await warned(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(CONFIRM);
      // 잠긴 단추 안의 글을 눌러도 문서까지 알려지는 브라우저가 있다.
      need(document, CONFIRM).append(document.createElement('i'));
      need(document, `${CONFIRM} i`).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      late.send(json({ success: true, message: '취소했습니다' }));
      await calm();
      expect(screen.sent()).toEqual([['/api/orders/7%2F%EA%B0%80/cancel-transfer', {
        method: 'POST', credentials: 'same-origin', headers: { Accept: 'application/json' }, body: undefined,
      }]]);
      expect(screen.log).toContainEqual(['알린다', '취소했습니다', 'success']);
      expect(screen.log).toContainEqual(['옮긴다', '/erp/drawing-workbench/7%2F%EA%B0%80?tab=timeline']);
      expect([screen.count('묻는다'), isOff(CONFIRM)]).toEqual([0, true]);
    });
  });

  it('서버가 글을 주지 않으면 정해 둔 글로 알린다', async () => {
    await warned(async (screen) => {
      screen.replies.push(json({ success: true }));
      await screen.press(CONFIRM);
      expect(screen.toasts).toEqual(['전달을 취소했어요.']);
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, message: '이미 확정했어요' }, 409), '이미 확정했어요'],
    ['까닭이 묶음', json({ success: false, message: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 다른 칸에만', json({ success: false, error: '막혔어요' }, 400), FAILED],
    ['까닭 없음', json({}), FAILED],
    ['인터넷 끊김', () => cut(), BROKEN],
    ['JSON 이 아님', page(502), BROKEN],
  ])('취소하지 못하면 창에 까닭을 적고 다시 누를 수 있다: %s', async (_, answer, text) => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    await warned(async (screen) => {
      screen.replies.push(answer);
      await screen.press(CONFIRM);
      expect(textOf(document, ERROR)).toBe(text);
      expect([need(document, ERROR).hidden, isOff(CONFIRM), screen.count('옮긴다'), screen.toasts.length]).toEqual([false, false, 0, 0]);
      need(document, ERROR).remove();
      screen.replies.push(answer);
      await screen.press(CONFIRM);
      expect(screen.log).toContainEqual(['알린다', text, 'error']);
    });
    error.mockRestore();
  });

  it('답을 기다리는 사이 화면이 바뀌어도 취소한 주문으로 옮긴다', async () => {
    await warned(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(CONFIRM);
      document.body.innerHTML = modalHtml('8');
      await screen.run(WARN);
      late.send(json({ success: true }));
      await calm();
      expect(screen.log).toContainEqual(['옮긴다', '/erp/drawing-workbench/7%2F%EA%B0%80?tab=timeline']);
      expect(isOff(CONFIRM)).toBe(false);
    });
  });
});

it('주문 번호가 없거나 다른 곳을 누르면 아무 일도 없다', async () => {
  await warned(async (screen) => {
    await screen.press(`${MODAL} h5`);
    await screen.press(URGENT);
    await screen.press(CONFIRM);
    document.body.insertAdjacentHTML('beforeend', '<button data-dw-cancel-warn-confirm id="outside"></button>');
    await screen.press('#outside');
    expect([screen.sent().length, calls(screen).length, screen.count('닫는다')]).toEqual([0, 0, 0]);
    expect((screen.log as unknown[][]).filter(([what]) => what === '누른다').map((line) => line[2])).toEqual([false, true, true, false]);
  }, modalHtml(''));
});

it.each([['옛', '새'], ['새', '옛'], ['새', '새']] as const)('화면을 갈아 끼워도 한 번만 취소한다: %s → %s', async (...sides) => {
  await sameCards(async (screen) => {
    for (const side of sides) {
      document.body.innerHTML = modalHtml('8');
      await screen.load(side, WARN);
    }
    screen.replies.push(json({ success: true }));
    await screen.press(CONFIRM);
    expect([screen.sent().length, screen.count('옮긴다')]).toEqual([1, 1]);
  });
});
