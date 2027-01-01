/** 휴대폰의 출고 · 시공 화면에서 항목을 추가해도 포장 창이 그대로 열려 있다. 셸은 method 가 없는 폼을 찾기 폼으로 보고 화면을 옮긴다. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import shellScript from '../../../static/js/runtime/erp-shell.js?raw';
import factoryScript from '../../../static/js/shipment/foms-packing-factory.js?raw';
import factoryViewScript from '../../../static/js/shipment/foms-packing-factory-view.js?raw';
import listScript from '../../../static/js/shipment/foms-packing.js?raw';
import sheet from '../../../templates/shipment/partials/packing_sheet.html?raw';

const ITEMS = [{ key: 'hardware:1', label: '철물', qty: 1, factory: 1, checked: false }];
const DATA = {
  layout: 'factory', items: ITEMS, total: 1, checked_count: 0, can_check: [1],
  groups: [{ factory: 1, label: '1공장', total: 1, checked: 0, can_check: true, made: true }],
};
const heard: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
let asked: string[] = [];

const settle = () => new Promise((resolve) => { setTimeout(resolve, 20); });

beforeEach(async () => {
  asked = [];
  window.history.replaceState(null, '', '/erp/shipment?date=2026-05-03');
  document.body.innerHTML = `<main id="main-content"></main>
    <button id="list" data-foms-packing-trigger data-order-id="7">포장</button>
    <button id="factory" data-foms-pf-trigger data-order-id="7"><span data-pf-label>패킹</span></button>${sheet.replace(/\{[#%][\s\S]*?[#%]\}/g, '')}`;
  vi.stubGlobal('fetch', async (url: unknown, init?: RequestInit) => {
    asked.push(`${init?.method ?? 'GET'} ${String(url)}`);
    return new Response(JSON.stringify({ success: true, data: DATA }));
  });
  for (const mark of ['__FOMS_PACKING_BOUND', '__FOMS_PF_BOUND', 'FomsPackingFactoryView', 'FomsPackingFocus']) vi.stubGlobal(mark, undefined);
  const spies = [document, window].map((target) => {
    const listen = target.addEventListener.bind(target) as EventTarget['addEventListener'];
    return vi.spyOn(target as EventTarget, 'addEventListener').mockImplementation((...args) => {
      heard.push([target, args]);
      listen(...args);
    });
  });
  for (const script of [shellScript, factoryViewScript, factoryScript, listScript]) new Function(script)();
  spies.forEach((spy) => spy.mockRestore());
  await settle();
});

afterEach(() => {
  for (const [target, args] of heard.splice(0)) target.removeEventListener(...args);
  vi.unstubAllGlobals();
});

it.each([['목록', '#list', '[data-foms-packing-add]'], ['공장마다 나눈', '#factory', '[data-pf-add]']])(
  '%s 창에서 항목을 추가하면 저장만 하고 화면을 옮기지 않는다', async (_name, opener, form) => {
    document.querySelector<HTMLElement>(opener)?.click();
    await settle();
    asked = [];
    const label = document.querySelector<HTMLInputElement>(`${form} [name="label"]`);
    if (label) label.value = '상판';
    document.querySelector(form)?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    expect(asked).toEqual(['POST /api/erp/shipment/packing/7']);
    expect(window.location.search).toBe('?date=2026-05-03');
  });
