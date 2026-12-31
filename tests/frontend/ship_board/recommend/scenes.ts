/** 추천 창 시험이 함께 쓰는 화면과 답. */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import type { Reply, Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { watched } from '../watched';

export const ASK = 'POST /api/erp/shipment/as-recommendations';
export const APPLY = `${ASK}/apply`;
export const CANCEL = `${ASK}/cancel`;
export const PREWARM = `${ASK}/prewarm`;

export const OPEN = '#shipment-as-recommend-btn';
export const APPLY_BUTTON = '.js-shipment-as-rec-apply';

const MODALS = `
  <div class="modal" id="shipmentAsRecommendModal">
    <div id="shipment-as-rec-status"></div>
    <div id="shipment-as-rec-progress" class="progress d-none"><div class="progress-bar" style="width: 0%;"></div></div>
    <div id="shipment-as-rec-empty" class="d-none">없음</div>
    <div id="shipment-as-rec-linked" class="d-none"><div id="shipment-as-rec-linked-body"></div></div>
    <div id="shipment-as-rec-groups"></div>
  </div>
  <div class="modal" id="scheduleMapModal"><div id="scheduleMapContainer"></div></div>`;

/** 번호가 큰 줄이 AS 다. */
export function table(ids: number[], asIds: number[] = []): string {
  const row = (id: number, as: number): string => `<tr class="shipment-row" data-order-id="${id}" data-as="${as}"><td>${id}</td></tr>`;
  return `<table id="shipment-dashboard-table"><tbody>${ids.map((id) => row(id, 0)).join('')}${asIds.map((id) => row(id, 1)).join('')}</tbody></table>`;
}

/** 표가 없는 휴대폰 화면의 자리표. */
export function deferred(rows: unknown): string {
  const text = typeof rows === 'string' ? rows : JSON.stringify(rows);
  return `<div data-ship-pc-table-deferred data-ship-as-rec-rows='${text}'></div>`;
}

interface ScreenOptions {
  canEdit?: boolean;
  date?: string;
}

export function screen(board: string, { canEdit = true, date = '2026-12-16' }: ScreenOptions = {}): string {
  return `<div class="erp-dashboard-shipment">
    <div id="shipment-dashboard-config" data-can-edit="${canEdit}" data-selected-date="${date}"></div>
    <button id="shipment-as-recommend-btn"><i class="icon"></i>추천</button>${board}${MODALS}</div>`;
}

export const found = (id: number, more: object = {}): object => ({
  as_order_id: id, as_info_id: 7, customer_name: '김철수', address: '서울 "가" <1>', lat: 37.5, lng: 127.1,
  current_visit_date: '2026-12-18', score_text: '3.2km', will_apply_workers: ['홍길동', '이영희'],
  already_scheduled: false, linked_from_shipment_order_id: null, as_timeline_html: '<ul><li>문 처짐</li></ul>', ...more,
});

export const target = (id: number, more: object = {}): object => ({
  order_id: id, customer_name: '홍길동 & 가족', address: '인천 1', lat: 37.4, lng: 126.7,
  linked_as_schedules: [], recommendations: [found(id + 900)], ...more,
});

export const answer = (targets: object[], more: object = {}): Reply => () => json({ success: true, targets, ...more });

/** 물어본 주문마다 추천 하나를 준다. */
export const oneEach: Reply = ({ body }) => json({ success: true, targets: (body as { order_ids: number[] }).order_ids.map((id) => target(id)) });

/** 옛 창과 지도 · 화면 갈아 끼우기를 흉내 낸다. 창을 열면 `show` 가 붙는다. */
export function browserParts(watch: Watch): void {
  const Modal = {
    getOrCreateInstance: (element: HTMLElement) => ({ show: () => { watch.note('show', element.id); element.classList.add('show'); } }),
    getInstance: () => null,
  };
  vi.stubGlobal('bootstrap', { Modal });
  vi.stubGlobal('FOMS_SCHEDULE_MAP', {
    open: ({ modalEl, ...rest }: { modalEl: HTMLElement }) => watch.note('map', modalEl.parentElement === document.body, rest),
  });
  vi.stubGlobal('FOMS_ERP_SHELL', { navigateByShell: (...call: unknown[]) => { watch.note('navigate', ...call); return Promise.resolve(); } });
}

const SAVE_LINE = 'static/js/shipment/ship-save-line.js';
const OLD_FILE = 'static/js/shipment/shipment-dashboard.js';

const boardIn = (main: Element): HTMLElement => main.querySelector<HTMLElement>('.erp-dashboard-shipment') ?? (main as HTMLElement);

/** 지금 도는 쪽의 스크립트를 처음부터 다시 돌린다. */
let runAgain: (main: Element) => void = () => undefined;

/** 셸이 하듯 화면을 새 글로 바꾸고 알린다. 새 글에 든 스크립트는 받아 오느라 알림보다 늦게 돈다. */
export function swap(markup: string): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup;
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
  if (main.querySelector('.erp-dashboard-shipment')) runAgain(main);
}

/** 옛 코드는 끊긴 미리 계산을 받아 주지 않아 브라우저 기록에만 남긴다. 그 거절이 시험을 멈추지 않게 한다. */
function swallowLooseFailures(): void {
  const send = window.fetch;
  vi.stubGlobal('fetch', (...call: Parameters<typeof fetch>) => {
    const reply = send(...call);
    reply.finally = (done) => {
      const after = Promise.prototype.finally.call(reply, done) as Promise<Response>;
      after.catch(() => undefined);
      return after;
    };
    return reply;
  });
}

interface Play {
  markup: string;
  answers?: (server: Server) => void;
  confirms?: boolean;
  act: (watch: Watch) => Promise<void>;
}

/** 옛 파일의 앞쪽(표)이 켜질 때마다 받는 설정. 추천 창의 일이 아니다. */
const SETTINGS = '/api/erp/shipment-settings';

const forRecommend = (seen: Seen): Seen => ({
  ...seen,
  requests: seen.requests.filter(({ path }) => path !== SETTINGS),
  calls: seen.calls.filter(([name, path]) => name !== 'fetch' || path !== SETTINGS),
});

/** 옛것과 같은지 보고, 새것에서 본 것을 돌려준다. 출고 화면은 틀의 본문(#main-content) 안에 있다. 탭을 새로 연 것처럼 새 코드를 처음부터 읽는다. */
export async function play({ markup, act, ...rest }: Play): Promise<Seen> {
  vi.resetModules();
  const { startRecommendations } = await import('../../../../frontend/ship_board/recommend/window');
  runAgain = () => { for (const file of [SAVE_LINE, OLD_FILE]) new Function(readFileSync(file, 'utf8')).call(window); };
  const { before, after } = await watched({
    ...rest,
    markup: `<main id="main-content">${markup}</main>`,
    oldScripts: [SAVE_LINE, OLD_FILE],
    start: (main) => {
      runAgain = (now) => startRecommendations(boardIn(now));
      runAgain(main);
    },
    act: async (watch) => {
      browserParts(watch);
      swallowLooseFailures();
      await act(watch);
      // 옛것이 걸어 둔 타이머가 새것 차례에 울리지 않게 한다.
      vi.clearAllTimers();
    },
  });
  expect(after).toEqual(forRecommend(before));
  return after;
}

/** 창을 열어 추천이 다 그려질 때까지 기다린다. */
export async function openWindow(watch: Watch): Promise<void> {
  await watch.press(OPEN);
  await watch.wait(500);
}

export const names = (seen: Seen): unknown[] => seen.calls.map(([name]) => name);
