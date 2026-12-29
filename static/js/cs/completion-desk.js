/**
 * 완료 탭 — PC 화면(시안 pc-cmp-mock Main.dc.html "① 3칸", 2026-12-15): 완료 목록 · 자세히 · AS 목록 세 칸.
 * 세 칸은 화면 높이 안에서 각자 안쪽에서 넘겨 본다. 보기 창 오른쪽 칸(Viewer.dc.html)도 여기서 만든다.
 * 머리(시공 기사 · 영업 담당 · 찾기)는 템플릿에 있고, 여기서는 날짜 줄 · 세 칸을 그린다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var PAGE = 20;
  var desk = { day: 'all', selected: null, kind: null, pin: null, query: '', as: 'all', asShown: PAGE };
  var X_SVG = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

  function matches(o) {
    var q = desk.query.trim().toLowerCase();
    return !q || String(o.customer_name || '').toLowerCase().indexOf(q) !== -1 || String(o._visit ? o.order_id : o.id).indexOf(q.replace(/^#/, '')) !== -1;
  }
  /** 찾는 말이 있으면 날짜와 상관없이 불러온 완료 전부에서 찾는다. */
  function deskDone() {
    if (!desk.query.trim()) return ns.mainDone(desk.day);
    return ns.mainDone('').filter(matches);
  }
  /** AS 칸 = 고른 날에 방문이 잡혔거나 그날 끝낸 AS, 방문 날짜가 없으면 접수한 날(사장님 12-22 "접수한 날에 보여" — '방문 날짜 미정'). 방문일이 생기면 그 날로 옮겨 간다.
   *  찾는 말이 있으면 완료 칸처럼 날짜와 상관없이 찾는다. */
  function deskAs() {
    var q = !!desk.query.trim();
    var open = ns.asOpenList().filter(function (o) { return q || ns.isoInDay(ns.asDayIso(o), desk.day); });
    var done = ns.doneList().filter(function (o) { return o.status === 'AS_COMPLETED' && (q || ns.isoInDay(ns.doneIso(o), desk.day)); });
    return open.concat(done).filter(matches);
  }
  /** AS 칸 걸러 보기: 방문 잡힘 = 아직 안 끝난 AS. 끝난 AS 는 전체에만 보인다. */
  function asFilter(rows, key) {
    if (key === 'remake') return (ns.remakeList ? ns.remakeList() : []).filter(matches);  // 재시공 = 따로 묶음(사장님 12-21)
    return rows.filter(function (o) { return key !== 'set' || o.status === 'AS_RECEIVED'; });
  }

  function chipFor(o) {
    if (o.status === 'AS_RECEIVED') return '<span class="foms-cmp-chip is-alert">AS 접수</span>';
    if (o.status === 'AS_COMPLETED') return '<span class="foms-cmp-chip">AS 끝 · 사진 ' + ((o.photo_count || 0) + (o.as_photo_count || 0)) + '</span>';
    return ns.photoChip(o.photo_count || 0);
  }

  function subFor(o, kind) {
    var worker = ns.firstWorker(o) || '기사 미정';
    if (o.remake) return ns.remakeWhen(o) + ' · ' + worker;
    if (kind === 'construction') return [ns.crewName(o) || worker, o.manager_name && o.manager_name !== '-' ? '영업 ' + o.manager_name : ''].filter(Boolean).join(' · ');
    if (o.status === 'AS_RECEIVED') return (o.as_visit_date ? ns.dayLabelFull(o.as_visit_date) + ' 방문' : '방문 날짜 미정') + ' · ' + (ns.asWorker(o) || '기사 미정');
    if (o.status === 'AS_COMPLETED') return ns.dayLabelFull(ns.doneIso(o)) + ' 끝 · ' + (ns.asWorker(o) || '기사 미정');
    return subFor(o, 'construction');
  }

  /** 줄마다 어느 칸에서 골랐는지 단다 — AS 접수라도 완료 칸(kind 'construction')에서 고르면 시공 사진을 보인다. AS 칸은 kind 없이 부른다. */
  function kindOf(o) { return o.status === 'AS_RECEIVED' ? 'as' : 'construction'; }
  /** AS 칸 줄: 끝난 AS 도 AS 로 연다(완료 칸의 같은 집 본 시공 줄과 갈린다 — 'AS 끝' 배지 · AS 사진). */
  function asKindOf(o) { return o.status === 'AS_COMPLETED' ? 'as' : kindOf(o); }
  function qrow(o, kind) {
    if (o._visit) return ns.visitDeskRow(o, desk.selected);
    var asRow = kind === 'as' || (kind !== 'construction' && o.status.indexOf('AS_') === 0);
    var active = o.id === desk.selected && (desk.kind || kindOf(o)) === (kind || kindOf(o));
    return '<button type="button" class="foms-cmp-qrow' + (asRow ? ' is-as' : '') + (active ? ' is-active' : '') + '" data-cmp-pick="' + o.id + '" data-cmp-kind="' + (kind || kindOf(o)) + '" data-order-id="' + o.id + '">' +
      '<span class="foms-cmp-qrow__main"><span class="foms-cmp-qrow__title"><strong>' + ns.esc(o.customer_name) + '</strong> <span>#' + o.id + '</span></span>' +
      '<span class="foms-cmp-qrow__sub">' + ns.esc(subFor(o, kind)) + '</span></span>' +
      (o.remake ? ns.remakeChip(o) : kind === 'construction' ? ns.photoChip(o.photo_count || 0) + ns.asBadge(o) : chipFor(o)) + '</button>';
  }

  var HEAD = function (title, count) { return '<div class="foms-cmp-qhead"><h2>' + title + '</h2><span>' + ns.esc(count) + '</span></div>'; };
  function queueHtml(done, today) {
    return HEAD('완료', ns.doneCountLabel(done, desk.day === 'all' && !desk.query.trim())) + '<div class="foms-cmp-scroll">' +
      (done.length ? ns.dayGroupsHtml(done, today, function (o) { return qrow(o, 'construction'); }, 'foms-cmp-qgroup')
        : '<p class="foms-cmp-empty">' + (desk.day === 'all' ? '이번 주에 완료된 시공이 없습니다' : '이날 완료된 시공이 없습니다') + '</p>') + '</div>';
  }

  function asHtml(all) {
    var open = all.filter(function (o) { return o.status === 'AS_RECEIVED'; });
    var tabs = [['all', '전체', all.length], ['set', '방문 잡힘', asFilter(all, 'set').length], ['remake', '재시공', asFilter(all, 'remake').length]];
    var rm = desk.as === 'remake';
    var rows = asFilter(all, desk.as);
    var more = rows.length - desk.asShown;
    return '<div class="foms-cmp-qhead is-as-head"><div class="foms-cmp-qhead__line"><h2>' + (rm ? '재시공' : 'AS') + '</h2><span>' + (rm ? '진행 ' + rows.length : '접수 ' + open.length + ' · 끝 ' + (all.length - open.length)) + '</span></div>' +
      '<div class="foms-cmp-aschips">' + tabs.map(function (t) {
        return '<button type="button" class="foms-cmp-aschip" data-cmp-asfilter="' + t[0] + '" aria-pressed="' + (t[0] === desk.as) + '">' + t[1] + ' ' + t[2] + '</button>';
      }).join('') + '</div></div><div class="foms-cmp-scroll">' +
      (rows.length ? rows.slice(0, desk.asShown).map(function (o) { return qrow(o, o.status === 'AS_COMPLETED' ? 'as' : undefined); }).join('') : '<p class="foms-cmp-empty">' + (rm ? '진행 중인 재시공이 없습니다' : desk.day === 'all' ? '이번 주 AS 가 없습니다' : '이날 AS 가 없습니다') + '</p>') +
      '<div class="foms-cmp-more-wrap"><button type="button" class="foms-cmp-more-btn" data-cmp-asmore' + (more > 0 ? '' : ' disabled') + '>' + (more > 0 ? more + '건 더 보기' : '다 봤습니다') + '</button></div></div>';
  }

  function memo(title, body, noneText) {
    var has = String(body || '').trim();
    return '<div class="foms-cmp-memo"><div class="foms-cmp-memo__title">' + title + '</div>' +
      '<div class="foms-cmp-memo__body' + (has ? '' : ' is-none') + '">' + ns.esc(has || noneText) + '</div></div>';
  }

  function detailHtml(o, state, pickKind) {
    var isAs = (pickKind || kindOf(o)) === 'as';
    var kind = isAs ? 'as' : 'construction';
    var photos = ns.buildPhotos(o, kind);
    var dateIso = isAs ? (o.as_visit_date || '') : (o.construction_iso || '');
    var chip = isAs ? (o.status === 'AS_COMPLETED' ? '<span class="foms-cmp-chip">AS 끝</span>' : '<span class="foms-cmp-chip is-alert">AS 접수</span>')
      : o.remake ? ns.remakeChip(o) : '<span class="foms-cmp-chip">완료</span>' + ns.asBadge(o);
    var grid = gridHtml(o, kind, photos);
    // 시공을 끝낸 뒤 AS 접수된 집은 AS 칸에서 시공 사진도 함께 보인다(12-18 지시).
    var donePhotos = isAs && ns.builtBefore(o) ? ns.buildPhotos(o, 'construction') : [];
    var doneBlock = donePhotos.length ? '<div class="foms-cmp-photos"><div class="foms-cmp-photos__label">시공 사진 ' + donePhotos.length + '장 <span>· 누르면 화면 가득 크게</span></div>' + gridHtml(o, 'construction', donePhotos) + '</div>' : '';
    var sig = !isAs && o.signature && o.signature.view_url ? o.signature : null;
    var signBlock = isAs ? '' : '<div class="foms-cmp-signcell"><div class="foms-cmp-signcell__title">고객 사인</div>' + (sig
      ? '<button type="button" class="foms-cmp-signbox is-sign" data-cmp-view="' + o.id + '" data-kind="construction" data-index="' + photos.length + '" aria-label="고객 사인 크게 보기"><img src="' + ns.attr(sig.small_url || sig.view_url) + '" alt="" loading="lazy"></button>'
      : '<div class="foms-cmp-signbox is-none">없음</div>') + '</div>';
    var actions = '<button type="button" class="foms-cmp-btn is-as" data-cmp-as="' + o.id + '">AS 접수</button>' +
      (state.canFinance ? '<button type="button" class="foms-cmp-btn is-push" data-action="open-settlement-modal" data-order-id="' + o.id + '">비용 청구</button>' : '');
    return '<div class="foms-cmp-detail__top">' + chip + '<h2>' + ns.esc(o.customer_name) + '</h2>' +
      '<span class="foms-cmp-detail__no">#' + o.id + '</span>' +
      '<a class="foms-cmp-detail__open" href="/edit/' + o.id + '?open=erp-order">주문 자세히 열기</a></div>' +
      '<dl class="foms-cmp-facts">' + factsHtml(o, dateIso, isAs) + '</dl>' +
      '<div class="foms-cmp-photos"><div class="foms-cmp-photos__label">' + (isAs ? 'AS 사진 ' : '시공 사진 ') + photos.length + '장 <span>· 누르면 화면 가득 크게</span></div>' + grid + '</div>' + doneBlock +
      '<div class="foms-cmp-memos' + (isAs ? ' is-two' : '') + '">' + signBlock +
      (isAs ? memo('고칠 것', ns.asText(o), '적힌 내용이 없습니다') : memo('기사님이 남긴 말', o.completion_note, '없음')) +
      memo('못 끝낸 것', o.remaining_summary, '없음') + '</div>' +
      '<div class="foms-cmp-detail__actions">' + actions + '</div>';
  }
  function gridHtml(o, kind, photos, start) {
    if (start === undefined && kind === 'construction' && (o.photo_groups || []).length) return ns.groupedPhotosHtml(o, photos, function (list, at) { return gridHtml(o, kind, list, at); });
    return photos.length ? '<div class="foms-cmp-thumbs">' + photos.map(function (p, i) {
      var inner = ns.isVideo(p) ? '<span class="foms-cmp-thumb__play" aria-hidden="true">&#9654;</span>'
        : '<img src="' + ns.attr(p.small_url || p.view_url || '#') + '" alt="" loading="lazy">';
      return '<button type="button" class="foms-cmp-thumb" data-cmp-view="' + o.id + '" data-kind="' + kind + '" data-index="' + ((start || 0) + i) + '" aria-label="사진 ' + ((start || 0) + i + 1) + ' 크게 보기">' + inner + '</button>';
    }).join('') + '</div>' : '<p class="foms-cmp-empty">올라온 사진이 없습니다</p>';
  }
  function factsHtml(o, dateIso, isAs) {
    var f = [[isAs ? 'AS 방문일' : '시공일', dateIso ? ns.dayLabelFull(dateIso) : '미정'], isAs ? ['AS 기사', (o.as_workers || o.workers || []).join(' · ') || '미정'] : ['시공 기사', (o.workers || []).join(' · ') || '미정', ns.workerItemsHtml(o)],
      ['영업 담당', o.manager_name || '-'], ['품목', o.items_label || o.product_summary || '-']];
    return f.map(function (x) { return '<div><dt>' + x[0] + '</dt><dd>' + (x[2] || ns.esc(x[1])) + '</dd></div>'; }).join('');
  }

  /** 보기 창 오른쪽 칸(시안 Viewer.dc.html): 주문 정보 · 사인 · 메모 · 사진 더 올리기 · 원본 내려받기. viewer.js 가 그릴 때마다 부른다. */
  ns.viewerAsideHtml = function (v, cur) {
    var o = v.order;
    var isAs = v.kind === 'as';
    var raw = cur && cur.sign ? o.signature : ns.buildPhotos(o, v.kind)[v.index];
    var href = (raw && (raw.download_url || raw.view_url)) || (cur && cur.url) || '';
    var sig = !isAs && o.signature && o.signature.view_url ? '<img src="' + ns.attr(o.signature.small_url || o.signature.view_url) + '" alt="고객 사인">' : '<span>없음</span>';
    var dateIso = isAs ? o.as_visit_date : o.construction_iso;
    var facts = [[isAs ? 'AS 기사' : '시공 기사', ((isAs && o.as_workers) || o.workers || []).join(' · ') || '미정', isAs ? '' : ns.workerItemsHtml(o)], ['영업 담당', o.manager_name || '-'], ['품목', o.items_label || o.product_summary || '-'], [isAs ? 'AS 방문일' : '시공일', dateIso ? ns.dayLabelFull(dateIso) : '미정']];
    return '<aside class="foms-cmp-vaside"><button type="button" class="foms-cmp-vaside__close" data-viewer-close>' + X_SVG + '닫기</button>' +
      '<dl class="foms-cmp-vaside__facts">' + facts.map(function (x) { return '<div><dt>' + x[0] + '</dt><dd>' + (x[2] || ns.esc(x[1])) + '</dd></div>'; }).join('') + '</dl>' +
      (isAs ? '' : '<div><div class="foms-cmp-vaside__label">고객 사인</div><div class="foms-cmp-vaside__sign">' + sig + '</div></div>') +
      (isAs ? memo('고칠 것', ns.asText(o), '없음') : memo('기사님이 남긴 말', o.completion_note, '없음')) + memo('못 끝낸 것', o.remaining_summary, '없음') +
      '<div class="foms-cmp-vaside__foot">' + (ns.state && ns.state.canUpload && !o.no_upload ? '<button type="button" class="foms-cmp-vaside__upload" data-viewer-upload>사진 더 올리기</button>' : '') +
      '<div class="foms-cmp-vaside__pair">' + (href ? '<a class="foms-cmp-vaside__btn" href="' + ns.attr(href) + '" download>원본 내려받기</a>' : '<span class="foms-cmp-vaside__btn is-off">원본 내려받기</span>') +
      '<a class="foms-cmp-vaside__btn" href="/edit/' + o.id + '?open=erp-order">주문 자세히 열기</a></div></div></aside>';
  };

  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];
  ns.dayLabelFull = function (iso) {
    var d = new Date(String(iso).slice(0, 10) + 'T00:00:00');
    if (isNaN(d.getTime())) return iso;
    return String(iso).slice(5, 10) + '(' + WEEK[d.getDay()] + ')';
  };

  /** 세 칸이 화면 아래까지 딱 맞게 높이를 잰다(앱 확대 · 축소는 html zoom 이라 나눠서 잰다). 못 재면 CSS 기본값을 쓴다. */
  function fit(rootEl) {
    var box = rootEl.querySelector('.foms-cmp-desk');
    if (!box || !box.offsetParent) return;
    var zoom = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--foms-ui-zoom')) || 1;
    var top = box.getBoundingClientRect().top;
    box.style.setProperty('--cmp-desk-h', Math.max(520, Math.floor((window.innerHeight - top - 12) / zoom)) + 'px');
  }

  ns.renderDesk = function (rootEl, state) {
    var queue = rootEl.querySelector('[data-cmp-queue]');
    var detail = rootEl.querySelector('[data-cmp-detail]');
    var asBox = rootEl.querySelector('[data-cmp-asbox]');
    if (!queue || !detail || !asBox) return;
    var countChip = rootEl.querySelector('[data-cmp-today-count]');
    if (countChip) {
      var n = ns.doneList().filter(function (o) { return ns.doneIso(o) === state.today; }).length;
      countChip.textContent = '오늘 끝남 ' + n + '건';
    }
    var days = rootEl.querySelector('[data-cmp-desk-days]');
    if (days) days.innerHTML = ns.dayNavHtml({ today: state.today, sel: desk.day, count: ns.mainDoneCount, attr: 'data-cmp-desk-day', wide: true });
    var done = deskDone();
    var asAll = deskAs();
    var asRows = asFilter(asAll, desk.as);
    var picks = done.map(function (o) { return [o, 'construction']; }).concat(asRows.map(function (o) { return [o, asKindOf(o)]; }));
    // 알림으로 연 집(pin)은 AS · 재시공이라 두 칸에 없어도 자세히 칸에 그대로 둔다.
    if (!(desk.pin && desk.pin === desk.selected) && !picks.some(function (p) { return p[0].id === desk.selected && (p[0]._visit || p[1] === (desk.kind || kindOf(p[0]))); })) {
      desk.selected = picks.length ? picks[0][0].id : null;
      desk.kind = picks.length && !picks[0][0]._visit ? picks[0][1] : null;
    }
    var keep = [queue, asBox].map(function (el) { var sc = el.querySelector('.foms-cmp-scroll'); return sc ? sc.scrollTop : 0; });
    queue.innerHTML = queueHtml(done, state.today);
    asBox.innerHTML = asHtml(asAll);
    [queue, asBox].forEach(function (el, i) { var sc = el.querySelector('.foms-cmp-scroll'); if (sc) sc.scrollTop = keep[i]; });
    var o = desk.selected ? (ns.isVisitId(desk.selected) ? ns.findVisit(desk.selected) : ns.findOrder(desk.selected)) : null;
    var kind = o && !o._visit ? (desk.kind || kindOf(o)) : null;
    detail.classList.toggle('is-as', !!(o && (kind === 'as' || o.verdict === 'unresolved')));
    var shown = o ? o.id + ':' + (kind || '') : '';
    if (!o || detail.getAttribute('data-shown') !== shown) detail.scrollTop = 0;
    detail.setAttribute('data-shown', shown);
    detail.innerHTML = o ? (o._visit ? ns.visitDetailHtml(o, state) : detailHtml(o, state, kind)) : '<p class="foms-cmp-empty">목록에서 하나를 골라 주세요</p>';
    fit(rootEl);
  };

  /** 알림 등에서 focus_order 로 들어오면 그 줄을 골라 보이게 한다. */
  ns.focusOrder = function (rootEl, orderId) {
    var o = ns.findOrder(orderId);
    if (!o) return;
    if ((o.status === 'COMPLETED' || o.status === 'CS') && !o.this_week && desk.day === 'all') desk.day = ns.doneIso(o) || 'all';
    if (desk.selected !== o.id || desk.pin !== o.id) {
      desk.selected = desk.pin = o.id;
      desk.kind = o.status === 'AS_RECEIVED' && !ns.builtBefore(o) ? 'as' : 'construction';  // 시공을 끝낸 집이면 시공 사진(폰과 같은 규칙)
      ns.renderDesk(rootEl, ns.state);
    }
    var card = rootEl.querySelector('#erp-completion-list [data-order-id="' + o.id + '"]');
    if (card && card.offsetParent) card.scrollIntoView({ block: 'center' });
  };

  /**
   * 폰 · 세로 태블릿(foms-completion-field.css 의 .foms-cmp-phone 이 보이는 구간과 같은 조건)에서 focus_order 로 들어오면,
   * 목록은 평소대로 두고 그 집의 사진 보기 창(카드를 눌렀을 때 열리는 것)을 바로 연다. 지난주 이전에 끝난 집도 같다.
   * 닫으면 평소 목록이다. 주문을 못 찾거나 볼 권한이 없으면 창 없이 목록만. 폰이면 true(feed 가 focus_order 를 목록 요청에서 뺀다).
   */
  var PHONE_MQ = '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';
  ns.openPhoneFocus = function (orderId, mine) {
    if (!window.matchMedia || !window.matchMedia(PHONE_MQ).matches) return false;
    var p = new URLSearchParams({ focus_order: orderId });
    if (mine) p.set('mine', mine);
    if (new URLSearchParams(window.location.search).get('from_alert') === '1') p.set('from_alert', '1');  // 알림으로 오면 협력사 거르기를 쉰다
    fetch('/api/orders/completion?' + p.toString(), { credentials: 'same-origin' })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        var o = data && data.success && Array.isArray(data.orders) ? data.orders[0] : null;
        if (o && ns.openViewer) ns.openViewer(o, o.status === 'AS_RECEIVED' && !ns.builtBefore(o) ? 'as' : 'construction', 0);
      })
      .catch(function (err) { console.error('completion focus load error', err); });
    return true;
  };

  /** feed 가 화면을 열 때마다 부른다(탭 바꿔 다시 들어오면 새 뿌리 · 새 상태). */
  ns.bindDesk = function (rootEl) {
    desk.day = 'all';
    desk.selected = desk.pin = null;
    desk.kind = null;
    desk.query = '';
    desk.as = 'all';
    desk.asShown = PAGE;
    // resize 는 한 번만 붙이고, 지금 화면의 뿌리(window.__FOMS_CMP_DESK_ROOT)를 그때그때 쓴다(옛 뿌리를 붙잡지 않음).
    window.__FOMS_CMP_DESK_ROOT = rootEl;
    ns.fitDesk = fit;
    if (!window.__FOMS_CMP_DESK_RESIZE_BOUND) {
      window.__FOMS_CMP_DESK_RESIZE_BOUND = true;
      window.addEventListener('resize', function () {
        var cur = window.__FOMS_CMP_DESK_ROOT;
        var cmp = window.FomsCompletion;
        if (cur && cur.isConnected && cmp && cmp.fitDesk) cmp.fitDesk(cur);
      });
    }
    rootEl.addEventListener('click', function (event) {
      var calInput = event.target.closest('.foms-cmp-day.is-cal input');
      if (calInput && calInput.showPicker) { try { calInput.showPicker(); } catch (e) { /* 막힌 브라우저는 기본 동작 */ } return; }
      var dayBtn = event.target.closest('[data-cmp-desk-day]');
      if (dayBtn) {
        desk.day = dayBtn.getAttribute('data-cmp-desk-day');
        desk.selected = null;
        desk.kind = null;
        ns.renderDesk(rootEl, ns.state);
        return;
      }
      var chip = event.target.closest('[data-cmp-asfilter]');
      if (chip) {
        desk.as = chip.getAttribute('data-cmp-asfilter');
        desk.asShown = PAGE;
        ns.renderDesk(rootEl, ns.state);
        return;
      }
      if (event.target.closest('[data-cmp-asmore]')) {
        desk.asShown += PAGE;
        ns.renderDesk(rootEl, ns.state);
        return;
      }
      var pick = event.target.closest('[data-cmp-pick]');
      if (!pick) return;
      var key = pick.getAttribute('data-cmp-pick');
      desk.selected = ns.isVisitId(key) ? key : Number(key);
      desk.kind = pick.getAttribute('data-cmp-kind') || null;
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
      desk.pin = null;
      desk.asShown = PAGE;
      ns.renderDesk(rootEl, ns.state);
    });
  };
})();
