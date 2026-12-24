/* 도면 작업실 "요청 · 알림" 서랍 — AS 칸의 차례 · 머리글 · 카드 글(설계서 2026-12-24-as-request-drawer-flow §2).
 * 시안 docs/design/mockups/2026-12-24-as-request-drawer-flow-mockup.html 35-41 · 78-90 · 147줄부터.
 * 칸은 긴급 상자 바로 아래. 미완료가 먼저(방문일 가까운 순, 방문일 미정은 뒤), 완료는 맨 아래(최근에 보낸 순).
 * 순수 함수만 있다. 받아 오기 · 그리기는 workbench-request-drawer.js 가 하고, 이 파일을 먼저 싣는다. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) { module.exports = api; return; }
  root.FOMSRequestDrawerAS = api;
})(typeof window !== 'undefined' ? window : this, function () {
  'use strict';
  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];

  function isAs(it) { return it.src === 'as'; }
  // 도면을 보냈지만 아직 [확인]을 안 눌렀고 7일도 안 지난 줄 — '끝남' 칩으로 가지 않고 AS 칸에 남는다(서버가 정한 값)
  function kept(it) { return isAs(it) && it.status === 'done' && !!it.as_box; }
  // [확인]을 다는 줄 — 도면을 보낸 줄, 그리고 차수 기록이 없는 옛 알림(끝났는지 알 수 없어 받은 사람이 치운다)
  function confirmable(it) { return kept(it) || (isAs(it) && (it.status === 'new' || it.status === 'seen')); }
  function okTitle(it) { return kept(it) ? '끝남으로 옮깁니다' : '내 목록에서 없앱니다'; }
  function rank(it) {
    if (it.status === 'open' || it.status === 'new') return 0;
    return it.status === 'seen' ? 1 : 2;
  }

  function order(a, b) {
    var ra = rank(a), rb = rank(b);
    if (ra !== rb) return ra - rb;
    if (ra === 2) {
      var sa = a.sent_at || a.at || '', sb = b.sent_at || b.at || '';
      if (sa !== sb) return sa < sb ? 1 : -1;
    } else if ((a.visit || '') !== (b.visit || '')) {
      if (!a.visit) return 1;
      if (!b.visit) return -1;
      return a.visit < b.visit ? -1 : 1;
    }
    if (a.at !== b.at) return a.at < b.at ? 1 : -1;
    return (b.id || 0) - (a.id || 0);
  }

  // 보이는 줄 가운데 AS 줄의 묶음. '끝남' 칩에서는 상자 없이 카드만 둔다. AS 가 없으면 null(칸을 숨긴다)
  function group(list, st) {
    var items = list.filter(isAs).sort(order);
    return items.length ? { kind: st.src === 'done' ? 'as-done' : 'as', items: items } : null;
  }

  function headHtml(items) {
    var done = items.filter(function (it) { return it.status === 'done'; }).length, todo = items.length - done;
    return '<div class="dwrd-as-head">AS 요청' + (todo ? ' ' + todo + '건' : '') + (done ? '<span>완료 ' + done + '건</span>' : '') + '</div>';
  }

  function visitHtml(it) {
    var p = String(it.visit || '').split('-'), d = p.length === 3 ? new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])) : null;
    var text = d && !isNaN(d) ? '방문 ' + (d.getUTCMonth() + 1) + '/' + d.getUTCDate() + '(' + WEEK[d.getUTCDay()] + ')' : '방문일 미정';
    return ' · <span class="dwrd-visit">' + text + '</span>';
  }

  return { isAs: isAs, kept: kept, confirmable: confirmable, okTitle: okTitle, order: order, group: group, headHtml: headHtml, visitHtml: visitHtml };
});
