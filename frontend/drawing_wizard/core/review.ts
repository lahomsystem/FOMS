// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장한 뒤 보여 주는 검수 메모. */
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
import { switchSheet, sheetIndexById } from './tabs';

/**
 * 상태를 서버에 저장한다. Promise<boolean> 반환(true = 상태 PUT 성공).
 * @param {Object} [opts]
 * @param {boolean} [opts.auto] 자동 저장(주기 타이머)일 때 true. 이 경우
 *   (a) PNG 도면 탭 갱신 생략(수동 저장 전용), (b) 409 시 confirm 대신 1회성 경고
 *   토스트 + dirty 유지, (c) 성공 토스트 없음(저장 버튼 dirty 해제로 충분).
 * @returns {Promise<boolean>}
 */
/* AI 도면팀원 검수 메모(설계서 2026-10-27 A1 · review-memo.js 규칙 · review-card.js 카드) — [저장] · [일괄 저장] 때
   시트를 읽어 확실한 것만 메모한다(시트 그림은 안 고친다). 지금 시트는 화면 노드로 테두리를 재고, 다른 시트는
   돌리지 않은 그림만 저장 값으로 잰다. 메모 계산이 터져도 저장은 그대로 간다. */
function reviewCtx(live) {
  return { unsure: PART_LABELS[PART_LABELS.length - 1], border: PART_BORDER, minText: 8, bom: window.FomsBomCalc || null,
    textOf: function (o) { return partTextOf(o); },
    rectOf: function (o) {
      if (live) { return partObjRect(o); }
      return normalizeRotation(o.rotation) ? null : { x: o.x, y: o.y, w: o.w, h: o.h };
    } };
}

/** 시트들의 메모 → 카드 묶음. 보인 메모 key 를 sheet.review 에 적는다(저장 본문을 만들기 전에 부른다). */
export function reviewSheets(sheets) {
  const M = window.FomsReviewMemo, cs = currentSheet(), groups = [];
  if (!M || !canSave) { return groups; }
  (sheets || []).forEach(function (s) {
    if (!s) { return; }
    try {
      const memos = M.check(s, reviewCtx(s === cs)), review = M.note(s, memos);
      if (review) { s.review = review; } else { delete s.review; }
      if (memos.length) { groups.push({ sheetId: s.id, sheetName: s.name, memos: memos }); }
    } catch (e) { console.warn('[dws] review', e); }
  });
  return groups;
}

export function showReview(groups) {
  const K = window.FomsReviewCard;
  if (!K || !groups) { return; }
  if (groups.length) { K.show(groups, { look: reviewLook, off: reviewOff }); } else { K.hide(); }
}

/** [보기] — 그 시트로 가서 머리칸이면 그 칸, 자재표면 계산 칸, 그림이면 그 그림들을 고른다. */
function reviewLook(sheetId, memo) {
  const i = sheetIndexById(sheetId);
  if (i < 0 || !memo) { return; }
  if (i !== wiz.current) { switchSheet(i); }
  if (memo.field && els.form) {
    const cell = els.form.querySelector('[data-dws-form-key="' + memo.field + '"]');
    if (cell && cell.focus) { cell.focus(); }
    return;
  }
  if (memo.rule === 'bom') {
    const calc = document.getElementById('dws-calc');   // 자재표 계산 칸(initBomPanel) — 닫혀 있을 때만 연다
    if (window.FomsBomPanel && calc && calc.hidden) { window.FomsBomPanel.toggle(); }
    return;
  }
  wiz.selectedIds = (memo.ids || []).filter(function (id) { return !!nodeById[id]; });
  if (wiz.selectedIds.length) { applySelection(); } else { deselect(); }
}

/** [끄기] — 그 시트에서 그 메모를 다시 띄우지 않는다(다음 자동 저장 때 같이 나간다). */
function reviewOff(sheetId, memo) {
  const i = sheetIndexById(sheetId), M = window.FomsReviewMemo;
  if (i < 0 || !M || !canSave) { return; }
  const s = wiz.state.sheets[i], review = M.off(s, memo);
  if (review) { s.review = review; }
  markDirty();
}
