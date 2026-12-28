/** 위 줄의 띠와 서랍 시험이 함께 쓰는 화면. 출고 화면은 틀의 본문(#main-content) 안에, 줄 서랍은 그 밖에 있다. */
import { readFileSync } from 'node:fs';
import { startDateBar } from '../../../../frontend/ship_board/tablet/date-bar';
import { startPartnerDrop } from '../../../../frontend/ship_board/tablet/partner-drop';
import { startRowDrawer } from '../../../../frontend/ship_board/tablet/row-drawer';
import { startSpareStrip } from '../../../../frontend/ship_board/tablet/spare-strip';
import type { Server } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld } from '../watched';

const OLD_SCRIPTS = ['tablet-prb-drop', 'tablet-ship-capstrip', 'tablet-ship-datebar', 'tablet-ship-sheet']
  .map((name) => `static/js/shipment/${name}.js`);

const arrow = (way: number): string => `<button type="button" class="foms-ship-days__nav" data-ship-days-nav="${way}">넘기기</button>`;

/** `selected` 번째 날을 고른 날짜 띠. */
export function dayStrip(count: number, selected = -1): string {
  const days = Array.from({ length: count }, (_, at) =>
    `<a class="foms-ship-day${at === selected ? ' is-selected' : ''}" data-at="${at}">${at + 1}일</a>`);
  return `<div class="foms-ship-days">${arrow(-1)}<div class="foms-ship-days__track" data-ship-days-track>${days.join('')}</div>${arrow(1)}</div>`;
}

export const POPS = `
  <div data-ship-pop data-ship-find><button type="button" data-ship-search-toggle aria-expanded="false">검색</button>
    <form><input type="search" class="foms-ship-pcbar__filter-q" name="q"></form></div>
  <div data-ship-pop data-ship-more><button type="button" data-ship-more-toggle aria-expanded="false">더보기</button>
    <div><label id="in-menu">다른 날짜 고르기</label>
      <button type="button" data-ship-cap-toggle aria-expanded="false">날짜별 남은 자수</button>
      <button type="button" class="js-shipment-export-trigger">이미지 저장</button></div></div>`;

/** 협력사 희망 단추와 판, 바깥 글까지 든 출고 화면. */
export const screenWith = (strip = dayStrip(14, 0), day = '2026-12-16'): string => `
  <div class="foms-ship-pcbar">${strip}<button type="button" data-prb-drop-toggle aria-expanded="false">협력사 희망 2</button>${POPS}</div>
  <div data-prb-drop-scrim></div><section id="foms-prb-drop"><button type="button" data-prb-drop-close>닫기</button><p id="in-board">판</p></section>
  <div id="shipment-dashboard-config" data-selected-date="${day}"></div>
  <div class="foms-tablet-shipgrid-wrap"><table><tbody><tr id="row" data-foms-sheet-url="/erp/shipment/sheet/1?old=1"><td id="cell">홍길동</td></tr>
    <tr id="no-url" data-foms-sheet-url=""><td>김철수</td></tr></tbody></table></div>
  <table><tbody><tr id="other-row" data-foms-sheet-url="/erp/other/1?old=1"><td>이영희</td></tr></tbody></table>
  <p id="outside">바깥</p>`;

const screen = (markup: string): string => `<div class="erp-dashboard-shipment">${markup}</div>`;

/** 틀이 조각을 넣고 보내는 신호. */
export const tellSwapped = (detail?: { source?: string }): boolean =>
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped', { detail }));

function runNew(): void {
  const root = document.querySelector<HTMLElement>('.erp-dashboard-shipment');
  if (!root) throw new Error('출고 화면이 없습니다.');
  startPartnerDrop(root);
  startSpareStrip(root);
  startDateBar(root);
  startRowDrawer(root);
}

const runOld = (paths: readonly string[]): void => { for (const path of paths) new Function(readFileSync(path, 'utf8')).call(window); };

let runAgain: () => void = () => undefined;

/** 셸이 하듯 화면을 새 글로 바꾸고 알린 뒤, 새 글에 든 스크립트를 다시 돌린다. null 이면 다른 화면으로 떠난다. */
export function swap(markup: string | null): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup === null ? '<p id="elsewhere">다른 화면</p>' : screen(markup);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  tellSwapped({});
  if (markup !== null) runAgain();
}

/** 줄 서랍에 조각을 넣고 알린다. */
export function openSheet(markup: string, source = 'tablet-sheet'): void {
  const body = document.querySelector('.foms-tablet-sheet__body');
  if (!body) throw new Error('서랍이 없습니다.');
  body.innerHTML = markup;
  tellSwapped({ source });
}

interface Extra {
  markup?: string;
  answers?: (server: Server) => void;
  /** 시공 화면을 들렀다 온 탭처럼, 새 조각보다 먼저 돌아 남아 있는 옛 스크립트. */
  leftBehind?: string[];
}

/** 옛 스크립트 넷과 새 조각 넷에 같은 일을 시켜 견준다. */
export function play(act: (watch: Watch) => Promise<void>, { markup = screenWith(), answers, leftBehind = [] }: Extra = {}): Promise<Seen> {
  runAgain = () => runOld(OLD_SCRIPTS);
  return sameAsOld({
    markup: `<main id="main-content">${screen(markup)}</main><aside><div class="foms-tablet-sheet__body"></div></aside>`,
    oldScripts: OLD_SCRIPTS,
    start: () => {
      runOld(leftBehind);
      runAgain = runNew;
      runNew();
    },
    act,
    ...(answers ? { answers } : {}),
  });
}
