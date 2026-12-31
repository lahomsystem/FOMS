/** 품목마다 시공자를 고르는 세 화면. 이름판은 옛것을 그대로 쓰고, 품목 일만 새 조각에 맡겨 견준다. */
import { readFileSync } from 'node:fs';
import { beforeEach, vi } from 'vitest';
import { expand } from '../../../../frontend/ship_board/item-workers/fold';
import type { Person } from '../../../../frontend/ship_board/item-workers/items';
import { isItemCell } from '../../../../frontend/ship_board/item-workers/items';
import type { NameBoard } from '../../../../frontend/ship_board/item-workers/panel';
import { check, close, open, pick } from '../../../../frontend/ship_board/item-workers/panel';
import { startItemWorkers } from '../../../../frontend/ship_board/item-workers/pick';
import { place } from '../../../../frontend/ship_board/item-workers/place';
import { synced } from '../../../../frontend/ship_board/item-workers/refs';
import { join } from '../../../../frontend/ship_board/item-workers/rules';
import type { Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

export const SAVE = 'POST /api/erp/shipment/update/1';

/** 참조, 제품 이름, 자수, 이름들. */
export type Row = [string, string, number, string[]];

const SAVE_LINE = 'static/js/shipment/ship-save-line.js';
const NAME_BOARD = ['tablet-ship-assign-sep', 'tablet-ship-assign', 'tablet-ship-expand'].map((name) => `static/js/shipment/${name}.js`);
const [SEP = '', ...BOARD] = NAME_BOARD;
const OLD_SCRIPTS = [SAVE_LINE, SEP, 'static/js/shipment/ship-item-workers.js', ...BOARD];

const person = (name: string, more: Partial<Person> = {}): Person =>
  ({ name, count: 1, units: 2, capacity: null, over: false, color_index: 1, ...more });

export const PEOPLE = [
  person('김철수', { capacity: 5 }), person('이영희', { color_index: 2, units: 6 }), person('홍길동', { color_index: 3, count: 0, units: 0 }),
  person('외주 갑', { color_index: 4, sep: 'outsource' }), person('협력사 을', { color_index: 5, sep: 'partner' }),
];

const attr = (value: unknown): string => JSON.stringify(value).replace(/&/g, '&amp;').replace(/'/g, '&#39;').replace(/</g, '&lt;');

const wrapData = (people: unknown): string => `data-ship-people='${attr(people)}' data-ship-can-assign="true"`;
const itemsData = (rows: Row[], version: string): string =>
  `data-items='${attr(rows)}' data-order-id="1" data-version="${version}" data-iw-label="홍길동 · 품목 ${rows.length}개"`;
const stack = (rows: Row[]): string => `<div class="ship-iw">${rows.map(([, name, , who], k) =>
  `<button type="button" class="ship-iw__btn" data-ship-worker-cell data-item-index="${k}" data-workers='${attr(who)}' aria-label="${name} 시공자">${who.join(', ')}</button>`).join('')}</div>`;

interface More {
  version?: string;
  people?: unknown;
}

/** PC 표. 품목마다 시공자 단추가 있다. */
export const pcTable = (rows: Row[], { version = '7', people = PEOPLE }: More = {}): string => `<div class="erp-dashboard-shipment">
  <div class="shipment-table-wrapper" ${wrapData(people)}><table><tbody><tr class="shipment-row" data-order-id="1">
  <td class="shipment-worker-cell has-iw" ${itemsData(rows, version)}>${stack(rows)}</td></tr></tbody></table></div>
  <button data-load-pick data-order-id="1" data-load-ref="${rows[0]?.[0] ?? ''}">1</button></div>`;

/** 태블릿 표. 품목마다 사람이 같으면 한 줄로 접혀 있다. */
export const tablet = (rows: Row[], { version = '7', people = PEOPLE }: More = {}, folded = true): string => `<div class="erp-dashboard-shipment">
  <div class="foms-tablet-shipgrid-wrap" ${wrapData(people)}><table><tbody><tr class="foms-tablet-shipgrid__row" data-order-id="1" data-version="${version}">
  <td class="foms-tablet-shipgrid__product"><button type="button" class="foms-tablet-shipgrid__pname" data-ship-expand>붙박이장 외</button></td>
  <td class="foms-tablet-shipgrid__spec">모두 <b>14.5</b></td>
  <td class="foms-tablet-shipgrid__worker" ${itemsData(rows, version)}>${folded
  ? `<button type="button" class="foms-tablet-shipgrid__wbtn" data-ship-worker-cell data-label="홍길동" data-workers='${attr(rows[0]?.[3] ?? [])}'>묶음</button>` : stack(rows)}</td></tr></tbody></table></div></div>`;

/** 휴대폰 세부 창. 이름판이 아래에서 올라온다. */
export const phone = (rows: Row[]): string => `<section data-ship-ph class="is-drawer" ${wrapData(PEOPLE)}><div class="ship-ph-sheet">
  <div class="ship-ph-wk" ${itemsData(rows, '7')}>${stack(rows)}</div></div></section>`;

/** 품목으로 나누지 않은 칸. */
export const single = (who: string[], more = '', people: unknown = PEOPLE): string => `<div class="shipment-table-wrapper" ${wrapData(people)}>
  <table><tbody><tr><td data-order-id="1"><button data-ship-worker-cell data-order-id="1" data-version="7" data-units="6" data-label="홍길동"
  data-workers='${attr(who)}' ${more}>칸</button></td></tr></tbody></table></div>`;

export const cellOf = (k: number): string => `[data-item-index="${k}"]`;
export const nameOf = (name: string): string => `[data-ship-name="${name}"]`;
export const checkOf = (k: number): string => `[data-iw-chk="${k}"]`;
export const act = (name: string): string => `[data-ship-act="${name}"]`;

export const saved = (workers: Record<string, string[]>, more: object = {}) => json({ success: true, data: { version: 8, item_workers: workers, ...more } });

/** 체크한 품목의 자리. */
export const checkedIn = (html = ''): number[] =>
  Array.from(html.matchAll(/aria-checked="true" data-iw-chk="(\d+)"/g), ([, k]) => Number(k));
/** 칸마다 적힌 품목 자료. */
export const writtenIn = (html: string): Row[][] =>
  Array.from(new DOMParser().parseFromString(html, 'text/html').querySelectorAll('[data-items]'), (cell) => JSON.parse(cell.getAttribute('data-items') ?? ''));
/** 첫 칸에 적힌 품목마다의 이름. */
export const whoIn = (html: string): string[][] => (writtenIn(html)[0] ?? []).map(([, , , who]) => who);
export const textIn = (html: string | undefined, selector: string): string =>
  new DOMParser().parseFromString(html ?? '', 'text/html').querySelector(selector)?.textContent ?? '(없음)';

/** 마지막으로 브라우저에 부탁한 일. */
export const lastCall = ({ calls }: Seen): unknown[] | undefined => calls[calls.length - 1];

function startWithOldNameBoard(root: HTMLElement): void {
  startItemWorkers(root);
  const forOldBoard = {
    on: isItemCell, join, open, pick, check, close, synced, place,
    expand: (button: HTMLElement, board: NameBoard) => expand(button, board.person),
  };
  vi.stubGlobal('FomsShipItems', forOldBoard);
  for (const path of [SAVE_LINE, ...NAME_BOARD]) new Function(readFileSync(path, 'utf8')).call(window);
}

/** 저장 열쇠를 고정하고, 옛 스크립트와 새 조각에 같은 일을 시킨다. */
export function useWorkerScreens(): (markup: string, act: (watch: Watch) => Promise<void>, answers?: (server: Server) => void) => Promise<Seen> {
  useHandClock();
  beforeEach(() => { vi.stubGlobal('crypto', { randomUUID: () => 'fixed-key' }); });
  return (markup, does, answers) => sameAsOld({ markup, oldScripts: OLD_SCRIPTS, start: startWithOldNameBoard, act: does, ...(answers ? { answers } : {}) });
}
