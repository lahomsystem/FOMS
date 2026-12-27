/** 고른 것을 잠그기 · 뒤집기 · 지우기 · 차례 바꾸기. */
import { moveObjectBy } from './align';
import { markDirty } from './backup';
import { emitCopiesAdded, freshCopy } from './clipboard';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { isStrokeType, rid } from './rules';
import { applySelection, deselect, rebuildAnno, reselect, selectedObjects } from './selection';
import { updateSelectedShape } from './shape-draw';
import { wiz } from './state';
import { updateSelectedText } from './text-edit';
import { toast } from './toast';
import type { SheetObject } from './types';

/* ---- 잠그기 · 뒤집기 · 색 가져오기 ---- */
export function isLockedNode(n: Konva.Node | null | undefined): boolean { return !!(n && n.getAttr('annoLocked')); }

/** 고른 것이 모두 잠겨 있으면 풀고, 하나라도 풀려 있으면 모두 잠근다. */
export function toggleLockSelected(): void {
  if (!canSave) { return; }
  const objs = selectedObjects();
  if (!objs.length) { toast('잠글 객체를 먼저 선택하세요.', undefined); return; }
  const unlock = objs.every(function (o) { return o.locked; });
  recordUndo();
  objs.forEach(function (o) { if (unlock) { delete o.locked; } else { o.locked = true; } });
  markDirty();
  reselect(wiz.selectedIds.slice());
  toast(unlock ? '잠금을 해제했습니다.' : '잠갔습니다. 이동·변형·삭제가 막힙니다 (Ctrl+L 로 해제).', undefined);
}

/** 지금 시트의 잠긴 것을 모두 푼다(Ctrl+Shift+L · Ctrl+Alt+L). */
export function unlockAllOnSheet(): void {
  const cs = currentSheet();
  if (!canSave || !cs) { return; }
  const locked = (cs.objects || []).filter(function (o) { return o.locked; });
  if (!locked.length) { toast('잠긴 객체가 없습니다.', undefined); return; }
  recordUndo();
  locked.forEach(function (o) { delete o.locked; });
  markDirty();
  reselect(wiz.selectedIds.slice());
  toast('잠긴 객체 ' + locked.length + '개를 모두 풀었습니다.', undefined);
}

/** 고른 그림을 좌우(flipX)나 상하(flipY)로 뒤집는다. 자리와 크기는 그대로다. */
export function flipSelectedImage(axis: 'flipX' | 'flipY'): void {
  const o = findObj(wiz.selected);
  if (!canSave || !o || o.type !== 'image') { return; }
  if (o.locked) { toast('잠긴 객체는 뒤집을 수 없습니다.', undefined); return; }
  recordUndo();
  if (o[axis]) { delete o[axis]; } else { o[axis] = true; }
  markDirty();
  reselect([o.id]);
}

/** 색 가져오기를 켰는지. 켠 뒤에 누른 것의 색을 고른 글이나 도형에 입힌다. */
export let eyedropArmed = false;

function setEyedropUi(on: boolean): void {
  eyedropArmed = on;
  if (els.anno) { els.anno.classList.toggle('dws-eyedrop-armed', on); }
  els.mtEyedropBtns.forEach(function (b) { b.classList.toggle('dws-active', on); });
}

export function armEyedrop(): void {
  const o = findObj(wiz.selected);
  if (!canSave || !o || !(o.type === 'text' || isStrokeType(o.type))) { return; }
  setEyedropUi(true);
  toast('색을 가져올 객체를 클릭하세요 (Esc 취소).', undefined);
}

export function cancelEyedrop(): void { if (eyedropArmed) { setEyedropUi(false); toast('스포이트를 취소했습니다.', undefined); } }

function objColorOf(o: SheetObject | null): string | null {
  if (!o) { return null; }
  if (o.type === 'text') { return (o.runs && o.runs.length) ? o.runs[0]!.c : o.color; }
  return o.type === 'image' ? null : o.stroke;
}

/** 누른 것의 색을 고른 것에 입힌다. */
export function pickEyedropColor(sourceId: string | undefined): void {
  const target = findObj(wiz.selected);
  const color = objColorOf(findObj(sourceId));
  setEyedropUi(false);
  if (!target) { return; }
  if (!color) { toast('이 객체에는 가져올 색이 없습니다.', undefined); return; }
  if (target.locked) { toast('잠긴 객체에는 색을 적용할 수 없습니다.', undefined); return; }
  if (target.type === 'text') { updateSelectedText({ color: color }); }
  else if (isStrokeType(target.type)) { updateSelectedShape({ stroke: color }); }
  toast('색을 가져왔습니다: ' + color, undefined);
}

/* ---- 지우기 · 베끼기 · 차례 바꾸기 ---- */
/** 시트에서만 뺀다. 그림 판은 다시 그려야 한다. */
export function spliceObject(id: string): void {
  const objs = currentSheet()!.objects;
  const i = objs.findIndex(function (o) { return o.id === id; });
  if (i >= 0) { objs.splice(i, 1); }
}

export function removeObject(id: string): void { spliceObject(id); rebuildAnno(); }

/** 고른 것을 지운다. 잠긴 것은 남긴다. 되돌리기 한 번에 모두 돌아온다.
    자동 배치 중이면 알림(removed)을 받은 쪽이 남은 그림을 다시 놓는다. */
export function deleteSelected(): void {
  if (!canSave || !wiz.selectedIds.length) { return; }
  const ids = wiz.selectedIds.filter(function (id) { const o = findObj(id); return !(o && o.locked); });
  if (!ids.length) { toast('잠긴 객체는 삭제할 수 없습니다. Ctrl+L 로 잠금을 해제하세요.', undefined); return; }
  const images = ids.filter(function (id) { const o = findObj(id); return !!(o && o.type === 'image'); }).length;
  recordUndo();
  deselect();
  ids.forEach(spliceObject);
  rebuildAnno();
  markDirty();
  emitCore('removed', { ids: ids, images: images });
}

/** 고른 것을 10px 옆에 베끼고 베낀 것을 고른다(Ctrl+J). 한 시트에 200개까지만 둔다. */
export function duplicateSelectedInPlace(): void {
  const cs = currentSheet();
  if (!cs || !wiz.selectedIds.length) { return; }
  const objs = cs.objects || (cs.objects = []);
  const src = selectedObjects();
  if (!src.length) { return; }
  if (objs.length + src.length > 200) { toast('한 시트의 객체가 200개를 넘어 복제할 수 없습니다.', undefined); return; }
  recordUndo();
  const ids: string[] = [];
  src.forEach(function (s) {
    const o = freshCopy(JSON.parse(JSON.stringify(s)));
    o.id = rid('o-');
    delete o.locked;   // 베낀 것은 잠그지 않는다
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

export type LayerMove = 'up' | 'down' | 'front' | 'back';

/** 고른 것(`picked`)을 바로 옆의 `to` 자리와 바꾼다. 옆도 고른 것이면 그대로 둔다. */
function swapUnlessPicked(objs: SheetObject[], picked: Set<string>, at: number, to: number): void {
  const one = objs[at]!, other = objs[to]!;
  if (picked.has(one.id) && !picked.has(other.id)) { objs[at] = other; objs[to] = one; }
}

/** 차례를 바꾼 새 목록. 뒤에 있는 것일수록 위에 그린다. */
function movedLayers(objs: SheetObject[], picked: Set<string>, dir: LayerMove): SheetObject[] {
  const next = objs.slice();
  if (dir === 'front' || dir === 'back') {
    const chosen = next.filter(function (o) { return picked.has(o.id); });
    const rest = next.filter(function (o) { return !picked.has(o.id); });
    return dir === 'front' ? rest.concat(chosen) : chosen.concat(rest);
  }
  if (dir === 'up') { for (let i = next.length - 2; i >= 0; i--) { swapUnlessPicked(next, picked, i, i + 1); } }
  else { for (let i = 1; i < next.length; i++) { swapUnlessPicked(next, picked, i, i - 1); } }
  return next;
}

/** 고른 것을 한 층 위(up) · 한 층 아래(down) · 맨 위(front) · 맨 아래(back)로 옮긴다. */
export function reorderSelected(dir: LayerMove): void {
  const cs = currentSheet();
  if (!cs || !wiz.selectedIds.length) { return; }
  const objs = cs.objects || [];
  const next = movedLayers(objs, new Set(wiz.selectedIds), dir);
  if (next.every(function (o, i) { return o === objs[i]; })) { return; }
  recordUndo();
  cs.objects = next;
  markDirty();
  rebuildAnno();
}
