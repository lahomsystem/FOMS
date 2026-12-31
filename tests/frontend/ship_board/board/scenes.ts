/** 일정표 시험이 함께 쓰는 화면과 답. */
import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';
import type { Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { watched } from '../watched';

const SAVE_LINE = 'static/js/shipment/ship-save-line.js';
const OLD_FILE = 'static/js/shipment/shipment-dashboard.js';
export const SETTINGS = 'GET /api/erp/shipment-settings';
export const save = (id: number): string => `POST /api/erp/shipment/update/${id}`;
export const saved = json({ success: true });

const LOAD = '<button type="button" class="shipment-btn-load-saved-text-row"><i></i></button>';
const REMOVE = '<button type="button" class="btn-remove-shipment-text-row">×</button>';

const FIELDS = {
  time: { field: 'construction_time', key: 'construction_time', list: 'construction-time', view: '' },
  manager: { field: 'drawing_managers', key: 'drawing_manager', list: 'drawing-manager', view: ' drawing-manager-view' },
  worker: { field: 'construction_workers', key: 'construction_workers', list: 'construction-workers', view: ' worker-view' },
};

function cell(id: number, name: keyof typeof FIELDS, values: string[], canEdit: boolean): string {
  const { field, key, list, view } = FIELDS[name];
  const single = name === 'time';
  const rows = values.map((value) => `<li class="shipment-text-row ${value ? 'has-value' : single ? 'is-empty' : 'editing'}">
    <span class="shipment-text-view${view}"${single ? ' data-empty-placeholder="입력" data-time-tone=""' : ''}>${value}</span>${canEdit ? `
    <div class="shipment-text-edit"><input type="text" class="shipment-text-input" data-order-id="${id}" data-field="${field}" value="${value}">${LOAD}${REMOVE}</div>` : ''}</li>`);
  const add = canEdit && !single ? `<li class="actions-on-hover"><button type="button" class="btn-add-shipment-text-row" data-order-id="${id}">+</button></li>` : '';
  return `<ul class="shipment-edit-list${name === 'worker' ? ' shipment-workers-list' : ''} ${name}" data-order-id="${id}" data-field="${field}"
    data-list-key="${key}" data-storage-key="${key}" data-datalist-id="datalist-${list}" data-placeholder="예: &quot;값&quot;"
    ${single ? 'data-single="true" data-empty-placeholder="입력"' : ''}>${rows.join('')}${add}</ul>`;
}

export interface Order {
  id: number;
  as?: number;
  manager?: string;
  managers?: string[];
  time?: string;
  workers?: string[];
  extras?: [text: string, color: string][];
  canEdit?: boolean;
  /** 화면을 되살린 때처럼, 직원이 더한 줄이 처음부터 그려져 있다. */
  restored?: boolean;
}

function extra([text, color]: [string, string], { canEdit = true, restored = false }: Order): string {
  const colors = ['black', 'red', 'blue'].map((name) => `<option value="${name}"${name === color ? ' selected' : ''}>${name}</option>`).join('');
  const load = restored ? '<button type="button" class="shipment-btn-load-saved-site-extra-row">불러오기</button>' : '';
  const editing = `<button type="button" class="line-remove-btn">×</button><div class="site-extra-edit">
    <input type="text" class="shipment-input site-extra-input site-extra-color-${color} last" data-color="${color}" value="${text}">
    <select class="site-extra-color">${colors}</select>${load}<button type="button" class="btn-remove-site-extra">×</button></div>`;
  return `<li class="shipment-site-extra-row ${text ? 'has-value' : 'editing'}" data-color="${color}">
    <span class="site-extra-view site-extra-color-${color}">${text}</span>${canEdit ? editing : ''}</li>`;
}

function extras(order: Order): string {
  const { id, canEdit = true, restored } = order;
  const load = restored ? `<button type="button" class="shipment-btn-load-saved-site-extra" data-order-id="${id}">불러오기</button>` : '';
  const actions = canEdit ? `<li class="address-row-actions"><button type="button" class="btn-add-site-extra" data-order-id="${id}">+</button>${load}</li>` : '';
  return `<ul class="shipment-site-extra-list" data-order-id="${id}">${(order.extras ?? []).map((line) => extra(line, order)).join('')}${actions}</ul>`;
}

function orderRow(order: Order): string {
  const { id, as = 0, manager = '', managers = [], time = '', workers = [], canEdit = true } = order;
  return `<tr class="shipment-row" id="row-${id}" data-order-id="${id}" data-as="${as}" data-manager="${manager}">
    <td><div class="shipment-address-block"><div class="shipment-address-text">인천 1</div>${extras(order)}</div></td>
    <td>${cell(id, 'time', [time], canEdit)}</td><td>${cell(id, 'manager', managers, canEdit)}</td>
    <td class="shipment-worker-cell" data-worker-bg-color="#123456" data-worker-text-color="#ffffff">${cell(id, 'worker', workers, canEdit)}</td></tr>`;
}

const LISTS = ['construction-time', 'drawing-manager', 'construction-workers'].map((name) => `<datalist id="datalist-${name}"></datalist>`).join('');

export interface Page {
  /** 표에 더 붙일 속성. */
  attributes?: string;
  /** 줄 사이에 끼울 묶음 머리의 열쇠. */
  heads?: string[];
  more?: string;
}

export function screen(orders: Order[], { attributes = '', heads = [], more = '' }: Page = {}): string {
  const groups = heads.map((key) => `<tr class="shipment-grp-row" data-grp-key="${key}"><td>${key}</td></tr>`).join('');
  return `<div class="erp-dashboard-shipment"><div id="shipment-dashboard-config" data-can-edit="false" data-selected-date="2026-12-16"></div>
    <button type="button" id="outside">바깥</button>${more}
    <table class="shipment-table" id="shipment-dashboard-table" ${attributes}><tbody>${groups}${orders.map(orderRow).join('')}</tbody></table>${LISTS}</div>`;
}

type Start = (root: HTMLElement) => void;

const boardIn = (main: Element): HTMLElement => main.querySelector<HTMLElement>('.erp-dashboard-shipment') ?? (main as HTMLElement);
const runOld = (): void => { for (const file of [SAVE_LINE, OLD_FILE]) new Function(readFileSync(file, 'utf8')).call(window); };

/** 지금 도는 쪽의 스크립트를 처음부터 다시 돌린다. */
let runAgain: (main: Element) => void = runOld;

/** 셸이 하듯 화면을 새 글로 바꾸고 알린다. 새 글에 든 스크립트는 받아 오느라 알림보다 늦게 돈다. */
export function swap(markup: string): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup;
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  runAgain(main);
}

interface Play {
  markup: string;
  answers?: (server: Server) => void;
  /** 이 브라우저가 기억하고 있는 값. */
  kept?: Record<string, string[] | string>;
  act?: (watch: Watch) => Promise<void>;
}

/** 옛 코드가 새 줄에 바로 적던 너비. 새 코드는 같은 값을 `styles/table-edit.css` 에 둔다. */
const withoutWidths = (html: string): string => html.replace(/ style="(min-width: 80px|width: 70px; flex-shrink: 0);"/g, '');

/** 옛것과 같은지 보고, 새것에서 본 것을 돌려준다. 탭을 새로 연 것처럼 새 코드를 처음부터 읽는다. */
export async function play({ markup, answers, kept = {}, act }: Play): Promise<Seen> {
  vi.resetModules();
  const { startBoard } = await import('../../../../frontend/ship_board/board/screen') as { startBoard: Start };
  runAgain = runOld;
  const { before, after } = await watched({
    markup: `<main id="main-content">${markup}</main>`,
    oldScripts: [SAVE_LINE, OLD_FILE],
    start: (main) => {
      runAgain = (now) => startBoard(boardIn(now));
      runAgain(main);
    },
    answers: (server) => {
      for (const [name, values] of Object.entries(kept)) {
        localStorage.setItem(`erp_shipment_${name}_list`, typeof values === 'string' ? values : JSON.stringify(values));
      }
      server.on(SETTINGS, () => json({ success: true, settings: {} }));
      for (const id of [1, 2, 3, 4, 5]) server.on(save(id), () => saved);
      answers?.(server);
    },
    act: async (watch) => {
      await act?.(watch);
      watch.note('kept', Object.fromEntries(Object.entries(localStorage)));
      // 옛것이 걸어 둔 타이머가 새것 차례에 울리지 않게 한다.
      vi.clearAllTimers();
    },
  });
  expect(after).toEqual({ ...before, html: withoutWidths(before.html), steps: before.steps.map(withoutWidths) });
  return after;
}

const mouse = (name: string): MouseEvent => new MouseEvent(name, { bubbles: true, cancelable: true });

/** 사람이 마우스로 누른 것. 누르기 시작할 때 입력 칸을 떠난다. 막힌 이벤트면 떠나지 않는다. */
export async function mousePress(watch: Watch, selector: string): Promise<void> {
  const element = watch.find(selector);
  await watch.step(() => {
    const stays = !element.dispatchEvent(mouse('mousedown'));
    if (!stays && document.activeElement instanceof HTMLElement) document.activeElement.blur();
    watch.note('막힘', stays);
  });
  await watch.step(() => { watch.note('막힘', !element.dispatchEvent(mouse('click'))); });
}

/** 칸에 적고 다른 곳으로 옮겨 간다. */
export function type(watch: Watch, selector: string, text: string): Promise<void> {
  return watch.step(() => {
    const input = watch.find<HTMLInputElement>(selector);
    input.focus();
    input.value = text;
    input.blur();
  });
}

export const rowIds = (): string[] => [...document.querySelectorAll('tbody tr')].map((row) => row.id || row.getAttribute('data-grp-key') || '');
export const bodies = (seen: Seen): unknown[] => seen.requests.filter(({ method }) => method === 'POST').map(({ body }) => body);
export const MENU = '#shipment-saved-dropdown';
