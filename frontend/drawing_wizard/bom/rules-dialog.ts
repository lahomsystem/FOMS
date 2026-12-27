// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 자재 셈 — bom-rules-dialog. */

let dlg = null;
let title = null;
let body = null;
let returnFocus = null;
let refocusFn = null;
let toastFn = null;
let canEdit = false;
const SAVE_NOTE = '규칙은 [규칙 저장] 단추로 저장합니다. 도면 저장(Ctrl+S)은 규칙 창을 닫은 뒤에 해 주세요.';
const SAVE_NOTE_VIEW = '규칙 창이 열려 있어 도면을 저장하지 않았습니다. 창을 닫은 뒤 Ctrl+S 를 눌러 주세요.';

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) { e.className = cls; }
  if (text != null) { e.textContent = text; }
  return e;
}

function close() {
  if (!dlg) { return; }
  if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
  if (!dlg.close) { restoreFocus(); }   // close 이벤트가 없는 옛 브라우저
}

function restoreFocus() {
  if (returnFocus && returnFocus.isConnected !== false && typeof returnFocus.focus === 'function') { returnFocus.focus(); }
  else if (refocusFn) { refocusFn(); }
  returnFocus = null;
}

function isSaveKey(e) { return (e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S' || e.code === 'KeyS'); } // 한글 자판은 code

/** 창이 열린 채 누른 Ctrl+S — 도면 저장(마법사 save)까지 가지 않게 막고 안내만 한다(꾹 누름 반복은 안내 한 번). */
function blockSave(e) {
  e.preventDefault();
  e.stopPropagation();
  if (!e.repeat && toastFn) { toastFn(canEdit ? SAVE_NOTE : SAVE_NOTE_VIEW); }
}

/** window 잡는 단계(문서 단축키보다 먼저) — 초점이 창 밖(body)으로 빠진 채 누른 키도 뒤 그림에 닿지 않게.
    창 안의 키는 창의 keydown 이 맡는다(입력 칸 글자·Esc 닫기는 그대로). */
function guardOutside(e) {
  if (!dlg || !dlg.open || dlg.contains(e.target)) { return; }
  if (isSaveKey(e)) { blockSave(e); return; }
  e.stopPropagation();
}

function build() {
  dlg = el('dialog', 'dws-dialog dws-calc-rules-dialog dws-ui');
  dlg.id = 'dws-calc-rules-dialog';
  dlg.setAttribute('aria-labelledby', 'dws-calc-rules-title');
  const wrap = dlg.appendChild(el('div', 'dws-dialog-body'));
  const head = wrap.appendChild(el('div', 'dws-calc-rules-head'));
  title = head.appendChild(el('h2', 'dws-dialog-title', '계산 규칙 숫자'));
  title.id = 'dws-calc-rules-title';
  const x = head.appendChild(el('button', 'dws-calc-close', '✕'));
  x.type = 'button';
  x.title = '닫기 (Esc)';
  x.setAttribute('aria-label', '규칙 창 닫기');
  x.addEventListener('click', close);
  body = wrap.appendChild(el('div', 'dws-calc-rules-body'));
  dlg.addEventListener('keydown', function (e) {
    if (isSaveKey(e)) { blockSave(e); return; }
    e.stopPropagation();   // 뒤 캔버스 단축키로 새지 않게(Esc 닫기는 대화 상자 기본 동작)
  });
  if (typeof window.addEventListener === 'function') { window.addEventListener('keydown', guardOutside, true); }
  dlg.addEventListener('close', restoreFocus);
  (document.getElementById('dws-root') || document.body).appendChild(dlg);
}

function fill(info, onSaved, toast) {
  toastFn = toast || null;
  canEdit = !!info.can_edit;
  title.textContent = '계산 규칙 숫자 · ' + window.FomsBomRules.labelName(info.label);
  const row = window.FomsBomRules.renderEditor(body, info, function (next, conflict) {
    onSaved(next);
    if (conflict) { fill(next, onSaved, toast); } else { close(); }
  }, toast);
  const done = el('button', 'dws-btn', '닫기');
  done.type = 'button';
  done.addEventListener('click', close);
  row.insertBefore(done, row.firstChild);
}

/** 규칙 창 열기 — info 는 계산 칸이 받아 둔 규칙(GET bom-rules). */
function open(info, onSaved, toast, refocus) {
  if (!info || !window.FomsBomRules) { return false; }
  if (!dlg) { build(); }
  returnFocus = document.activeElement;
  refocusFn = refocus || null;
  fill(info, onSaved, toast);
  if (dlg.showModal) { try { dlg.showModal(); } catch (_) { dlg.setAttribute('open', ''); } } else { dlg.setAttribute('open', ''); }
  return true;
}

export {};
