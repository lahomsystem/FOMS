// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 양식 칸에 값을 그리고 적은 것을 받기. */
import { markDirty } from './backup';
import { UI } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { applyFormLayout } from './form-layout';
import { currentSheet, recordUndo } from './history';
import { canSave } from './load';
import { openLogoPopup, renderLogo } from './logo';
import { PART_FRAME, partObjRect } from './part-arrange';
import { wiz } from './state';
import { toast } from './toast';

export let suppressLogoHideUntil = 0; // 로고 셀 열림 제스처의 같은 native click 억제 창(ms 타임스탬프)

function formCells() { return Array.prototype.slice.call(els.form.querySelectorAll('[data-dws-form-key]')); }

function checkEls() { return Array.prototype.slice.call(els.form.querySelectorAll('[data-dws-check]')); }

/* 이미 저장된 도면의 '010-1111-2222 /010-3333-4444' 도 서버 포맷(format_phone_no_prefix)처럼 줄마다 하나로 */
function splitPhones(v) {
  const parts = v.split(/[\/,;\n]+/).map(function (p) { return p.trim(); }).filter(Boolean);
  if (parts.length < 2) { return v; }
  return parts.map(function (p) {
    const d = p.replace(/[^0-9]/g, '');
    return (d.length === 11 && d.indexOf('010') === 0) ? d.slice(3, 7) + '-' + d.slice(7) : p;
  }).join('\n');
}

/* 칸 크기는 종이 양식에 고정 — 글이 넘치면 글씨만 줄여 칸 안에 맞춘다(최소 7px).
   시작 크기는 표 글자 설정값(data-dws-base-font, applyFormLayout 가 기록). */
export function fitCellText(el) {
  const base = parseFloat(el.getAttribute('data-dws-base-font'));
  el.style.fontSize = base ? base + 'px' : '';
  if (!el.clientHeight) { return; }   // 숨은 상태면 잴 수 없다
  let size = parseFloat(getComputedStyle(el).fontSize) || 16;
  while (size > 7 && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) {
    size -= 0.5;
    el.style.fontSize = size + 'px';
  }
}

/* V2 아래 띠 '장 N / 시트 수' — 도면 번호가 '-'(제품 1개 주문 규칙)나 빈칸이면 몇 번째 시트인지 보인다('장 - / 1' → '1 / 1').
   화면 · PNG 글만 바꾸고 저장 값('-' · 파일 이름 규칙)은 그대로. 번호가 매겨진 시트가 있으면(여러 제품) 손대지 않는다. */
function v2PageText(text) {
  const t = text.trim();
  if (t !== '' && t !== '-') { return text; }
  const numbered = wiz.state.sheets.some(function (s) { return /^\d+$/.test(String((s.form || {}).page_no == null ? '' : s.form.page_no).trim()); });
  return numbered ? text : String(wiz.current + 1);
}

export function renderForm() {
  const cs = currentSheet();
  if (!cs) { return; }   // 시트 0개(빈 상태): 빈 안내 오버레이는 renderTabs 가 표시
  const form = cs.form || {};
  formCells().forEach(function (el) {
    const k = el.getAttribute('data-dws-form-key');
    el.textContent = (form[k] != null) ? String(form[k]) : '';
    if (k === 'phone') { el.textContent = splitPhones(el.textContent); }
    if (k === 'page_no' && UI === 'v2') { el.textContent = v2PageText(el.textContent); }
  });
  renderChecks();
  renderOrderList(form);
  renderLogo(form.logo);
  applyFormLayout(cs);
}

function renderChecks() {
  const cs = currentSheet();
  if (!cs) { return; }
  const checks = (cs.form || {}).checks || {};
  checkEls().forEach(function (el) {
    const k = el.getAttribute('data-dws-check');
    const on = !!checks[k];
    el.textContent = on ? '✓' : '';
    el.classList.toggle('dws-check-on', on);
  });
}

/** 발주 리스트 칸(V1 오른쪽 위) — form.order_list_on='1' 일 때만 보인다. 체크 칸은 편집 권한일 때만. */
function renderOrderList(form) {
  if (!els.orderToggle || !document.getElementById('dws-orderbox')) { return; }
  const on = form.order_list_on === '1';
  els.form.classList.toggle('dws-order-on', on);
  els.orderOn.checked = on;
  els.orderToggle.hidden = !canSave;
}

function toggleOrderList() {
  const cs = currentSheet();
  if (!canSave || !cs) { renderForm(); return; }
  recordUndo();
  cs.form.order_list_on = els.orderOn.checked ? '1' : '';
  renderForm();
  markDirty();
  emitCore('orderbox', { on: cs.form.order_list_on === '1' });   // V2 칸 배치가 칸을 비켜 다시 놓는다(v2-shell · v2-plan ORDER_BOX)
  if (UI !== 'v2' && cs.form.order_list_on === '1' && orderBoxCovered(cs) > 0) {   // V1 은 스스로 옮기지 않는다 — 그림이 칸 위로 그려지니 알린다
    toast('그림 ' + orderBoxCovered(cs) + '장이 발주 리스트 칸에 걸려요 — [자동 배치]를 누르면 비켜 놓아요');
  }
}

/** 발주 리스트 칸(PART_FRAME.orderBox)에 걸친 그림 수. */
function orderBoxCovered(s) {
  const b = PART_FRAME.orderBox;
  return (s.objects || []).filter(function (o) {
    const r = o.type === 'image' ? partObjRect(o) : null;
    return r && r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h;
  }).length;
}

export function syncEditable(el) {
  const k = el.getAttribute('data-dws-form-key');
  if (!k) { return; }
  fitCellText(el);
  const cs = currentSheet();
  if (!cs) { return; }
  cs.form[k] = el.textContent;
  markDirty();
}

function toggleCheck(key) {
  if (!canSave || !currentSheet()) { return; }
  recordUndo();
  const checks = currentSheet().form.checks || (currentSheet().form.checks = {});
  checks[key] = !checks[key];
  renderChecks();
  markDirty();
}

/** 편집 리스너 배선(저장 권한 있을 때만). 캔버스가 위에 있어 폼 클릭은 passthrough로 전달됨. */
export function wireFormEditing() {
  if (!canSave) { return; }
  if (els.form.getAttribute('data-dws-wired') === '1') { return; }
  els.form.setAttribute('data-dws-wired', '1');
  formCells().forEach(function (el) {
    el.setAttribute('contenteditable', 'plaintext-only');
    el.addEventListener('focus', function () { el._dwsPushed = false; });
    el.addEventListener('input', function () {
      if (!el._dwsPushed) { recordUndo(); el._dwsPushed = true; }
      syncEditable(el);
    });
  });
  checkEls().forEach(function (el) {
    el.addEventListener('click', function () { toggleCheck(el.getAttribute('data-dws-check')); });
  });
  els.logoCell.addEventListener('click', function (e) { e.stopPropagation(); openLogoPopup(); });
  if (els.orderOn) { els.orderOn.addEventListener('change', toggleOrderList); }
}

/** 캔버스 빈 영역 클릭을 아래 폼 요소로 투과(폼 셀 편집·체크박스·로고 공존). */
export function passthroughToForm(evt) {
  els.anno.style.pointerEvents = 'none';
  const under = document.elementFromPoint(evt.clientX, evt.clientY);
  const range = document.caretRangeFromPoint ? document.caretRangeFromPoint(evt.clientX, evt.clientY) : null;
  els.anno.style.pointerEvents = '';
  if (!under || !els.form.contains(under)) { return; }
  const cell = under.closest('[data-dws-form-key]');
  if (cell) {
    cell.focus();
    if (range && cell.contains(range.startContainer)) {
      try { const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range); } catch (_) { /* noop */ }
    }
    return;
  }
  const interactive = under.closest('[data-dws-check]') || under.closest('#dws-logo-cell');
  if (interactive) {
    // 로고 셀 열림 제스처: 같은 제스처의 native click(target=캔버스)이 도큐먼트
    // 핸들러의 로고 hide 분기를 타서 팝업이 즉시 닫히는 것을 막는다(450ms 창).
    if (interactive.id === 'dws-logo-cell') { suppressLogoHideUntil = Date.now() + 450; }
    interactive.dispatchEvent(new MouseEvent('click', {
      bubbles: true, cancelable: true, view: window, clientX: evt.clientX, clientY: evt.clientY
    }));
  }
}
