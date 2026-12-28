/** 지도 본문을 옛 스크립트와 새 코드로 저마다 열고, 같은 손짓에 화면과 요청이 어떻게 바뀌는지 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { json, startServer } from '../../support/server';
import type { Reply, Server } from '../../support/server';
import { NEW_BODY, sameHiding } from './new-page';

const TEMPLATE = readFileSync('templates/measurement/map_view.html', 'utf8').replace(/\r\n/g, '\n');
const BODY = TEMPLATE.slice(TEMPLATE.indexOf('<body>') + 6, TEMPLATE.indexOf('<!-- Bootstrap JS -->'))
  .replace(/{#[\s\S]*?#}/g, '').replace('{{ kakao_js_key }}', 'test-key');
const SCRIPT = TEMPLATE.slice(TEMPLATE.lastIndexOf('<script>') + 8, TEMPLATE.lastIndexOf('</script>'));

/** 옛 onclick 과 새 단추 표시. */
const BUTTONS: Record<string, string> = {
  'loadMap()': 'reload',
  'resetMapFilters()': 'reset',
  'closeMap()': 'close',
  'clearGeocodePoll()': 'stop-poll',
  'closeOrderDetail()': 'close-detail',
};
const newButtons = (html: string): string =>
  html.replace(/onclick="([^"]+)"/g, (whole, call: string) => (BUTTONS[call] ? `data-map-action="${BUTTONS[call]}"` : whole));

/** 가짜로 바꿔 둔 이웃 파일. 무엇을 시켰는지만 적는다. */
export interface Neighbours {
  log: (...what: unknown[]) => void;
  usable: boolean;
  active: boolean;
  /** 카카오 지도를 그렸는지. */
  drawn: boolean;
}

export interface Scene {
  /** 주소의 물음표 뒤. */
  query?: string;
  /** 카카오 지도를 쓸 수 없는 화면. */
  folium?: boolean;
  /** 카카오 스크립트를 받지 못한 화면. */
  kakaoFails?: boolean;
  /** 화면 맨 위의 스크립트가 미리 보내 둔 요청. */
  early?: { url: string; answer: object };
  replies?: Record<string, Reply>;
}

export interface Hand {
  server: Server;
  /** 옛 화면이면 onclick 을, 새 화면이면 단추를 누른다. */
  click(action: string): void;
  type(id: string, value: string, event: string): void;
  key(id: string | null, init: KeyboardEventInit): void;
}
export type Step = (hand: Hand) => unknown;

export type Seen = ReturnType<typeof look>;

const FIELDS = ['date-filter', 'status-filter', 'as-bucket-filter', 'as-avail-days-filter', 'as-avail-time-filter', 'manager-filter', 'map-search-input'];

function look(server: Server, happened: unknown[]) {
  return structuredClone({
    html: newButtons(sameHiding(document.body).innerHTML).replace(/<!--[\s\S]*?-->/g, '').replace(/ data-started="true"/, '')
      .replace(/\s+/g, ' ').replace(/ ?([<>]) ?/g, '$1'),
    body: document.body.className,
    fields: FIELDS.map((id) => (document.getElementById(id) as HTMLInputElement).value),
    title: document.querySelector('.header-title')?.textContent?.replace(/\s+/g, ' ').trim(),
    // 주소에 적는 차례까지 같은지 보려고 글로 바꾼다.
    asked: server.requests.map((sent) => `${sent.method} ${sent.path} ${JSON.stringify(sent.query)}`),
    happened,
  });
}

function runOld(neighbours: Neighbours, signal: AbortSignal): void {
  const { log } = neighbours;
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener')
    .mockImplementation((kind: string, act: unknown) => listen(kind, act as EventListener, { signal }));
  Object.assign(window, {
    bootstrap: { Modal: class {} },
    FomsMapViewKakao: {
      isUsable: () => neighbours.usable,
      isActive: () => neighbours.active,
      warm: (key: string) => log('warm', key),
      render: async (_box: unknown, pins: unknown, options: object) => { log('render', pins, Object.values(options).map((v) => typeof v)); return neighbours.drawn; },
      updateMarkers: (_box: unknown, pins: unknown) => log('updateMarkers', pins),
    },
  });
  (0, eval)(SCRIPT);
  Object.assign(window, {
    updateOrderList: (orders: unknown) => log('목록', orders),
    closeOrderDetail: () => log('상세 닫기'),
  });
  document.dispatchEvent(new Event('DOMContentLoaded'));
  spy.mockRestore();
}

async function runNew(signal: AbortSignal): Promise<void> {
  vi.resetModules();
  const { fillFilters } = await import('../../../../frontend/site_map/page/filters');
  const { loadManagerNames, openFirstMap, startControls } = await import('../../../../frontend/site_map/page/controls');
  fillFilters();
  void loadManagerNames();
  startControls(document.body.firstElementChild as HTMLElement, signal);
  openFirstMap();
}

const settle = async (): Promise<void> => { await vi.advanceTimersByTimeAsync(0); };

async function play(isOld: boolean, neighbours: Neighbours, scene: Scene, steps: readonly Step[]): Promise<Seen[]> {
  vi.setSystemTime(new Date(2026, 0, 5, 9));
  const happened: unknown[] = [];
  neighbours.log = (...what) => { happened.push(structuredClone(what)); };
  Object.assign(neighbours, { usable: !scene.folium, active: !scene.folium && !scene.kakaoFails, drawn: !scene.kakaoFails });
  const server = startServer();
  server.on('GET /api/erp/shipment-settings', () => json({ success: true, settings: { measurement_manager: ['홍길동', { name: '김철수' }, ''] } }));
  Object.entries(scene.replies ?? {}).forEach(([route, reply]) => { server.on(route, reply); });
  window.history.replaceState(null, '', `/map_view?${scene.query ?? ''}`);
  const early = scene.early && { url: scene.early.url, promise: Promise.resolve(scene.early.answer), used: false };
  Object.assign(window, { __FOMS_MAP_EARLY: early });
  document.body.className = '';
  document.body.innerHTML = `<div class="site-map-page">${isOld ? BODY : NEW_BODY}</div>`;
  const leaving = new AbortController();
  if (isOld) runOld(neighbours, leaving.signal);
  else await runNew(leaving.signal);

  const hand: Hand = {
    server,
    click: (action) => {
      if (!isOld) {
        (document.querySelector(`[data-map-action="${action}"]`) as HTMLElement).click();
        return;
      }
      const call = Object.keys(BUTTONS).find((name) => BUTTONS[name] === action) ?? '';
      if (!document.querySelector(`[onclick="${call}"]`)) throw new Error(`옛 화면에 ${call} 단추가 없습니다.`);
      (0, eval)(call);
    },
    type: (id, value, event) => {
      const field = document.getElementById(id) as HTMLInputElement;
      field.value = value;
      field.dispatchEvent(new Event(event, { bubbles: true }));
    },
    key: (id, init) => {
      const event = new KeyboardEvent('keydown', { ...init, bubbles: true, cancelable: true });
      (id ? document.getElementById(id) as HTMLElement : document).dispatchEvent(event);
      neighbours.log('막음', event.defaultPrevented);
    },
  };
  await settle();
  const seen = [look(server, happened)];
  for (const step of steps) {
    await step(hand);
    await settle();
    seen.push(look(server, happened));
  }
  leaving.abort();
  vi.clearAllTimers();
  return seen;
}

/** 같은 화면에서 같은 손짓을 옛것과 새것에 한 번씩 한다. */
export async function both(neighbours: Neighbours, scene: Scene, steps: readonly Step[] = []): Promise<{ old: Seen[]; fresh: Seen[] }> {
  const old = await play(true, neighbours, scene, steps);
  const fresh = await play(false, neighbours, scene, steps);
  return { old, fresh };
}
