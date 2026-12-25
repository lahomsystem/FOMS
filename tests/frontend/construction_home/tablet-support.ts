/** 태블릿 작업 화면 시험의 도우미. 옛 스크립트와 새 모듈에 같은 일을 시키고, 화면과 보낸 요청을 견준다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { startServer } from '../support/server';
import type { Server } from '../support/server';
import { nextTurn } from '../support/turn';

const read = (path: string): string => readFileSync(path, 'utf8').replace(/\r\n/g, '\n');
const REASON_HTML = plainHtml(read('templates/partials/shared/foms_reason_sheet.html'));
const REASON = read('static/js/foms/foms-reason-sheet.js');
const OLD_WORK = read('static/js/foms/tablet-construction-workmode.js');
const OLD_NAMES = ['__FOMS_CWORK_BOUND', '__FOMS_REASON_SHEET_BOUND', 'FomsReasonSheet', 'fomsMountErpAttachmentPreviewGalleries', 'fomsUiZoom', 'fomsHub'];
const TABLET = '(min-width: 992px) and (orientation: landscape) and (pointer: coarse)';

export const TODAY = '2026-12-16';
export const FAIL = 'POST /api/orders/12/construction/fail';
export const SWAPPED = 'foms:main-content-swapped';

export interface Home { id: string; date: string; sheets?: string[] }
/** 어제 · 오늘 · 내일 · 이레 뒤 · 여드레 뒤 · 날짜 없는 집. */
export const HOMES: Home[] = [
  { id: '11', date: '2026-12-15' },
  { id: '12', date: TODAY, sheets: ['평면', '', '입면'] },
  { id: '13', date: TODAY },
  { id: '14', date: '2026-12-17' },
  { id: '15', date: '2026-12-22' },
  { id: '16', date: '2026-12-23' },
  { id: '17', date: '' },
];

export interface Options {
  homes?: Home[];
  /** 처음에 켜져 있는 집. */
  active?: string;
  today?: string;
  /** 집을 눌러 들어온 화면이면 'detail'. 기간 단추가 없다. */
  mode?: string;
  /** 작업 화면이 아예 없는 첫 화면. */
  first?: boolean;
  setup?: (server: Server) => void;
  withoutReason?: boolean;
  withoutGallery?: boolean;
  /** 화면을 그린 뒤, 스크립트가 돌기 전에 손본다. */
  prepare?: (root: HTMLElement) => void;
}

export interface World {
  root: HTMLElement;
  server: Server;
  /** 기기 모습. 시험 중에 바꿀 수 있다. */
  device: { wide: boolean; ready: boolean };
  tap(selector: string): Promise<void>;
  key(selector: string, key: string): Promise<void>;
  /** 화면은 그대로 두고 갈아 끼웠다는 신호만 낸다. */
  signal(): Promise<void>;
  leave(): Promise<void>;
  comeBack(): Promise<void>;
  keep(): void;
}

type Act = (world: World) => Promise<void>;
type Listener = [string, EventListenerOrEventListenerObject];

export interface Outcome {
  shots: string[];
  requests: unknown[];
  alerts: string[];
  reloads: number;
  prevented: boolean[];
  /** 대신 누른 숨긴 그림. */
  opened: (string | null)[];
  scrolls: number[];
}

const runScript = (source: string): void => { new Function(source)(); };
const settle = async (): Promise<void> => { for (let i = 0; i < 15; i += 1) await nextTurn(); };
const forget = (): void => { for (const name of OLD_NAMES) Reflect.deleteProperty(window, name); };

function panelHtml({ id, sheets = [] }: Home, active: string): string {
  const chips = sheets.map((label, i) => `<button class="foms-cwork-sheet-chip${i ? '' : ' is-active'}" data-cwork-sheet data-cwork-sheet-idx="${i}">${label}</button>`);
  const images = sheets.map((label, i) => `<img src="/thumb/${id}/${i}" data-foms-erp-attachment-view-url="/view/${id}/${i}" data-foms-erp-attachment-label="${label}">`);
  return `<div class="foms-cwork-viewer__panel" data-cwork-panel="${id}"${id === active ? '' : ' hidden'}>${chips.join('')}
    ${sheets.length ? `<img data-cwork-stage-img data-cwork-active-idx="0" src="/view/${id}/0" alt="${sheets[0]}" role="button" tabindex="0">` : ''}
    <div class="foms-cwork-drawings" data-foms-erp-attachment-preview-gallery>${images.join('')}</div>
    <button data-cwork-fail data-order-id="${id}"><span>시공 불가</span></button>
    <button class="erp-construction-action" data-action="openCompleteGate" data-order-id="${id}">시공 완료</button></div>`;
}

function workHtml({ homes = HOMES, active = '12', today = TODAY, mode = '' }: Options): string {
  const chips = ['today', 'tomorrow', 'week', 'all'].map((range, i) => `<button class="foms-cwork-chip${i ? '' : ' is-active'}" data-cwork-range="${range}"></button>`);
  const cards = homes.map(({ id, date }) => `<button class="foms-cwork-card${id === active ? ' is-active' : ''}" data-order-id="${id}" data-cwork-date="${date}"><span>홍길동</span></button>`);
  const confirms = homes.map(({ id }) => `<div data-cwork-confirm="${id}"${id === active ? '' : ' hidden'}></div>`);
  return `<section class="foms-construction-workmode" data-cwork-today="${today}"${mode ? ` data-cwork-mode="${mode}"` : ''}>
    <aside class="foms-cwork-timeline">${mode ? '<div class="foms-cwork-back"></div>' : chips.join('')}<span data-cwork-count>${homes.length}</span>${cards.join('')}
    <div data-cwork-empty${homes.length ? ' hidden' : ''}><p data-cwork-empty-title>시공 일정이 없습니다</p><p data-cwork-empty-hint></p></div></aside>
    ${homes.map((home) => panelHtml(home, active)).join('')}<div data-cwork-viewer-empty${homes.length ? ' hidden' : ''}></div>${confirms.join('')}</section>`;
}

/** 문서에 달린 듣기를 센다. 옛 스크립트는 스스로 떼지 않아 시험이 대신 뗀다. */
function watchListeners(): { alive: Listener[]; clear(): void } {
  const alive: Listener[] = [];
  const add = document.addEventListener.bind(document);
  const remove = document.removeEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    alive.push([name, listener]);
    add(name, listener);
  });
  vi.spyOn(document, 'removeEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    const at = alive.findIndex((each) => each[0] === name && each[1] === listener);
    if (at >= 0) alive.splice(at, 1);
    remove(name, listener);
  });
  return { alive, clear: () => { for (const [name, listener] of alive.splice(0)) remove(name, listener); } };
}

/** 자료를 받을 때의 `Accept` 는 새 도우미가 더 붙이는 머리글이라 견주지 않는다. */
function watchRequests(log: unknown[]): void {
  const inner = globalThis.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    const { Accept: _, ...headers } = (init.headers ?? {}) as Record<string, string>;
    log.push({ url, method: init.method, credentials: init.credentials, headers, body: init.body });
    return inner(url, init);
  });
}

function fakeDevice(device: World['device']): void {
  vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({ get matches() { return query === TABLET && device.wide; } }) as MediaQueryList);
  vi.spyOn(window, 'getComputedStyle').mockImplementation(() => ({ getPropertyValue: (name: string) => (name === '--foms-tablet-ui' && device.ready ? ' ready' : '') }) as CSSStyleDeclaration);
}

/** 공용 사진 창 흉내. 갤러리마다 한 번만 묶고, 어느 그림을 열었는지 적는다. */
function fakeGallery(opened: Outcome['opened']): void {
  const bound = new WeakSet<Element>();
  Reflect.set(window, 'fomsMountErpAttachmentPreviewGalleries', (root: ParentNode) => {
    for (const gallery of root.querySelectorAll('[data-foms-erp-attachment-preview-gallery]')) {
      if (bound.has(gallery)) continue;
      bound.add(gallery);
      for (const image of gallery.querySelectorAll('img')) {
        image.addEventListener('click', (event) => {
          event.stopPropagation();
          opened.push(image.getAttribute('data-foms-erp-attachment-view-url'));
        });
      }
    }
  });
}

async function outcome(isNew: boolean, act: Act, options: Options): Promise<Outcome> {
  forget();
  const seen: Outcome = { shots: [], requests: [], alerts: [], reloads: 0, prevented: [], opened: [], scrolls: [] };
  const listeners = watchListeners();
  const server = startServer();
  options.setup?.(server);
  watchRequests(seen.requests);
  vi.stubGlobal('alert', (text: string) => { seen.alerts.push(String(text)); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { seen.reloads += 1; });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const device = { wide: true, ready: true };
  fakeDevice(device);
  if (!options.withoutGallery) fakeGallery(seen.opened);
  if (!options.withoutReason) runScript(REASON);
  const alwaysOn = listeners.alive.length;
  const draw = (): HTMLElement => {
    const root = document.createElement('div');
    root.className = 'erp-construction-dashboard';
    root.innerHTML = (options.first ? '' : workHtml(options)) + REASON_HTML + '<div data-foms-cgate-sheet hidden></div>';
    document.body.append(root);
    options.prepare?.(root);
    return root;
  };
  // 옛 스크립트는 문서에서 한 번만 돌고, 새 묶음은 화면을 열 때마다 다시 돈다.
  const start = async (): Promise<void> => {
    if (!isNew) return runScript(OLD_WORK);
    vi.resetModules();
    await import('../../../frontend/construction_home/main');
  };
  const send = async (event: Event, selector: string): Promise<void> => {
    need(world.root, selector).dispatchEvent(event);
    seen.prevented.push(event.defaultPrevented);
    await settle();
  };
  const signal = async (): Promise<void> => { document.dispatchEvent(new Event(SWAPPED)); await settle(); };
  const world: World = {
    root: draw(), server, device, signal,
    tap: (selector) => send(new MouseEvent('click', { bubbles: true, cancelable: true }), selector),
    key: (selector, key) => send(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }), selector),
    leave: async () => { world.root.remove(); await signal(); },
    comeBack: async () => {
      world.root = draw();
      await start();
      await signal();
    },
    keep: () => {
      const copy = world.root.cloneNode(true) as HTMLElement;
      copy.removeAttribute('data-started');
      seen.shots.push(copy.outerHTML);
      seen.scrolls.push(world.root.querySelector('.foms-cwork-timeline')?.scrollTop ?? -1);
    },
  };
  try {
    await start();
    world.keep();
    await act(world);
    world.keep();
    await world.leave();
    if (isNew) expect(listeners.alive.length, '화면을 떠난 뒤에도 문서에 남은 듣기').toBe(alwaysOn);
  } finally {
    listeners.clear();
    document.body.innerHTML = '';
    document.documentElement.removeAttribute('data-foms-ui-zoom');
    forget();
    vi.restoreAllMocks();
  }
  return seen;
}

/** 옛것과 새것에 같은 일을 시켜 견주고, 새것의 결과를 돌려준다. */
export async function expectSame(act: Act, options: Options = {}): Promise<Outcome> {
  const old = await outcome(false, act, options);
  const now = await outcome(true, act, options);
  expect(now).toEqual(old);
  return now;
}

/** 지금 보이는 집. */
export const shownHomes = ({ root }: World): (string | null)[] => Array.from(root.querySelectorAll<HTMLElement>('.foms-cwork-card'))
  .filter((card) => !card.hidden).map((card) => card.getAttribute('data-order-id'));
export const activeHome = ({ root }: World): string | null | undefined => root.querySelector('.foms-cwork-card.is-active')?.getAttribute('data-order-id');
export const openPanels = ({ root }: World): (string | null)[] => Array.from(root.querySelectorAll<HTMLElement>('[data-cwork-panel], [data-cwork-confirm]'))
  .filter((panel) => !panel.hidden).map((panel) => panel.getAttribute('data-cwork-panel') ?? panel.getAttribute('data-cwork-confirm'));
