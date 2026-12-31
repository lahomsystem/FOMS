/** 옆 창 시험이 함께 쓰는 화면. 출고 화면은 틀의 본문(#main-content) 안에 있고, 창은 그 바깥에 붙는다. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import type { Reply, Server } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

const SAVE_LINE = 'static/js/shipment/ship-save-line.js';
const OLD_FILE = 'static/js/shipment/pc-ship-sheet.js';
export const DRAWER = '.foms-pc-ship-drawer';
export const TIME = '[data-tablet-assign-time]';
export const SAVE = '[data-tablet-sheet-action="shipment-save"]';
export const SHEET = (id: number): string => `GET /erp/shipment/tablet-sheet/${id}`;
export const UPDATE = (id: number): string => `POST /api/erp/shipment/update/${id}`;
export const AS_LOG = 'GET /erp/as/timeline/1';

/** 표의 한 줄. */
export const row = (id: number, { url = `/erp/shipment/tablet-sheet/${id}`, first = `<a href="/edit/${id}" title="주문 상세">#${id}</a>` } = {}): string => `
  <tr class="shipment-row" id="row-${id}" data-order-id="${id}" data-foms-sheet-url="${url}">
    <td>${first}</td><td class="customer">손님 ${id}</td><td><button type="button" class="own-button">단추</button><label class="own-label">표시</label>
    <div class="shipment-edit-list">시간</div><div class="shipment-site-extra-list">메모</div><div data-ship-worker-cell>시공자</div>
    <span class="erp-ship-change">바뀜</span><span class="col-resize-handle">|</span></td></tr>`;

export const board = (rows = row(1) + row(2) + row(3), config = '<div id="shipment-dashboard-config" data-selected-date="2026-12-16"></div>'): string => `
  ${config}<table id="shipment-dashboard-table"><tbody>${rows}<tr class="shipment-row" id="no-sheet"><td>주소 없는 줄</td></tr></tbody></table>
  <div class="foms-ship-names" id="names">이름판</div><div class="modal" id="modal">창</div><div class="dropdown-menu" id="menu">목록</div>
  <input id="search"><p id="outside">바깥</p>`;

/** 고칠 수 있는 사람이 받는 세부. */
export const sheet = (id: number, { top = '', time = '오전 8시', memo = '문 앞에 두기' } = {}): string => `<div class="foms-ship-sheet" data-order-id="${id}">
  <a class="foms-ship-sheet__link-btn" href="tel:01000000000">전화 걸기</a>${top}
  <input type="text" class="foms-ship-sheet__input" data-tablet-assign-time value="${time}">
  <input type="text" class="foms-ship-sheet__input" data-tablet-assign-memo value="${memo}">
  <div class="foms-ship-sheet__foot"><button type="button" data-tablet-sheet-action="sheet-cancel">취소</button>
  <button type="button" data-tablet-sheet-action="shipment-save" data-order-id="${id}"><span id="save-text">저장</span></button></div></div>`;

/** 읽기만 되는 사람이 받는 세부. */
export const readOnlySheet = (id: number): string => `<div class="foms-ship-sheet" data-order-id="${id}"><span class="foms-ship-sheet__v">오전 8시</span>
  <div class="foms-ship-sheet__foot"><button type="button" data-tablet-sheet-action="sheet-cancel">닫기</button></div></div>`;

export const text = (body: string, status = 200) => () => new Response(body, { status, headers: { 'Content-Type': 'text/html' } });

/** 세 줄 모두 고칠 수 있는 세부를 준다. */
export const sheets = (server: Server): void => {
  for (const id of [1, 2, 3]) server.on(SHEET(id), () => text(sheet(id)));
};

export const saving = (reply: Reply) => (server: Server): void => {
  sheets(server);
  server.on(UPDATE(1), reply);
};

const wrap = (markup: string): string => `<div class="erp-dashboard-shipment">${markup}</div>`;

/** 지금 도는 쪽의 스크립트를 처음부터 다시 돌린다. */
let runAgain: () => void = () => undefined;

/** 셸이 하듯 화면을 새 글로 바꾸고 알린 뒤, 새 글에 든 스크립트를 다시 돌린다. `null` 이면 다른 화면으로 떠난다. */
export function swap(markup: string | null): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup === null ? '<p id="elsewhere">다른 화면</p>' : wrap(markup);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
  if (markup !== null) runAgain();
}

type Start = (root: HTMLElement) => void;

/** 브라우저는 화면을 바꿀 때마다 묶음을 처음부터 다시 돌린다. 변수가 이어지지 않게 매번 새로 읽어 둔다. */
async function loadAfresh(times: number): Promise<Start[]> {
  const starts: Start[] = [];
  for (let i = 0; i < times; i += 1) {
    vi.resetModules();
    starts.push((await import('../../../../frontend/ship_board/side-sheet/sheet')).startSideSheet);
  }
  return starts;
}

function runNew(starts: Start[]): void {
  const root = document.querySelector<HTMLElement>('.erp-dashboard-shipment');
  const start = starts.shift();
  if (!root || !start) throw new Error('출고 화면이 없거나 준비한 묶음이 모자랍니다.');
  start(root);
}

/** 셸은 다시 받아 달라는 부탁만 적고 화면은 그대로 둔다. */
export function withShell(watch: Watch): void {
  vi.stubGlobal('FOMS_ERP_SHELL', { navigateByShell: (...call: unknown[]) => { watch.note('navigate', ...call); return Promise.resolve(); } });
}

const useScreen = (pc: boolean): void => {
  vi.stubGlobal('matchMedia', (query: string) => ({ matches: pc && query === '(min-width: 992px) and (pointer: fine)' }));
};

interface Play {
  markup?: string;
  answers?: (server: Server) => void;
  /** 넓은 화면을 마우스로 쓰는지. */
  pc?: boolean;
}

export type PlayScene = (act: (watch: Watch) => Promise<void>, play?: Play) => Promise<Seen>;

/** 옛 스크립트와 새 조각에 같은 일을 시키고, 새것에서 본 것을 돌려준다. */
export function useSideSheetScreens(): PlayScene {
  useHandClock();
  return async (act, { markup = board(), answers = sheets, pc = true } = {}) => {
    const starts = await loadAfresh(3);
    runAgain = () => { for (const file of [SAVE_LINE, OLD_FILE]) new Function(readFileSync(file, 'utf8')).call(window); };
    return sameAsOld({
      markup: `<main id="main-content">${wrap(markup)}</main>`,
      oldScripts: [SAVE_LINE, OLD_FILE],
      answers,
      start: () => {
        runAgain = () => runNew(starts);
        runAgain();
      },
      act: async (watch) => {
        useScreen(pc);
        await act(watch);
      },
    });
  };
}

export const last = <Item>(items: readonly Item[]): Item | undefined => items[items.length - 1];

/** 키를 누르고 기본 동작이 막혔는지 적는다. */
export function key(watch: Watch, name: string, selector = 'body'): Promise<void> {
  return watch.step(() => {
    const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
    watch.find(selector).dispatchEvent(event);
    watch.note('key', name, event.defaultPrevented);
  });
}

/** 그 걸음 뒤의 화면. 0 은 아무것도 하기 전이고, -1 은 마지막이다. */
export function at(seen: Seen, step: number): Document {
  const html = seen.steps[step < 0 ? seen.steps.length + step : step];
  if (html === undefined) throw new Error(`${step} 번째 걸음이 없습니다.`);
  return new DOMParser().parseFromString(html, 'text/html');
}

/** 걸음마다 창이 어느 줄에 열려 있는지. 닫혀 있으면 빈 글이다. */
export const openRows = (seen: Seen): string[] => seen.steps.map((_, step) => {
  const screen = at(seen, step);
  const drawer = screen.querySelector<HTMLElement>(DRAWER);
  return drawer && !drawer.hidden ? screen.querySelector('.is-sheet-open')?.id ?? '줄 없음' : '';
});

export const asked = ({ requests }: Seen): string[] => requests.map(({ method, path, query }) => `${method} ${path}?${new URLSearchParams(query).toString()}`);
