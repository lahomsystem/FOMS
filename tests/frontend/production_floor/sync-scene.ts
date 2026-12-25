/** 도면 표시 받아 오기 시험에서 함께 쓰는 화면 준비와 서버 답. */
import { vi } from 'vitest';
import { mark } from './board-parts-scene';
import { type Answer, ok, play, same, type Scene, type Seen, type Step } from './home-screen';

const swap = {
  'parts-near': async () => { (await import('../../../frontend/production_floor/board/near')).startNear(); },
  parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
  'parts-sync': async () => { (await import('../../../frontend/production_floor/board/sync')).startSync(); },
  'parts-live': async () => { (await import('../../../frontend/production_floor/board/live')).startLive(); },
};

type Listener = (message?: unknown) => void;
type FloorHooks = { syncTick?: (now?: boolean) => boolean; flowReload?: unknown; flowSynced?: unknown; flowOrphan?: unknown };
type Page = Window & { __FOMS_PROD_PARTS_BOUND: FloorHooks };

/** 공용 머리의 소켓. 들고 나는 것은 기록에 남고, 듣는 쪽은 `heard` 에 모인다. */
export const socket = { connected: true, heard: new Map<string, Listener[]>() };
let hidden = false;

/** 시험 브라우저는 화면이 보이는지 모른다. */
function open(log: unknown[][], late: number): void {
  hidden = false;
  socket.connected = true;
  socket.heard = new Map();
  vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => (hidden ? 'hidden' : 'visible'));
  const live = {
    get connected() { return socket.connected; },
    on: (name: string, listener: Listener) => { socket.heard.set(name, [...socket.heard.get(name) ?? [], listener]); },
    off: (name: string, listener: Listener) => { socket.heard.set(name, (socket.heard.get(name) ?? []).filter((one) => one !== listener)); },
    emit: (name: string) => { log.push(['emit', name]); },
  };
  let looks = 0;
  vi.stubGlobal('getAppSocket', () => { looks += 1; return looks > late ? live : null; });
}

export interface More extends Partial<Scene> {
  /** 소켓이 몇 번째 찾을 때 생기는지. */
  late?: number;
}

const scene = (page: string, answers: Answer[], steps: Step[], { late = 0, before, ...more }: More): Scene => (
  { page, swap, answers, steps, ...more, before: (log) => { open(log, late); before?.(log); } });

export const floor = (page: string, answers: Answer[], steps: Step[], more: More = {}): Promise<Seen> => same(scene(page, answers, steps, more));
/** 화면을 떠난 뒤처럼 옛것과 일부러 다른 자리는 새것만 돌려 본다. */
export const onlyNew = (page: string, answers: Answer[], steps: Step[], more: More = {}): Promise<Seen> => play('new', scene(page, answers, steps, more));

export const hooks = (): FloorHooks => (window as unknown as Page).__FOMS_PROD_PARTS_BOUND;
export const hear = (name: string, message?: unknown): Step => () => { (socket.heard.get(name) ?? []).forEach((listener) => { listener(message); }); };
export const signal = (order: unknown): Step => hear('production_drawing_changed', { order_id: order });
export const show = (visible: boolean): Step => () => {
  hidden = !visible;
  document.dispatchEvent(new Event('visibilitychange'));
};
export const leave: Step = () => {
  document.body.innerHTML = '<main></main>';
  document.dispatchEvent(new Event('foms:main-content-swapped'));
};

export const LATER = '2026-12-16T05:00:30+00:00';
export const synced = (marks: unknown[], more: Record<string, unknown> = {}): Answer => ok({ marks, server_time: LATER, ...more });
/** 어느 파트의 표시인지까지 적은 줄. */
export const line = (part: string, spot: string, state: string, more: Record<string, unknown> = {}): Record<string, unknown> => (
  ({ part, ...mark(spot, state), ...more }));

/** 표시를 받아 온 요청의 주소. */
export const asked = (seen: Seen): URL[] => seen.log.filter(([kind, url]) => kind === 'fetch' && String(url).startsWith('/api/production/part-marks'))
  .map(([, url]) => new URL(String(url), 'https://foms.test'));
export const sinces = (seen: Seen): (string | null)[] => asked(seen).map((url) => url.searchParams.get('since'));
export const arrived = (seen: Seen): number => seen.log.filter(([, name]) => name === 'foms:prod-parts-synced').length;
