/** 주소에 적힌 탭은 주문 값을 다 채운 뒤에 연다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

const opened: string[] = [];
let ready: () => void;

beforeEach(() => {
  vi.resetModules();
  opened.length = 0;
  document.body.innerHTML = '<div id="edit-order-page"></div><input id="erp-customer-name"><button id="erp-estimate-tab"></button><button id="erp-order-tab"></button>';
  const Tab = {
    getOrCreateInstance: (button: Element) => ({
      show: () => { opened.push(`${button.id} · 이름 '${document.querySelector<HTMLInputElement>('#erp-customer-name')?.value}'`); },
    }),
  };
  vi.stubGlobal('bootstrap', { Tab });
  ready = () => { document.dispatchEvent(new Event('DOMContentLoaded')); };
});
afterEach(() => { vi.unstubAllGlobals(); window.history.replaceState(null, '', '/'); });

const name = (): HTMLInputElement => document.querySelector<HTMLInputElement>('#erp-customer-name')!;

/** 옛 화면은 값을 채운 뒤에 견적서를 열어, 고친 것이 없어도 한 번 저장하고 그렸다. 이름이 비면 저장을 건너뛴다. */
it('값을 채우는 중이면 다 채운 뒤에 연다', async () => {
  for (const target of ['erp-estimate', 'erp-order']) {
    vi.resetModules();
    opened.length = 0;
    name().value = '';
    window.history.replaceState(null, '', `/edit/7?open=${target}`);
    const { rememberFirstFill } = await import('../../../frontend/order_edit/shared/first-fill');
    const { startOpenTab } = await import('../../../frontend/order_edit/page/open-tab');
    const spy = vi.spyOn(document, 'addEventListener');
    startOpenTab();
    const heard = spy.mock.calls[0]![1] as () => void;
    spy.mockRestore();
    document.removeEventListener('DOMContentLoaded', heard);
    let finish = (): void => undefined;
    rememberFirstFill(new Promise((resolve) => { finish = resolve; }));
    heard();
    expect(opened).toEqual([]);
    name().value = '홍길동';
    finish();
    await vi.waitFor(() => { expect(opened).toEqual([`${target}-tab · 이름 '홍길동'`]); });
  }
});

it('채울 것이 없으면 문서를 다 읽는 대로 연다', async () => {
  window.history.replaceState(null, '', '/edit/7?open=erp-estimate');
  const { startOpenTab } = await import('../../../frontend/order_edit/page/open-tab');
  startOpenTab();
  ready();
  expect(opened).toEqual(["erp-estimate-tab · 이름 ''"]);
});
