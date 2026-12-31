/** 이름판과 펼치기 시험이 함께 쓰는 화면. 출고 화면은 틀의 본문(#main-content) 안에 있다. */
import { readFileSync } from 'node:fs';
import { beforeEach, vi } from 'vitest';
import { startItemWorkers } from '../../../../frontend/ship_board/item-workers/pick';
import { startExpand } from '../../../../frontend/ship_board/tablet/expand';
import { startNameBoard } from '../../../../frontend/ship_board/tablet/name-board';
import { dropBoard } from '../../../../frontend/ship_board/tablet/name-panel';
import type { BoardPerson } from '../../../../frontend/ship_board/tablet/name-people';
import type { Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

export const CELL = '[data-ship-worker-cell]';
export const INPUT = '.foms-ship-names__input';

const OLD_SCRIPTS = ['ship-save-line', 'tablet-ship-assign-sep', 'ship-item-workers', 'tablet-ship-assign', 'tablet-ship-expand']
  .map((name) => `static/js/shipment/${name}.js`);

const person = (name: string, more: Partial<BoardPerson> = {}): BoardPerson =>
  ({ name, count: 1, units: 2, capacity: null, over: false, off: false, color_index: 1, ...more });

/** 우리 시공자와 AS 기사. */
export const OURS = [
  person('김철수', { capacity: 5 }), person('이영희', { color_index: 2, units: 6, capacity: 5, over: true }),
  person('홍길동', { color_index: 3, count: 0, units: 0, off: true }), person('기사 "가" <1>', { color_index: 4, as_tech: true }),
];
/** 외주와 협력사까지 있는 날. */
export const WITH_SEPARATE = [...OURS, person('외주 갑', { sep: 'outsource' }), person('협력사 을', { sep: 'partner' }), person('모름 병', { sep: 'etc' })];

const attr = (value: unknown): string => JSON.stringify(value).replace(/&/g, '&amp;').replace(/'/g, '&#39;').replace(/</g, '&lt;');

interface CellOptions {
  /** 단추에 더 적을 속성. */
  more?: string;
  /** 단추를 감싼 칸에 더 적을 속성. */
  around?: string;
  people?: unknown;
  can?: string;
}

const row = (id: number, who: unknown, { more = '', around = '' }: CellOptions): string => `<tr data-order-id="${id}" data-version="7" ${around}><td>
  <button type="button" id="cell-${id}" class="foms-tablet-shipgrid__wbtn" data-ship-worker-cell data-units="6" data-label="홍길동 &amp; 가족" data-workers='${attr(who)}' ${more}>칸</button></td></tr>`;

/** 품목으로 나누지 않은 두 주문. */
export const grid = (who: unknown, { people = WITH_SEPARATE, can = 'true', ...rest }: CellOptions = {}): string => `
  <div id="shipment-dashboard-config" data-selected-date="2026-12-16"></div>
  <div class="foms-tablet-shipgrid-wrap" data-ship-people='${attr(people)}' data-ship-can-assign="${can}"><table><tbody>${row(1, who, rest)}${row(2, [], rest)}</tbody></table></div>
  <p id="outside">바깥</p>`;

/** 저장이 되면 판 번호가 하나 오른다. */
export const done = (more: object = {}) => json({ success: true, data: { version: 8, ...more } });

/** 누르고, 누름이 화면까지 갔는지와 기본 동작이 막혔는지 적는다. */
export function tap(watch: Watch, selector: string): Promise<void> {
  return watch.step(() => {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    let reached = false;
    const target = watch.find(selector);
    target.addEventListener('click', () => { reached = true; }, { once: true });
    target.dispatchEvent(event);
    watch.note('tap', selector, reached, event.defaultPrevented);
  });
}

export function key(watch: Watch, name: string, selector = 'body'): Promise<void> {
  return watch.step(() => {
    const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
    let reached = false;
    const target = watch.find(selector);
    target.addEventListener('keydown', () => { reached = true; }, { once: true });
    target.dispatchEvent(event);
    watch.note('key', name, reached, event.defaultPrevented);
  });
}

const write = (watch: Watch, text: string): void => { watch.find<HTMLInputElement>(INPUT).value = text; };

export async function writeAndAdd(watch: Watch, text: string): Promise<void> {
  write(watch, text);
  await tap(watch, '[data-ship-act="add"]');
}

export async function writeAndEnter(watch: Watch, text: string): Promise<void> {
  write(watch, text);
  await key(watch, 'Enter', INPUT);
}

/** 셸이 하듯 화면을 새 글로 바꾸고 알린 뒤, 새 글에 든 스크립트를 다시 돌린다. */
let runAgain: () => void = () => undefined;

const screen = (markup: string): string => `<div class="erp-dashboard-shipment">${markup}</div>`;

export function swap(markup: string | null): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup === null ? '<p>다른 화면</p>' : screen(markup);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
  if (markup !== null) runAgain();
}

const runOld = (): void => { for (const path of OLD_SCRIPTS) new Function(readFileSync(path, 'utf8')).call(window); };

function runNew(): void {
  const root = document.querySelector<HTMLElement>('.erp-dashboard-shipment');
  if (!root) throw new Error('출고 화면이 없습니다.');
  startExpand(root);
  startItemWorkers(root);
  startNameBoard(root);
}

/** 셸은 다시 받아 달라는 부탁만 적고 화면은 그대로 둔다. */
export function withShell(watch: Watch): void {
  const navigateByShell = (...call: unknown[]): Promise<void> => { watch.note('navigate', ...call); return Promise.resolve(); };
  vi.stubGlobal('FOMS_ERP_SHELL', { navigateByShell });
}

type Play = (markup: string, act: (watch: Watch) => Promise<void>, answers?: (server: Server) => void) => Promise<Seen>;

/** 앞 시험이 열어 둔 판은 브라우저를 새로 연 것처럼 치우고 켠다. */
function startFresh(): void {
  dropBoard();
  runAgain = runNew;
  runNew();
}

/** 저장 열쇠를 고정하고, 옛 스크립트 넷과 새 조각 셋에 같은 일을 시킨다. */
export function useNameBoardScreens(): Play {
  useHandClock();
  beforeEach(() => { vi.stubGlobal('crypto', { randomUUID: () => 'fixed-key' }); });
  return (markup, act, answers) => {
    runAgain = runOld;
    return sameAsOld({
      markup: `<main id="main-content">${screen(markup)}</main>`,
      oldScripts: OLD_SCRIPTS,
      start: startFresh,
      act: (watch) => {
        document.addEventListener('foms:ship-phone-edit-saved', () => watch.note('phone saved'));
        return act(watch);
      },
      ...(answers ? { answers } : {}),
    });
  };
}
