/** 휴지통 묶음을 처음부터 다시 돌려도 창과 듣기가 겹치지 않는지 본다. 셸은 화면을 갈아 끼울 때마다 묶음을 다시 돌린다. */
import { afterEach, describe, expect, it, vi } from 'vitest';

const PAGE = `<div class="otrash-page">
  <input type="checkbox" id="select-all-trash"><input type="checkbox" class="trash-order-checkbox">
  <button type="button" data-ask-first="복원할까요?">복원</button>
</div>`;

const runMain = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/order_trash/main');
};
const press = (selector: string): void => document.querySelector<HTMLElement>(selector)!.click();

afterEach(() => {
  document.body.innerHTML = '';
  Reflect.deleteProperty(window, 'fomsHub');
  window.sessionStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('휴지통 묶음', () => {
  it('통째로 열면 전체 고르기가 되고, 갈아 끼운 화면은 복원 확인만 한 번 묻는다', async () => {
    const confirm = vi.fn(() => false);
    vi.stubGlobal('confirm', confirm);
    document.body.innerHTML = PAGE + '<template data-otrash-full-load></template>';
    await runMain();
    press('#select-all-trash');
    expect(document.querySelector<HTMLInputElement>('.trash-order-checkbox')!.checked).toBe(true);

    document.body.innerHTML = PAGE;
    await runMain();
    press('#select-all-trash');
    expect(document.querySelector<HTMLInputElement>('.trash-order-checkbox')!.checked).toBe(false);
    press('[data-ask-first]');
    expect(confirm).toHaveBeenCalledTimes(1);
  });

  it('묶음이 늦게 와서 같은 화면에서 두 번 돌아도 한 번만 묻고, 그 전에는 보내지 않는 단추다', async () => {
    const confirm = vi.fn(() => false);
    vi.stubGlobal('confirm', confirm);
    document.body.innerHTML = PAGE;
    const button = document.querySelector<HTMLButtonElement>('[data-ask-first]')!;
    expect(button.type).toBe('button');
    await runMain();
    await runMain();
    expect(button.type).toBe('submit');
    button.click();
    expect(confirm).toHaveBeenCalledTimes(1);
  });

  it('떠 있던 되돌리기 띠는 화면을 갈아 끼워도 남고 눌린다', async () => {
    const fetched = vi.spyOn(window, 'fetch').mockResolvedValue(new Response('{"success":false,"error":"안 됨"}'));
    window.sessionStorage.setItem('foms:mdel:undo', JSON.stringify({ order_id: 7, undo_seconds: 5, until: Date.now() + 5000 }));
    document.body.innerHTML = '<main></main>';
    await runMain();
    document.querySelector('main')!.innerHTML = '<p>다음 화면</p>';
    await runMain();
    expect(document.querySelectorAll('.foms-mdel-toast')).toHaveLength(1);
    press('.foms-mdel-toast__action');
    expect(fetched).toHaveBeenCalledTimes(1);
  });

  it('지우는 까닭은 묶음이 두 번 실려도 한 번만 묻는다', async () => {
    const { offer } = await import('../../../frontend/shell/hub');
    const prompt = vi.fn().mockResolvedValue(null);
    offer('FomsChangeReason', { prompt });
    document.body.innerHTML = '<form id="f"></form><button type="button" form="f" data-foms-delete-reason="7">취소</button>';
    for (let turn = 0; turn < 2; turn += 1) {
      vi.resetModules();
      await import('../../../frontend/order_trash/delete-reason-main');
    }
    press('button');
    expect(prompt).toHaveBeenCalledTimes(1);
  });
});
