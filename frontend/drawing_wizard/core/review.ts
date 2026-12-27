/** 저장한 뒤 보여 주는 검수 메모. */
import { compare, parseBom } from '../bom/compare';
import { toggle as toggleCalc } from '../bom/panel';
import { hide, show, type ReviewGroup } from '../review/card';
import { check, note, off as offMemo, type ReviewContext, type ReviewMemo } from '../review/memo';
import { markDirty } from './backup';
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { PART_BORDER, partObjRect } from './part-arrange';
import { partTextOf } from './part-memory';
import { normalizeRotation } from './rules';
import { PART_LABELS } from './saved-shape';
import { applySelection, deselect, nodeById } from './selection';
import { wiz } from './state';
import { sheetIndexById, switchSheet } from './tabs';
import type { Sheet } from './types';

/** 시트를 살필 때 쓰는 잣대. 보고 있는 시트(`live`)는 화면에 그린 것으로 테두리를 재고, 다른 시트는 그려져 있지 않아
    저장된 값으로 잰다. 돌린 그림은 저장된 값만으로 테두리를 알 수 없어 재지 않는다. */
function reviewCtx(live: boolean): ReviewContext {
  return { unsure: PART_LABELS[PART_LABELS.length - 1], border: PART_BORDER, minText: 8, bom: { parseBom, compare },
    textOf: function (o) { return partTextOf(o, undefined); },
    rectOf: function (o) {
      if (live) { return partObjRect(o); }
      return normalizeRotation(o.rotation) ? null : { x: o.x, y: o.y, w: o.w, h: o.h };
    } };
}

/** 시트마다 메모를 모은다. 보인 메모의 이름을 시트에 적으므로 저장할 본문을 만들기 전에 부른다.
    그림은 고치지 않고, 살피다 넘어져도 저장은 그대로 나간다. */
export function reviewSheets(sheets: (Sheet | null | undefined)[] | null | undefined): ReviewGroup[] {
  const cs = currentSheet(), groups: ReviewGroup[] = [];
  if (!canSave) { return groups; }
  (sheets || []).forEach(function (s) {
    if (!s) { return; }
    try {
      const memos = check(s, reviewCtx(s === cs)), review = note(s, memos);
      if (review) { s.review = review; } else { delete s.review; }
      if (memos.length) { groups.push({ sheetId: s.id, sheetName: s.name, memos: memos }); }
    } catch (e) { console.warn('[dws] review', e); }
  });
  return groups;
}

export function showReview(groups: ReviewGroup[] | null | undefined): void {
  if (!groups) { return; }
  if (groups.length) { show(groups, { look: reviewLook, off: reviewOff }); } else { hide(); }
}

/** [보기]를 누르면 그 시트로 가서 메모가 말하는 것을 보여 준다. */
function reviewLook(sheetId: string, memo: ReviewMemo): void {
  const i = sheetIndexById(sheetId);
  if (i < 0 || !memo) { return; }
  if (i !== wiz.current) { switchSheet(i); }
  if (memo.field && els.form) { focusField(memo.field); return; }
  if (memo.rule === 'bom') { openCalc(); return; }
  wiz.selectedIds = (memo.ids || []).filter(function (id) { return !!nodeById[id]; });
  if (wiz.selectedIds.length) { applySelection(); } else { deselect(); }
}

function focusField(field: string): void {
  const cell = els.form.querySelector<HTMLElement>('[data-dws-form-key="' + field + '"]');
  if (cell && cell.focus) { cell.focus(); }
}

/** 자재표 계산 칸이 닫혀 있으면 연다. */
function openCalc(): void {
  const calc = document.getElementById('dws-calc');
  if (calc && calc.hidden) { toggleCalc(); }
}

/** [끄기]를 누르면 그 시트에서 그 메모를 다시 띄우지 않는다. 다음에 저장할 때 함께 나간다. */
function reviewOff(sheetId: string, memo: ReviewMemo): void {
  const s = wiz.state.sheets[sheetIndexById(sheetId)];
  if (!s || !canSave) { return; }
  const review = offMemo(s, memo);
  if (review) { s.review = review; }
  markDirty();
}
