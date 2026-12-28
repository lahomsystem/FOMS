/**
 * 새 승인 대기 화면 — 합치기 카드 줄(설계 글 docs/specs/2026-11-29-brain-merge-card_SPEC.md 3절).
 *
 * 있는 카드 상자 안에 글 줄만 그린다(새 칩 · 요약 상자 없음): 남길 글 → 은퇴할 지식(한 줄에 하나 — 이름 + 지금 글) →
 * 옮겨 갈 연결 → 빼는 연결 · 옮기지 못한 연결(있을 때만) → 칸이 모자라 넣지 못한 다른 이름 수(있을 때만).
 * 더하는 다른 이름은 '바뀌는 칸'(자세히 보기)에 이미 나와 따로 줄을 두지 않는다. 재료는 서버 prop.merge(merge_view.py).
 * FOMS_DS_INBOX_MERGE = { block(prop) } — 합치기 카드가 아니면 null. ds-inbox-card.js 가 ② 문장 칸 자리에 부른다.
 * 글은 textContent 만(dom.el) · 인라인 스타일 없음.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  if (!dom) return;
  var el = dom.el;
  /** 연결 묶음 — [재료 칸, 줄 제목]. */
  var LINK_PARTS = [['moves', '남길 지식으로 옮길 연결'], ['drops', '남길 지식에 이미 있어서 해제할 연결'],
                    ['stays', '옮기지 못해 사용이 끝난 지식에 그대로 두는 연결']];

  /** 제목 한 줄 + 글 줄들(줄이 없으면 아무것도 넣지 않는다). */
  function section(box, title, lines, cls) {
    var rows = (lines || []).filter(function (line) { return line; });
    if (!rows.length) return;
    box.appendChild(el('span', { cls: 'f-h6', text: title }));
    rows.forEach(function (line) { box.appendChild(el('p', { cls: cls || 'f-small', text: line })); });
  }

  function retireLine(item) {
    return (item.title || '') + ': ' + (item.text || '(내용 없음)');
  }

  function block(prop) {
    var merge = prop && prop.merge;
    if (!merge) return null;
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-merge': '1' } });
    section(box, '남길 내용', [merge.keep_text || prop.sentence || ''], 'f-quote');
    section(box, '사용 중지할 지식', (merge.retire || []).map(retireLine));
    LINK_PARTS.forEach(function (part) { section(box, part[1], merge[part[0]]); });
    var over = Number(merge.overflow) || 0;
    if (over > 0) box.appendChild(el('p', { cls: 'f-help', text: '다른 이름 ' + over + '개는 등록할 수 있는 개수를 넘어 등록하지 못했습니다.' }));
    return box;
  }

  window.FOMS_DS_INBOX_MERGE = { block: block };
})();
