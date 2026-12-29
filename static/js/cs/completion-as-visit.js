/**
 * 완료 탭 — AS 방문 줄(시안 mobile-as-installer-tab.html 의 pc · mcmp 패널).
 * 서버(/api/orders/completion)가 as_visits 로 실어 준 판정 기록을 날짜 묶음에 시공 줄과 함께 넣는다.
 * 줄 모양 · 가운데 칸 · 폰 줄만 여기서 그리고, 날짜 묶음 · 선택은 completion-feed.js / completion-desk.js 가 맡는다.
 * 미완료로 다녀온 날 · 재시공을 끝낸 날(서버 work_days — partial · fail · redone, kind 가 있다)도 같은 줄로 그린다(2026-12-22 U7).
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var rootEl = document.querySelector('.erp-completion[data-completion-view]');
  var isAsInstaller = !!rootEl && rootEl.dataset.asInstaller === 'true';

  function toRow(v) { return Object.assign({ _visit: true }, v); }
  ns.visitList = function () {
    var s = ns.state || {};
    return (s.visits || []).concat(s.olderVisits || []).map(toRow);
  };
  ns.isVisitId = function (id) { return typeof id === 'string' && /^(asv|wd)-/.test(id); };
  ns.findVisit = function (id) { return ns.visitList().filter(function (v) { return v.id === id; })[0] || null; };

  function weekStart(today) {
    var d = new Date(today + 'T00:00:00');
    return ns.shiftIso(today, -((d.getDay() + 6) % 7));
  }
  /** 날짜 iso 가 고른 날에 드는가 — day: 'all' = 이번 주(월~일), 날짜 = 그날, 빈 값 = 언제든. */
  ns.isoInDay = function (iso, day) {
    if (!day) return true;
    if (!iso) return false;
    var start = weekStart((ns.state || {}).today);
    return day === 'all' ? iso >= start && iso <= ns.shiftIso(start, 6) : iso === day;
  };
  function visitsOn(day) {
    return ns.visitList().filter(function (v) { return ns.isoInDay(v.visit_date, day); });
  }
  ns.visitCount = function (iso) { return visitsOn(iso).length; };
  /** 시공 줄 묶음에 AS 방문 줄을 합쳐 끝난 날 늦은 순으로 놓는다(같은 날은 시공 줄이 먼저). */
  ns.withVisits = function (rows, day) {
    return rows.concat(visitsOn(day)).sort(function (a, b) { return ns.doneIso(b).localeCompare(ns.doneIso(a)); });
  };
  /** 제목 오른쪽 글: "이번 주 7건 · 시공 4 · AS 3"(미완료로 다녀온 날은 시공으로 센다). */
  ns.doneCountLabel = function (rows, weekly) {
    var as = rows.filter(function (o) { return o._visit && !o.kind; }).length;
    return (weekly ? '이번 주 ' : '') + rows.length + '건 · 시공 ' + (rows.length - as) + ' · AS ' + as;
  };

  var KIND_WORD = { partial: '일부 시공', fail: '시공 불가', redone: '재시공 완료' };
  function tagHtml(v) {
    if (v.kind === 'redone') return '<span class="foms-cmp-vtag is-ok">재시공 완료 · 사진 ' + v.photo_count + '</span>';
    if (v.kind) return '<span class="foms-cmp-vtag is-undone">미완료 · 사진 ' + v.photo_count + '</span>';
    if (v.verdict === 'done') return '<span class="foms-cmp-vtag is-ok">AS 처리 완료 · 사진 ' + v.photo_count + '</span>';
    return v.verdict === 'resolved' ? '<span class="foms-cmp-vtag is-ok">AS 완결 · 사진 ' + v.photo_count + '</span>'
      : '<span class="foms-cmp-vtag is-ng">AS 미결 · 사진 ' + v.photo_count + '</span>';
  }
  function subText(v) {
    if (v.kind) return [v.kind === 'redone' ? '' : KIND_WORD[v.kind] || '', v.note, v.installer].filter(Boolean).join(' · ');
    return 'AS ' + v.round + '회차' + (v.installer ? ' · ' + v.installer : '');
  }
  function cls(v) { return v.kind === 'redone' ? 'as-ok' : v.kind ? 'wd-undone' : v.verdict === 'resolved' || v.verdict === 'done' ? 'as-ok' : 'as-ng'; }

  /** PC 왼쪽 칸 줄(시안 .pc-row.as-ok / .as-ng). */
  ns.visitDeskRow = function (v, selected) {
    return '<button type="button" class="foms-cmp-qrow is-visit ' + cls(v) + (v.id === selected ? ' is-active' : '') + '" data-cmp-pick="' + ns.attr(v.id) + '">' +
      '<span class="foms-cmp-qrow__main"><span class="foms-cmp-qrow__title"><strong>' + ns.esc(v.customer_name) + '</strong> <span>' + ns.esc(v.order_no) + '</span></span>' +
      '<span class="foms-cmp-qrow__sub">' + ns.esc(subText(v)) + '</span></span>' + tagHtml(v) + '</button>';
  };

  /** 폰 줄(시안 .mc-row): 시공 기사 · AS 담당은 그날 사진(AS 담당을 AS 탭으로 보내면 끝난 집은 빈 목록만 떴다), 그 밖은 주문 상세. */
  ns.visitPhoneRow = function (v) {
    var isField = !!rootEl && rootEl.dataset.completionView === 'field';
    if (v.kind || isField || isAsInstaller) {  // 미완료로 다녀온 날은 누구나 그날 사진을 크게 본다
      return '<button type="button" class="foms-cmp-row is-visit ' + cls(v) + '" data-cmp-vview="' + ns.attr(v.id) + '" data-index="0" data-order-id="' + v.order_id + '">' +
        '<span class="foms-cmp-row__main"><span class="foms-cmp-row__name">' + ns.esc(v.customer_name) + '<small>' + ns.esc(v.order_no) + '</small></span>' +
        '<span class="foms-cmp-row__sub">' + ns.esc(subText(v)) + '</span></span>' + tagHtml(v) + ns.ICON.arrow + '</button>';
    }
    var href = '/edit/' + v.order_id + '?open=erp-order';
    return '<a class="foms-cmp-row is-visit ' + cls(v) + '" href="' + ns.attr(href) + '" data-order-id="' + v.order_id + '">' +
      '<span class="foms-cmp-row__main"><span class="foms-cmp-row__name">' + ns.esc(v.customer_name) + '<small>' + ns.esc(v.order_no) + '</small></span>' +
      '<span class="foms-cmp-row__sub">' + ns.esc(subText(v)) + '</span></span>' + tagHtml(v) + ns.ICON.arrow + '</a>';
  };

  function fact(label, value, extra) {
    return '<div><small>' + label + '</small><strong' + (extra ? ' class="' + extra + '"' : '') + '>' + ns.esc(value) + '</strong></div>';
  }
  function box(title, body, extra) {
    return '<div class="foms-cmp-vbox' + (extra ? ' ' + extra : '') + '"><small>' + title + '</small>' + ns.esc(body) + '</div>';
  }
  function dateLabel(v) { return v.visit_date ? ns.dayLabelFull(v.visit_date) : '-'; }

  /** 사진 보기 창에 넘길 주문 모양(사진은 AS 사진으로 본다). */
  ns.visitAsOrder = function (v) {
    return { id: v.order_id, no_upload: true, customer_name: v.customer_name, workers: v.installer ? [v.installer] : [], manager_name: v.manager_name,
      items_label: '', as_visit_date: v.visit_date, construction_iso: v.visit_date, visit_word: KIND_WORD[v.kind], as_content_text: v.as_content,
      construction_photos: (v.photos || []).map(function (p) { return { view_url: p.view_url, small_url: p.small_url, category: v.kind ? 'construction' : 'as' }; }) };
  };

  /** PC 가운데 칸(시안 .pc-det). */
  ns.visitDetailHtml = function (v, state) {
    if (v.kind) return workDayDetailHtml(v);
    var bad = v.verdict === 'unresolved';
    var next = (v.next_round || 0);
    var photos = thumbsHtml(v);
    var round = v.round + '회차 ' + (bad ? '미결 → ' + next + '회차' : '완결');
    var nextBox = bad ? box('다음 할 일', next + "회차 AS 방문 날짜를 잡아 주세요. AS 탭에 '날짜 미정'으로 올라가 있습니다.", 'is-next') : '';
    var acts = '<a class="foms-cmp-btn is-push" href="/erp/as?focus_order=' + v.order_id + '">AS 탭에서 열기</a>' +
      (state.canFinance ? '<button type="button" class="foms-cmp-btn" data-action="open-settlement-modal" data-order-id="' + v.order_id + '">비용 청구</button>' : '');
    var word = bad ? 'AS 미결' : v.verdict === 'done' ? 'AS 처리 완료' : 'AS 완결';
    return '<div class="foms-cmp-detail__top"><span class="foms-cmp-vtag ' + (bad ? 'is-ng' : 'is-ok') + '">' + word + '</span><h2>' + ns.esc(v.customer_name) + '</h2>' +
      '<span class="foms-cmp-detail__no">' + ns.esc(v.order_no) + '</span><a class="foms-cmp-detail__open" href="/edit/' + v.order_id + '?open=erp-order">주문 자세히 열기</a></div>' +
      '<div class="foms-cmp-vgrid">' + fact('AS 방문일', dateLabel(v)) + fact('AS 기사', v.installer || '미정') + fact('회차', v.verdict === 'done' ? v.round + '회차' : round, bad ? 'is-ng' : '') + fact('영업 담당', v.manager_name || '-') + '</div>' +
      '<div class="foms-cmp-vsec">완료 사진 ' + v.photo_count + '장 <span>· ' + ns.esc((v.installer || '') + ' · ' + (v.visit_date || '').slice(5).replace('-', '/') + ' ' + v.visit_time) + ' · 누르면 화면 가득 크게</span></div>' +
      (photos ? '<div class="foms-cmp-thumbs">' + photos + '</div>' : '<p class="foms-cmp-empty">올라온 사진이 없습니다</p>') +
      '<div class="foms-cmp-vsec">AS 내용</div><div class="foms-cmp-vtext">' + ns.esc(v.as_content || '적힌 내용이 없습니다') + '</div>' +
      '<div class="foms-cmp-vboxes' + (bad ? ' is-two' : '') + '">' + box('기사님이 남긴 말', v.installer_note || '없음') + nextBox + '</div>' +
      '<div class="foms-cmp-detail__actions">' + acts + '</div>';
  };

  function thumbsHtml(v) {
    return (v.photos || []).map(function (p, i) {
      return '<button type="button" class="foms-cmp-thumb" data-cmp-vview="' + ns.attr(v.id) + '" data-index="' + i + '" aria-label="사진 ' + (i + 1) + ' 크게 보기">' +
        '<img src="' + ns.attr(p.small_url || p.view_url || '#') + '" alt="" loading="lazy"></button>';
    }).join('');
  }
  /** PC 가운데 칸 — 미완료로 다녀온 날(일부만 끝낸 날 · 못 한 날) · 재시공을 끝낸 날. */
  function workDayDetailHtml(v) {
    var photos = thumbsHtml(v), redone = v.kind === 'redone';
    return '<div class="foms-cmp-detail__top"><span class="foms-cmp-vtag ' + (redone ? 'is-ok">재시공 완료' : 'is-undone">미완료') + '</span><h2>' + ns.esc(v.customer_name) + '</h2>' +
      '<span class="foms-cmp-detail__no">' + ns.esc(v.order_no) + '</span><a class="foms-cmp-detail__open" href="/edit/' + v.order_id + '?open=erp-order">주문 자세히 열기</a></div>' +
      '<div class="foms-cmp-vgrid">' + fact('다녀온 날', dateLabel(v)) + fact('시공 기사', v.installer || '미정') + fact('한 일', KIND_WORD[v.kind] || '-', redone ? '' : 'is-ng') + fact('영업 담당', v.manager_name || '-') + '</div>' +
      '<div class="foms-cmp-vsec">그날 사진 ' + v.photo_count + '장 <span>· ' + ns.esc((v.installer || '') + ' · ' + (v.visit_date || '').slice(5).replace('-', '/') + ' ' + v.visit_time) + ' · 누르면 화면 가득 크게</span></div>' +
      (photos ? '<div class="foms-cmp-thumbs">' + photos + '</div>' : '<p class="foms-cmp-empty">올라온 사진이 없습니다</p>') +
      '<div class="foms-cmp-vboxes">' + box(v.kind === 'fail' ? '못 한 까닭' : redone ? '다시 시공한 제품' : '이날 끝낸 제품', v.note || '적힌 내용이 없습니다') + (v.remaining ? box('이날 남은 제품', v.remaining) : '') + '</div>';
  }

  /** 가운데 칸 사진 누르기 → 보기 창(completion-viewer.js). */
  // 조각을 갈아 끼울 때마다 이 파일이 다시 실행된다 — document 리스너는 전역 가드로 한 번만 붙이고,
  // 리스너 안에서는 부를 때마다 ns(공유 객체)의 지금 함수를 쓴다.
  if (!window.__FOMS_CMP_VISIT_CLICK_BOUND) {
    window.__FOMS_CMP_VISIT_CLICK_BOUND = true;
    document.addEventListener('click', function (event) {
      var cmp = window.FomsCompletion;
      if (!cmp || !event.target || typeof event.target.closest !== 'function') return;
      var btn = event.target.closest('[data-cmp-vview]');
      var v = btn && cmp.findVisit(btn.getAttribute('data-cmp-vview'));
      if (v && cmp.openViewer) cmp.openViewer(cmp.visitAsOrder(v), v.kind ? 'construction' : 'as', parseInt(btn.getAttribute('data-index') || '0', 10));
    });
  }
  // 크게 보기 창(completion-viewer.js)의 전역 리스너도 여기서 한 번만 붙인다 — 일은 ns 의 지금 함수(onViewerPop · onViewerSwap)가 맡는다.
  if (!window.__FOMS_CMP_VIEWER_BOUND) {
    window.__FOMS_CMP_VIEWER_BOUND = true;
    window.addEventListener('popstate', function () {
      var cmp = window.FomsCompletion;
      if (cmp && cmp.onViewerPop) cmp.onViewerPop();
    });
    document.addEventListener('foms:main-content-swapped', function () {
      var cmp = window.FomsCompletion;
      if (cmp && cmp.onViewerSwap) cmp.onViewerSwap();
    });
  }
})();
