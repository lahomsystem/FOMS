/** 지도 화면의 오른쪽 목록과 상세 칸, 주소 창을 띄운다. 같은 일을 옛 본문 스크립트와 새 코드로 해 보고 화면을 견준다. */

import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import type { ListOrder } from '../../../../frontend/site_map/page/state';
import { need, plainHtml } from '../../support/screen';
import { startServer, type Reply } from '../../support/server';

const TEMPLATE = readFileSync('templates/measurement/map_view.html', 'utf8').replace(/\r\n/g, '\n');
/** 견줄 옛 함수. 나머지는 시험이 흉내 낸다. */
const OLD_FUNCTIONS = [
  'asVisitValueHtml', 'asOrderRowsHtml', 'updateOrderList', 'selectOrder', 'toggleAsCardChart', 'loadOrderDetail',
  'closeOrderDetail', 'getStatusText', 'escapeHtml', 'escapeForJsString', 'closeMapManagerDropdown',
  'bindMapManagerActionButton', 'applyMapManagerValue', 'openMapManagerEdit', 'closeMapManagerEdit',
  'showMapManagerDropdown', 'serverErrorText', 'saveMapManager', 'openAddressEdit', 'doMapAddressSearch', 'applyAddressEdit',
];

export type Version = '옛것' | '새것';

export interface Setting {
  orders?: ListOrder[];
  /** 어느 화면에서 연 지도인지. `as` 나 `shipment`. */
  dashboard?: string;
  managers?: string[];
  answers?: Record<string, Reply>;
  /** 확인 창에서 누르는 것. */
  agree?: boolean;
}

export interface OrderPage {
  /** 주소 요청 · 알림 · 창 열기처럼 화면 밖으로 나간 일. */
  log: string[];
  redraw(orders?: ListOrder[] | null): void;
  press(selector: string, index?: number): Promise<void>;
  pointer(selector: string): Promise<void>;
  type(selector: string, value: string): void;
  key(selector: string, name: string): Promise<void>;
  /** 지금 화면. 새 코드가 누르기 표시로 쓰는 것과 태그 사이 빈칸은 뺀다. */
  look(): string;
}

export const rest = (ms = 15): Promise<void> => new Promise((done) => { setTimeout(done, ms); });

function between(start: string, end: string): string {
  const from = TEMPLATE.indexOf(start);
  return TEMPLATE.slice(from, TEMPLATE.indexOf(end, from) + end.length);
}

function oldFunction(name: string): string {
  const found = new RegExp(`^ {8}(?:async )?function ${name}\\([\\s\\S]*?^ {8}\\}`, 'm').exec(TEMPLATE);
  if (!found) throw new Error(`옛 본문에 함수가 없습니다: ${name}`);
  return found[0];
}

function pageHtml(): string {
  const detail = between('<div class="order-detail-panel"', '세부 정보가 여기에 표시됩니다 -->');
  const modal = between('<div class="modal fade" id="mapAddressSearchModal"', '닫기\n                    </button>');
  return plainHtml(`<main id="page"><div class="map-right-panel"><div class="order-list-header">주문 목록</div>
    <div class="order-list-content" id="order-list-content"></div>${detail}</div></div></div>${modal}</div></div></div></div></main>`);
}

type Redraw = (orders?: ListOrder[] | null) => void;

/** 시험 도구의 문서는 onclick 을 돌리지 않는다. 브라우저처럼 안쪽부터 차례로 돌린다. */
function runOnclick(event: Event): void {
  let stopped = false;
  const passed = { stopPropagation: () => { stopped = true; } };
  for (let at = event.target as Element | null; at && !stopped; at = at.parentElement) {
    const code = at.getAttribute('onclick');
    if (code) new Function('event', code)(passed);
  }
}

function startOld(setting: Setting, log: string[]): Redraw {
  const globals = window as unknown as Record<string, unknown>;
  globals['loadMap'] = () => log.push('지도 다시 받기');
  // 창 단추에 거는 이벤트는 함수 사이에 놓여 있어 따로 떼어 온다.
  const events = between('// 주소 검색 버튼 이벤트', 'await applyAddressEdit();\n        });');
  (0, eval)(`
    var currentOrders = ${JSON.stringify(setting.orders ?? [])}, selectedOrderId = null;
    var isAsMap = ${setting.dashboard === 'as'}, isShipMap = ${setting.dashboard === 'shipment'};
    var _mapManagerList = ${JSON.stringify(setting.managers ?? [])}, _activeMapManagerDropdown = null;
    var selectedModalAddress = '', addressSearchModal = new bootstrap.Modal(document.getElementById('mapAddressSearchModal'));
    ${OLD_FUNCTIONS.map(oldFunction).join('\n')}
    ${events}
    var redrawOldList = (...given) => updateOrderList(given.length ? given[0] : currentOrders);`);
  need(document, '#page').addEventListener('click', runOnclick);
  return globals['redrawOldList'] as Redraw;
}

async function startNew(setting: Setting, log: string[], leaving: AbortSignal): Promise<Redraw> {
  need(document, '.order-detail-header button').removeAttribute('onclick');
  need(document, '.order-detail-header button').dataset.mapAction = 'close-detail';
  vi.resetModules();
  vi.doMock('../../../../frontend/site_map/page/load-map', () => ({ loadMap: () => log.push('지도 다시 받기') }));
  const state = await import('../../../../frontend/site_map/page/state');
  const list = await import('../../../../frontend/site_map/page/order-list');
  const detail = await import('../../../../frontend/site_map/page/order-detail');
  const { setMapManagers } = await import('../../../../frontend/site_map/page/manager-edit');
  const { startAddressEdit } = await import('../../../../frontend/site_map/page/address-edit');
  const { connectDetail } = await import('../../../../frontend/site_map/phone-sheet/detail');
  const { findParts } = await import('../../../../frontend/site_map/phone-sheet/state');
  findParts();
  connectDetail(detail.loadOrderDetail, detail.closeOrderDetail);
  state.setCurrentOrders(structuredClone(setting.orders ?? []));
  setMapManagers(setting.managers ?? []);
  list.startOrderList(need(document, '#page'), leaving);
  startAddressEdit(leaving);
  return (...given) => list.updateOrderList(given.length ? given[0] : state.currentOrders);
}

function fakeBrowser(log: string[], agree: boolean): void {
  class Modal {
    static getOrCreateInstance = (): Modal => new Modal();
    static getInstance = (): Modal => new Modal();
    show(): void { log.push('창 열기'); }
    hide(): void { log.push('창 닫기'); }
  }
  vi.stubGlobal('bootstrap', { Modal });
  vi.stubGlobal('alert', (text: string) => log.push(`알림: ${text}`));
  vi.stubGlobal('confirm', (text: string) => { log.push(`물음: ${text}`); return agree; });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
}

function lookNow(): string {
  const copy = document.body.cloneNode(true) as HTMLElement;
  copy.querySelectorAll('*').forEach((element) => {
    element.removeAttribute('onclick');
    element.removeAttribute('data-map-action');
  });
  const values = [...document.querySelectorAll('input')].map((input) => `${input.id}=${input.value}`);
  const focused = document.activeElement?.id || document.activeElement?.className;
  const tags = copy.innerHTML.replace(/>\s+/g, (gap) => (gap.includes('\n') ? '>' : gap)).replace(/\s*\n\s*</g, '<');
  return `${tags}\n${values.join('\n')}\n커서: ${focused}`;
}

export async function openOrderPage(version: Version, setting: Setting = {}): Promise<OrderPage> {
  const log: string[] = [];
  const server = startServer();
  for (const [route, reply] of Object.entries(setting.answers ?? {})) {
    server.on(route, (sent) => {
      log.push(`요청: ${route} ${JSON.stringify(sent.body ?? sent.query)}`);
      return reply(sent);
    });
  }
  fakeBrowser(log, setting.agree ?? true);
  window.history.replaceState(null, '', `/map?dashboard=${setting.dashboard ?? ''}`);
  document.body.innerHTML = pageHtml();
  const leaving = new AbortController();
  onTestFinished(() => {
    leaving.abort();
    vi.restoreAllMocks();
    vi.doUnmock('../../../../frontend/site_map/page/load-map');
    document.body.innerHTML = '';
  });
  const redraw = version === '옛것' ? startOld(setting, log) : await startNew(setting, log, leaving.signal);
  redraw();
  const send = async (selector: string, event: Event, index = 0): Promise<void> => {
    const element = document.querySelectorAll(selector)[index];
    if (!element) throw new Error(`화면에 없습니다: ${selector}`);
    element.dispatchEvent(event);
    await rest();
  };
  const options = { bubbles: true, cancelable: true };
  return {
    log,
    redraw,
    look: lookNow,
    press: (selector, index) => send(selector, new MouseEvent('click', options), index),
    pointer: (selector) => send(selector, new PointerEvent('pointerdown', options)),
    key: (selector, key) => send(selector, new KeyboardEvent('keydown', { ...options, key })),
    type: (selector, value) => {
      const input = need<HTMLInputElement>(document, selector);
      input.value = value;
      input.dispatchEvent(new Event('input', options));
    },
  };
}

/** 같은 일을 옛것과 새것으로 해 보고, 걸음마다의 화면과 나간 일을 나란히 준다. */
export async function bothWays(setting: Setting, walk: (page: OrderPage, note: () => void) => Promise<void> | void): Promise<{ old: string[]; now: string[]; log: string[] }> {
  const run = async (version: Version): Promise<{ seen: string[]; log: string[] }> => {
    const page = await openOrderPage(version, setting);
    const seen = [page.look()];
    await walk(page, () => seen.push(page.look()));
    return { seen: [...seen, page.look(), ...page.log], log: page.log };
  };
  const old = await run('옛것');
  const now = await run('새것');
  return { old: old.seen, now: now.seen, log: now.log };
}
