/** 화면에 적힌 값 내놓기와 도면 탭의 단추: 옛 화면의 인라인 스크립트 · 속성과 같은 일을 하는지 본다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldBody from '../../../templates/orders/partials/edit_order_body.html?raw';
import newTab from '../../../templates/order_edit/blueprint_tab.html?raw';

const HANDLERS = ['handleBlueprintDrop', 'handleBlueprintSelect', 'openBlueprintViewer', 'deleteBlueprint'];
/** 새 화면은 처음 색을 클래스로 준다. */
const PLAIN = '#f8f9fa';
const VALUES = ['__ERP_PAYMENT_ICON_URLS', 'ERP_SPEC_PICKER_ENABLED', 'MY_ROLE'];

/** 템플릿 표시를 걷어 내고 주문 번호만 채운다. */
const draw = (template: string): string => template.replace(/\{\{ order\.id \}\}/g, '7').replace(/\{[{%#][\s\S]*?[}%#]\}/g, '');
const OLD_TAB = draw(oldBody.slice(oldBody.indexOf('id="blueprint"') - 40, oldBody.indexOf('<!-- ERP Order')).replace(/^[^<]*/, ''));

let calls: [string, unknown][] = [];

function listen(names = HANDLERS): void {
  for (const name of names) Reflect.set(window, name, (value: unknown) => calls.push([name, value instanceof Event ? value.type : value]));
  vi.stubGlobal('alert', (text: string) => calls.push(['alert', text]));
}

function find(selector: string): HTMLElement {
  const found = document.querySelector<HTMLElement>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
}

/** 시험용 화면은 태그에 적힌 스크립트를 돌리지 않아, 옛 화면을 그릴 때 브라우저처럼 직접 건다. */
function drawOld(): void {
  document.body.innerHTML = OLD_TAB;
  for (const element of document.body.querySelectorAll('*')) {
    for (const { name, value } of [...element.attributes]) {
      if (name.startsWith('on')) element.addEventListener(name.slice(2), new Function('event', value) as EventListener);
    }
  }
}

/** 도면 탭에서 할 수 있는 일을 모두 해 보고 일어난 일을 적는다. */
function useTab(): unknown[] {
  calls = [];
  const input = find('#blueprint-file-input');
  const box = input.parentElement?.classList.contains('text-center') ? input.parentElement : find('.border.rounded.p-4');
  const seen: unknown[] = [];
  // 브라우저는 겹쳐 부른 click() 을 무시하지만 시험용 화면은 끝없이 돌아, 불린 것만 센다.
  input.click = () => calls.push(['파일 고르기', null]);
  for (const type of ['click', 'dragover', 'dragleave', 'drop']) {
    const event = new Event(type, { bubbles: true, cancelable: true });
    box.dispatchEvent(event);
    seen.push([type, event.defaultPrevented, box.style.backgroundColor || PLAIN]);
  }
  input.dispatchEvent(new Event('change', { bubbles: true }));
  for (const button of document.querySelectorAll<HTMLElement>('#blueprint-preview button, #blueprint-preview-img')) button.click();
  return [...seen, ...calls];
}

async function start(): Promise<void> {
  vi.resetModules();
  (await import('../../../frontend/order_edit/page/blueprint-tab')).startBlueprintTab();
}

const spied: [string, EventListenerOrEventListenerObject][] = [];

beforeEach(() => {
  const real = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject) => {
    spied.push([type, listener]);
    real(type, listener);
  });
});

afterEach(() => {
  for (const [type, listener] of spied.splice(0)) document.removeEventListener(type, listener);
  for (const name of [...HANDLERS, ...VALUES]) Reflect.deleteProperty(window, name);
  document.body.innerHTML = '';
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('도면 탭', () => {
  it('누르기 · 끌어다 놓기 · 파일 고르기가 옛 화면과 같은 일을 한다', async () => {
    listen();
    drawOld();
    const old = useTab();
    document.body.innerHTML = draw(newTab);
    await start();
    expect(useTab()).toEqual(old);
    expect(calls.map(([name]) => name)).toEqual([
      '파일 고르기', 'handleBlueprintDrop', 'handleBlueprintSelect', 'openBlueprintViewer', 'deleteBlueprint', 'openBlueprintViewer',
    ]);
  });

  it('도면 뷰어가 없으면 옛 화면과 같은 말을 띄운다', async () => {
    listen(HANDLERS.filter((name) => name !== 'openBlueprintViewer'));
    drawOld();
    const old = useTab();
    document.body.innerHTML = draw(newTab);
    await start();
    expect(useTab()).toEqual(old);
    expect(calls).toContainEqual(['alert', '도면 뷰어를 불러올 수 없습니다.']);
  });

  it('주문을 갈아 끼우면 새 탭도 눌리고, 같은 탭에는 두 번 걸지 않는다', async () => {
    listen();
    document.body.innerHTML = draw(newTab);
    await start();
    document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
    const first = useTab();
    document.body.innerHTML = draw(newTab);
    document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
    expect(useTab()).toEqual(first);
    expect(calls).toHaveLength(6);
  });

  it('도면 탭이 없는 주문에서는 아무 일도 하지 않는다', async () => {
    document.body.innerHTML = '<p>ERP 주문</p>';
    await expect(start()).resolves.toBeUndefined();
  });
});

describe('화면에 적힌 값', () => {
  const page = (picker: string, role: string): string => `<div id="erp-order-config" data-pay-icon-deposit-confirmed="/a.png"
    data-pay-icon-deposit-unconfirmed="/b.png" data-pay-icon-balance-confirmed="/c.png" data-pay-icon-balance-unconfirmed="/d.png"
    data-spec-picker-enabled="${picker}" data-my-role="${role}"></div>`;

  async function read(html: string): Promise<unknown[]> {
    document.body.innerHTML = html;
    vi.resetModules();
    (await import('../../../frontend/order_edit/shared/page-values')).startPageValues();
    return VALUES.map((name) => Reflect.get(window, name) as unknown);
  }

  it('옛 이름과 옛 꼴로 내놓는다', async () => {
    const icons = { depositConfirmed: '/a.png', depositUnconfirmed: '/b.png', balanceConfirmed: '/c.png', balanceUnconfirmed: '/d.png' };
    expect(await read(page('true', 'ADMIN'))).toEqual([icons, true, 'ADMIN']);
    expect(await read(page('false', ''))).toEqual([icons, false, '']);
  });

  it('값을 적어 두지 않은 화면에서는 그 화면이 내놓은 값을 건드리지 않는다', async () => {
    Reflect.set(window, 'MY_ROLE', 'STAFF');
    expect(await read('<div id="erp-order-config"></div>')).toEqual([undefined, undefined, 'STAFF']);
    expect(await read('')).toEqual([undefined, undefined, 'STAFF']);
  });
});
