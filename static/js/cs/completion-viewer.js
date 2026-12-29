/**
 * 완료 탭 — ② 사진 크게 보기(시안 Viewer.dc.html) · 사진 더 올리기 · AS 접수 작은 창.
 * 사진 더 올리기는 기존 사진을 지우지 않고 덧붙인다(fomsUploadOrderAttachmentsBatch).
 * AS 접수는 POST /api/orders/<id>/as/register 를 부르기만 한다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var CLOSE_SVG = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  var PREV_SVG = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg>';
  var NEXT_SVG = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
  var viewer = null;

  function toast(text) { if (typeof window.fomsShowToast === 'function') window.fomsShowToast(text); else window.alert(text); }

  function isAndroid() { return /android/i.test(navigator.userAgent || ''); }

  /** 큰 사진은 원래 크기(view_url)로, 작은 그림 줄은 줄인 그림(small_url)으로 띄운다. */
  function photoEntry(photo) {
    return { url: photo.view_url, mid: midUrl(photo.small_url), thumb: photo.small_url || photo.view_url, filename: photo.filename, key: photo.storage_key, video: ns.isVideo(photo) };
  }

  /** 중간 크기(긴 변 640px) 주소 — 원본(평균 2.4MB)을 기다리지 않고 먼저 띄운다. 작은 그림 길이 없으면 원본 그대로. */
  function midUrl(small) { return small ? small + (small.indexOf('?') === -1 ? '?' : '&') + 'w=640' : ''; }

  /** 지금 보는 사진의 원본을 뒤에서 받아, 다 오면 조용히 바꿔 끼운다. 받은 원본은 다시 열 때 그대로 쓴다. */
  function loadFull(entry) {
    var v = viewer;
    if (!v || !entry || entry.video || !entry.mid) return;
    if (v.full[entry.url]) return;
    var img = new Image();
    img.alt = entry.filename || '';
    img.setAttribute('data-full', entry.url);
    img.onload = function () {
      if (viewer !== v) return;
      v.full[entry.url] = img;  // 받은 그림 자체를 끼운다 — 주소를 다시 넣으면 원본을 또 받는다(보기 길은 no-store)
      var shown = v.el.querySelector('.foms-cmp-viewer__frame img[data-full="' + ns.attr(entry.url) + '"]');
      if (shown && shown !== img) shown.replaceWith(img);
    };
    img.src = entry.url;
  }

  /** 앞뒤 사진은 중간 크기만 미리 받아 둔다(넘기자마자 보이게). */
  function preloadNeighbors() {
    var v = viewer;
    [-1, 1].forEach(function (d) {
      var p = v.photos[(v.index + d + v.photos.length) % v.photos.length];
      if (p && !p.video && p.mid && !v.pre[p.mid]) { v.pre[p.mid] = new Image(); v.pre[p.mid].src = p.mid; }
    });
  }

  /** 고객 사인은 사진 뒤에 따로 붙인다(흰 바탕 · 사진 수에 넣지 않음). */
  function signEntry(order) {
    var sig = order.signature;
    if (!sig || !sig.view_url) return null;
    return { url: sig.view_url, thumb: sig.small_url || sig.view_url, filename: '고객 사인', sign: true, who: sig.signed_by_name || '' };
  }

  // 뒤로 가기 = 크게 보기 닫기. 셸(erp-shell.js)이 같은 화면을 다시 읽지 않게 fomsShellKeep 표식을 단다
  // (mobile-glance-sheet.js 와 같은 방식). 표식 없이 열면 뒤로 가기가 탭을 바꾸고 창만 남아 화면이 깨졌다(12-14).
  var hist = { pushed: false, expectPop: false };
  function plainState() {
    var base = window.history.state && typeof window.history.state === 'object' ? window.history.state : {};
    var next = {};
    Object.keys(base).forEach(function (k) { if (k !== 'cmpViewer' && k !== 'fomsShellKeep') next[k] = base[k]; });
    return next;
  }
  function pushViewerState() {
    if (hist.pushed) return;
    try {
      var keep = plainState(); keep.fomsShellKeep = 1;
      window.history.replaceState(keep, '');
      var top = plainState(); top.cmpViewer = 1; top.fomsShellKeep = 1;
      window.history.pushState(top, '');
      hist.pushed = true;
    } catch (e) { hist.pushed = false; }  // 기록 실패: 닫기 단추로만 닫는다
  }
  function unkeep() { try { window.history.replaceState(plainState(), ''); } catch (e) { /* 무시 */ } }

  function closeViewer(fromPop) {
    if (!viewer) return;
    viewer.el.remove();
    document.removeEventListener('keydown', onKey, true);
    viewer = null;
    if (!fromPop && hist.pushed && window.history.state && window.history.state.cmpViewer) {
      hist.expectPop = true;
      window.history.back();
    }
    hist.pushed = false;
  }

  // 이 파일은 조각을 갈 때마다 다시 실행된다 — 전역 리스너는 completion-as-visit.js 가 한 번만 붙이고, 일은 ns 의 지금 함수가 맡는다.
  ns.onViewerPop = function () {
    if (hist.expectPop) { hist.expectPop = false; unkeep(); return; }
    // 큰 사진(공통 크게 보기)이 떠 있으면 '뒤로'는 그것만 닫고 기록을 다시 쌓아, 다음 '뒤로'가 사진 창을 닫게 한다(사장님 2026-12-20 '둘 다 고쳐').
    if (viewer && bigOpen()) { window.GlobalImageViewer.close(); hist.pushed = false; pushViewerState(); return; }
    if (viewer) { closeViewer(true); unkeep(); }
  };
  function bigOpen() { return !!(window.GlobalImageViewer && document.querySelector('#global-image-viewer[aria-hidden="false"]')); }
  // 셸이 다른 화면으로 바꾸면 몸(body)에 붙인 창 · 작은 창을 함께 치운다(다른 화면엔 이 CSS 가 없다).
  ns.onViewerSwap = function () {
    closeViewer(true);
    document.querySelectorAll('.foms-cmp-sheet').forEach(function (el) { el.remove(); });
  };

  function onKey(event) {
    if (!viewer || bigOpen()) return;  // 공통 크게 보기 창이 열려 있으면 그쪽 키
    if (event.key === 'Escape') closeViewer();
    else if (event.key === 'ArrowLeft') step(-1);
    else if (event.key === 'ArrowRight') step(1);
  }

  function step(delta) {
    var n = viewer.photos.length;
    if (n < 2) return;
    viewer.index = (viewer.index + delta + n) % n;
    paint();
  }

  function dateWord(order, kind) {
    if (kind === 'as') return (order.as_visit_date ? String(order.as_visit_date).slice(5, 10) : '날짜 미정') + ' AS';
    return (order.construction_iso ? order.construction_iso.slice(5, 10) : '날짜 미정') + ' ' + (order.visit_word || '시공');
  }

  function paint() {
    var v = viewer;
    var o = v.order;
    var cur = v.photos[v.index];
    var n = v.photos.filter(function (p) { return !p.sign; }).length;
    var where = cur && cur.sign ? '고객 사인' + (cur.who ? ' · ' + cur.who : '') : (n ? (v.index + 1) + ' / ' + n + '장' : '사진 없음');
    var frame = cur
      ? (cur.video ? '<video src="' + ns.attr(cur.url) + '" controls playsinline preload="metadata"></video>' : '<img src="' + ns.attr(cur.mid || cur.url) + '" data-full="' + ns.attr(cur.url) + '" alt="' + ns.attr(cur.filename || '') + '">')
      : '';
    var nav = v.photos.length > 1
      ? '<button type="button" class="foms-cmp-viewer__icon foms-cmp-viewer__nav is-prev" data-viewer-step="-1" aria-label="앞 사진">' + PREV_SVG + '</button>' +
        '<button type="button" class="foms-cmp-viewer__icon foms-cmp-viewer__nav is-next" data-viewer-step="1" aria-label="다음 사진">' + NEXT_SVG + '</button>'
      : '';
    var chips = v.photos.map(function (p, i) {
      var inner = p.video ? '&#9654;' : '<img src="' + ns.attr(p.thumb) + '" alt="" loading="lazy">';
      var label = p.sign ? '<span class="foms-cmp-viewer__strip-label">사인</span>' : '';
      return label + '<button type="button" class="foms-cmp-viewer__chip' + (p.sign ? ' is-sign' : '') + (i === v.index ? ' is-active' : '') + '" data-viewer-go="' + i + '" aria-label="' + (p.sign ? '고객 사인 보기' : '사진 고르기') + '">' + inner + '</button>';
    });
    var strip = v.kind === 'as' ? chips.join('') : ns.viewerStripHtml(o, chips);
    var memoTitle = v.kind === 'as' ? '고칠 것' : '기사님이 남긴 말';
    var memoBody = v.kind === 'as' ? ns.asText(o) : String(o.completion_note || '').trim();
    var crew = v.kind === 'as' ? '' : ns.workerItemsHtml(o, true);
    var upload = ns.state && ns.state.canUpload && !o.no_upload  // 다녀온 날 줄(AS · 시공 불가 · 일부 시공): 여기서 올리면 그날 줄에 안 붙는다
      ? '<div class="foms-cmp-viewer__actions"><button type="button" class="foms-cmp-viewer__upload" data-viewer-upload>사진 더 올리기</button></div>'
      : '';
    v.el.querySelector('.foms-cmp-viewer__panel').innerHTML =
      '<header class="foms-cmp-viewer__head"><div class="foms-cmp-viewer__titles">' +
      '<strong>' + ns.esc(o.customer_name || '') + ' · #' + o.id + '</strong>' +
      '<span>' + ns.esc(dateWord(o, v.kind)) + '<i>' + ns.esc(where) + '</i></span></div>' +
      '<button type="button" class="foms-cmp-viewer__icon" data-viewer-close aria-label="닫기">' + CLOSE_SVG + '</button></header>' +
      '<div class="foms-cmp-viewer__stage"><div class="foms-cmp-viewer__frame' + (cur && cur.sign ? ' is-sign' : '') + '">' + frame + '</div>' + nav + '</div>' + (v.kind === 'as' ? '' : ns.viewerWhoHtml(o, v.index)) +
      (v.photos.length > 1 ? '<div class="foms-cmp-viewer__strip">' + strip + '</div>' : '') +
      '<div class="foms-cmp-viewer__memo">' + (crew ? '<div class="foms-cmp-viewer__memo-title">시공 기사</div><div class="foms-cmp-viewer__memo-body">' + crew + '</div>' : '') + '<div class="foms-cmp-viewer__memo-title">' + memoTitle + '</div>' +
      '<div class="foms-cmp-viewer__memo-body">' + ns.esc(memoBody || '없음') + '</div></div>' + upload + (ns.viewerAsideHtml ? ns.viewerAsideHtml(v, cur) : '');
    var shown = v.el.querySelector('.foms-cmp-viewer__frame img');
    if (shown && cur && v.full[cur.url]) shown.replaceWith(v.full[cur.url]);  // 이미 받은 원본은 다시 받지 않는다
    else if (shown && cur && cur.mid) {
      // 중간 크기가 아직 없으면 길이 원본을 대신 보낸다 — 그때는 원본을 또 받지 않는다(같은 사진 두 번 받기 방지).
      shown.addEventListener('load', function () {
        if (Math.max(shown.naturalWidth, shown.naturalHeight) > 700) v.full[cur.url] = shown;
        else loadFull(cur);
      }, { once: true });
    }
    if (v.photos.length > 1) preloadNeighbors();
    var active = v.el.querySelector('.foms-cmp-viewer__chip.is-active');
    if (active && active.scrollIntoView) active.scrollIntoView({ block: 'nearest', inline: 'center' });
  }

  /** 사진을 누르면 FOMS 공통 사진 크게 보기 창으로(휠 · 두 손가락 · 끌기 확대는 그 창 몫). */
  function openBig() {
    if (!window.GlobalImageViewer || !window.GlobalImageViewer.open) return;
    window.GlobalImageViewer.open(viewer.photos.map(function (p) { return { view_url: p.url, filename: p.filename, key: p.key }; }), viewer.index);
  }

  ns.openViewer = function (order, kind, index) {
    if (!order) return;
    if (viewer) { viewer.el.remove(); document.removeEventListener('keydown', onKey, true); viewer = null; }  // 기록은 그대로 다시 쓴다
    var photos = ns.buildPhotos(order, kind === 'as' ? 'as' : 'construction').map(photoEntry);
    var sign = kind === 'as' ? null : signEntry(order);
    if (sign) photos.push(sign);
    var el = document.createElement('div');
    el.className = 'foms-cmp foms-cmp-viewer';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-label', '사진 크게 보기');
    el.innerHTML = '<div class="foms-cmp-viewer__panel"></div>';
    document.body.appendChild(el);
    viewer = { el: el, order: order, kind: kind === 'as' ? 'as' : 'construction', photos: photos, full: {}, pre: {}, index: Math.min(Math.max(index || 0, 0), Math.max(photos.length - 1, 0)) };
    paint();
    pushViewerState();
    document.addEventListener('keydown', onKey, true);
    el.addEventListener('click', function (event) {
      if (event.target === el || event.target.closest('[data-viewer-close]')) { closeViewer(); return; }
      var stepBtn = event.target.closest('[data-viewer-step]');
      if (stepBtn) { step(parseInt(stepBtn.getAttribute('data-viewer-step'), 10)); return; }
      var go = event.target.closest('[data-viewer-go]');
      if (go) { viewer.index = parseInt(go.getAttribute('data-viewer-go'), 10) || 0; paint(); return; }
      if (event.target.closest('[data-viewer-upload]')) ns.pickUpload(viewer.order);
      if (event.target.closest('.foms-cmp-viewer__frame img')) openBig();
    });
  };

  /** 사진 더 올리기: 갤러리 · 앨범에서 고른다(카메라만 열리지 않게 data-foms-no-capture). */
  ns.pickUpload = function (order) {
    if (!order || typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return;
    var input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;
    // 안드로이드 삼성 갤러리 앨범이 보이게 하는 가짜 형식 — 지우지 않는다.
    input.accept = 'image/*,video/*' + (isAndroid() ? ',application/x-foms-gallery' : '');
    input.setAttribute('data-foms-no-capture', '');
    input.hidden = true;
    document.body.appendChild(input);
    input.addEventListener('change', async function () {
      var files = Array.prototype.slice.call(input.files || []);
      input.remove();
      if (!files.length) return;
      var btns = document.querySelectorAll('[data-viewer-upload], [data-cmp-upload="' + order.id + '"]');
      btns.forEach(function (b) { b.disabled = true; });
      toast('사진 ' + files.length + '장을 올리는 중입니다');
      try {
        var result = await window.fomsUploadOrderAttachmentsBatch({
          orderId: order.id,
          files: files,
          folder: 'orders/' + order.id + '/attachments',
          category: 'construction',
          useDirectUpload: !!(ns.state && ns.state.directUpload)
        });
        var ok = (result && result.ok) || 0;
        toast(ok === files.length ? '사진 ' + ok + '장을 더 올렸습니다' : '사진 ' + files.length + '장 가운데 ' + ok + '장만 올라갔습니다');
        closeViewer();
        if (ok && ns.reload) await ns.reload();
      } catch (err) {
        console.error('completion photo upload error', err);
        toast('사진을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.');
      } finally {
        btns.forEach(function (b) { b.disabled = false; });
      }
    });
    input.click();
  };

  function closeSheet(sheet) { if (sheet) sheet.remove(); }

  /** AS 접수: 고칠 것을 적어 보낸다. */
  ns.openAsSheet = function (order) {
    if (!order) return;
    closeSheet(document.querySelector('.foms-cmp-sheet'));
    var sheet = document.createElement('div');
    sheet.className = 'foms-cmp foms-cmp-sheet';
    sheet.setAttribute('role', 'dialog');
    sheet.setAttribute('aria-modal', 'true');
    sheet.setAttribute('aria-label', 'AS 접수');
    sheet.innerHTML = '<form class="foms-cmp-sheet__panel" novalidate>' +
      '<h2 class="foms-cmp-sheet__title">AS 접수</h2>' +
      '<div class="foms-cmp-sheet__who">' + ns.esc(order.customer_name || '') + ' · #' + order.id + '</div>' +
      '<textarea name="as_content" placeholder="고칠 것을 적어 주세요" aria-label="고칠 것"></textarea>' +
      '<p class="foms-cmp-sheet__msg" data-sheet-msg hidden></p>' +
      '<div class="foms-cmp-actions"><button type="button" class="foms-cmp-btn" data-sheet-cancel>취소</button>' +
      '<button type="submit" class="foms-cmp-btn is-as">접수</button></div></form>';
    document.body.appendChild(sheet);
    var form = sheet.querySelector('form');
    var area = sheet.querySelector('textarea');
    var msg = sheet.querySelector('[data-sheet-msg]');
    area.focus();
    sheet.addEventListener('click', function (event) {
      if (event.target === sheet || event.target.closest('[data-sheet-cancel]')) closeSheet(sheet);
    });
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var text = area.value.trim();
      if (!text) { msg.textContent = '고칠 것을 적어 주세요.'; msg.hidden = false; area.focus(); return; }
      var submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      try {
        var res = await fetch('/api/orders/' + encodeURIComponent(order.id) + '/as/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          credentials: 'same-origin',
          body: JSON.stringify({ as_content: text, source_screen: 'erp_completion_dashboard' })
        });
        var data = await res.json();
        if (!data || !data.success) throw new Error((data && (data.message || data.error)) || 'AS 접수를 하지 못했습니다.');
        closeSheet(sheet);
        toast('AS 를 접수했습니다');
        if (ns.reload) await ns.reload();
      } catch (err) {
        msg.textContent = (err && err.message) || '네트워크 문제로 접수하지 못했습니다.';
        msg.hidden = false;
      } finally {
        submit.disabled = false;
      }
    });
  };
})();
