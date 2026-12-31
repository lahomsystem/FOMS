/** 상차지를 고르는 세 화면. 서버가 그리는 것과 같은 단추와 칩을 만든다. */
import { beforeEach, vi } from 'vitest';
import { startItemLoad } from '../../../../frontend/ship_board/item-load/pick';
import type { Server } from '../../support/server';
import { json } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

export const SAVE = 'POST /api/erp/shipment/update/1';

/** 제품 참조와 상차지. */
export type Line = [ref: string, load: number];

const icon = '<i class="ship-load__ico is-s13" aria-hidden="true"></i>';
export const chip = (place: number): string => `<span class="ship-load-chip is-f${place}" data-load-chip="" data-load-place="${place}" title="${place}공장에서 싣기">${icon}${place}</span>`;

const pickGroup = (id: number, [ref, load]: Line, size: string): string => `<span class="ship-load ship-load--${size}" role="group" aria-label="상차지" data-load-size="${size}">${
  [1, 2].map((place) => `<button type="button" class="ship-load__btn is-f${place}" aria-pressed="${load === place || load === 12}" data-load-pick data-order-id="${id}" data-load-ref="${ref}" data-load-val="${place}">${place}</button>`).join('')}</span>`;

const bothButton = (id: number, [ref, load]: Line, made: string): string =>
  `<button type="button" class="ship-load__both" data-load-both data-order-id="${id}" data-load-ref="${ref}" data-load-made="${made}" aria-pressed="${load === 12}">두 곳에서 나눠 싣기</button>`;

const allGroup = (id: number, places: number[], refs: string[], size: string): string => `<span class="ship-load ship-load--all" role="group" data-load-size="${size}">${
  [1, 2].map((place) => `<button type="button" class="ship-load__btn is-f${place}" aria-pressed="${places.includes(place)}" data-load-all data-order-id="${id}" data-load-refs="${refs.join(',')}" data-load-val="${place}">${place}</button>`).join('')}</span>`;

const placesOf = (lines: Line[]): number[] => [1, 2].filter((place) => lines.some(([, load]) => load === 12 || load === place));
const refsOf = (lines: Line[]): string[] => lines.map(([ref]) => ref);
const rowData = (id: number, lines: Line[], version: string): string =>
  `data-order-id="${id}" data-version="${version}" data-load-places="${placesOf(lines).join(',')}" data-load-n="${lines.length}"`;

/** PC 표. 제품마다 [1][2] 가 있고 맨 위에 상차 요약이 있다. */
export function pcTable(orders: Record<number, Line[]>, version = '7'): string {
  const rows = Object.entries(orders).map(([id, lines]) => `<tr class="shipment-row" ${rowData(Number(id), lines, version)}><td>
    <div class="shipment-load-list" data-load-mode="instant" data-order-id="${id}" data-version="${version}">${
  lines.map((line) => `<div class="shipment-load-line">${pickGroup(Number(id), line, 'pc')}</div>`).join('')}</div></td></tr>`);
  return `<div class="erp-dashboard-shipment"><div data-load-summary><span data-ls="homes">-</span><span data-ls="items">-</span>
    <span data-ls="one">-</span><span data-ls="two">-</span><strong data-ls="both">-</strong><i data-ls="없는 것">-</i></div>
    <table><tbody>${rows.join('')}<tr class="shipment-row" data-order-id="99" data-load-places="" data-load-n="0"><td>AS</td></tr></tbody></table></div>`;
}

/** 태블릿 표와 옆 창. 한 주문의 단추가 두 군데에 있다. */
export function tablet(lines: Line[], { version = '7', made = '2' } = {}): string {
  return `<div class="erp-dashboard-shipment"><div class="foms-tablet-shipgrid-wrap"><table><tbody>
    <tr class="foms-tablet-shipgrid__row" ${rowData(1, lines, version)}><td><div class="ship-ld" data-load-mode="instant">
      <div class="ship-ld__all">${allGroup(1, placesOf(lines), refsOf(lines), 'tab')}</div>
      <div class="ship-ld__items">${lines.map((line) => pickGroup(1, line, 'tab')).join('')}</div></div></td></tr></tbody></table></div>
    <div class="ship-sheet-load__list" data-load-mode="instant" data-order-id="1" data-version="${version}">${
  lines.map((line) => `<div class="ship-sheet-load__ctl">${pickGroup(1, line, 'tab')}${bothButton(1, line, made)}</div>`).join('')}</div>
    <div data-load-chips data-order-id="1">${placesOf(lines).map(chip).join('')}</div></div>`;
}

/** 휴대폰 하루 목록과 세부 창. [저장]을 눌러야 저장한다. */
export function phone(lines: Line[], { version = '7', message = true, attrs = 'data-load-mode="staged"', saveAttrs = '' } = {}): string {
  const row = (id: number, places: number[]): string =>
    `<span class="ship-ph-row__ld" data-load-places="${places.join(',')}" data-load-chips data-order-id="${id}">${places.map(chip).join('')}</span>`;
  return `<section data-ship-ph><p class="ship-ph-sum"><span data-ship-day-load>상차</span></p>${row(1, placesOf(lines))}${row(2, [1])}
    <div class="ship-ph-sheet"><button type="button" data-ship-ph-close>닫기</button>
    <section class="ship-ph-load" data-order-id="1" data-version="${version}" ${attrs}><span data-load-sum></span>
      ${allGroup(1, placesOf(lines), refsOf(lines), 'phone')}
      ${lines.map((line) => `<div>${pickGroup(1, line, 'phone')}${bothButton(1, line, '1')}</div>`).join('')}
      <p data-load-note hidden>저장하면 알려요</p>${message ? '<p data-load-msg role="alert" hidden></p>' : ''}
      <button type="button" data-load-save ${saveAttrs}>저장</button></section></div></section>`;
}

/** 제품 하나의 단추. */
export const pickOf = (ref: string, place: number, within = ''): string => `${within} [data-load-pick][data-load-ref="${ref}"][data-load-val="${place}"]`;
export const bothOf = (ref: string): string => `[data-load-both][data-load-ref="${ref}"]`;
export const allOf = (place: number): string => `[data-load-all][data-load-val="${place}"]`;

export const saved = (loads: Record<string, number>, more: object = {}) => json({ success: true, data: { version: 8, item_load: loads, load_places: [1], ...more } });

/** 켜진 단추를 `참조:상차지` 로 적는다. */
export const turnedOn = (html: string): string[] => {
  const page = new DOMParser().parseFromString(html, 'text/html');
  return Array.from(page.querySelectorAll('[data-load-pick][aria-pressed="true"]'), (button) => `${button.getAttribute('data-load-ref')}:${button.getAttribute('data-load-val')}`);
};

/** 저장 열쇠를 고정하고, 옛 스크립트와 새 조각에 같은 일을 시킨다. 기록에 남긴 오류도 견준다. */
export function useLoadScreens(): (markup: string, act: (watch: Watch) => Promise<void>, answers?: (server: Server) => void) => Promise<Seen> {
  useHandClock();
  beforeEach(() => { vi.stubGlobal('crypto', { randomUUID: () => 'fixed-key' }); });
  return (markup, act, answers) => sameAsOld({
    markup,
    oldScripts: ['static/js/shipment/ship-save-line.js', 'static/js/shipment/ship-item-load.js', 'static/js/shipment/ship-item-load-both.js'],
    start: startItemLoad,
    act: async (watch) => {
      vi.mocked(console.error).mockImplementation((...call: unknown[]) => watch.note('error', ...call.map(String)));
      document.querySelector('[data-ship-ph-close]')?.addEventListener('click', () => watch.note('닫음'));
      await act(watch);
    },
    ...(answers ? { answers } : {}),
  });
}

export const named = (seen: Seen, name: string): unknown[][] => seen.calls.filter(([call]) => call === name).map(([, ...rest]) => rest);
