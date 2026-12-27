/** 양식 표의 칸 너비 · 높이와 글자 크기 바꾸기. */
import { markDirty } from './backup';
import {
  CELL_FONT_DEFAULT,
  CELL_FONT_MAX,
  CELL_FONT_MIN,
  DIVIDERS,
  LAYOUT_DEFAULT,
  TBL_X0,
  TBL_X1,
  TBL_Y1,
  root,
} from './config';
import { commitDividerMove } from './divider-move';
import { els } from './els';
import { fitCellText } from './form';
import { cloneSheet, currentSheet, pushUndoSnapshot, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { clamp, sanitizeCellFont, sanitizeLayout } from './rules';
import { wiz } from './state';
import { toast } from './toast';
import { annoMode } from './tool-mode';
import type { Divider, Point, Sheet, SheetForm, TableLayout } from './types';

/** 표의 줄을 끄는 손잡이. */
interface DividerHandle extends HTMLElement {
  /** 마지막으로 누른 때. 바로 또 누르면 두 번 누른 것으로 본다. */
  __dwsTapTs?: number;
}

/** 세로줄 여덟과 가로줄 셋. */
type Cols = [number, number, number, number, number, number, number, number];
type Rows = [number, number, number];

/** 표의 칸과 선을 한 번 찾아 둔다. 시트를 바꿔도 같은 것을 쓴다. */
export function cacheLayoutEls(): void {
  const f = els.form;
  function g(cls: string): HTMLElement { return f.querySelector('.' + cls) as HTMLElement; }
  els.lay = {
    aL1: g('dws-c-a-l1'), aL2: g('dws-c-a-l2'), aL3: g('dws-c-a-l3'), aL4: g('dws-c-a-l4'),
    aProduct: g('dws-c-a-product'), aL5: g('dws-c-a-l5'), aSite: g('dws-c-a-sitespec'),
    aL6: g('dws-c-a-l6'), aSales: g('dws-c-a-sales'),
    bCdate: g('dws-c-b-cdate'), bCname: g('dws-c-b-cname'), bPhone: g('dws-c-b-phone'),
    bL1: g('dws-c-b-l1'), bColor: g('dws-c-b-color'), bL2: g('dws-c-b-l2'),
    bW300: g('dws-c-b-w300'), bL3: g('dws-c-b-l3'), bMphone: g('dws-c-b-mphone'),
    addrLabel: g('dws-c-cd-addrlabel'), addr: g('dws-c-cd-addr'),
    handleLabel: g('dws-c-c-handlelabel'), handle: g('dws-c-c-handle'),
    drawerLabel: g('dws-c-d-drawerlabel'), drawer: g('dws-c-d-drawer'),
    etcLabel: g('dws-c-cd-etclabel'), misc: g('dws-c-cd-misc'), logo: g('dws-c-cd-logo'),
    topFrame: g('dws-table-frame'),
    hAb: g('dws-hline-ab'), hBc: g('dws-hline-bc'), hCd: g('dws-hline-cd'),
    vC1: g('dws-v-123'), vC2: g('dws-v-211'), vC3: g('dws-v-310'), vC4: g('dws-v-399'),
    vC5: g('dws-v-728'), vC6: g('dws-v-820'), vC7: g('dws-v-1227'), vC8: g('dws-v-1330'),
    vAddr: g('dws-v-89'),
    cells: f.querySelectorAll('.dws-cell')
  };
}

function setBox(el: HTMLElement, left: number, top: number, width: number, height: number): void {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = width + 'px'; el.style.height = height + 'px';
}

function setHLine(el: HTMLElement, left: number, top: number, width: number): void {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = width + 'px'; el.style.height = '1px';
}

function setVLine(el: HTMLElement, left: number, top: number, height: number): void {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = '1px'; el.style.height = height + 'px';
}

/** 시트에 적힌 줄 자리와 글자 크기대로 표의 칸 · 선 · 손잡이를 놓는다. */
export function applyFormLayout(sheet: Sheet | undefined): void {
  if (!els.lay) { return; }
  const s = sheet || currentSheet();
  if (!s) { return; }
  const form: Partial<SheetForm> = s.form || {};
  const L = sanitizeLayout(form.layout);
  const font = sanitizeCellFont(form.cell_font);
  const c = L.cols as Cols, addr = L.addr, r = L.rows as Rows, top = L.top;
  const X0 = TBL_X0, X1 = TBL_X1, Y1 = TBL_Y1;
  const aTop = top, aH = r[0] - top;
  const bTop = r[0], bH = r[1] - r[0];
  const cdTop = r[1], cdH = Y1 - r[1];
  const cTop = r[1], cH = r[2] - r[1];
  const dTop = r[2], dH = Y1 - r[2];
  const q = els.lay;
  // 첫째 줄: 이름과 값 아홉 칸
  setBox(q.aL1, X0, aTop, c[0] - X0, aH); setBox(q.aL2, c[0], aTop, c[1] - c[0], aH);
  setBox(q.aL3, c[1], aTop, c[2] - c[1], aH); setBox(q.aL4, c[2], aTop, c[3] - c[2], aH);
  setBox(q.aProduct, c[3], aTop, c[4] - c[3], aH); setBox(q.aL5, c[4], aTop, c[5] - c[4], aH);
  setBox(q.aSite, c[5], aTop, c[6] - c[5], aH); setBox(q.aL6, c[6], aTop, c[7] - c[6], aH);
  setBox(q.aSales, c[7], aTop, X1 - c[7], aH);
  // 둘째 줄
  setBox(q.bCdate, X0, bTop, c[0] - X0, bH); setBox(q.bCname, c[0], bTop, c[1] - c[0], bH);
  setBox(q.bPhone, c[1], bTop, c[2] - c[1], bH); setBox(q.bL1, c[2], bTop, c[3] - c[2], bH);
  setBox(q.bColor, c[3], bTop, c[4] - c[3], bH); setBox(q.bL2, c[4], bTop, c[5] - c[4], bH);
  setBox(q.bW300, c[5], bTop, c[6] - c[5], bH); setBox(q.bL3, c[6], bTop, c[7] - c[6], bH);
  setBox(q.bMphone, c[7], bTop, X1 - c[7], bH);
  // 셋째와 넷째 줄. 주소 · 기타 · 로고는 두 줄을 합쳐 쓴다
  setBox(q.addrLabel, X0, cdTop, addr - X0, cdH); setBox(q.addr, addr, cdTop, c[2] - addr, cdH);
  setBox(q.handleLabel, c[2], cTop, c[3] - c[2], cH); setBox(q.handle, c[3], cTop, c[4] - c[3], cH);
  setBox(q.drawerLabel, c[2], dTop, c[3] - c[2], dH); setBox(q.drawer, c[3], dTop, c[4] - c[3], dH);
  setBox(q.etcLabel, c[4], cdTop, c[5] - c[4], cdH); setBox(q.misc, c[5], cdTop, c[6] - c[5], cdH);
  setBox(q.logo, c[6], cdTop, X1 - c[6], cdH);
  // 표의 바깥 테두리는 윗줄만 움직인다
  if (q.topFrame) { q.topFrame.style.top = top + 'px'; }
  // 선
  setHLine(q.hAb, X0, r[0], X1 - X0); setHLine(q.hBc, X0, r[1], X1 - X0);
  setHLine(q.hCd, c[2], r[2], c[4] - c[2]);
  setVLine(q.vC1, c[0], top, r[1] - top); setVLine(q.vC2, c[1], top, r[1] - top);
  setVLine(q.vC3, c[2], top, Y1 - top); setVLine(q.vC4, c[3], top, Y1 - top);
  setVLine(q.vC5, c[4], top, Y1 - top); setVLine(q.vC6, c[5], top, Y1 - top);
  setVLine(q.vC7, c[6], top, Y1 - top); setVLine(q.vC8, c[7], top, r[1] - top);
  setVLine(q.vAddr, addr, r[1], Y1 - r[1]);
  // 글자 크기는 모든 칸이 같다
  if (q.cells) { q.cells.forEach(function (el) { el.setAttribute('data-dws-base-font', String(font)); }); }
  if (els.fontDecBtn) { els.fontDecBtn.title = '표 글자 작게 (현재 ' + font + 'px)'; }
  if (els.fontIncBtn) { els.fontIncBtn.title = '표 글자 크게 (현재 ' + font + 'px)'; }
  positionDividers(L);
  if (q.cells) { q.cells.forEach(fitCellText); }
}

/* ---- 줄을 끌어 칸 크기 바꾸기 ---- */

/** 줄마다 7px 손잡이를 겹쳐 놓는다. */
function positionDividers(L: TableLayout): void {
  if (!els.divEls) { return; }
  if (!currentSheet()) { return; }
  const c = L.cols as Cols, addr = L.addr, r = L.rows as Rows, r2 = r[1], topY = L.top;
  els.divEls.forEach(function (item) {
    const d = item.meta, el = item.el;
    if (d.kind === 'col') {
      el.style.left = (c[d.idx!]! - 3.5) + 'px'; el.style.top = topY + 'px';
      el.style.width = '7px'; el.style.height = ((d.span === 'ab') ? (r2 - topY) : (TBL_Y1 - topY)) + 'px';
    } else if (d.kind === 'addr') {
      el.style.left = (addr - 3.5) + 'px'; el.style.top = r2 + 'px';
      el.style.width = '7px'; el.style.height = (TBL_Y1 - r2) + 'px';
    } else if (d.kind === 'top') {
      el.style.left = TBL_X0 + 'px'; el.style.top = (topY - 3.5) + 'px';
      el.style.width = (TBL_X1 - TBL_X0) + 'px'; el.style.height = '7px';
    } else {
      const partial = (d.span === 'partial');
      el.style.left = (partial ? c[2] : TBL_X0) + 'px'; el.style.top = (r[d.idx!]! - 3.5) + 'px';
      el.style.width = (partial ? (c[4] - c[2]) : (TBL_X1 - TBL_X0)) + 'px'; el.style.height = '7px';
    }
  });
}

/** 끈 자리를 도면 좌표로 바꾼다. */
function dividerLogical(evt: PointerEvent): Point {
  const rect = els.dividers.getBoundingClientRect();
  return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
}

/** 두 번 누른 줄을 기본 자리로 돌린다. */
function resetDivider(d: Divider): void {
  recordUndo();
  if (d.kind === 'col') { commitDividerMove(d, { x: LAYOUT_DEFAULT.cols[d.idx!]! }); }
  else if (d.kind === 'addr') { commitDividerMove(d, { x: LAYOUT_DEFAULT.addr }); }
  else if (d.kind === 'top') { commitDividerMove(d, { y: LAYOUT_DEFAULT.top }); }
  else { commitDividerMove(d, { y: LAYOUT_DEFAULT.rows[d.idx!]! }); }
  markDirty();
  applyFormLayout(currentSheet());
}

function wireDivider(el: DividerHandle, meta: Divider): void {
  let drag: { snap: Sheet; moved: boolean; pid: number } | null = null, rafPending = false, pendingLogical: Point | null = null;
  el.addEventListener('pointerdown', function (e) {
    const cs = currentSheet();
    if (!canSave || annoMode !== 'select' || !cs) { return; }
    const now = Date.now();
    if (now - (el.__dwsTapTs || 0) < 320) {   // 두 번 누르면 기본 자리로. 누름을 막아 두어 dblclick 이 오지 않으니 직접 잰다
      el.__dwsTapTs = 0; e.preventDefault(); e.stopPropagation();
      resetDivider(meta); return;
    }
    el.__dwsTapTs = now;
    e.preventDefault(); e.stopPropagation();
    try { el.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
    drag = { snap: cloneSheet(cs), moved: false, pid: e.pointerId };
    wiz.dragActive = true;
  });
  el.addEventListener('pointermove', function (e) {
    if (!drag || e.pointerId !== drag.pid) { return; }
    e.preventDefault();
    pendingLogical = dividerLogical(e);
    drag.moved = true;
    if (!rafPending) {
      rafPending = true;
      requestAnimationFrame(function () {
        rafPending = false;
        if (!drag || !pendingLogical) { return; }
        commitDividerMove(meta, pendingLogical);
        applyFormLayout(currentSheet());
      });
    }
  });
  function finish(): void {
    if (!drag) { return; }
    try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
    const moved = drag.moved, snap = drag.snap, last = pendingLogical;
    drag = null; pendingLogical = null; wiz.dragActive = false;
    if (moved) {
      if (last) { commitDividerMove(meta, last); }   // 아직 그리지 못한 마지막 자리까지 옮긴다
      el.__dwsTapTs = 0; pushUndoSnapshot(snap); markDirty(); applyFormLayout(currentSheet());
    }
  }
  el.addEventListener('pointerup', finish);
  el.addEventListener('pointercancel', function () {
    if (!drag) { return; }
    try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
    const moved = drag.moved, snap = drag.snap;
    drag = null; pendingLogical = null; wiz.dragActive = false;
    if (moved) { wiz.state.sheets[wiz.current] = snap; applyFormLayout(currentSheet()); }   // 끌기가 끊기면 끌기 전으로 돌린다
  });
}

/** 줄마다 끌 손잡이를 만든다. */
export function buildDividers(): void {
  if (!els.dividers) { return; }
  const made: NonNullable<typeof els.divEls> = els.divEls = [];
  DIVIDERS.forEach(function (meta) {
    const el = document.createElement('div');
    const horizontal = (meta.kind === 'row' || meta.kind === 'top');   // 위아래로 끄는 줄
    el.className = 'dws-divider dws-divider-' + (horizontal ? 'row' : 'col');
    if (meta.kind === 'top') { el.title = '드래그: 표 상단선 이동 · 더블클릭: 초기화'; }
    else if (meta.kind === 'row') { el.title = '드래그: 행 높이 조절 · 더블클릭: 초기화'; }
    else { el.title = '드래그: 열 너비 조절 · 더블클릭: 초기화'; }
    wireDivider(el, meta);
    els.dividers.appendChild(el);
    made.push({ el: el, meta: meta });
  });
}

/** 고칠 수 없거나 무엇을 그리는 중이면 손잡이를 끈다. 그리기와 칸에 적기를 막지 않게 한다. */
export function updateDividerState(): void {
  if (root) { root.classList.toggle('dws-dividers-off', (!canSave || annoMode !== 'select')); }
}

/** 표 글자를 `delta` 만큼 키우거나 줄인다. */
export function bumpCellFont(delta: number): void {
  const cs = currentSheet();
  if (!canSave || !cs) { return; }
  const form = cs.form;
  const cur = sanitizeCellFont(form.cell_font);
  const next = clamp(cur + delta, CELL_FONT_MIN, CELL_FONT_MAX);
  if (next === cur) { return; }
  recordUndo();
  form.cell_font = next;
  markDirty();
  applyFormLayout(currentSheet());
}

/** 보고 있는 시트의 표를 처음 모양으로 되돌린다. */
export function resetTableLayout(): void {
  const cs = currentSheet();
  if (!canSave || !cs) { return; }
  recordUndo();
  const form = cs.form;
  form.layout = {
    cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr,
    rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top
  };
  form.cell_font = CELL_FONT_DEFAULT;
  markDirty();
  applyFormLayout(currentSheet());
  toast('표 칸 크기를 기본값으로 되돌렸습니다.', undefined);
}
