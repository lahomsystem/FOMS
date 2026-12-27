// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 마법사 안의 사건을 다른 조각에 알리기. */

export const coreHandlers = {}; // V2 화면 연결 사건 → [처리 함수] (emitCore)

/* ========================================================================
 * [8] V2 화면 연결 — 설계서 docs/plans/2026-10-26-drawing-wizard-v2-spec.md
 * V2 모듈(v2-*.js)은 이 창구(window.FomsWizardCore)로만 마법사 상태를 읽고 바꾼다. V1 화면은 아무도 듣지 않는다.
 * 사건: ready · loaded · sheet(탭을 다시 그림) · render(객체를 다시 그림) · change(markDirty) · added(그림 한 장 놓음 · 붙여넣기 ·
 *       복제 사본) · removed(선택을 지움 — { ids, images }) · trimmed(여백 자르기) · labels(그림 종류가 바뀜)
 *       · batch(같이 올린 묶음이 끝남) · arrange([자동 배치] — V2 가 받는다) · moved(그림을 끌거나 크기를 바꾸거나 돌리기를 마침 — { ids })
 * ====================================================================== */
export function emitCore(name, data) {
  const list = coreHandlers[name];
  if (!list) { return; }
  list.slice().forEach(function (fn) {
    try { fn(data); } catch (e) { console.warn('[dws] core ' + name, e); }
  });
}
