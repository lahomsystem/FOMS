/** 주문 목록의 시작 파일이 늦게 오거나 두 번 돌아도 한 번씩만 움직이는지 본다. 셸은 화면을 갈아 끼울 때마다 묶음을 다시 돌린다. */
import { afterEach, describe, expect, it, vi } from 'vitest';

const PAGE = `<div class="order-list-container">
  <button type="button" id="bulk-action-btn" form="bulk-action-form">적용</button>
  <form id="bulk-action-form"><table><tbody><tr><td>주문</td><td><input type="checkbox" class="order-checkbox"></td>
    <td><button type="button" id="trash" data-ask-first="옮길까요?">휴지통</button></td></tr></tbody></table></form></div>`;

const runMain = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/order_list/main');
};
const at = <T extends HTMLElement>(selector: string): T => document.querySelector<T>(selector)!;

afterEach(() => {
  document.body.innerHTML = '';
  Reflect.deleteProperty(window, 'fomsHub');
  Reflect.deleteProperty(window, '__FOMS_ORDERS_INDEX_BOUND');
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('주문 목록 묶음', () => {
  it('같은 화면에서 두 번 돌아도 줄은 한 번만 뒤집히고 한 번만 묻는다', async () => {
    const [confirm, alert] = [vi.fn(() => false), vi.fn()];
    vi.stubGlobal('confirm', confirm);
    vi.stubGlobal('alert', alert);
    document.body.innerHTML = PAGE;
    await runMain();
    await runMain();

    at('td').click();
    expect(at<HTMLInputElement>('.order-checkbox').checked).toBe(true);
    at('#trash').click();
    expect(confirm.mock.calls).toEqual([['옮길까요?']]);
    at('#bulk-action-form').dispatchEvent(new Event('submit', { cancelable: true }));
    expect(alert.mock.calls).toEqual([['수행할 작업을 선택해주세요.']]);
  });

  it('화면을 갈아 끼우면 새 화면의 단추를 다시 맡고, 그때부터 보내는 단추가 된다', async () => {
    for (let screen = 0; screen < 2; screen += 1) {
      document.body.innerHTML = PAGE;
      expect([...document.querySelectorAll('button')].map((button) => button.type)).toEqual(['button', 'button']);
      await runMain();
      expect([...document.querySelectorAll('button')].map((button) => button.type)).toEqual(['submit', 'submit']);
    }
  });

  it('옛 목록을 보던 탭이면 한 번 새로 읽어 옛 스크립트를 걷어 낸다', async () => {
    const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
    Reflect.set(window, '__FOMS_ORDERS_INDEX_BOUND', true);
    document.body.innerHTML = PAGE;
    await runMain();

    expect(reload).toHaveBeenCalledTimes(1);
    expect(at<HTMLButtonElement>('#trash').type).toBe('button');
  });
});
