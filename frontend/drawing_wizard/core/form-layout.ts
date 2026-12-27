// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 양식 표의 칸 너비 · 높이와 글자 크기 바꾸기. */
import { markDirty } from './backup';
import {
  CELL_FONT_DEFAULT,
  CELL_FONT_MAX,
  CELL_FONT_MIN,
  COL_MIN_GAP,
  DIVIDERS,
  LAYOUT_DEFAULT,
  ROW_MIN_GAP,
  TBL_X0,
  TBL_X1,
  TBL_Y1,
  TOP_MIN,
  root,
} from './config';
import { els } from './els';
import { fitCellText } from './form';
import { cloneSheet, currentSheet, pushUndoSnapshot, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { clamp, isFiniteNum, sanitizeCellFont, sanitizeLayout } from './rules';
import { wiz } from './state';
import { toast } from './toast';
import { annoMode } from './tool-mode';

/* ---- 표 레이아웃 렌더 엔진 (CSS 고정 → JS 주도, 단일 소스=state) -------- */
/** 표 셀·그리드라인 DOM 참조를 1회 캐시(정적 DOM, 시트 전환 시 재사용). */
export function cacheLayoutEls() {
  const f = els.form;
  function g(cls) { return f.querySelector('.' + cls); }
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

function setBox(el, left, top, width, height) {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = width + 'px'; el.style.height = height + 'px';
}

function setHLine(el, left, top, width) {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = width + 'px'; el.style.height = '1px';
}

function setVLine(el, left, top, height) {
  if (!el) { return; }
  el.style.left = left + 'px'; el.style.top = top + 'px';
  el.style.width = '1px'; el.style.height = height + 'px';
}

/** 시트 layout+cell_font → 셀/그리드라인/폰트 style 직접 세팅 + 히트존 재배치. */
export function applyFormLayout(sheet) {
  if (!els.lay) { return; }
  const s = sheet || currentSheet();
  if (!s) { return; }
  const form = s.form || {};
  const L = sanitizeLayout(form.layout);
  const font = sanitizeCellFont(form.cell_font);
  const c = L.cols, addr = L.addr, r = L.rows, top = L.top;
  const X0 = TBL_X0, X1 = TBL_X1, Y1 = TBL_Y1;
  const aTop = top, aH = r[0] - top;
  const bTop = r[0], bH = r[1] - r[0];
  const cdTop = r[1], cdH = Y1 - r[1];
  const cTop = r[1], cH = r[2] - r[1];
  const dTop = r[2], dH = Y1 - r[2];
  const q = els.lay;
  // A행 (라벨/값 9칸)
  setBox(q.aL1, X0, aTop, c[0] - X0, aH); setBox(q.aL2, c[0], aTop, c[1] - c[0], aH);
  setBox(q.aL3, c[1], aTop, c[2] - c[1], aH); setBox(q.aL4, c[2], aTop, c[3] - c[2], aH);
  setBox(q.aProduct, c[3], aTop, c[4] - c[3], aH); setBox(q.aL5, c[4], aTop, c[5] - c[4], aH);
  setBox(q.aSite, c[5], aTop, c[6] - c[5], aH); setBox(q.aL6, c[6], aTop, c[7] - c[6], aH);
  setBox(q.aSales, c[7], aTop, X1 - c[7], aH);
  // B행
  setBox(q.bCdate, X0, bTop, c[0] - X0, bH); setBox(q.bCname, c[0], bTop, c[1] - c[0], bH);
  setBox(q.bPhone, c[1], bTop, c[2] - c[1], bH); setBox(q.bL1, c[2], bTop, c[3] - c[2], bH);
  setBox(q.bColor, c[3], bTop, c[4] - c[3], bH); setBox(q.bL2, c[4], bTop, c[5] - c[4], bH);
  setBox(q.bW300, c[5], bTop, c[6] - c[5], bH); setBox(q.bL3, c[6], bTop, c[7] - c[6], bH);
  setBox(q.bMphone, c[7], bTop, X1 - c[7], bH);
  // C/D행 (주소/기타/로고는 C+D 병합, 손잡이·서랍은 각 행)
  setBox(q.addrLabel, X0, cdTop, addr - X0, cdH); setBox(q.addr, addr, cdTop, c[2] - addr, cdH);
  setBox(q.handleLabel, c[2], cTop, c[3] - c[2], cH); setBox(q.handle, c[3], cTop, c[4] - c[3], cH);
  setBox(q.drawerLabel, c[2], dTop, c[3] - c[2], dH); setBox(q.drawer, c[3], dTop, c[4] - c[3], dH);
  setBox(q.etcLabel, c[4], cdTop, c[5] - c[4], cdH); setBox(q.misc, c[5], cdTop, c[6] - c[5], cdH);
  setBox(q.logo, c[6], cdTop, X1 - c[6], cdH);
  // 표 상단 프레임(top 이동 반영 — 좌/우/폭은 CSS 유지, y만 갱신)
  if (q.topFrame) { q.topFrame.style.top = top + 'px'; }
  // 그리드 라인
  setHLine(q.hAb, X0, r[0], X1 - X0); setHLine(q.hBc, X0, r[1], X1 - X0);
  setHLine(q.hCd, c[2], r[2], c[4] - c[2]);
  setVLine(q.vC1, c[0], top, r[1] - top); setVLine(q.vC2, c[1], top, r[1] - top);
  setVLine(q.vC3, c[2], top, Y1 - top); setVLine(q.vC4, c[3], top, Y1 - top);
  setVLine(q.vC5, c[4], top, Y1 - top); setVLine(q.vC6, c[5], top, Y1 - top);
  setVLine(q.vC7, c[6], top, Y1 - top); setVLine(q.vC8, c[7], top, r[1] - top);
  setVLine(q.vAddr, addr, r[1], Y1 - r[1]);
  // 폰트(표 셀 전체 동일)
  if (q.cells) { Array.prototype.forEach.call(q.cells, function (el) { el.setAttribute('data-dws-base-font', font); }); }
  if (els.fontDecBtn) { els.fontDecBtn.title = '표 글자 작게 (현재 ' + font + 'px)'; }
  if (els.fontIncBtn) { els.fontIncBtn.title = '표 글자 크게 (현재 ' + font + 'px)'; }
  positionDividers(L);
  if (q.cells) { Array.prototype.forEach.call(q.cells, fitCellText); }
}

/* ---- 경계선 드래그(열/행 폭 조절) --------------------------------------- */
function positionDividers(L) {
  if (!els.divEls) { return; }
  const cs = currentSheet();
  if (!cs) { return; }
  L = L || sanitizeLayout(cs.form.layout);
  const c = L.cols, addr = L.addr, r = L.rows, r2 = r[1], topY = L.top;
  els.divEls.forEach(function (item) {
    const d = item.meta, el = item.el;
    if (d.kind === 'col') {
      el.style.left = (c[d.idx] - 3.5) + 'px'; el.style.top = topY + 'px';
      el.style.width = '7px'; el.style.height = ((d.span === 'ab') ? (r2 - topY) : (TBL_Y1 - topY)) + 'px';
    } else if (d.kind === 'addr') {
      el.style.left = (addr - 3.5) + 'px'; el.style.top = r2 + 'px';
      el.style.width = '7px'; el.style.height = (TBL_Y1 - r2) + 'px';
    } else if (d.kind === 'top') {
      el.style.left = TBL_X0 + 'px'; el.style.top = (topY - 3.5) + 'px';
      el.style.width = (TBL_X1 - TBL_X0) + 'px'; el.style.height = '7px';
    } else {
      const partial = (d.span === 'partial');
      el.style.left = (partial ? c[2] : TBL_X0) + 'px'; el.style.top = (r[d.idx] - 3.5) + 'px';
      el.style.width = (partial ? (c[4] - c[2]) : (TBL_X1 - TBL_X0)) + 'px'; el.style.height = '7px';
    }
  });
}

function dividerLogical(evt) {
  const rect = els.dividers.getBoundingClientRect();
  return { x: (evt.clientX - rect.left) / zoom, y: (evt.clientY - rect.top) / zoom };
}

/** 경계 이동을 제약(이웃·외곽 최소간격) 안에서 layout에 반영. logical={x}|{y}. */
function commitDividerMove(d, logical) {
  let lay = currentSheet().form.layout;
  if (!lay || !lay.cols) { lay = currentSheet().form.layout = sanitizeLayout(lay); }
  if (!isFiniteNum(lay.top)) { lay.top = LAYOUT_DEFAULT.top; }   // 구 저장분(top 없음) 방어
  const G = COL_MIN_GAP, GR = ROW_MIN_GAP;
  if (d.kind === 'col') {
    const i = d.idx;
    let lo = (i === 0 ? TBL_X0 : lay.cols[i - 1]) + G;
    const hi = (i === 7 ? TBL_X1 : lay.cols[i + 1]) - G;
    if (i === 2) { lo = Math.max(lo, lay.addr + G); }   // c3 은 addr 오른쪽 유지
    lay.cols[i] = Math.round(clamp(logical.x, lo, hi));
  } else if (d.kind === 'addr') {
    lay.addr = Math.round(clamp(logical.x, TBL_X0 + G, lay.cols[2] - G));
  } else if (d.kind === 'top') {
    lay.top = Math.round(clamp(logical.y, TOP_MIN, lay.rows[0] - GR));   // 위=120, 아래=r1-18
  } else {
    const j = d.idx;
    const loR = (j === 0 ? lay.top : lay.rows[j - 1]) + GR;   // r1 상한은 top 아래로만
    const hiR = (j === 2 ? TBL_Y1 : lay.rows[j + 1]) - GR;
    lay.rows[j] = Math.round(clamp(logical.y, loR, hiR));
  }
}

function resetDivider(d) {
  recordUndo();
  if (d.kind === 'col') { commitDividerMove(d, { x: LAYOUT_DEFAULT.cols[d.idx] }); }
  else if (d.kind === 'addr') { commitDividerMove(d, { x: LAYOUT_DEFAULT.addr }); }
  else if (d.kind === 'top') { commitDividerMove(d, { y: LAYOUT_DEFAULT.top }); }
  else { commitDividerMove(d, { y: LAYOUT_DEFAULT.rows[d.idx] }); }
  markDirty();
  applyFormLayout(currentSheet());
}

function wireDivider(el, meta) {
  let drag = null, rafPending = false, pendingLogical = null;
  el.addEventListener('pointerdown', function (e) {
    if (!canSave || annoMode !== 'select' || !currentSheet()) { return; }
    const now = Date.now();
    if (now - (el.__dwsTapTs || 0) < 320) {   // 두 번째 탭 = 초기화(dblclick 합성 억제와 무관)
      el.__dwsTapTs = 0; e.preventDefault(); e.stopPropagation();
      resetDivider(meta); return;
    }
    el.__dwsTapTs = now;
    e.preventDefault(); e.stopPropagation();
    try { el.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
    drag = { snap: cloneSheet(currentSheet()), moved: false, pid: e.pointerId };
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
  function finish() {
    if (!drag) { return; }
    try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
    const moved = drag.moved, snap = drag.snap, last = pendingLogical;
    drag = null; pendingLogical = null; wiz.dragActive = false;
    if (moved) {
      if (last) { commitDividerMove(meta, last); }   // 마지막 프레임(rAF 미발화분) 확정
      el.__dwsTapTs = 0; pushUndoSnapshot(snap); markDirty(); applyFormLayout(currentSheet());
    }
  }
  el.addEventListener('pointerup', finish);
  el.addEventListener('pointercancel', function () {
    if (!drag) { return; }
    try { el.releasePointerCapture(drag.pid); } catch (_) { /* noop */ }
    const moved = drag.moved, snap = drag.snap;
    drag = null; pendingLogical = null; wiz.dragActive = false;
    if (moved) { wiz.state.sheets[wiz.current] = snap; applyFormLayout(currentSheet()); }   // 취소 = 드래그 시작 상태 복원
  });
}

export function buildDividers() {
  if (!els.dividers) { return; }
  els.divEls = [];
  DIVIDERS.forEach(function (meta) {
    const el = document.createElement('div');
    const horizontal = (meta.kind === 'row' || meta.kind === 'top');   // 가로선=행/상단선(row-resize 커서)
    el.className = 'dws-divider dws-divider-' + (horizontal ? 'row' : 'col');
    if (meta.kind === 'top') { el.title = '드래그: 표 상단선 이동 · 더블클릭: 초기화'; }
    else if (meta.kind === 'row') { el.title = '드래그: 행 높이 조절 · 더블클릭: 초기화'; }
    else { el.title = '드래그: 열 너비 조절 · 더블클릭: 초기화'; }
    wireDivider(el, meta);
    els.dividers.appendChild(el);
    els.divEls.push({ el: el, meta: meta });
  });
}

/** 편집 불가·비select 모드에서 히트존 비활성(도형 드로잉·셀 편집 방해 금지). */
export function updateDividerState() {
  if (root) { root.classList.toggle('dws-dividers-off', (!canSave || annoMode !== 'select')); }
}

function bumpCellFont(delta) {
  if (!canSave || !currentSheet()) { return; }
  const form = currentSheet().form;
  const cur = sanitizeCellFont(form.cell_font);
  const next = clamp(cur + delta, CELL_FONT_MIN, CELL_FONT_MAX);
  if (next === cur) { return; }
  recordUndo();
  form.cell_font = next;
  markDirty();
  applyFormLayout(currentSheet());
}

/** 현재 시트의 표 칸 폭·행 높이·상단선·글자 크기를 기본값으로 되돌린다(원상 복구). */
function resetTableLayout() {
  if (!canSave || !currentSheet()) { return; }
  recordUndo();
  const form = currentSheet().form;
  form.layout = {
    cols: LAYOUT_DEFAULT.cols.slice(), addr: LAYOUT_DEFAULT.addr,
    rows: LAYOUT_DEFAULT.rows.slice(), top: LAYOUT_DEFAULT.top
  };
  form.cell_font = CELL_FONT_DEFAULT;
  markDirty();
  applyFormLayout(currentSheet());   // positionDividers 포함(내부 마지막 호출)
  toast('표 칸 크기를 기본값으로 되돌렸습니다.');
}
