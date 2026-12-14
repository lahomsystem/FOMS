/**
 * 완료 탭 — PC 화면(시안 ③ Cs.dc.html, 1280): 왼쪽 줄 목록 + 오른쪽 자세히.
 * 날짜 줄 · 왼쪽 목록(완료 날짜별 위 · AS 아래)은 시안 cmp-order-mock ③ Pc.dc.html(2026-12-14).
 * 머리(시공 기사 · 찾기)는 템플릿에 있고, 여기서는 날짜 줄 · 목록 · 자세히를 그린다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var desk = { day: 'all', selected: null, query: '' };

  function matches(o) {
    var q = desk.query.trim().toLowerCase();
    return !q || String(o.customer_name || '').toLowerCase().indexOf(q) !== -1 || String(o.id).indexOf(q.replace(/^#/, '')) !== -1;
  }
  /** 찾는 말이 있으면 날짜와 상관없이 불러온 완료 전부에서 찾는다. */
  function deskDone() {
    if (!desk.query.trim()) return ns.mainDone(desk.day);
    return ns.doneList().filter(function (o) { return o.status !== 'AS_COMPLETED' && matches(o); });
  }
  function deskAs() { return ns.asOpenList().concat(ns.asDoneWeek()).filter(matches); }

  function chipFor(o) {
    if (o.status === 'AS_RECEIVED') return '<span class="foms-cmp-chip is-alert">AS 접수</span>';
    if (o.status === 'AS_COMPLETED') return '<span class="foms-cmp-chip">AS 끝 · 사진 ' + ((o.photo_count || 0) + (o.as_photo_count || 0)) + '</span>';
    return ns.photoChip(o.photo_count || 0);
  }

  function subFor(o) {
    var worker = ns.firstWorker(o) || '기사 미정';
    if (o.status === 'AS_RECEIVED') return (o.as_visit_date ? ns.dayLabelFull(o.as_visit_date) + ' 방문' : '방문 날짜 미정') + ' · ' + worker;
    if (o.status === 'AS_COMPLETED') return ns.dayLabelFull(ns.doneIso(o)) + ' 끝 · ' + worker;
    return [worker, o.manager_name && o.manager_name !== '-' ? '영업 ' + o.manager_name : ''].filter(Boolean).join(' · ');
  }

  function qrow(o) {
    return '<button type="button" class="foms-cmp-qrow' + (o.status.indexOf('AS_') === 0 ? ' is-as' : '') + (o.id === desk.selected ? ' is-active' : '') + '" data-cmp-pick="' + o.id + '" data-order-id="' + o.id + '">' +
      '<span class="foms-cmp-qrow__main"><span class="foms-cmp-qrow__title"><strong>' + ns.esc(o.customer_name) + '</strong><span>#' + o.id + '</span></span>' +
      '<span class="foms-cmp-qrow__sub">' + ns.esc(subFor(o)) + '</span></span>' + chipFor(o) + '</button>';
  }

  function queueHtml(done, asRows, today) {
    var head = function (title, count, cls) { return '<div class="foms-cmp-qhead' + cls + '"><h2>' + title + '</h2><span>' + ns.esc(count) + '</span></div>'; };
    var asOpenN = asRows.filter(function (o) { return o.status === 'AS_RECEIVED'; }).length;
    var html = head('완료', (desk.day === 'all' && !desk.query.trim() ? '이번 주 ' : '') + done.length + '건', '');
    html += done.length ? ns.dayGroupsHtml(done, today, qrow, 'foms-cmp-qgroup')
      : '<p class="foms-cmp-empty">' + (desk.day === 'all' ? '이번 주에 완료된 시공이 없습니다' : '이날 완료된 시공이 없습니다') + '</p>';
    html += head('AS', '접수 ' + asOpenN + ' · 끝 ' + (asRows.length - asOpenN), ' is-as');
    html += asRows.length ? asRows.map(qrow).join('') : '<p class="foms-cmp-empty">AS 가 없습니다</p>';
    return html;
  }

  function memo(title, body, noneText) {
    var has = String(body || '').trim();
    return '<div class="foms-cmp-memo"><div class="foms-cmp-memo__title">' + title + '</div>' +
      '<div class="foms-cmp-memo__body' + (has ? '' : ' is-none') + '">' + ns.esc(has || noneText) + '</div></div>';
  }

  function detailHtml(o, state) {
    var isAs = o.status === 'AS_RECEIVED';
    var kind = isAs ? 'as' : 'construction';
    var photos = ns.buildPhotos(o, kind);
    var dateIso = isAs ? (o.as_visit_date || '') : (o.construction_iso || '');
    var chip = isAs ? '<span class="foms-cmp-chip is-alert">AS 접수</span>'
      : '<span class="foms-cmp-chip">' + (o.status === 'AS_COMPLETED' ? 'AS 끝' : '완료') + '</span>';
    var grid = photos.length ? '<div class="foms-cmp-thumbs">' + photos.map(function (p, i) {
      var inner = ns.isVideo(p) ? '<span class="foms-cmp-thumb__play" aria-hidden="true">&#9654;</span>'
        : '<img src="' + ns.attr(p.small_url || p.view_url || '#') + '" alt="" loading="lazy">';
      return '<button type="button" class="foms-cmp-thumb" data-cmp-view="' + o.id + '" data-kind="' + kind + '" data-index="' + i + '" aria-label="사진 크게 보기">' + inner + '</button>';
    }).join('') + '</div>' : '<p class="foms-cmp-empty">올라온 사진이 없습니다</p>';
    var label = (isAs ? 'AS 사진 ' : '시공 사진 ') + photos.length + '장';
    var sig = !isAs && o.signature && o.signature.view_url ? o.signature : null;
    var signBlock = sig ? '<div class="foms-cmp-photos"><div class="foms-cmp-photos__label">고객 사인' + (sig.signed_by_name ? ' <span>· ' + ns.esc(sig.signed_by_name) + '</span>' : '') + '</div>' +
      '<div class="foms-cmp-thumbs"><button type="button" class="foms-cmp-thumb is-sign" data-cmp-view="' + o.id + '" data-kind="construction" data-index="' + photos.length + '" aria-label="고객 사인 크게 보기">' +
      '<img src="' + ns.attr(sig.small_url || sig.view_url) + '" alt="" loading="lazy"></button></div></div>' : '';
    var actions = '<button type="button" class="foms-cmp-btn is-as" data-cmp-as="' + o.id + '">AS 접수</button>' +
      (state.canFinance ? '<button type="button" class="foms-cmp-btn is-push" data-action="open-settlement-modal" data-order-id="' + o.id + '">비용 청구</button>' : '');
    return '<div class="foms-cmp-detail__top">' + chip + '<h2>' + ns.esc(o.customer_name) + '</h2>' +
      '<span class="foms-cmp-detail__no">#' + o.id + '</span>' +
      '<a class="foms-cmp-detail__open" href="/edit/' + o.id + '?open=erp-order">주문 자세히 열기</a></div>' +
      '<dl class="foms-cmp-facts">' +
      '<div><dt>' + (isAs ? 'AS 방문일' : '시공일') + '</dt><dd>' + ns.esc(dateIso ? ns.dayLabelFull(dateIso) : '미정') + '</dd></div>' +
      '<div><dt>시공 기사</dt><dd>' + ns.esc((o.workers || []).join(' · ') || '미정') + '</dd></div>' +
      '<div><dt>영업 담당</dt><dd>' + ns.esc(o.manager_name || '-') + '</dd></div>' +
      '<div><dt>품목</dt><dd>' + ns.esc(o.items_label || o.product_summary || '-') + '</dd></div></dl>' +
      '<div class="foms-cmp-photos"><div class="foms-cmp-photos__label">' + label + ' <span>· 누르면 크게</span></div>' + grid + '</div>' +
      signBlock +
      '<div class="foms-cmp-memos">' +
      (isAs ? memo('고칠 것', ns.asText(o), '적힌 내용이 없습니다') : memo('기사님이 남긴 말', o.completion_note, '없음')) +
      memo('못 끝낸 것', o.remaining_summary, '없음') + '</div>' +
      '<div class="foms-cmp-detail__actions">' + actions + '</div>';
  }

  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];
  ns.dayLabelFull = function (iso) {
    var d = new Date(String(iso).slice(0, 10) + 'T00:00:00');
    if (isNaN(d.getTime())) return iso;
    return String(iso).slice(5, 10) + '(' + WEEK[d.getDay()] + ')';
  };

  ns.renderDesk = function (rootEl, state) {
    var queue = rootEl.querySelector('[data-cmp-queue]');
    var detail = rootEl.querySelector('[data-cmp-detail]');
    if (!queue || !detail) return;
    var countChip = rootEl.querySelector('[data-cmp-today-count]');
    if (countChip) {
      var n = ns.doneList().filter(function (o) { return ns.doneIso(o) === state.today; }).length;
      countChip.textContent = '오늘 끝남 ' + n + '건';
    }
    var days = rootEl.querySelector('[data-cmp-desk-days]');
    if (days) days.innerHTML = ns.dayNavHtml({ today: state.today, sel: desk.day, count: ns.mainDoneCount, attr: 'data-cmp-desk-day', wide: true });
    var done = deskDone();
    var asRows = deskAs();
    var rows = done.concat(asRows);
    if (!rows.some(function (o) { return o.id === desk.selected; })) desk.selected = rows.length ? rows[0].id : null;
    queue.innerHTML = queueHtml(done, asRows, state.today);
    var o = desk.selected ? ns.findOrder(desk.selected) : null;
    detail.hidden = !o;
    detail.classList.toggle('is-as', !!(o && o.status === 'AS_RECEIVED'));
    detail.innerHTML = o ? detailHtml(o, state) : '';
  };

  /** 알림 등에서 focus_order 로 들어오면 그 줄을 골라 보이게 한다. */
  ns.focusOrder = function (rootEl, orderId) {
    var o = ns.findOrder(orderId);
    if (!o) return;
    if ((o.status === 'COMPLETED' || o.status === 'CS') && !o.this_week && desk.day === 'all') desk.day = ns.doneIso(o) || 'all';
    if (desk.selected !== o.id) {
      desk.selected = o.id;
      ns.renderDesk(rootEl, ns.state);
    }
    var card = rootEl.querySelector('#erp-completion-list [data-order-id="' + o.id + '"]');
    if (card && card.offsetParent) card.scrollIntoView({ block: 'center' });
  };

  /** feed 가 화면을 열 때마다 부른다(탭 바꿔 다시 들어오면 새 뿌리 · 새 상태). */
  ns.bindDesk = function (rootEl) {
    desk.day = 'all';
    desk.selected = null;
    desk.query = '';
    rootEl.addEventListener('click', function (event) {
      var calInput = event.target.closest('.foms-cmp-day.is-cal input');
      if (calInput && calInput.showPicker) { try { calInput.showPicker(); } catch (e) { /* 막힌 브라우저는 기본 동작 */ } return; }
      var dayBtn = event.target.closest('[data-cmp-desk-day]');
      if (dayBtn) {
        desk.day = dayBtn.getAttribute('data-cmp-desk-day');
        desk.selected = null;
        ns.renderDesk(rootEl, ns.state);
        return;
      }
      var pick = event.target.closest('[data-cmp-pick]');
      if (!pick) return;
      desk.selected = Number(pick.getAttribute('data-cmp-pick'));
      ns.renderDesk(rootEl, ns.state);
    });
    rootEl.addEventListener('change', function (event) {
      var dayPick = event.target.closest('[data-cmp-desk-day-pick]');
      if (dayPick) ns.pickDay(dayPick.value, function (iso) { desk.day = iso; desk.selected = null; });
    });
    rootEl.addEventListener('input', function (event) {
      var input = event.target.closest('[data-cmp-search]');
      if (!input) return;
      desk.query = input.value || '';
      ns.renderDesk(rootEl, ns.state);
    });
  };
})();
