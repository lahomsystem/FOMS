// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 고른 것을 잠그기 · 뒤집기 · 지우기 · 차례 바꾸기. */
import { moveObjectBy } from './align';
import { markDirty } from './backup';
import { emitCopiesAdded, freshCopy } from './clipboard';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { isStrokeType, rid } from './rules';
import { applySelection, deselect, rebuildAnno, reselect } from './selection';
import { updateSelectedShape } from './shape-draw';
import { wiz } from './state';
import { updateSelectedText } from './text-edit';
import { toast } from './toast';

/* ---- 잠금 / 뒤집기 / 스포이트 ------------------------------------------- */
export function isLockedNode(n) { return !!(n && n.getAttr('annoLocked')); }

/** 선택 잠금 토글: 전부 잠겨 있으면 해제, 하나라도 풀려 있으면 전부 잠금. */
export function toggleLockSelected() {
  if (!canSave) { return; }
  const objs = wiz.selectedIds.map(findObj).filter(Boolean);
  if (!objs.length) { toast('잠글 객체를 먼저 선택하세요.'); return; }
  const unlock = objs.every(function (o) { return o.locked; });
  recordUndo();
  objs.forEach(function (o) { if (unlock) { delete o.locked; } else { o.locked = true; } });
  markDirty();
  reselect(wiz.selectedIds.slice());
  toast(unlock ? '잠금을 해제했습니다.' : '잠갔습니다. 이동·변형·삭제가 막힙니다 (Ctrl+L 로 해제).');
}

/** 현재 시트의 잠긴 객체 전부 잠금 해제(Ctrl+Shift+L / Ctrl+Alt+L). */
export function unlockAllOnSheet() {
  if (!canSave || !currentSheet()) { return; }
  const locked = (currentSheet().objects || []).filter(function (o) { return o.locked; });
  if (!locked.length) { toast('잠긴 객체가 없습니다.'); return; }
  recordUndo();
  locked.forEach(function (o) { delete o.locked; });
  markDirty();
  reselect(wiz.selectedIds.slice());
  toast('잠긴 객체 ' + locked.length + '개를 모두 풀었습니다.');
}

/** 이미지 좌우(flipX)/상하(flipY) 뒤집기 — 위치·크기는 그대로, 실행 취소 가능. */
function flipSelectedImage(axis) {
  const o = findObj(wiz.selected);
  if (!canSave || !o || o.type !== 'image') { return; }
  if (o.locked) { toast('잠긴 객체는 뒤집을 수 없습니다.'); return; }
  recordUndo();
  if (o[axis]) { delete o[axis]; } else { o[axis] = true; }
  markDirty();
  reselect([o.id]);
}

/* 스포이트: 텍스트/도형 선택 후 버튼 → 다음에 클릭한 객체의 색(글자색/선색)을 선택 객체에 적용. */
export let eyedropArmed = false;

function setEyedropUi(on) {
  eyedropArmed = on;
  if (els.anno) { els.anno.classList.toggle('dws-eyedrop-armed', on); }
  els.mtEyedropBtns.forEach(function (b) { b.classList.toggle('dws-active', on); });
}

function armEyedrop() {
  const o = findObj(wiz.selected);
  if (!canSave || !o || !(o.type === 'text' || isStrokeType(o.type))) { return; }
  setEyedropUi(true);
  toast('색을 가져올 객체를 클릭하세요 (Esc 취소).');
}

export function cancelEyedrop() { if (eyedropArmed) { setEyedropUi(false); toast('스포이트를 취소했습니다.'); } }

function objColorOf(o) {
  if (!o) { return null; }
  if (o.type === 'text') { return (o.runs && o.runs.length) ? o.runs[0].c : o.color; }
  if (isStrokeType(o.type)) { return o.stroke; }
  return null;
}

export function pickEyedropColor(sourceId) {
  const target = findObj(wiz.selected);
  const color = objColorOf(findObj(sourceId));
  setEyedropUi(false);
  if (!target) { return; }
  if (!color) { toast('이 객체에는 가져올 색이 없습니다.'); return; }
  if (target.locked) { toast('잠긴 객체에는 색을 적용할 수 없습니다.'); return; }
  // 견본(data-color / data-shape-color) 클릭과 같은 적용 경로를 쓴다.
  if (target.type === 'text') { updateSelectedText({ color: color }); }
  else if (isStrokeType(target.type)) { updateSelectedShape({ stroke: color }); }
  toast('색을 가져왔습니다: ' + color);
}

/* ---- 삭제 / 이동 -------------------------------------------------------- */
export function spliceObject(id) {
  let objs = currentSheet().objects, i = -1;
  objs.some(function (o, idx) { if (o.id === id) { i = idx; return true; } return false; });
  if (i >= 0) { objs.splice(i, 1); }
}

export function removeObject(id) { spliceObject(id); rebuildAnno(); }

/** 선택 전체 삭제(단일·다중 공용) — recordUndo 1회로 묶고 rebuild 1회.
    V2: removed 사건 → 자동 배치 모드면 남은 그림을 다시 놓는다(v2-shell.js — 되돌리기는 여기서 남긴 한 번에 함께). */
export function deleteSelected() {
  if (!canSave || !wiz.selectedIds.length) { return; }
  const ids = wiz.selectedIds.filter(function (id) { const o = findObj(id); return !(o && o.locked); });
  if (!ids.length) { toast('잠긴 객체는 삭제할 수 없습니다. Ctrl+L 로 잠금을 해제하세요.'); return; }
  const images = ids.filter(function (id) { const o = findObj(id); return !!(o && o.type === 'image'); }).length;
  recordUndo();
  deselect();
  ids.forEach(spliceObject);
  rebuildAnno();
  markDirty();
  emitCore('removed', { ids: ids, images: images });
}

/** Ctrl+J: 선택 객체를 제자리(10px 어긋나게) 복제하고 복제본을 선택. 200개 상한 지킴. */
export function duplicateSelectedInPlace() {
  const cs = currentSheet();
  if (!cs || !wiz.selectedIds.length) { return; }
  const objs = cs.objects || (cs.objects = []);
  const src = wiz.selectedIds.map(findObj).filter(Boolean);
  if (!src.length) { return; }
  if (objs.length + src.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.'); return; }
  recordUndo();
  const ids = [];
  src.forEach(function (s) {
    const o = freshCopy(JSON.parse(JSON.stringify(s)));
    o.id = rid('o-');
    delete o.locked;   // 복제본은 잠금 없이 시작
    moveObjectBy(o, 10, 10);
    objs.push(o);
    ids.push(o.id);
  });
  markDirty();
  rebuildAnno();
  wiz.selectedIds = ids;
  applySelection();
  emitCopiesAdded(ids);
}

/** Ctrl+]/[ 계열: 시트 objects 배열 순서(=그리는 순서)를 바꿔 층을 옮기고 선택 유지.
    dir: 'up' 한 층 앞 · 'down' 한 층 뒤 · 'front' 맨 앞 · 'back' 맨 뒤. */
export function reorderSelected(dir) {
  const cs = currentSheet();
  if (!cs || !wiz.selectedIds.length) { return; }
  const objs = cs.objects || [];
  const sel = {};
  wiz.selectedIds.forEach(function (id) { sel[id] = true; });
  let next = objs.slice();
  let i, t;
  if (dir === 'front' || dir === 'back') {
    const picked = next.filter(function (o) { return sel[o.id]; });
    const rest = next.filter(function (o) { return !sel[o.id]; });
    next = dir === 'front' ? rest.concat(picked) : picked.concat(rest);
  } else if (dir === 'up') {
    for (i = next.length - 2; i >= 0; i--) {
      if (sel[next[i].id] && !sel[next[i + 1].id]) { t = next[i]; next[i] = next[i + 1]; next[i + 1] = t; }
    }
  } else {
    for (i = 1; i < next.length; i++) {
      if (sel[next[i].id] && !sel[next[i - 1].id]) { t = next[i]; next[i] = next[i - 1]; next[i - 1] = t; }
    }
  }
  let changed = false;
  for (i = 0; i < next.length; i++) { if (next[i] !== objs[i]) { changed = true; break; } }
  if (!changed) { return; }
  recordUndo();
  cs.objects = next;
  markDirty();
  rebuildAnno();   // rebuildAnno 가 selectedIds 를 복원한다
}
