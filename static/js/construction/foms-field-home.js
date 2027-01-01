/**
 * 폰 시공 탭 첫 화면 · 현장 상세(설계서 2026-12-09 시공팀 모바일 "시공" 화면).
 *
 * - 현장 상세 탭 바꾸기: [data-fld-tab-key] 링크를 누르면 그 자리에서 패널만 바꾸고 주소 ?tab= 을 맞춘다
 *   (history.replaceState — 뒤로 가기 줄은 늘리지 않는다). 스크립트가 없어도 링크라 서버가 같은 탭을 그린다.
 * - 도면 고르기: [data-fld-thumb] 를 누르면 큰 도면(data-fld-drawing-stage)을 그 도면으로 바꾼다.
 *   큰 도면을 누르면 숨긴 갤러리([data-fld-gallery])의 같은 순번을 눌러 기존 뷰어(erp-attachment-preview-open.js →
 *   GlobalImageViewer)로 연다. 갤러리 스크립트가 없으면 링크 그대로 새 창에서 연다.
 * - 완료 창이 'foms:cgate-evidence' {orderId, afterCount, signed} 를 내보내면 같은 주문의
 *   [data-fld-photos="<id>"] · [data-fld-signed="<id>"] · [data-fld-left="<id>"] 글을 고친다(첫 화면 카드 · 상세 모두).
 * - 주간 띠([data-fld-week]) 좌우 밀기: 손가락을 따라 띠가 움직이고, 60px 넘게 밀면 밀려 나간 뒤 숨긴
 *   [data-fld-week-prev] / [data-fld-week-next] 링크를 누른다(오른쪽으로 밀면 지난 주). 덜 밀면 제자리로 돌아온다.
 *   가로로 움직인 손가락 뒤에 오는 누름은 날짜 링크로 보내지 않는다(시안 weekcal 가, 2026-12-13).
 *
 * 문서 위임 + 싱글턴(window.__FOMS_FLD_HOME_BOUND) — 셸 조각이 바뀌어 다시 실행돼도 한 번만 묶는다.
 * jQuery · Alpine · 인라인 스타일 없음.
 */
(function () {
  'use strict';
  if (window.__FOMS_FLD_HOME_BOUND) return;
  window.__FOMS_FLD_HOME_BOUND = true;

  var TABS = ['drawing', 'info', 'done'];
  var PHOTOS_NEED_DEFAULT = 2;

  // ---- 탭 -----------------------------------------------------------------
  function setTab(root, key) {
    if (!root || TABS.indexOf(key) < 0) return;
    root.setAttribute('data-fld-tab', key);
    root.querySelectorAll('[data-fld-tab-key]').forEach(function (tab) {
      var on = tab.getAttribute('data-fld-tab-key') === key;
      tab.classList.toggle('fld-detail__tab--active', on);
      tab.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    root.querySelectorAll('[data-fld-panel]').forEach(function (panel) {
      panel.hidden = panel.getAttribute('data-fld-panel') !== key;
    });
  }

  function syncTabInUrl(key) {
    if (!window.history || typeof window.history.replaceState !== 'function') return;
    try {
      var url = new URL(window.location.href);
      if (url.searchParams.get('tab') === key) return;
      url.searchParams.set('tab', key);
      window.history.replaceState(window.history.state, '', url.toString());
    } catch (err) {
      // 주소를 못 맞춰도 화면 탭은 이미 바뀌었다 — 조용히 넘긴다.
    }
  }

  function onTabClick(ev, tab) {
    var root = tab.closest('[data-fld-detail]');
    if (!root) return;
    var key = tab.getAttribute('data-fld-tab-key');
    if (TABS.indexOf(key) < 0) return;
    ev.preventDefault();
    setTab(root, key);
    syncTabInUrl(key);
  }

  function onTabKeydown(ev, tab) {
    if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
    var list = tab.closest('[role="tablist"]');
    if (!list) return;
    var tabs = Array.prototype.slice.call(list.querySelectorAll('[data-fld-tab-key]'));
    var i = tabs.indexOf(tab);
    if (i < 0) return;
    var next = tabs[(i + (ev.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
    ev.preventDefault();
    next.focus();
    next.click();
  }

  // ---- 도면 ---------------------------------------------------------------
  // 분할시공 현장에서 다른 차수의 도면을 접어 둔 상태인가.
  function isFolded(root) {
    var box = root.querySelector('[data-fld-rounds]');
    return !!box && box.hidden;
  }

  // 다른 차수의 도면을 펴거나 접은 뒤 장수를 다시 적는다. 접으면 이번 차수의 첫 도면으로 돌아간다.
  function settleRounds(root) {
    var stage = root.querySelector('[data-fld-drawing-stage]');
    var idx = isFolded(root) || !stage ? '0' : stage.getAttribute('data-fld-index') || '0';
    var thumb = root.querySelector('[data-fld-thumb="' + idx + '"]');
    if (thumb) selectDrawing(thumb);
  }

  function selectDrawing(thumb) {
    var root = thumb.closest('[data-fld-detail]');
    if (!root) return;
    var idx = parseInt(thumb.getAttribute('data-fld-thumb') || '0', 10);
    if (isNaN(idx) || idx < 0) idx = 0;
    var src = thumb.getAttribute('data-fld-src') || '';
    var stage = root.querySelector('[data-fld-drawing-stage]');
    var thumbs = root.querySelectorAll('[data-fld-thumb]');
    var shown = isFolded(root) ? root.querySelectorAll('[data-fld-thumb]:not([data-fld-other])') : thumbs;
    if (stage && src) {
      stage.setAttribute('data-fld-index', String(idx));
      stage.setAttribute('href', src);
      var img = stage.querySelector('[data-fld-drawing-img]');
      if (img) {
        img.src = thumb.getAttribute('data-fld-pic') || src;   // PDF 는 'PDF' 글자 그림
        img.alt = thumb.getAttribute('data-fld-title') || '도면';
      }
      var count = stage.querySelector('[data-fld-drawing-count]');
      if (count) count.textContent = (idx + 1) + ' / ' + shown.length;
    }
    thumbs.forEach(function (t) {
      var on = t === thumb;
      t.classList.toggle('fld-detail__thumb--selected', on);
      t.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  function openDrawingViewer(ev, stage) {
    var root = stage.closest('[data-fld-detail]');
    var gallery = root && ((isFolded(root) && root.querySelector('[data-fld-gallery="round"]')) || root.querySelector('[data-fld-gallery]'));
    if (!gallery) return;
    if (typeof window.fomsMountErpAttachmentPreviewGalleries === 'function') {
      window.fomsMountErpAttachmentPreviewGalleries(root);
    }
    // 갤러리 스크립트가 묶지 않았으면(뷰어 없음) 링크 그대로 새 창에서 연다.
    if (!gallery._fomsErpAttachmentPreviewGalleryBound) return;
    var nodes = gallery.querySelectorAll('[data-foms-erp-attachment-view-url]');
    // 갤러리에는 그림만 있다. PDF 는 여기 없어서 링크 그대로 새 창에서 열린다.
    var href = stage.getAttribute('href') || '';
    var node = Array.prototype.find.call(nodes, function (n) {
      return n.getAttribute('data-foms-erp-attachment-view-url') === href;
    });
    if (!node) return;
    ev.preventDefault();
    node.click();
  }

  // ---- 완료 증빙(사진 장수 · 서명) ------------------------------------------
  function sameOrder(attr, orderId) {
    var want = String(orderId);
    return Array.prototype.filter.call(document.querySelectorAll('[' + attr + ']'), function (el) {
      return el.getAttribute(attr) === want;
    });
  }

  function photosNeed(el) {
    var n = parseInt(el.getAttribute('data-fld-photos-need') || '', 10);
    return isNaN(n) || n < 1 ? PHOTOS_NEED_DEFAULT : n;
  }

  function applyEvidence(detail) {
    if (!detail || detail.orderId == null || detail.orderId === '') return;
    var after = parseInt(detail.afterCount, 10);
    if (isNaN(after) || after < 0) after = 0;
    var signed = !!detail.signed;

    sameOrder('data-fld-photos', detail.orderId).forEach(function (el) {
      var need = photosNeed(el);
      // 글 모양은 그리는 쪽이 data-fld-photos-format 으로 정한다({n} = 올린 장수, {need} = 필요한 장수, {left} = 남은 장수).
      var fmt = el.getAttribute('data-fld-photos-format') || '{n}/{need}장';
      el.textContent = fmt
        .replace('{n}', String(after))
        .replace('{need}', String(need))
        .replace('{left}', String(Math.max(0, need - after)));
      el.setAttribute('data-fld-ok', after >= need ? '1' : '0');
    });

    sameOrder('data-fld-signed', detail.orderId).forEach(function (el) {
      el.textContent = signed
        ? (el.getAttribute('data-fld-signed-yes') || '서명 받음')
        : (el.getAttribute('data-fld-signed-no') || '서명 받기 전');
      el.setAttribute('data-fld-ok', signed ? '1' : '0');
    });

    sameOrder('data-fld-left', detail.orderId).forEach(function (el) {
      var left = Math.max(0, photosNeed(el) - after);
      var parts = [];
      if (left) parts.push('시공 후 사진 ' + left + '장');
      if (!signed) parts.push('고객 서명');
      el.textContent = parts.length ? '남은 일: ' + parts.join(' · ') : '완료할 준비가 끝났습니다.';
      el.setAttribute('data-fld-ok', parts.length ? '0' : '1');
    });
  }

  // ---- 주간 띠 좌우 밀기 ----------------------------------------------------
  var WEEK_SWIPE_PX = 60;
  var LEAVE_MS = 220;
  var drag = null;
  var swallowClickUntil = 0;

  function weekDragStart(ev) {
    if (ev.touches.length !== 1) { drag = null; return; }
    var strip = ev.target && ev.target.closest && ev.target.closest('[data-fld-week]');
    if (!strip || strip.classList.contains('is-leaving')) { drag = null; return; }
    var p = ev.touches[0];
    drag = { strip: strip, x: p.clientX, y: p.clientY, dx: 0, axis: '' };
  }

  function weekDragMove(ev) {
    if (!drag || ev.touches.length !== 1) return;
    var p = ev.touches[0];
    var dx = p.clientX - drag.x;
    var dy = p.clientY - drag.y;
    if (!drag.axis) {
      if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
      drag.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
      if (drag.axis === 'x') drag.strip.classList.remove('is-settling');
    }
    if (drag.axis !== 'x') return;
    drag.dx = dx;
    drag.strip.classList.add('is-dragging');
    drag.strip.style.setProperty('--fld-week-drag', dx + 'px');
  }

  function weekDragEnd() {
    if (!drag) return;
    var d = drag;
    drag = null;
    if (d.axis !== 'x') return;
    swallowClickUntil = Date.now() + 400;
    var strip = d.strip;
    strip.classList.remove('is-dragging');
    var link = Math.abs(d.dx) > WEEK_SWIPE_PX
      ? document.querySelector(d.dx > 0 ? '[data-fld-week-prev]' : '[data-fld-week-next]')
      : null;
    if (!link) {
      strip.classList.add('is-settling');
      strip.style.setProperty('--fld-week-drag', '0px');
      return;
    }
    strip.classList.add('is-leaving');
    strip.style.setProperty('--fld-week-drag', (d.dx > 0 ? 1 : -1) * strip.offsetWidth + 'px');
    window.setTimeout(function () { link.click(); }, LEAVE_MS);
  }

  document.addEventListener('touchstart', weekDragStart, { passive: true });
  document.addEventListener('touchmove', weekDragMove, { passive: true });
  document.addEventListener('touchend', weekDragEnd);
  document.addEventListener('touchcancel', weekDragEnd);
  document.addEventListener('click', function (ev) {
    if (Date.now() > swallowClickUntil) return;
    if (ev.target && ev.target.closest && ev.target.closest('[data-fld-week]')) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }, true);
  // 뒤로 가기로 되살아난 화면(bfcache)이면 밀려 나간 띠를 제자리에 둔다.
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('[data-fld-week].is-leaving').forEach(function (strip) {
      strip.classList.remove('is-leaving', 'is-settling', 'is-dragging');
      strip.style.removeProperty('--fld-week-drag');
    });
  });

  // ---- 문서 위임 ------------------------------------------------------------
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    if (ev.defaultPrevented || ev.button > 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
    var tab = t.closest('[data-fld-tab-key]');
    if (tab) { onTabClick(ev, tab); return; }
    var thumb = t.closest('[data-fld-thumb]');
    if (thumb) { ev.preventDefault(); selectDrawing(thumb); return; }
    var more = t.closest('[data-spl-more]');
    var rounds = more && more.closest('[data-fld-detail]');
    // 상자를 펴고 접는 일은 분할시공 스크립트가 맡으므로 그 뒤에 센다.
    if (rounds) { window.setTimeout(function () { settleRounds(rounds); }, 0); return; }
    var stage = t.closest('[data-fld-drawing-stage]');
    if (stage) openDrawingViewer(ev, stage);
  });

  document.addEventListener('keydown', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var tab = t.closest('[data-fld-tab-key]');
    if (tab) onTabKeydown(ev, tab);
  });

  document.addEventListener('foms:cgate-evidence', function (ev) {
    applyEvidence(ev && ev.detail);
  });

  window.FomsFieldHome = { setTab: setTab, applyEvidence: applyEvidence };
})();
