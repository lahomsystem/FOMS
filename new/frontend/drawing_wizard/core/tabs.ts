/** 시트 탭 그리기 · 바꾸기 · 이름 바꾸기. */
import { emptyCopy } from '../save/status';
import { markDirty } from './backup';
import { UI } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory, currentSheet } from './history';
import { canSave, defaults, products } from './load';
import { newSheet } from './new-sheet';
import { pendingNames, syncSheetSaveUi, updateDeleteSavedBtn } from './pending';
import { rid } from './rules';
import { deselect, rebuildAnno } from './selection';
import { syncProductActive } from './side-lists';
import { wiz } from './state';
import { deleteSheet, sheetUndoName } from './tab-delete';
import { toast } from './toast';
import { setAnnoMode } from './tool-mode';
import type { Sheet } from './types';

/** 시트가 하나도 없으면 가운데에 시작하는 법을 보인다. 시트 수가 바뀌는 일은 모두 `renderTabs` 를 지나므로 거기서만 부른다. */
function updateEmptyOverlay(): void {
  if (!els.empty) { return; }
  els.empty.hidden = (wiz.state.sheets.length > 0);
  const copy = emptyCopy(products.length, canSave);   // 제품이 없는 주문에서 '제품을 선택해'라고 하지 않는다
  const titleEl = els.empty.querySelector('.dws-empty-title');
  const subEl = els.empty.querySelector('.dws-empty-sub');
  if (titleEl) { titleEl.textContent = copy.title; }
  if (subEl) { subEl.textContent = copy.sub; }
}

/** 탭에 마우스를 올리면 보이는 글. 이름이 잘려도 다 보이고, 고칠 수 있으면 이름 바꾸는 법도 알린다. */
function tabTitle(name: string): string {
  return canSave ? (String(name) + ' · 두 번 눌러 이름 바꾸기') : String(name);
}

export function renderTabs(): void {
  updateEmptyOverlay();
  syncSheetSaveUi();   // 전달본을 지우는 × 와 저장 상태도 지금 시트에 맞춘다
  els.tabbar.innerHTML = '';
  wiz.state.sheets.forEach(function (s, i) {
    const tab = document.createElement('button');
    tab.type = 'button';
    tab.className = 'dws-tab' + (i === wiz.current ? ' dws-tab-active' : '');
    const label = document.createElement('span');
    label.textContent = s.name;
    tab.appendChild(label);
    tab.title = tabTitle(s.name);
    tab.addEventListener('click', function () { switchSheet(i); });
    if (canSave) {
      tab.addEventListener('dblclick', function (e) { e.preventDefault(); renameSheet(i, tab); });
      const dup = document.createElement('span');
      dup.className = 'dws-tab-dup';
      dup.textContent = '⧉';
      dup.title = '시트 복제';
      dup.addEventListener('click', function (e) { e.stopPropagation(); duplicateSheet(i); });
      tab.appendChild(dup);
      const x = document.createElement('span');
      x.className = 'dws-tab-x';
      x.textContent = '×';
      x.title = '삭제';
      x.addEventListener('click', function (e) { e.stopPropagation(); deleteSheet(i); });
      tab.appendChild(x);
    }
    els.tabbar.appendChild(tab);
  });
  if (canSave && wiz.state.sheets.length < 10) {
    const add = document.createElement('button');
    add.type = 'button';
    add.className = 'dws-tab-add';
    add.textContent = '+ 시트';
    add.addEventListener('click', addSheet);
    els.tabbar.appendChild(add);
  }
  emitCore('sheet');
}

const v2LaidWarned: Record<string, boolean> = {}; // 아래 글로 이미 알린 시트들

/** 새 화면(v2)에서 정리한 시트를 옛 화면(v1)에서 열면 시트마다 한 번 알린다.
    새 화면의 종이에는 오른쪽 위 쪽 번호 칸이 없어 그 자리에 그림이 있을 수 있다. */
export function warnV2Laid(): void {
  const cs = currentSheet();
  if (UI !== 'v1' || !cs || !cs.form || !cs.form.v2_layout || v2LaidWarned[cs.id]) { return; }
  v2LaidWarned[cs.id] = true;
  toast('새 화면(V2)에서 칸으로 정리한 시트예요 — 오른쪽 위 쪽 번호 칸과 겹치면 [자동 배치]를 누르거나 새 화면에서 열어 주세요');
}

export function switchSheet(i: number): void {
  if (i === wiz.current || i < 0 || i >= wiz.state.sheets.length) { return; }
  const focused = document.activeElement as HTMLElement | null;
  if (focused && focused.blur) { focused.blur(); }   // 적던 칸의 글을 지금 시트에 먼저 담는다
  setAnnoMode('select');
  wiz.current = i;
  deselect();
  bindSheetHistory();   // 되돌리기도 이 시트의 것으로 바꾼다
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  updateDeleteSavedBtn();
  warnV2Laid();
}

/** 새 시트에 붙일, 겹치지 않는 이름. 50자까지다. 탭 · 전달 대기함 · 저장 알림이 모두 시트를 이름으로 부른다.
    - `want` 가 비면 '도면 N'. 시트 수보다 하나 큰 번호부터 비어 있는 번호를 찾는다.
    - `want` 가 있으면 그대로 쓰고, 겹치면 끝에 ' 2' · ' 3' 을 붙인다. 제품 이름 끝의 숫자는 치수일 수 있어 올리지 않는다.
    지금 있는 시트뿐 아니라 전달 대기함에 남은 그림과, 지웠지만 아직 되돌릴 수 있는 시트의 이름도 피한다. */
export function uniqueSheetName(want?: string | null): string {
  const taken = wiz.state.sheets.map(function (s) { return String(s.name == null ? '' : s.name).trim(); })
    .concat(pendingNames, sheetUndoName ? [sheetUndoName] : []);
  const used = function (nm: string) { return taken.indexOf(nm) >= 0; };
  const base = String(want == null ? '' : want).trim().slice(0, 50);
  let n, name = base;
  if (!base) {
    for (n = wiz.state.sheets.length + 1; used('도면 ' + n); n++) { /* 다음 번호 */ }
    return '도면 ' + n;
  }
  for (n = 2; used(name); n++) {
    name = base.slice(0, 50 - String(n).length - 1).trim() + ' ' + n;
  }
  return name;
}

export function addSheet(): void {
  if (!canSave) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  wiz.state.sheets.push(newSheet(uniqueSheetName(), defaults));
  wiz.current = wiz.state.sheets.length - 1;
  bindSheetHistory();
  deselect();
  markDirty();
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
}

/** 시트를 베껴 바로 뒤에 넣고 그 시트를 연다. 베낀 것을 저장할 때 원래 시트의 첨부를 덮어쓰지 않도록
    첨부와 이어진 것을 끊는다. 제품에 이어진 것도 끊고, id 는 모두 새로 준다. */
export function duplicateSheet(i: number): void {
  if (!canSave) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  const src = wiz.state.sheets[i];
  if (!src) { return; }
  const copy: Sheet = JSON.parse(JSON.stringify(src));
  copy.id = rid('s-');
  copy.name = uniqueSheetName(String(src.name || '도면').slice(0, 47) + ' 복사');   // ' 복사'까지 50자
  delete copy.attachment_id;
  delete copy.product_index;
  (copy.objects || []).forEach(function (o) { o.id = rid('o-'); });
  wiz.state.sheets.splice(i + 1, 0, copy);
  wiz.current = i + 1;
  bindSheetHistory();
  deselect();
  markDirty();
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  toast('시트를 복제했습니다.');
}

/** 탭 자리에서 시트 이름을 바꾼다. Enter 나 다른 곳을 누르면 담고 Esc 는 그만둔다.
    탭은 단추라서 그 안에 칸을 넣으면 띄어쓰기와 클릭이 단추로 샌다. 그래서 탭을 숨기고 그 앞에 칸을 둔다.
    끝나면 탭의 글자만 바꾼다. 탭을 다시 그리면 다른 탭을 눌러 끝냈을 때 그 클릭이 사라진다. */
function renameSheet(i: number, tabEl: HTMLElement): void {
  const sheet = wiz.state.sheets[i]!;
  if (!canSave || !sheet || !tabEl || !tabEl.parentNode) { return; }
  const input = document.createElement('input');
  input.type = 'text';
  input.className = 'dws-sheet-rename';
  input.value = sheet.name;
  input.maxLength = 50;
  input.size = Math.max(8, Math.min(24, String(sheet.name).length + 2));
  input.setAttribute('aria-label', '시트 이름');
  input.title = 'Enter 저장 · Esc 취소';
  let done = false;
  function finish(keep: boolean): void {
    if (done) { return; }
    done = true;
    const name = String(input.value || '').trim().slice(0, 50);
    if (input.parentNode) { input.parentNode.removeChild(input); }
    tabEl.hidden = false;
    tabEl.classList.remove('dws-sheet-renaming');
    if (!keep || !name || name === sheet.name) { return; }
    sheet.name = name;
    if (tabEl.firstChild) { tabEl.firstChild.textContent = name; }
    tabEl.title = tabTitle(name);
    markDirty();
  }
  input.addEventListener('keydown', function (e) {
    const composing = e.isComposing || e.keyCode === 229;   // 한글을 조합하는 중. 마지막 글자가 아직 붙지 않았다
    if (e.key === 'Enter' && !composing) { e.preventDefault(); finish(true); }
    else if (e.key === 'Escape' && !composing) { e.preventDefault(); finish(false); }
    if (!e.ctrlKey && !e.metaKey) { e.stopPropagation(); }   // 도구 단축키로 새지 않게 한다. Ctrl+S 저장은 지나간다
  });
  // 한글을 조합하다 누른 Enter 는 위에서 알아볼 수 없어 손을 뗄 때 끝낸다.
  input.addEventListener('keyup', function (e) { if (e.key === 'Enter') { finish(true); } });
  input.addEventListener('blur', function () { finish(true); });
  tabEl.parentNode.insertBefore(input, tabEl);
  tabEl.hidden = true;
  tabEl.classList.add('dws-sheet-renaming');   // CSS 가 탭의 display 를 정해도 숨긴 채로 있게 한다
  input.focus();
  input.select();
}

/** 시트가 몇째인지. 없으면 -1 이다. */
export function sheetIndexById(id: string): number {
  for (let i = 0; i < wiz.state.sheets.length; i += 1) { if (wiz.state.sheets[i]!.id === id) { return i; } }
  return -1;
}
