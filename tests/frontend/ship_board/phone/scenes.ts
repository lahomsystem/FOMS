/** 휴대폰 세부 창 시험이 함께 쓰는 화면. 옛 스크립트 둘과 새 조각에 같은 일을 시킨다. */
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { vi } from 'vitest';
import { startPhoneSheet } from '../../../../frontend/ship_board/phone/sheet';
import type { Server } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld } from '../watched';

/** 옛 고치기 창의 스크립트는 템플릿 안에 있어, 떼어 낸 파일을 돌린다. */
function cutInlineScript(): string {
  const template = readFileSync('templates/shipment/partials/shipment_mobile_edit_sheet.html', 'utf8').replace(/\r\n/g, '\n');
  const script = /<script>([\s\S]*)<\/script>/.exec(template)?.[1];
  if (!script) throw new Error('고치기 창에 스크립트가 없습니다.');
  const file = join(mkdtempSync(join(tmpdir(), 'phone-edit-')), 'edit.js');
  writeFileSync(file, script);
  return file;
}

const OLD_SCRIPTS = ['static/js/shipment/ship-save-line.js', cutInlineScript(), 'static/js/shipment/phone-ship-sheet.js'];
const runOld = (): void => { for (const path of OLD_SCRIPTS) new Function(readFileSync(path, 'utf8')).call(window); };

const EDITOR = `
  <div class="offcanvas" id="erp-shipment-mobile-edit-sheet"><form data-shipment-mobile-edit-form>
    <input type="hidden" name="order_id"><input name="construction_time"><input name="drawing_managers"><input name="construction_workers">
    <div data-shipment-mobile-workers-lock hidden>품목마다 다르게 정한 주문이에요.</div><textarea name="site_extra"></textarea>
    <div class="d-none" data-shipment-mobile-edit-error></div><button type="submit" data-shipment-mobile-edit-submit>저장</button></form></div>`;

const PHONE = `
  <div data-ship-ph>
    <div data-ship-ph-chips><a id="chip-1">15</a><a id="chip-2" class="is-sel">16</a></div>
    <form id="days"><input type="date" id="day" data-ship-ph-other-date></form>
    <button type="button" id="row-1" data-ship-ph-row="1" data-ship-ph-sheet="/sheet/1"><b id="name-1">홍길동</b></button>
    <button type="button" id="row-2" data-ship-ph-row="2" data-ship-ph-sheet="/sheet/2">김철수</button>
    <div id="dim" data-ship-ph-close></div>
    <section data-ship-ph-drawer aria-hidden="true"><p id="handle">손잡이</p><div data-ship-ph-body></div></section>
    ${EDITOR}</div>
  <button type="button" id="outside" data-ship-ph-close>바깥</button>`;

export const editButton = (more = ''): string => `<button type="button" id="edit" data-shipment-mobile-edit-trigger data-order-id="1"
  data-construction-time="오전 10:00" data-drawing-managers="이영희" data-construction-workers="홍길동, 김철수" data-site-extra="2층&#10;주차 됨" ${more}>출고 정보 수정</button>`;

export const sheetOf = (order: number, more = ''): string => `<div class="ship-ph-sheet"><div class="ship-ph-sheet__scroll" id="scroll">
  <button type="button" id="close-${order}" data-ship-ph-close>닫기</button><button type="button" id="hidden" hidden>숨은 단추</button><p id="text">주문 ${order}</p><input id="memo">
  <button type="button" id="drawings" data-ship-ph-drawings="/drawings/${order}" aria-expanded="false"><i id="drawings-icon"></i>도면 2장</button>
  <div data-ship-ph-drawings-box hidden></div><a id="call" href="#call">전화</a>${more}</div></div>`;

const screen = (markup: string): string => `<div class="erp-dashboard-shipment">${markup}</div>`;

/** 서버가 그린 조각으로 답한다. */
export const part = (markup: string) => (): Response => new Response(markup, { headers: { 'Content-Type': 'text/html' } });

/** 틀이 조각을 넣고 보내는 신호. */
export const tellSwapped = (detail: { source?: string } = {}): boolean =>
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped', { detail }));

let runAgain: () => void = () => undefined;

/** 셸이 하듯 화면을 바꾸고 알린 뒤 스크립트를 다시 돌린다. `away` 면 다른 화면으로 떠난다. */
export function swap(away = false): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = away ? '<p id="elsewhere">다른 화면</p>' : screen(PHONE);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  tellSwapped();
  if (!away) runAgain();
}

/** 화면 글에는 남지 않는 것: 초점 · 뒤 화면 잠금 · 칩 줄의 자리. */
export function look(watch: Watch): void {
  watch.note('look', document.activeElement?.id, document.documentElement.className, document.querySelector('[data-ship-ph-chips]')?.scrollLeft);
}

/** 누르고 나서 화면 밖의 것까지 적는다. */
export async function press(watch: Watch, selector: string): Promise<void> {
  watch.find(selector).focus();
  let isTaken = false;
  const seeTaken = (event: Event): void => { isTaken = event.defaultPrevented; };
  window.addEventListener('click', seeTaken, { once: true });
  await watch.press(selector);
  watch.note('press', selector, isTaken);
  look(watch);
}

export function fakeOffcanvas(watch: Watch): void {
  const getOrCreateInstance = (element: Element) => ({
    show: () => { watch.note('show'); element.classList.add('show'); },
    hide: () => { watch.note('hide'); element.classList.replace('show', 'hiding'); },
  });
  Object.assign(window, { bootstrap: { Offcanvas: { getOrCreateInstance } } });
}

/** 셸을 흉내 낸다. 화면 바꾸기는 `navigate` 가 정한다. */
export function fakeShell(watch: Watch, navigate: () => Promise<unknown> | undefined): void {
  Object.assign(window, { FOMS_ERP_SHELL: {
    invalidateFragmentCache: (url: string) => watch.note('forget', url),
    navigateByShell: (url: string, how: unknown) => { watch.note('go', url, how); return navigate(); },
  } });
}

export function answerSheets(server: Server, more = editButton()): void {
  server.on('GET /sheet/1', () => part(sheetOf(1, more)));
  server.on('GET /sheet/2', () => part(sheetOf(2)));
  server.on('GET /drawings/1', () => part('<img id="drawing" alt="도면">'));
}

interface Extra {
  answers?: (server: Server) => void;
  /** 옛것과 일부러 다르게 한 곳은 `onlyNew` 를 준다. */
  run?: typeof sameAsOld;
}

export function play(act: (watch: Watch) => Promise<void>, { answers = answerSheets, run = sameAsOld }: Extra = {}): Promise<Seen> {
  document.documentElement.className = '';
  vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([{}] as unknown as DOMRectList);
  vi.spyOn(HTMLElement.prototype, 'offsetLeft', 'get').mockImplementation(function left(this: HTMLElement) {
    return this.id === 'chip-2' ? 300 : 10;
  });
  runAgain = runOld;
  return run({
    markup: `<main id="main-content">${screen(PHONE)}</main>`,
    oldScripts: OLD_SCRIPTS,
    start: () => {
      runAgain = runNew;
      document.documentElement.className = '';
      runNew();
    },
    act: async (watch) => { look(watch); await act(watch); },
    answers,
  });
}

function runNew(): void {
  const root = document.querySelector<HTMLElement>('.erp-dashboard-shipment');
  if (!root) throw new Error('출고 화면이 없습니다.');
  startPhoneSheet(root);
}
