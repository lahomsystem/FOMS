/**
 * 완료 탭 — "그날 한 일 한 줄"(2026-12-22 사장님 "시공 완료 후 AS 접수 후에도 본 시공일에는 시공 완료 사진이 보여야 돼").
 * 줄의 날짜는 기록(시공일 · 방문일 · 접수일)에서 오고, 주문의 지금 상태는 줄을 넣고 빼는 데 쓰지 않고 'AS 접수' 배지에만 쓴다.
 * 끝난 집 숫자(끝남 탭 · 고리)는 completion-feed.js 의 isDone 만 센다 — 여기 줄은 숫자에 넣지 않는다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var AS_STATUS = { AS_RECEIVED: 1, AS_COMPLETED: 1 };

  /** 본 시공일: 시공일 → 없으면 완료 누른 날. */
  ns.mainIso = function (o) { return String(o.construction_iso || '').slice(0, 10) || String(o.completed_at || '').slice(0, 10); };
  /** AS 가 걸린 집이 본 시공을 끝냈는가 — 기사가 누른 완료 시각, 없으면 서버가 준 main_done(사무실에서 완료한 집). */
  ns.builtBefore = function (o) { return !!(o.completed_at || o.main_done); };
  /** 시공을 끝낸 기록이 있는가 — 완료 · CS 는 늘, AS 상태는 본 시공을 끝냈을 때(AS 만 따로 접수된 집은 아님). 재시공은 뺀다. */
  ns.hasMain = function (o) {
    if (o.remake) return false;
    return o.status === 'COMPLETED' || o.status === 'CS' || (!!AS_STATUS[o.status] && ns.builtBefore(o));
  };
  /** AS 상태 주문은 본 시공일 줄에서 날짜를 본 시공일로 읽도록 표시를 단 사본을 쓴다(원본은 AS 줄이 그대로 쓴다). */
  ns.mainView = function (o) { return AS_STATUS[o.status] ? Object.assign({}, o, { _main: true }) : o; };
  /** AS 칸 날짜: 방문 날짜, 없으면 접수한 날(방문 날짜 미정). */
  ns.asDayIso = function (o) { return String(o.as_visit_date || '').slice(0, 10) || String(o.as_received_date || '').slice(0, 10); };
  ns.asBadge = function (o) { return o.status === 'AS_RECEIVED' ? '<span class="foms-cmp-chip is-alert">AS 접수</span>' : ''; };
  /** 기사 · 영업 폰 [끝남]에 끝난 집 줄과 함께 놓을 본 시공일 줄(AS 상태인 집만 — 완료 · CS 는 끝난 집 줄이 이미 본 시공일 줄이다).
   *  AS 완료일이 없는 옛 AS 끝 집은 끝난 집 줄이 이미 본 시공일에 놓이므로 한 번 더 넣지 않는다(같은 날 두 줄이던 문제). */
  ns.mainExtraRows = function () {
    var s = ns.state || {};
    return (s.orders || []).concat(s.older || []).filter(function (o) {
      return !!AS_STATUS[o.status] && ns.hasMain(o) && !(o.status === 'AS_COMPLETED' && !o.as_completed_date);
    }).map(ns.mainView);
  };
  /** 폰 줄: 끝난 집 줄과 같은 모양에 'AS 접수' 배지를 붙인다. */
  ns.mainDayRow = function (o) {
    return '<button type="button" class="foms-cmp-row" data-cmp-view="' + o.id + '" data-kind="construction" data-index="0">' +
      '<span class="foms-cmp-row__main"><span class="foms-cmp-row__name">' + ns.esc(o.customer_name) + '<small>#' + o.id + '</small></span>' +
      '<span class="foms-cmp-row__sub">' + ns.esc(o.items_label || o.product_summary) + '</span></span>' +
      ns.photoChip(o.photo_count || 0) + ns.asBadge(o) + ns.ICON.arrow + '</button>';
  };
})();
