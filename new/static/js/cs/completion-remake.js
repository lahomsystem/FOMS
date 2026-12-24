/**
 * 완료 탭 — 재시공 칸(사장님 2026-12-21 "AS, 재시공 등 완전 완료가 아닌 건 별도 탭으로 나눠 줘").
 * 서버가 재시공이 열린 집을 줄마다 ``remake``({status, label, items_text, visit_date, visit_label})로 실어 준다.
 * 시공 기사 · 영업은 [재시공] 탭과 첫 탭([오늘] · [이번 주]) 아래에, 관리자 폰은 AS 묶음 위에, PC 는 오른쪽 칸 [재시공] 단추로 보인다.
 * completion-cards.js 다음, completion-feed.js 앞에 실린다(feed 가 ns.remakeList · ns.remakeHtml 을 부른다).
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};

  var chip = ns.remakeChip = function (o) { return '<span class="foms-cmp-chip is-remake">재시공 · ' + ns.esc(o.remake.label) + '</span>'; };
  var when = ns.remakeWhen = function (o) { return o.remake.visit_label ? o.remake.visit_label + ' 재방문' : '재방문 날짜 미정'; };

  /** 재시공이 열린 집 — 재방문 날이 빠른 순서, 날짜 없는 집은 뒤로. */
  ns.remakeList = function () {
    var rows = ((ns.state && ns.state.orders) || []).filter(function (o) { return !!o.remake; });
    return rows.sort(function (a, b) {
      var da = a.remake.visit_date || '9999';
      var db = b.remake.visit_date || '9999';
      return da.localeCompare(db) || b.id - a.id;
    });
  };

  /** 폰 카드(시공 기사 · 영업) — AS 카드와 같은 꼴, 누르면 시공 사진 보기 창. */
  function card(o) {
    var worker = ns.firstWorker ? ns.firstWorker(o) : '';
    var parts = [o.remake.items_text, worker ? '시공 기사 ' + worker : ''].filter(Boolean);
    return '<article class="foms-cmp-card is-remake is-tight" data-order-id="' + o.id + '" data-cmp-view="' + o.id + '" data-kind="construction" data-index="0">' +
      '<div class="foms-cmp-card__top"><span class="foms-cmp-card__when">' + ns.esc(when(o)) + '</span>' + chip(o) +
      '<span class="foms-cmp-card__no">#' + o.id + '</span></div>' +
      '<strong class="foms-cmp-card__name">' + ns.esc(o.customer_name) + '</strong>' +
      (o.address ? '<div class="foms-cmp-card__sub">' + ns.esc(o.address) + '</div>' : '') +
      (parts.length ? '<div class="foms-cmp-card__sub foms-cmp-card__sub--flat">' + ns.esc(parts.join(' · ')) + '</div>' : '') +
      '</article>';
  }

  /** 관리자 한 줄 — AS 줄과 같은 꼴. */
  function bossRow(o) {
    var sub = [when(o), ns.firstWorker(o), o.remake.items_text].filter(Boolean).join(' · ');
    return ns.bossRow(o, sub, chip(o), 'construction');
  }

  function empty() { return '<p class="foms-cmp-empty">진행 중인 재시공이 없습니다</p>'; }

  /** 재시공 묶음 — 이 탭에서 그릴 게 없으면 빈 글자. */
  ns.remakeHtml = function (view, tab) {
    var rows = ns.remakeList();
    if (view === 'boss') {
      return ns.secHead('재시공 진행 중', rows.length + '건', 'gap') +
        (rows.length ? '<div class="foms-cmp-list is-remake-top is-boss">' + rows.map(bossRow).join('') + '</div>' : empty());
    }
    var firstTab = view === 'sales' ? 'week' : 'today';
    if (tab !== 'remake' && tab !== firstTab) return '';
    if (tab === firstTab && !rows.length) return '';
    return ns.secHead('재시공 진행 중', rows.length + '건', tab === 'remake' ? true : 'gap') +
      (rows.length ? rows.map(card).join('') : empty());
  };
})();
