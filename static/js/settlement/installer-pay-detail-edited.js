/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 창 줄마다 "누가 · 언제 · 무엇을 고쳤는지" 작은 회색 글 한 줄(사장님 12-19
 * "주문건에 대해 회계팀이 수정을 하면 누가 수정을 했는지 건별로 표기 필요").
 *
 * 서버가 줄마다 붙인 기록 {reason, created_by, created_at('YYYY-MM-DD HH:MM')} 를 읽는다 — 품목 줄 override_record ·
 * worker_pick_record · category_pick_record, AS 줄 record, 뺀 품목 record, 날 fill_override_record · freight_override_record.
 * 새 칩 · 요약 상자는 만들지 않고 글 한 줄과 까닭 한 줄만 쓴다. 이름이 비어 있으면 이름 없이 날짜 · 시각만 보인다.
 *
 * P.editedNote([{ rec: 기록, what: '시공비 고침' }, ...]) → 글 덩어리(span) 또는 null(보일 기록이 없을 때).
 *   기록이 여럿이면 만든 시각 순으로 줄을 나눈다. 고친 까닭은 바로 아래 줄에 글로 보인다.
 * P.lineEditVerb(줄) → 품목 줄 직접 고침 글('시공비 고침' · '자수 고침').
 * 쓰는 곳: installer-pay-detail-cells.js(고친 금액 밑) · -picks.js(정한 시공자 · 분류, 뺀 품목) · -as.js(AS 확정).
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el;

  /** '2026-12-19 14:03' → '12/19 14:03'(시각이 없으면 '12/19'). 읽지 못하면 빈 글. */
  function when(at) {
    var m = /^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?/.exec(String(at || ''));
    return m ? P.shortDay(m[1]) + (m[2] ? ' ' + m[2] : '') : '';
  }

  /** 한 줄 글 — '김회계 · 12/19 14:03 시공비 고침'. 이름이 없으면 '12/19 14:03 시공비 고침'. 이름도 시각도 없으면 빈 글. */
  function noteText(rec, what) {
    var who = String((rec && rec.created_by) || '').trim(), at = when(rec && rec.created_at);
    if (!who && !at) return '';
    return (who ? who + ' · ' : '') + (at ? at + ' ' : '') + (what || '고침');
  }

  P.editedNote = function (items) {
    var rows = (items || []).filter(function (x) { return x && x.rec && noteText(x.rec, x.what); })
      .sort(function (a, b) { return String(a.rec.created_at || '') < String(b.rec.created_at || '') ? -1 : String(a.rec.created_at || '') > String(b.rec.created_at || '') ? 1 : 0; });
    if (!rows.length) return null;
    var box = el('span', 's-ipp-edited');
    rows.forEach(function (x) {
      box.appendChild(el('span', 's-ipp-edited-row', noteText(x.rec, x.what)));
      if (x.rec.reason) box.appendChild(el('span', 's-ipp-edited-why', '까닭: ' + x.rec.reason));
    });
    return box;
  };

  P.lineEditVerb = function (l) { return l && l.units_overridden && l.override_mode !== 'AMOUNT' ? '자수 고침' : '시공비 고침'; };

  P.detailEdited = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
