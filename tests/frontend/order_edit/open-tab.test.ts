/** 주소에 적힌 탭을 언제 여는지 본다. 주문서는 값을 다 채운 뒤에, 견적서는 바로 연다. */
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

/** 값을 채우는 중에 문서가 다 읽힌 것처럼 하고, 채우기를 마치는 함수를 준다. */
async function readyWhileFilling(target: string): Promise<() => void> {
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
  return finish;
}

it('주문서는 값을 채우는 중이면 다 채운 뒤에 연다', async () => {
  const finish = await readyWhileFilling('erp-order');
  expect(opened).toEqual([]);
  name().value = '홍길동';
  finish();
  await vi.waitFor(() => { expect(opened).toEqual(["erp-order-tab · 이름 '홍길동'"]); });
});

it('견적서는 값을 채우는 중이어도 옛 화면처럼 바로 연다', async () => {
  const finish = await readyWhileFilling('erp-estimate');
  expect(opened).toEqual(["erp-estimate-tab · 이름 ''"]);
  name().value = '홍길동';
  finish();
  await new Promise((resolve) => { setTimeout(resolve, 5); });
  expect(opened).toHaveLength(1);
});

it('채울 것이 없으면 문서를 다 읽는 대로 연다', async () => {
  window.history.replaceState(null, '', '/edit/7?open=erp-estimate');
  const { startOpenTab } = await import('../../../frontend/order_edit/page/open-tab');
  startOpenTab();
  ready();
  expect(opened).toEqual(["erp-estimate-tab · 이름 ''"]);
});
