// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 시트 탭 그리기 · 바꾸기 · 이름 바꾸기. */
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

/** 시트 0개면 빈 안내 오버레이 표시(제품 클릭·+시트로 첫 시트 생성 유도), ≥1이면 숨김.
    모든 상태 변경 렌더 경로(load·제품클릭·addSheet·switchSheet·복제·삭제·복원)가 renderTabs 를
    거치므로 여기서 단일 갱신한다. */
function updateEmptyOverlay() {
  if (!els.empty) { return; }
  els.empty.hidden = (wiz.state.sheets.length > 0);
  // 안내 글은 제품 수·권한으로 고른다 — 제품 없는 주문에 '좌측에서 제품을 선택'은 할 수 없는 일이다.
  const copy = window.FomsSaveStatus ? window.FomsSaveStatus.emptyCopy(products.length, canSave) : null;
  const titleEl = els.empty.querySelector('.dws-empty-title');
  const subEl = els.empty.querySelector('.dws-empty-sub');
  if (copy && titleEl) { titleEl.textContent = copy.title; }
  if (copy && subEl) { subEl.textContent = copy.sub; }
}

/** 탭 풍선 말 — 이름이 잘려 보여도 전체 이름이 보이고, 편집 권한이면 이름 바꾸는 법을 알려 준다. */
function tabTitle(name) {
  return canSave ? (String(name) + ' · 두 번 눌러 이름 바꾸기') : String(name);
}

export function renderTabs() {
  updateEmptyOverlay();
  syncSheetSaveUi();   // 시트 추가·전환·복제·삭제·되살리기 모두 여기를 지난다 → 캔버스 ×·저장 칩을 지금 시트로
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

/** V1 에서 V2(칸 자동 배치 화면)로 정리한 시트를 열었다 — V2 종이에는 위쪽 쪽 번호 칸이 없어(11-03 체크리스트는 둘 다 지웠다) 그 자리에 그림이 있을 수 있다.
    시트마다 한 번 알린다(설계서 2026-10-26 V2 §2 — V1 [자동 배치]가 다시 놓으면 V2 표시는 지워진다). */
const v2LaidWarned = {};

export function warnV2Laid() {
  const cs = currentSheet();
  if (UI !== 'v1' || !cs || !cs.form || !cs.form.v2_layout || v2LaidWarned[cs.id]) { return; }
  v2LaidWarned[cs.id] = true;
  toast('새 화면(V2)에서 칸으로 정리한 시트예요 — 오른쪽 위 쪽 번호 칸과 겹치면 [자동 배치]를 누르거나 새 화면에서 열어 주세요');
}

export function switchSheet(i) {
  if (i === wiz.current || i < 0 || i >= wiz.state.sheets.length) { return; }
  if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
  setAnnoMode('select');
  wiz.current = i;
  deselect();
  bindSheetHistory();   // 시트별 이력으로 교체(지우지 않는다)
  renderTabs();
  renderForm();
  rebuildAnno();
  syncProductActive();
  updateDeleteSavedBtn();
  warnV2Laid();
}

/** 새 시트 이름 — 이미 쓰는 이름이면 다음 번호로 넘긴다. 탭·전달 대기함·[저장] 알림이 시트 이름으로 말해서
    같은 이름이 둘이면 어느 시트인지 모른다(예전엔 시트를 지운 뒤 [+ 시트]를 누르면 '도면 10' 이 셋까지 생겼다).
    - want 가 비면 '도면 N' — N 은 시트 수 + 1 부터 비어 있는 번호까지 올린다.
    - want 가 있으면 그대로 쓰고, 겹치면 끝에 ' 2' · ' 3' …을 붙인다(제품 이름 끝 숫자는 치수일 수 있어 올리지 않는다).
    피하는 이름: 지금 시트들 · 전달 대기함 그림들(지운 시트 것도 남는다) · 되돌리기를 기다리는 지운 시트. 최대 50자. */
export function uniqueSheetName(want) {
  const taken = wiz.state.sheets.map(function (s) { return String(s.name == null ? '' : s.name).trim(); })
    .concat(pendingNames, sheetUndoName ? [sheetUndoName] : []);
  const used = function (nm) { return taken.indexOf(nm) >= 0; };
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

export function addSheet() {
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

/**
 * 시트 i 를 깊은 복제해 바로 뒤에 삽입·전환한다.
 * - attachment_id 삭제: 복제본 저장이 원본 도면 탭 첨부를 교체하는 사고를 차단(핵심).
 * - product_index 삭제: 제품 매핑 혼동 방지.
 * - 객체 id 재발급: state 내 id 중복 방지.
 * @param {number} i 복제할 시트 인덱스
 */
export function duplicateSheet(i) {
  if (!canSave) { return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  const src = wiz.state.sheets[i];
  if (!src) { return; }
  const copy = JSON.parse(JSON.stringify(src));
  copy.id = rid('s-');
  copy.name = uniqueSheetName(String(src.name || '도면').slice(0, 47) + ' 복사');   // ' 복사'(3자) 포함 최대 50자 · 두 번째부터 ' 복사 2'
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

/** 시트 이름 바꾸기 — 탭 자리에서 바로 고친다(Enter 저장 · Esc 취소 · 다른 곳을 누르면 저장).
    탭(<button>) 안에 입력 칸을 넣으면 브라우저마다 Space·클릭이 단추로 새서, 탭을 잠깐 숨기고 그 앞에 칸을 띄운다.
    끝나면 탭을 다시 그리지 않고 글자만 바꾼다 — 다른 탭을 눌러 끝낸 경우 그 클릭이 사라지지 않게. */
function renameSheet(i, tabEl) {
  const sheet = wiz.state.sheets[i];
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
  function finish(keep) {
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
    const composing = e.isComposing || e.keyCode === 229;   // 한글 조합 중(마지막 글자가 아직 안 붙었다)
    if (e.key === 'Enter' && !composing) { e.preventDefault(); finish(true); }
    else if (e.key === 'Escape' && !composing) { e.preventDefault(); finish(false); }
    if (!e.ctrlKey && !e.metaKey) { e.stopPropagation(); }   // 도구 단축키로 새지 않게(Ctrl+S 저장은 지나간다)
  });
  // 한글 조합 중 Enter 는 keydown 이 'Process'(229)로 와서 위에서 못 잡는다 → 손을 뗄 때 마무리(이미 끝났으면 무시).
  input.addEventListener('keyup', function (e) { if (e.key === 'Enter') { finish(true); } });
  input.addEventListener('blur', function () { finish(true); });
  tabEl.parentNode.insertBefore(input, tabEl);
  tabEl.hidden = true;
  tabEl.classList.add('dws-sheet-renaming');   // 탭에 display 규칙이 생겨도 숨김이 지켜지게(wizard.css)
  input.focus();
  input.select();
}

export function sheetIndexById(id) {
  for (let i = 0; i < wiz.state.sheets.length; i += 1) { if (wiz.state.sheets[i].id === id) { return i; } }
  return -1;
}
