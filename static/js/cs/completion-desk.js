/**
 * 완료 탭 — PC 화면(시안 ③ Cs.dc.html, 1280): 왼쪽 줄 목록 + 오른쪽 자세히.
 * 머리(시공 기사 · 보기 · 찾기)는 템플릿에 있고, 여기서는 목록 · 자세히만 그린다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var desk = { kind: 'done', selected: null, query: '' };

  function deskRows(state) {
    var rows = desk.kind === 'as' ? ns.asOpenList() : ns.doneList();
    var q = desk.query.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(function (o) {
      return String(o.customer_name || '').toLowerCase().indexOf(q) !== -1 || String(o.id).indexOf(q.replace(/^#/, '')) !== -1;
    });
  }

  function chipFor(o) {
    if (o.status === 'AS_RECEIVED') return '<span class="foms-cmp-chip is-alert">AS 접수</span>';
    if (!(o.photo_count || o.as_photo_count)) return '<span class="foms-cmp-chip is-alert">사진 없음</span>';
    return '<span class="foms-cmp-chip">' + (o.status === 'AS_COMPLETED' ? 'AS 끝' : '완료') + '</span>';
  }

  function subFor(o) {
    var n = (o.photo_count || 0) + (o.status === 'AS_COMPLETED' ? (o.as_photo_count || 0) : 0);
    var when = o.status === 'AS_RECEIVED'
      ? (o.as_visit_date ? o.as_visit_date.slice(5, 10) + ' 방문' : '방문 날짜 미정')
      : ns.dayWord(ns.doneIso(o)) + (o.status === 'AS_COMPLETED' ? ' AS' : '');
    return [when, ns.firstWorker(o) || '기사 미정', n ? '사진 ' + n + '장' : '사진 없음'].join(' · ');
  }

  function queueHtml(rows) {
    if (!rows.length) return '<p class="foms-cmp-empty">' + (desk.kind === 'as' ? '접수된 AS 가 없습니다' : '최근 30일에 끝난 시공이 없습니다') + '</p>';
    return rows.map(function (o) {
      return '<button type="button" class="foms-cmp-qrow' + (o.id === desk.selected ? ' is-active' : '') + '" data-cmp-pick="' + o.id + '" data-order-id="' + o.id + '">' +
        '<span class="foms-cmp-qrow__main"><span class="foms-cmp-qrow__title"><strong>' + ns.esc(o.customer_name) + '</strong><span>#' + o.id + '</span></span>' +
        '<span class="foms-cmp-qrow__sub">' + ns.esc(subFor(o)) + '</span></span>' + chipFor(o) + '</button>';
    }).join('');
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
    var rows = deskRows(state);
    if (!rows.some(function (o) { return o.id === desk.selected; })) desk.selected = rows.length ? rows[0].id : null;
    queue.innerHTML = queueHtml(rows);
    var o = desk.selected ? ns.findOrder(desk.selected) : null;
    detail.hidden = !o;
    detail.classList.toggle('is-as', !!(o && o.status === 'AS_RECEIVED'));
    detail.innerHTML = o ? detailHtml(o, state) : '';
  };

  /** 알림 등에서 focus_order 로 들어오면 그 줄을 골라 보이게 한다. */
  ns.focusOrder = function (rootEl, orderId) {
    var o = ns.findOrder(orderId);
    if (!o) return;
    if (o.status === 'AS_RECEIVED' && desk.kind !== 'as') {
      desk.kind = 'as';
      var kindSel = rootEl.querySelector('[data-cmp-desk-kind]');
      if (kindSel) kindSel.value = 'as';
    }
    if (desk.selected !== o.id) {
      desk.selected = o.id;
      ns.renderDesk(rootEl, ns.state);
    }
    var card = rootEl.querySelector('#erp-completion-list [data-order-id="' + o.id + '"]');
    if (card && card.offsetParent) card.scrollIntoView({ block: 'center' });
  };

  /** feed 가 화면을 열 때마다 부른다(탭 바꿔 다시 들어오면 새 뿌리 · 새 상태). */
  ns.bindDesk = function (rootEl) {
    desk.kind = 'done';
    desk.selected = null;
    desk.query = '';
    rootEl.addEventListener('click', function (event) {
      var pick = event.target.closest('[data-cmp-pick]');
      if (!pick) return;
      desk.selected = Number(pick.getAttribute('data-cmp-pick'));
      ns.renderDesk(rootEl, ns.state);
    });
    rootEl.addEventListener('change', function (event) {
      var kindSel = event.target.closest('[data-cmp-desk-kind]');
      if (!kindSel) return;
      desk.kind = kindSel.value === 'as' ? 'as' : 'done';
      desk.selected = null;
      ns.renderDesk(rootEl, ns.state);
    });
    rootEl.addEventListener('input', function (event) {
      var input = event.target.closest('[data-cmp-search]');
      if (!input) return;
      desk.query = input.value || '';
      ns.renderDesk(rootEl, ns.state);
    });
  };
})();
