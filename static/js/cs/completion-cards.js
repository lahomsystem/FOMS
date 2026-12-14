/**
 * 완료 탭 — 폰 화면 그리기(시안 ① Main · ④ Sales · ⑤ Boss, 2026-12-14).
 * 상태 · 불러오기는 completion-feed.js, PC 는 completion-desk.js, 보기 창은 completion-viewer.js.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};

  function escapeHtml(s) {
    if (s == null || s === '') return '';
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function escapeAttr(s) {
    if (s == null || s === '') return '';
    return escapeHtml(s).replace(/'/g, '&#39;');
  }
  ns.esc = escapeHtml;
  ns.attr = escapeAttr;

  var ICON = {
    check: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5"/></svg>',
    wrench: '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M21.7 6.3a6 6 0 0 1-7.9 7.2L6 21.3a2.4 2.4 0 0 1-3.4-3.4l7.8-7.8a6 6 0 0 1 7.2-7.9l-3.8 3.8.6 3 3 .6z"/></svg>',
    crew: '<svg width="18" height="14" viewBox="0 0 30 22" fill="#6c6686" aria-hidden="true"><circle cx="15" cy="5.5" r="5"/><circle cx="5.5" cy="7.5" r="3.6"/><circle cx="24.5" cy="7.5" r="3.6"/><path d="M6 22c0-5.5 4-9 9-9s9 3.5 9 9zM0 20c0-4 2.5-6.5 5.5-6.5 1.4 0 2.6.4 3.5 1.2C7 16 5.8 18 5.6 20zM30 20c0-4-2.5-6.5-5.5-6.5-1.4 0-2.6.4-3.5 1.2 2 1.3 3.2 3.3 3.4 5.3z"/></svg>',
    photo: '<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true"><path d="M3 4h18a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm2 13h14l-4.5-6-3.5 4.5-2.5-3z"/><circle cx="8" cy="8.5" r="1.8"/></svg>',
    camera: '<svg width="17" height="16" viewBox="0 0 24 22" fill="#6c5ce7" aria-hidden="true"><path d="M8 1h8l2 3h4a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h4zm4 6a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z"/></svg>',
    phone: '<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true"><path d="M6.6 2.2 9.4 5a1.5 1.5 0 0 1 .1 2L8 8.9a13 13 0 0 0 7.1 7.1l1.9-1.5a1.5 1.5 0 0 1 2 .1l2.8 2.8a1.5 1.5 0 0 1 0 2.1L20.3 21C18 23.2 10.5 21 6.7 17.3 3 13.5.8 6 3 3.7l1.5-1.5a1.5 1.5 0 0 1 2.1 0z"/></svg>',
    route: '<svg width="16" height="16" viewBox="0 0 24 24" fill="#6c5ce7" aria-hidden="true"><path d="M22 2 2 10.5l8.6 2.9L13.5 22z"/></svg>',
    arrow: '<svg class="foms-cmp-row__arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#6c5ce7" stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>'
  };
  ns.ICON = ICON;

  function isVideo(p) { return String(p.file_type || '').toLowerCase().indexOf('video') !== -1; }
  ns.isVideo = isVideo;
  ns.buildPhotos = function (order, kind) {
    var want = kind === 'as' ? 'as' : 'construction';
    return (order.construction_photos || []).filter(function (p) { return (p.category || 'construction') === want; });
  };

  /** 작은 그림 칸 하나. 동영상은 재생 표시만 둔다. 사진은 작은 주소(small_url)를 먼저 쓴다. */
  function thumbInner(photo) {
    if (isVideo(photo)) return '<span class="foms-cmp-thumb__play" aria-hidden="true">&#9654;</span>';
    return '<img src="' + escapeAttr(photo.small_url || photo.view_url || '#') + '" alt="" loading="lazy">';
  }

  /** 4칸 작은 그림(시안 ① 87-91): 5장 이상이면 넷째 칸이 "+(n-3)". */
  ns.thumbsHtml = function (order, kind, extraClass) {
    var photos = ns.buildPhotos(order, kind);
    if (!photos.length) return '';
    var n = photos.length;
    var html = '<div class="foms-cmp-thumbs' + (extraClass ? ' ' + extraClass : '') + '">';
    photos.slice(0, 4).forEach(function (p, i) {
      if (i === 3 && n > 4) {
        html += '<button type="button" class="foms-cmp-thumb is-more" data-cmp-view="' + order.id + '" data-kind="' + kind + '" data-index="3" aria-label="사진 크게 보기">+' + (n - 3) + '</button>';
        return;
      }
      html += '<button type="button" class="foms-cmp-thumb" data-cmp-view="' + order.id + '" data-kind="' + kind + '" data-index="' + i + '" aria-label="사진 크게 보기">' + thumbInner(p) + '</button>';
    });
    return html + '</div>';
  };

  function chipDone(withIcon) {
    return '<span class="foms-cmp-chip' + (withIcon ? ' has-icon' : '') + '">' + (withIcon ? ICON.check : '') + '완료</span>';
  }
  function chipAsOpen(withIcon) {
    return '<span class="foms-cmp-chip is-alert' + (withIcon ? ' has-icon' : '') + '">' + (withIcon ? ICON.wrench : '') + 'AS 접수</span>';
  }
  function photoChip(n) {
    return n > 0 ? '<span class="foms-cmp-chip">사진 ' + n + '</span>' : '<span class="foms-cmp-chip is-alert">사진 없음</span>';
  }
  ns.photoChip = photoChip;

  function top(when, chips, id) {
    return '<div class="foms-cmp-card__top"><span class="foms-cmp-card__when">' + escapeHtml(when) + '</span>' + chips +
      '<span class="foms-cmp-card__no">#' + id + '</span></div>';
  }
  function firstWorker(o) { return (o.workers && o.workers[0]) || ''; }
  ns.firstWorker = firstWorker;
  ns.asText = function (o) { return String(o.as_content_text || '').trim(); };
  ns.hhmm = function (o) { return (o.completed_at || '').slice(11, 16); };
  ns.asWhen = function (o) { return o.as_visit_label || '날짜 미정'; };

  /** ① 오늘 끝낸 것 카드(시안 72-101). */
  ns.cardToday = function (o, canUpload) {
    var isAs = o.status === 'AS_COMPLETED';
    var count = o.photo_count || 0;
    var crew = o.worker_count ? '<div class="foms-cmp-card__crew">' + ICON.crew + escapeHtml(o.worker_count + '명 · ' + firstWorker(o)) + '</div>' : '';
    var time = ns.hhmm(o);
    var posted = isAs
      ? '오늘 ' + (time ? time + ' ' : '') + 'AS 완료' + (ns.asText(o) ? ' · ' + ns.asText(o) : '')
      : '오늘 ' + (time ? time + ' ' : '') + '완료';
    var viewBtn = '<button type="button" class="foms-cmp-btn" data-cmp-view="' + o.id + '" data-kind="construction" data-index="0"' + (count ? '' : ' disabled') + '>' +
      ICON.photo + (count ? '사진 ' + count + '장 보기' : '사진 없음') + '</button>';
    var upBtn = canUpload ? '<button type="button" class="foms-cmp-btn" data-cmp-upload="' + o.id + '">' + ICON.camera + '사진 더 올리기</button>' : '';
    return '<article class="foms-cmp-card" data-order-id="' + o.id + '">' +
      top('오늘', chipDone(true) + (isAs ? '<span class="foms-cmp-chip is-alert">AS</span>' : ''), o.id) +
      '<strong class="foms-cmp-card__name">' + escapeHtml(o.customer_name) + '</strong>' +
      (o.address ? '<div class="foms-cmp-card__sub">' + escapeHtml(o.address) + '</div>' : '') + crew +
      ns.thumbsHtml(o, 'construction') +
      '<div class="foms-cmp-actions">' + viewBtn + upBtn + '</div>' +
      '<div class="foms-cmp-card__posted">' + escapeHtml(posted) + '</div></article>';
  };

  /** ① 가야 할 AS 카드(시안 103-133). */
  ns.cardAsField = function (o) {
    var asPhotos = ns.buildPhotos(o, 'as');
    var strip = asPhotos.length
      ? '<div class="foms-cmp-thumbs is-small">' + asPhotos.slice(0, 2).map(function (p, i) {
        return '<button type="button" class="foms-cmp-thumb" data-cmp-view="' + o.id + '" data-kind="as" data-index="' + i + '" aria-label="고객이 보낸 사진 크게 보기">' + thumbInner(p) + '</button>';
      }).join('') + '<span class="foms-cmp-thumbs__caption">고객이 보낸 사진 ' + asPhotos.length + '장</span></div>'
      : '';
    var tel = o.phone ? '<a class="foms-cmp-btn" href="tel:' + escapeAttr(String(o.phone).replace(/[^0-9+]/g, '')) + '">' + ICON.phone + '전화</a>'
      : '<button type="button" class="foms-cmp-btn" disabled>' + ICON.phone + '전화</button>';
    var map = o.address ? '<a class="foms-cmp-btn" href="https://map.kakao.com/link/search/' + encodeURIComponent(o.address) + '" target="_blank" rel="noopener">' + ICON.route + '길찾기</a>'
      : '<button type="button" class="foms-cmp-btn" disabled>' + ICON.route + '길찾기</button>';
    return '<article class="foms-cmp-card is-as" data-order-id="' + o.id + '">' +
      top(ns.asWhen(o), chipAsOpen(true), o.id) +
      '<strong class="foms-cmp-card__name">' + escapeHtml(o.customer_name) + '</strong>' +
      (o.address ? '<div class="foms-cmp-card__sub">' + escapeHtml(o.address) + '</div>' : '') +
      '<div class="foms-cmp-fix"><div class="foms-cmp-fix__title">고칠 것</div><div class="foms-cmp-fix__body">' + escapeHtml(ns.asText(o) || '적힌 내용이 없습니다') + '</div></div>' +
      strip + '<div class="foms-cmp-actions">' + tel + map + '</div></article>';
  };

  /** ④ 이번 주 시공 끝난 고객 카드. */
  ns.cardSalesWeek = function (o) {
    var worker = firstWorker(o);
    return '<article class="foms-cmp-card" data-order-id="' + o.id + '">' +
      top(o.construction_label || '-', chipDone(false), o.id) +
      '<strong class="foms-cmp-card__name">' + escapeHtml(o.customer_name) + '</strong>' +
      '<div class="foms-cmp-card__sub">' + escapeHtml(o.items_label || o.product_summary) + '</div>' +
      (worker ? '<div class="foms-cmp-card__crew">' + ICON.crew + escapeHtml('시공 기사 ' + worker) + '</div>' : '') +
      ns.thumbsHtml(o, 'construction') +
      '<button type="button" class="foms-cmp-btn is-as" data-cmp-as="' + o.id + '">' + ICON.wrench + 'AS 접수</button></article>';
  };

  /** ④ AS 진행 중 카드. */
  ns.cardSalesAs = function (o) {
    var worker = firstWorker(o);
    var parts = ['방문'];
    if (worker) parts.push('시공 기사 ' + worker);
    if (ns.asText(o)) parts.push(ns.asText(o));
    return '<article class="foms-cmp-card is-as is-tight" data-order-id="' + o.id + '" data-cmp-view="' + o.id + '" data-kind="as" data-index="0">' +
      top(ns.asWhen(o), chipAsOpen(false), o.id) +
      '<strong class="foms-cmp-card__name">' + escapeHtml(o.customer_name) + '</strong>' +
      '<div class="foms-cmp-card__sub foms-cmp-card__sub--flat">' + escapeHtml(parts.join(' · ')) + '</div></article>';
  };

  /** ① 끝난 것 한 줄(시안 135-152). */
  ns.doneRow = function (o, dateMd) {
    return '<button type="button" class="foms-cmp-row" data-cmp-view="' + o.id + '" data-kind="construction" data-index="0">' +
      '<span class="foms-cmp-row__date">' + escapeHtml(dateMd) + '</span>' +
      '<span class="foms-cmp-row__main"><span class="foms-cmp-row__name">' + escapeHtml(o.customer_name) + '</span>' +
      '<span class="foms-cmp-row__sub">' + escapeHtml(o.items_label || o.product_summary) + '</span></span>' +
      photoChip(o.photo_count || 0) + ICON.arrow + '</button>';
  };

  /** ⑤ 묶음 한 줄. */
  ns.bossRow = function (o, sub, chipHtml, kind) {
    return '<button type="button" class="foms-cmp-row" data-cmp-view="' + o.id + '" data-kind="' + kind + '" data-index="0">' +
      '<span class="foms-cmp-row__main"><span class="foms-cmp-row__name">' + escapeHtml(o.customer_name) + '<small>#' + o.id + '</small></span>' +
      '<span class="foms-cmp-row__sub">' + escapeHtml(sub) + '</span></span>' + chipHtml + ICON.arrow + '</button>';
  };

  /** 이번 주 고리(시안 ① 44-65 · ⑤): parts = [{n, color}] 순서대로 이어 그린다. */
  ns.ringHtml = function (o) {
    var C = 251.3;
    var total = Math.max(o.total, 0);
    var arcs = '';
    var offset = 0;
    o.parts.forEach(function (p) {
      if (!total || !p.n) return;
      var len = Math.round((p.n / total) * C * 10) / 10;
      arcs += '<circle cx="46" cy="46" r="40" fill="none" stroke="' + p.color + '" stroke-width="10" stroke-dasharray="' + len + ' ' + C + '"' +
        (offset ? ' stroke-dashoffset="-' + offset + '"' : '') + '/>';
      offset = Math.round((offset + len) * 10) / 10;
    });
    var legend = o.parts.map(function (p) {
      return '<li><span class="foms-cmp-dot9' + (p.cls ? ' ' + p.cls : '') + '"></span>' + escapeHtml(p.label) + ' <b>' + p.n + '</b></li>';
    }).join('');
    return '<div class="foms-cmp-ring__chart"><svg width="92" height="92" viewBox="0 0 92 92" aria-hidden="true">' +
      '<circle cx="46" cy="46" r="40" fill="none" stroke="#ffffff" stroke-width="10"/>' + arcs + '</svg>' +
      '<div class="foms-cmp-ring__center"><span class="foms-cmp-ring__big">' + o.done + '/' + total + '</span>' +
      '<span class="foms-cmp-ring__small">' + escapeHtml(o.centerLabel) + '</span></div></div>' +
      '<div class="foms-cmp-ring__text"><div class="foms-cmp-ring__range">이번 주 · ' + escapeHtml(o.range) + '</div>' +
      '<div class="foms-cmp-ring__headline">' + escapeHtml(o.headline) + '</div>' +
      '<ul class="foms-cmp-legend">' + legend + '</ul></div>';
  };

  ns.secHead = function (title, count, first) {
    return '<div class="foms-section-header foms-cmp-sec-head' + (first ? ' is-first' : '') + '"><h2>' + escapeHtml(title) + '</h2><span>' + escapeHtml(count) + '</span></div>';
  };
})();
