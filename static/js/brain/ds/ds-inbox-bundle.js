/**
 * 새 승인 대기 화면 — 묶음 · 결정 기록 카드 줄(설계 글 docs/specs/2026-11-29-brain-cq-ruler_SPEC.md 6절 끝 줄).
 *
 * 합치기 카드와 같은 상자 안에 글 줄만 그린다(새 칩 · 요약 상자 없음): 그날 말씀(결정 기록만) → 이을 것 → 못 잇는 것 — 까닭(있을
 * 때만). 승인의 뜻 한 줄은 카드 머리 아래(prop.meaning — 서버 bundle_view.py). 재료는 서버 prop.bundle.
 * FOMS_DS_INBOX_BUNDLE = { block(prop) } — 묶음 · 결정 기록 카드가 아니면 null. ds-inbox-card.js 가 ② 문장 칸 자리에 부른다.
 * 글은 textContent 만(dom.el) · 인라인 스타일 없음.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  if (!dom) return;
  var el = dom.el;

  /** 제목 한 줄 + 글 줄들(줄이 없으면 아무것도 넣지 않는다). */
  function section(box, title, lines, cls) {
    var rows = (lines || []).filter(function (line) { return line; });
    if (!rows.length) return;
    box.appendChild(el('span', { cls: 'f-h6', text: title }));
    rows.forEach(function (line) { box.appendChild(el('p', { cls: cls || 'f-small', text: line })); });
  }

  function block(prop) {
    var bundle = prop && prop.bundle;
    if (!bundle) return null;
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-bundle': '1' } });
    section(box, '결정 내용', [bundle.said || ''], 'f-quote');
    section(box, '연결할 항목', bundle.links);
    section(box, '연결할 수 없는 항목과 이유', bundle.held);
    if (!(bundle.links || []).length) box.appendChild(el('p', { cls: 'f-help', text: '지금은 연결할 지식이 없습니다.' }));
    return box;
  }

  window.FOMS_DS_INBOX_BUNDLE = { block: block };
})();
