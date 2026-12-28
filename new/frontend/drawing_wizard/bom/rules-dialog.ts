/**
 * 자재표 계산 규칙을 보고 고치는 창. 창이 열려 있는 동안 누른 글쇠는 뒤의 도면에 닿지 않는다.
 * [닫기] · Esc 로 닫으면 창을 연 단추로 초점이 돌아간다.
 */
import { el } from '../el';
import { labelName, renderEditor, type BomRulesInfo, type SayToast } from './rules';

let dlg: HTMLDialogElement | null = null;
let title!: HTMLElement;
let body!: HTMLElement;
let returnFocus: Element | null = null;
let refocusFn: (() => void) | null = null;
let toastFn: SayToast | null = null;
let canEdit = false;
const SAVE_NOTE = '규칙은 [규칙 저장] 단추로 저장합니다. 도면 저장(Ctrl+S)은 규칙 창을 닫은 뒤에 해 주세요.';
const SAVE_NOTE_VIEW = '규칙 창이 열려 있어 도면을 저장하지 않았습니다. 창을 닫은 뒤 Ctrl+S 를 눌러 주세요.';

function close(): void {
  if (!dlg) { return; }
  if (dlg.close) { try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); } } else { dlg.removeAttribute('open'); }
  if (!dlg.close) { restoreFocus(); }   // close 이벤트가 없는 옛 브라우저
}

function restoreFocus(): void {
  if (returnFocus instanceof HTMLElement && returnFocus.isConnected) { returnFocus.focus(); }
  else if (refocusFn) { refocusFn(); }
  returnFocus = null;
}

function isSaveKey(e: KeyboardEvent): boolean { return (e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S' || e.code === 'KeyS'); } // 한글 자판은 code

/** 창이 열린 채 누른 Ctrl+S — 도면 저장(마법사 save)까지 가지 않게 막고 안내만 한다(꾹 누름 반복은 안내 한 번). */
function blockSave(e: KeyboardEvent): void {
  e.preventDefault();
  e.stopPropagation();
  if (!e.repeat && toastFn) { toastFn(canEdit ? SAVE_NOTE : SAVE_NOTE_VIEW); }
}

/** window 잡는 단계(문서 단축키보다 먼저) — 초점이 창 밖(body)으로 빠진 채 누른 키도 뒤 그림에 닿지 않게.
    창 안의 키는 창의 keydown 이 맡는다(입력 칸 글자·Esc 닫기는 그대로). */
function guardOutside(e: KeyboardEvent): void {
  if (!dlg || !dlg.open || dlg.contains(e.target as Node)) { return; }
  if (isSaveKey(e)) { blockSave(e); return; }
  e.stopPropagation();
}

function build(): HTMLDialogElement {
  const made = dlg = el('dialog', 'dws-dialog dws-calc-rules-dialog dws-ui');
  made.id = 'dws-calc-rules-dialog';
  made.setAttribute('aria-labelledby', 'dws-calc-rules-title');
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
  made.addEventListener('keydown', function (e) {
    if (isSaveKey(e)) { blockSave(e); return; }
    e.stopPropagation();   // 뒤 캔버스 단축키로 새지 않게(Esc 닫기는 대화 상자 기본 동작)
  });
  window.addEventListener('keydown', guardOutside, true);
  made.addEventListener('close', restoreFocus);
  (document.getElementById('dws-root') || document.body).appendChild(made);
  return made;
}

/** 창 안을 새로 그린다. 저장하고 나면 닫고, 남이 먼저 고쳤으면 새 값으로 다시 그린다. */
function fill(info: BomRulesInfo, onSaved: (next: BomRulesInfo) => void, toast: SayToast): void {
  toastFn = toast;
  canEdit = !!info.can_edit;
  title.textContent = '계산 규칙 숫자 · ' + labelName(info.label);
  const row = renderEditor(body, info, function (next, conflict) {
    onSaved(next);
    if (conflict) { fill(next, onSaved, toast); } else { close(); }
  }, toast);
  const done = el('button', 'dws-btn', '닫기');
  done.type = 'button';
  done.addEventListener('click', close);
  row.insertBefore(done, row.firstChild);
}

/** 규칙 창을 연다. `info` 는 계산 칸이 받아 둔 규칙이고, `refocus` 는 창을 연 단추가 그사이 새로 그려졌을 때 초점을 돌려줄 곳이다. */
export function open(info: BomRulesInfo, onSaved: (next: BomRulesInfo) => void, toast: SayToast, refocus?: () => void): void {
  const shown = dlg || build();
  returnFocus = document.activeElement;
  refocusFn = refocus || null;
  fill(info, onSaved, toast);
  if (shown.showModal) { try { shown.showModal(); } catch (_) { shown.setAttribute('open', ''); } } else { shown.setAttribute('open', ''); }
}
