/** 마법사 시작 파일: 옛 스크립트를 같은 차례로 돌린 것과 거는 듣기 · 옛 이름으로 내놓는 것이 같은지 본다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import client from '../../../static/js/foms/draft.js?raw';
import device from '../../../static/js/foms/draft-device.js?raw';
import attachments from '../../../static/js/foms/wizard-attachments.js?raw';
import enrich from '../../../static/js/foms/wizard-enrich.js?raw';
import sameCustomer from '../../../static/js/foms/wizard-same-customer.js?raw';
import send from '../../../static/js/foms/wizard-send.js?raw';
import wizard from '../../../static/js/foms/wizard.js?raw';

const OLD = [client, device, attachments, enrich, wizard, send, sameCustomer];
const before = new Set(Object.getOwnPropertyNames(window));
const bound: { target: EventTarget; type: string; listener: EventListenerOrEventListenerObject; options?: boolean | AddEventListenerOptions }[] = [];

function prepare(): void {
  document.body.innerHTML = '<div id="foms-wizard-root" data-draft-key=""></div>';
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((type, listener, options) => {
      if (listener) bound.push({ target, type, listener, options });
      real(type, listener, options);
    });
  }
  // 화면이 다 실리기 전의 일만 본다. 실린 뒤의 일은 파일마다 따로 견준다.
  vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
  vi.stubGlobal('fetch', async () => new Response('{}'));
}

/** 거는 듣기와 window 에 새로 생긴 이름을 적고 처음으로 되돌린다. */
function takeStock(): { listeners: string[]; names: string[] } {
  const listeners = bound.map(({ target, type }) => `${target === document ? 'document' : 'window'}:${type}`).sort();
  const names = Object.getOwnPropertyNames(window).filter((name) => !before.has(name) && name !== 'fomsHub').sort();
  clean();
  return { listeners, names };
}

function clean(): void {
  for (const { target, type, listener, options } of bound) target.removeEventListener(type, listener, options);
  bound.length = 0;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
  for (const name of Object.getOwnPropertyNames(window)) if (!before.has(name)) Reflect.deleteProperty(window, name);
}

afterEach(clean);

describe('마법사 시작 파일', () => {
  it('거는 듣기와 옛 이름으로 내놓는 것이 옛것과 같다', async () => {
    prepare();
    for (const script of OLD) new Function(script)();
    const old = takeStock();
    prepare();
    vi.resetModules();
    await import('../../../frontend/order_new/main');
    expect(old.names.length).toBeGreaterThan(0);
    expect(takeStock()).toEqual(old);
  });
});
