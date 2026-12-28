/**
 * 완료 주문의 AS 도면. 원래 시트와 지난 차수 시트는 잠겨 있고, 이번 차수 시트만 고친다. 잠그는 일은 서버가 하고 여기서는 화면만 돕는다.
 * 종이 오른쪽 위의 'AS N차' 도장은 도면 안에 그려서 저장한 그림에도 찍힌다.
 */
import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { CONFIG } from '../core/config';
import type { AsDrawing, Sheet } from '../core/types';
import type { ToastOptions } from './toast';

/** 마법사 창구(`core/core.ts`) 가운데 AS 도면이 쓰는 것. */
export interface AsCore {
  readonly orderId: number;
  on(name: string, listener: () => void): void;
  state(): { sheets?: Sheet[] | null };
  sheet(): Sheet | null | undefined;
  tabbar(): HTMLElement | null | undefined;
  canSave(): boolean;
  hydrated(): boolean;
  addSheet(): void;
  duplicateSheet(index: number): void;
  markDirty(): void;
  renderTabs(): void;
  toast(text: string, options?: ToastOptions): void;
  /** AS 도면을 보내는 함수로 갈아 끼운다. */
  pushRoom(options?: { skipConfirm?: boolean } | null): Promise<unknown>;
}

type RoomPush = NonNullable<Window['FomsAsRoomPush']>;

const asd: AsDrawing | null = CONFIG.as_drawing || null;
const round = (asd && asd.round) || null;
const locked = new Set(((asd && asd.locked_sheet_ids) || []).map(String));

/** `initAs` 가 넣는다. */
let core!: AsCore;
let asked = false;

/** 고칠 수 없는 원래 시트나 지난 차수 시트인가. */
export function isLocked(sheet: Sheet | null | undefined): boolean { return !!sheet && locked.has(String(sheet.id)); }

function isAsSheet(sheet: Sheet | null | undefined): boolean { return !!(round && sheet && !isLocked(sheet)); }

function shortDate(v: unknown): string {
  const s = String(v || '');
  return s.length >= 10 ? s.slice(5, 10) : s;
}

/** 탭 앞에 붙이는 작은 표. */
function markTab(tab: HTMLElement, className: string, text: string): void {
  const mark = document.createElement('span');
  mark.className = className;
  mark.textContent = text;
  tab.insertBefore(mark, tab.firstChild);
}

function decorateTab(tab: HTMLElement, sheet: Sheet): void {
  if (isLocked(sheet)) {
    tab.classList.add('dws-tab-locked');
    tab.title = '원래 도면 — 고칠 수 없어요. ⧉ 로 복제하면 AS 시트가 돼요.';
    markTab(tab, 'dws-tab-lock', '잠금');
  } else if (round) {
    tab.classList.add('dws-tab-as');
    // 이름이 이미 'AS N' 으로 시작하면 빨간 표를 또 붙이지 않는다.
    if (String(sheet.name || '').replace(/\s+/g, '').indexOf('AS' + round.no) !== 0) { markTab(tab, 'dws-tab-asmark', 'AS ' + round.no); }
  }
}

function decorateTabs(): void {
  const bar = core.tabbar();
  if (!bar) { return; }
  const sheets = core.state().sheets || [];
  bar.querySelectorAll<HTMLElement>('.dws-tab').forEach(function (tab, i) {
    const sheet = sheets[i];
    if (!sheet || tab.querySelector('.dws-tab-lock, .dws-tab-asmark')) { return; }   // 탭을 다시 그리지 않고 부를 때 두 번 붙지 않게
    decorateTab(tab, sheet);
  });
}

function stampEl(): HTMLElement | null {
  const stage = document.getElementById('dws-stage');
  if (!stage) { return null; }
  let el = document.getElementById('dws-as-stamp');
  if (!el) {
    el = document.createElement('div');
    el.id = 'dws-as-stamp';
    el.className = 'dws-as-stamp';
    el.setAttribute('aria-hidden', 'true');
    stage.appendChild(el);
  }
  return el;
}

/** 도장 둘째 줄. 날짜가 없으면 ''. */
function stampDates(): string {
  const sub: string[] = [];
  if (asd && asd.as_received_date) { sub.push('AS 접수 ' + shortDate(asd.as_received_date)); }
  if (asd && asd.original_construction_date) { sub.push('원래 시공 ' + shortDate(asd.original_construction_date)); }
  return sub.join(' · ');
}

function updateStamp(): void {
  const el = stampEl();
  if (!el) { return; }
  if (!round || !isAsSheet(core.sheet())) {
    el.hidden = true;
    return;
  }
  const dates = stampDates();
  setHtml(el, html`<strong>AS ${round.no}차</strong>${dates ? html`<span>${dates}</span>` : ''}`);
  el.hidden = false;
}

/** AS 시트를 만들고 이름 앞에 'AS N' 을 붙인다. `fromIndex` 가 0 보다 작으면 빈 시트다. */
function makeAsSheet(no: number, fromIndex: number): void {
  const before = (core.state().sheets || []).length;
  if (fromIndex >= 0) {
    core.duplicateSheet(fromIndex);
  } else {
    core.addSheet();
  }
  if ((core.state().sheets || []).length === before) { return; }   // 시트가 꽉 차서 못 만들었다. 까닭은 만드는 쪽이 알렸다
  const sheet = core.sheet();
  if (sheet && String(sheet.name || '').indexOf('AS' + no) !== 0) {
    // 복제한 시트 이름 끝의 ' 복사' 는 뺀다. 앞에 붙는 'AS N' 으로 원래 시트와 가린다.
    const base = String(sheet.name || '').replace(/ 복사( \d+)?$/, '');
    sheet.name = ('AS' + no + ' ' + base).slice(0, 50);
    core.markDirty();
    core.renderTabs();
  }
  core.toast('AS 시트를 만들었어요. 바뀌는 곳만 고치고 [저장]을 눌러 주세요.');
}

/** 복사해서 시작할 수 있는 원래 시트. */
interface Source { i: number; name: string }

function dialogHtml(no: number, sources: Source[]) {
  const copy = html`
    <label class="dws-as-opt"><input type="radio" name="dws-as-src" value="copy" checked>
      <span><b>원래 도면 복사해서 시작</b><small>바뀌는 곳만 고치면 돼요.</small>
        <select class="dws-as-src-sel">${sources.map(function (src) { return html`<option value="${src.i}">${src.name}</option>`; })}</select></span></label>`;
  return html`
    <div class="dws-as-dialog-card"><h3>AS 시트 만들기</h3>
      <p class="dws-as-dialog-note">AS ${no}차 도면이에요. 원래 도면은 바뀌지 않아요.</p>
      ${sources.length ? copy : ''}
      <label class="dws-as-opt"><input type="radio" name="dws-as-src" value="blank"${sources.length ? '' : html` checked`}>
        <span><b>빈 시트로 시작</b><small>원래 도면과 모양이 많이 다를 때</small></span></label>
      <div class="dws-as-dialog-actions"><button type="button" class="dws-as-btn" data-as-close>닫기</button>
        <button type="button" class="dws-as-btn dws-as-btn-primary" data-as-make>만들기</button></div></div>`;
}

function openDialog(no: number): void {
  const sources: Source[] = [];
  (core.state().sheets || []).forEach(function (s, i) { if (isLocked(s)) { sources.push({ i: i, name: s.name || ('시트 ' + (i + 1)) }); } });
  const box = document.createElement('div');
  box.className = 'dws-as-dialog';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-label', 'AS 시트 만들기');
  setHtml(box, dialogHtml(no, sources));
  const sel = box.querySelector<HTMLSelectElement>('.dws-as-src-sel');
  box.addEventListener('click', function (ev) {
    const on = ev.target as Element;
    if (on.closest('[data-as-close]')) { box.remove(); return; }
    if (!on.closest('[data-as-make]')) { return; }
    const picked = box.querySelector<HTMLInputElement>('input[name="dws-as-src"]:checked');
    box.remove();
    makeAsSheet(no, picked && picked.value === 'copy' && sel ? Number(sel.value) : -1);
  });
  document.body.appendChild(box);
  box.querySelector<HTMLButtonElement>('[data-as-make]')!.focus();
}

/** 도면을 불러올 때마다 탭과 도장을 맞춘다. 안내와 만들기 창은 처음 한 번만 띄운다. */
function onLoaded(): void {
  decorateTabs();
  updateStamp();
  if (asked) { return; }
  asked = true;
  if (!round) {
    core.toast('시공이 끝난 주문이에요. 원래 도면은 볼 수만 있어요. 도면 작업실 실행판에서 [AS 도면 시작]을 먼저 눌러 주세요.');
    return;
  }
  const sheets = core.state().sheets || [];
  if (!sheets.some(isAsSheet) && core.canSave()) { openDialog(round.no); }
}

/** 완료 주문은 원래 최종 도면이 아니라 AS 도면을 도면방으로 보낸다. */
function guardRoomPush(): void {
  core.pushRoom = function (opts) {
    const push = round ? ask<RoomPush>('FomsAsRoomPush') : null;
    if (!push) {
      core.toast('AS 도면을 먼저 시작해야 도면방으로 보낼 수 있어요.');
      return Promise.resolve(false);
    }
    return push.send(core.orderId, { skipConfirm: !!(opts && opts.skipConfirm), toast: core.toast });
  };
}

export function initAs(given: AsCore): void {
  if (!asd) { return; }
  core = given;
  guardRoomPush();
  core.on('sheet', function () { decorateTabs(); updateStamp(); });
  core.on('loaded', onLoaded);
  if (core.hydrated()) { onLoaded(); }
}
