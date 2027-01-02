/* 생산 파트 도면 카드 — 보는 쪽(쓰기 없음). 설계서 §15.6 칸 단추 · '크게 보기'(시안 f63), P15-5.
 * 읽기 전용 직원도 싣는다(D55): 칸 단추 셋(보이기/숨기기만, 새 요청 없음) · 크게 보기(원본 한 장 · 같은 주문 장끼리 ◀ ▶ ·
 * 그 자리에서 손가락 확대 · 이동 — foms-production-parts-zoom.js, 사장님 2026-11-27 두 번째 확대 화면 없앰) ·
 * 그림을 못 받으면(원본 없음 404) 깨진 그림 대신 글.
 * 날 고르기 · 날 주소('도면 카드' 탭 포함)는 foms-production-home-days.js — 받아 끼운 장도 화면(root) 위임이라 그대로 묶여 있다.
 * 크게 보기의 큰 단추는 카드 단추를 대신 누른다(같은 확인 창 — 쓰기는 foms-production-parts.js 몫, 이 파일엔 fetch 없음).
 * 설정은 data-foms-parts-config(safeJsonParse). 셸 조각 교체로 다시 실행된다(11-14): 화면(root) 리스너는 화면마다 한 번
 * (window.__FOMS_PROD_PARTS_BOUND.viewer = 지금 화면), 문서 리스너는 문서에 한 번(.viewerDoc) 달고 지금 화면의 FomsPartsBoard 를 부른다.
 * 펜 기록(설계서 2026-11-28-production-pen-record §6-2 · §6-3, 스위치 켬 = 머리 줄 [data-pp-pbar]): 장 묶음(기록 있으면 점) · [생산 기록 | 원본](그림 주소만,
 * 처음 쪽 = pen.first) · 쓴 사람 시각 · [기록 쓰기](쓰기 JS 둘을 처음 누를 때 받는다). 쓰는 동안(FomsPen.editing)은 다시 그리지 않는다(30초 받아 오기에도 그대로). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var holder = root && root.querySelector('[data-foms-parts-config]');
  if (!root || !holder) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.viewer === root) { return; }
  bound.viewer = root;

  function safeJsonParse(value, fallback) {
    try { var text = String(value || '').trim(); return text ? JSON.parse(text) : fallback; } catch (e) { return fallback; }
  }
  function toArr(list) { return [].slice.call(list || []); }

  var cfg = safeJsonParse(holder.getAttribute('data-foms-parts-config'), {}) || {};
  var needTab = document.querySelector('[data-pp-view="need"]'); // 칸 이름 = 템플릿 글(파트 계정 '내 작업', 반장 · 보기만 '작업 중')
  var EMPTY_TEXT = { need: ((needTab && needTab.firstChild && String(needTab.firstChild.textContent || '').trim()) || '작업 중') + ' 도면이 없어요.', done: '완료한 도면이 없어요.' };
  var BROKEN_TEXT = '그림을 못 불러왔어요';

  // ── 그림을 못 받을 때: 그림을 숨기고 그 자리에 글(카드 · 크게 보기 같은 글, 인라인 오류 속성 없음) ──
  function markBroken(img) {
    var box = img && img.parentNode;
    if (!box || !img.getAttribute('src')) { return; }
    img.hidden = true;
    box.classList.add('is-broken');
    if (box.querySelector('.pp-broken')) { return; }
    var note = document.createElement('span');
    note.className = 'pp-broken';
    note.textContent = BROKEN_TEXT;
    box.appendChild(note);
  }
  function clearBroken(img) {
    var box = img && img.parentNode;
    if (!box) { return; }
    box.classList.remove('is-broken');
    var note = box.querySelector('.pp-broken');
    if (note) { box.removeChild(note); }
    img.hidden = false;
  }

  // ── 칸 단추 셋: 전체 도면 · 작업 필요 · 완료(보이기/숨기기만) ──
  function paneOf(el) { return el && el.closest('[data-pp-pane]'); }
  function cardsOf(pane) { return toArr(pane.querySelectorAll('[data-pp-card]')); }
  function inView(card, view) {
    if (view === 'need') { return card.getAttribute('data-in-need') === '1'; }
    if (view === 'done') { return card.getAttribute('data-in-done') === '1'; }
    return true;
  }
  function applyView(pane, view) {
    if (!pane) { return; }
    view = view || pane.getAttribute('data-pp-on') || 'all';
    pane.setAttribute('data-pp-on', view);
    toArr(pane.querySelectorAll('[data-pp-view]')).forEach(function (tab) {
      var on = tab.getAttribute('data-pp-view') === view;
      tab.classList.toggle('is-on', on);
      tab.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    var grid = pane.querySelector('[data-pp-grid]');
    if (grid) {
      grid.classList.toggle('is-need', view === 'need');
      grid.classList.toggle('is-done', view === 'done');
    }
    var shown = 0;
    cardsOf(pane).forEach(function (card) {
      var ok = inView(card, view);
      card.hidden = !ok;
      if (ok) { shown += 1; }
    });
    var empty = pane.querySelector('[data-pp-empty]');
    if (empty) {
      if (!empty.hasAttribute('data-pp-empty-all')) { empty.setAttribute('data-pp-empty-all', empty.textContent); }
      empty.textContent = EMPTY_TEXT[view] || empty.getAttribute('data-pp-empty-all');
      empty.hidden = shown > 0;
    }
  }

  // ── 크게 보기 ──
  var viewer = root.querySelector('[data-pp-viewer]');
  var vImg = viewer && viewer.querySelector('[data-pp-v-img]');
  var state = { list: [], index: 0, opener: null, show: 'orig' };
  var pen = cfg.pen || {};
  var pbar = viewer && viewer.querySelector('[data-pp-pbar]');
  var OLD_TEXT = "도면이 바뀌었어요 · 앞 기록은 주문 첨부 '생산'에 있어요";
  function cardText(card, sel) {
    var el = card.querySelector(sel);
    return el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  }
  function fillActions(card) {
    var box = viewer.querySelector('[data-pp-v-act]');
    box.textContent = '';
    var buttons = toArr(card.querySelectorAll('[data-pp-actbox] [data-pp-act]'));
    var badge = toArr(card.querySelectorAll('[data-pp-actbox] .fph-wi')).filter(function (el) {
      return !el.classList.contains('pp-only-need') && !el.classList.contains('pp-only-done');
    })[0];
    // 완료 줄 글 — 완료된 도면의 카드가 지금 완료 줄(글 + [<파트> 완료 취소])을 보여 주면 창에도 그 글("재단 완료 · 김재단")을
    // 단추 앞에 한 번. 단추 목록은 그대로(사장님 11-27 "단추는 그대로, 글만 더하기"). 자기 몫만 완료("재단 1/2 완료") · 기본 줄은 그대로
    var grid = card.closest('.pp-grid');
    var row = card.querySelector('[data-pp-actbox] .pp-undo-row');
    var line = row && card.getAttribute('data-state') === 'done' && !(grid && grid.classList.contains('is-need')) ? row : null;
    // 기본인 재단 장 — 하늘색 "기본 이시영"을 단추 앞에(내가 누른 장도, 2026-12-23)
    if (!line && card.getAttribute('data-state') === 'basic' && (card.getAttribute('data-part') || cfg.part) === 'cut') { line = row || card.querySelector('[data-pp-actbox] .pp-held'); }
    (buttons.length ? (line ? [line].concat(buttons) : buttons) : (badge ? [badge] : [])).forEach(function (el) {
      var copy = el.cloneNode(true);
      copy.classList.remove('pp-only-need', 'pp-only-done', 'pp-not-need', 'pp-not-done', 'pp-act', 'pp-undo-row');
      if (el === line) { toArr(copy.querySelectorAll('button')).forEach(function (b) { b.parentNode.removeChild(b); }); } // 글만(단추는 아래에서 한 번)
      if (copy.hasAttribute('data-pp-act')) {
        copy.setAttribute('data-pp-proxy', copy.getAttribute('data-pp-act'));
        copy.removeAttribute('data-pp-act');
      }
      box.appendChild(copy);
    });
  }
  function noted(card) { return !!(card && card.hasAttribute('data-note-v')); } // ── 펜 기록 머리 줄(스위치 꺼짐이면 pbar 가 없어 아무 일 없음) ──
  function viewable(card) { return noted(card) && !!card.getAttribute('data-note-url'); } // 합친 그림만 첨부에서 지워지면 주소가 빈 글 — 원본만
  function penEditing() { var p = window.FomsPen; return !!(p && p.editing && p.editing(viewer)); }
  function showOf(card) { var o = window.FomsPenOwners; return o ? o.first(card, pen) : pen.first && viewable(card) ? 'note' : 'orig'; }
  function pickShow() { state.show = showOf(state.list[state.index]); } // 이름 단추(pen-owners.js) — 없으면 옛 [생산 기록 | 원본]
  function srcOf(card, show) { var o = window.FomsPenOwners; return (o ? o.src(card, show) : card.getAttribute(show === 'note' && viewable(card) ? 'data-note-url' : card.hasAttribute('data-big-url') ? 'data-big-url' : 'data-view-url')) || ''; }
  function make(tag, attrs, text) {
    var n = document.createElement(tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    n.textContent = text || '';
    return n;
  }
  function renderPen(card, isImage) {
    var box = pbar.querySelector('[data-pp-sheets]');
    var meta = pbar.querySelector('[data-pp-pmeta]');
    var write = pbar.querySelector('[data-pp-pen-open]');
    var note = noted(card);
    var old = !note && card.getAttribute('data-note-old') === '1'; // 지금 도면엔 기록 없고 바뀌기 전 기록만(§3-4)
    box.textContent = '';
    window.FomsPartsSwipe.sheets(state.list, state.index).forEach(function (s) { // 넘기는 차례는 그날 전체, 이 줄은 지금 고객 장만
      var c = s.card, i = s.i;
      var no = '도면 ' + c.getAttribute('data-no');
      var b = box.appendChild(make('button', { type: 'button', 'data-pp-sheet': String(i), 'aria-pressed': String(i === state.index),
        'aria-label': no + (noted(c) ? ' · 생산 기록' : '') }, no));
      if (noted(c)) { b.appendChild(make('i', { 'class': 'pp-pdot', 'aria-hidden': 'true' })); }
    });
    meta.hidden = !note && !old;
    meta.classList.toggle('is-old', old);
    if (window.FomsProdLang && window.FomsProdLang.on && window.FomsProdLang.on()) { meta[note ? 'setAttribute' : 'removeAttribute']('translate', 'no'); } // 영어: 쓴 사람 이름 칸 표지
    meta.textContent = note ? ((card.getAttribute('data-note-by') || '') + ' ' + (card.getAttribute('data-note-at') || '')).trim() : old ? OLD_TEXT : '';
    pbar.querySelector('[data-pp-pshow]').hidden = !viewable(card);
    toArr(pbar.querySelectorAll('[data-pp-show]')).forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-pp-show') === state.show)); });
    if (window.FomsPenOwners) { window.FomsPenOwners.render(pbar, card, state.show, isImage); } else if (write) { write.hidden = !isImage; write.textContent = note ? '기록 고치기' : '기록 쓰기'; }
  }
  function render() {
    var card = state.list[state.index];
    if (!card || !viewer || penEditing()) { return; } // 쓰는 동안 그대로(받아 오기 · 카드 고치기가 불러도 쓰기 화면을 안 닫는다)
    var pane = paneOf(card);
    var head = pane.querySelector('.pp-head .fph-pane__h');
    var day = head && head.firstChild ? head.firstChild.textContent.trim() : '';
    // 하루 장(열쇠 YYYY-MM-DD)만 '… 출고' — 묶음 장(지난 7일 · 그 뒤 · 지난 출고일 · 출고일 없음)은 장 이름 그대로
    var dated = /^\d{4}-\d{2}-\d{2}$/.test(pane.getAttribute('data-pp-pane') || '');
    var L = window.FomsProdLang, sub = viewer.querySelector('[data-pp-v-sub]'), rest = (day ? ' · ' + day + (dated ? ' 출고' : '') : ''); // 영어: 이름 · 품목 칸 표지(L.raw)
    (L && L.raw ? L.raw(viewer.querySelector('[data-pp-v-title]')) : viewer.querySelector('[data-pp-v-title]')).textContent = cardText(card, '.fph-dr__nm b') + ' ' + cardText(card, '.fph-dr__nm small');
    if (L && L.on && L.on()) { sub.textContent = rest; sub.insertBefore(L.raw(document.createElement('span')), sub.firstChild).textContent = cardText(card, '.pp-item'); } else { sub.textContent = cardText(card, '.pp-item') + rest; }
    viewer.querySelector('[data-pp-v-page]').textContent = (state.index + 1) + ' / ' + state.list.length; // 그날 도면 가운데 몇째
    var by = viewer.querySelector('[data-pp-v-by]');
    var src = card.querySelector('.pp-by');
    by.textContent = '';
    toArr(src ? src.childNodes : []).forEach(function (n) { by.appendChild(n.cloneNode(true)); });
    var isImage = !!card.querySelector('[data-pp-open]');
    clearBroken(vImg);
    vImg.hidden = !isImage;
    if (isImage) { vImg.src = srcOf(card, state.show); window.FomsPartsSwipe.soon(card); } // 큰 그림이 올 때까지 작은 그림
    viewer.querySelector('[data-pp-v-zoom]').setAttribute('aria-label', isImage ? '손가락으로 크게 보기' : '파일 열기');
    toArr(viewer.querySelectorAll('[data-pp-v-step]')).forEach(function (btn) {
      var next = state.index + Number(btn.getAttribute('data-pp-v-step'));
      btn.disabled = next < 0 || next >= state.list.length;
    });
    fillActions(card);
    var req = viewer.querySelector('[data-pp-v-req]'); // 아래 줄 [도면 수정 요청](UI 평가 G5) — 카드에 표(data-pp-req)가 있고 숨지 않은 장만(카드가 그리던 조건 그대로)
    if (req) { var mark = card.querySelector('[data-pp-req]'); req.hidden = !mark || mark.hidden; }
    if (pbar) { renderPen(card, isImage); }
  }
  // 그림 칸 확대(zoom 파일) — 장을 열 · 넘길 · 닫을 때 1배(reset), 같은 장을 다시 그린 뒤 경계만 다시(refit)
  function zoomCall(name) { var z = window.FomsPartsZoom; if (z && typeof z[name] === 'function') { z[name](); } }
  function openViewer(card, opener) {
    if (!viewer) { return; }
    state.list = window.FomsPartsSwipe.list(paneOf(card)); // 그날 판 전체(parts-swipe.js)
    state.index = Math.max(0, state.list.indexOf(card));
    state.opener = opener || null;
    pickShow();
    viewer.hidden = false;
    zoomCall('reset');
    render();
    var close = viewer.querySelector('[data-pp-v-close]');
    if (close) { close.focus(); }
    var write = pbar && pbar.querySelector('[data-pp-pen-open]');
    if (write && !write.hidden) { loadPen(write); }
  }
  function go(index) { var was = state.list[state.index]; state.index = index; pickShow(); zoomCall('reset'); render(); window.FomsPartsSwipe.moved(was, state.list[index]); } // ◀ ▶ · 머리 줄 장 묶음
  function closeViewer() {
    if (!viewer || viewer.hidden || penEditing()) { return; }
    viewer.hidden = true;
    zoomCall('reset');
    vImg.removeAttribute('src');
    if (state.opener && typeof state.opener.focus === 'function') { state.opener.focus(); }
  }
  // 그림 칸 한 번 누름: 그림 장은 아무 것도 열지 않는다(확대는 그 자리 손짓). 그림이 아닌 파일 장만 새 창으로 연다(있던 길).
  function openFile() {
    var card = state.list[state.index];
    if (!card || card.querySelector('[data-pp-open]')) { return; }
    window.open(card.getAttribute('data-view-url') || '', '_blank', 'noopener');
  }
  function addScript(src) { // [기록 쓰기]를 처음 누를 때 쓰기 JS 넷(live → ink → touch → pen)을 차례로 받는다 — 못 받으면 단추를 풀어 다시 누르게, 받은 뒤는 문서에 남는다
    return new Promise(function (ok, bad) {
      var tag = make('script', { src: src });
      tag.addEventListener('load', ok);
      tag.addEventListener('error', bad);
      document.head.appendChild(tag);
    });
  }
  function loadPen(btn) { // 크게 보기를 열 때 미리 받는다(2026-12-31 — 첫 누름이 받는 동안 멈춘 듯 보였다). 못 받으면 다음 누름에 다시
    bound.penLoad = window.FomsPen ? Promise.resolve() : bound.penLoad || ['data-pp-pen-live', 'data-pp-pen-erase', 'data-pp-pen-white', 'data-pp-pen-ink', 'data-pp-pen-touch', 'data-pp-pen-mag', 'data-pp-pen-mag-fwd', 'data-pp-pen-js'].reduce(function (p, k) { return p.then(function () { return addScript(btn.getAttribute(k)); }); }, Promise.resolve());
    bound.penLoad.then(null, function () { bound.penLoad = null; });
    return bound.penLoad;
  }
  function openPen(btn) {
    var card = state.list[state.index];
    if (!card || btn.disabled) { return; }
    btn.disabled = true;
    loadPen(btn).then(function () {
      btn.disabled = false;
      if (!window.FomsPen || viewer.hidden || state.list[state.index] !== card) { return; } // 받는 사이 닫거나 장을 넘김
      window.FomsPen.start({ viewer: viewer, img: vImg, card: card, done: function (show) { var o = window.FomsPenOwners; state.show = o ? o.done(card, show, state.show) : show || state.show; render(); } });
    }, function () { btn.disabled = false; });
  }
  function proxy(btn) {
    var card = state.list[state.index], real = card && card.querySelector('[data-pp-actbox] [data-pp-act="' + btn.getAttribute('data-pp-proxy') + '"]');
    if (real) { real.click(); }
  }
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var tab = t.closest('[data-pp-view]');
    if (tab) { applyView(paneOf(tab), tab.getAttribute('data-pp-view')); return; }
    var open = t.closest('[data-pp-open]');
    if (open) { openViewer(open.closest('[data-pp-card]'), open); return; }
    if (!viewer || viewer.hidden || !viewer.contains(t)) { return; }
    var step = t.closest('[data-pp-v-step]');
    if (step && !step.disabled) { window.FomsPartsSwipe.step(Number(step.getAttribute('data-pp-v-step'))); return; }
    var sheet = t.closest('[data-pp-sheet]'); // 펜 기록 머리 줄 — 장 묶음 · [생산 기록 | 원본] · [기록 쓰기]
    if (sheet) { go(Number(sheet.getAttribute('data-pp-sheet'))); return; }
    var show = t.closest('[data-pp-show]');
    if (show) { state.show = show.getAttribute('data-pp-show'); render(); return; }
    if (t.closest('[data-pp-pen-open]')) { openPen(t.closest('[data-pp-pen-open]')); return; }
    if (t.closest('[data-pp-v-close]')) { closeViewer(); return; }
    if (t.closest('[data-pp-v-zoom]')) { openFile(); return; }
    if (t.closest('[data-pp-proxy]')) { proxy(t.closest('[data-pp-proxy]')); }
  });
  function onEscape() {
    var modal = root.querySelector('[data-pp-modal]');
    if (penEditing()) { window.FomsPen.cancel(); return; } // 쓰는 중이면 [취소]와 같다(쓴 것이 있으면 묻는 줄)
    if (!modal || modal.hidden) { closeViewer(); }
  }
  // 카드 작은 그림 · 크게 보기 원본을 못 받으면 글(카드는 그대로 쓸 수 있다). error 는 거품이 안 올라 잡기 단계로 받는다.
  root.addEventListener('error', function (e) {
    var img = e.target;
    if (img && img.tagName === 'IMG' && (img.classList.contains('pp-thumb') || img === vImg)) { markBroken(img); }
  }, true);
  // defer 라 이 파일보다 먼저 실패한 그림(첫 화면 장)은 error 를 놓친다 — 끝난 채 크기 0 인 그림을 한 번 훑는다.
  toArr(root.querySelectorAll('img.pp-thumb')).forEach(function (img) {
    if (img.complete && img.naturalWidth === 0) { markBroken(img); }
  });
  // 쓰기 쪽이 카드를 고치면 열린 크게 보기도 같은 상태로
  function onCardUpdated() { if (viewer && !viewer.hidden) { render(); zoomCall('refit'); } } // 확대는 그대로(30초마다 1배로 안 돌아감)

  window.FomsPartsBoard = { cfg: cfg, root: root, applyView: applyView, paneOf: paneOf, cardsOf: cardsOf, closeViewer: closeViewer,
    srcOf: function (card) { return card.querySelector('[data-pp-open]') ? srcOf(card, showOf(card)) : ''; }, // 그 장을 열면 처음 뜰 그림(미리 받기 — parts-swipe.js)
    go: go, at: function () { return { list: state.list, index: state.index }; }, onEscape: onEscape, onCardUpdated: onCardUpdated, current: function () { return viewer && !viewer.hidden ? state.list[state.index] || null : null; } };
  if (window.FomsTabletApp && window.FomsTabletApp.proto === 1 && !window.FomsPenNative && pbar && pbar.querySelector('[data-pp-pen-native]')) { addScript(pbar.querySelector('[data-pp-pen-native]').getAttribute('data-pp-pen-native')).then(null, function () {}); } // 태블릿 앱 다리는 화면을 열 때 받는다(쓰기 화면 전에 오는 앱 진단 요약도 보내게)
  if (!bound.viewerDoc) {
    bound.viewerDoc = true;
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') { return; }
      var b = window.FomsPartsBoard;
      var c = window.FomsPartsCards;
      if (b && b.onEscape) { b.onEscape(); } // 확인 창이 열려 있으면 크게 보기는 그대로(창이 먼저 닫힌다)
      if (c && c.onEscape) { c.onEscape(); }
    });
    document.addEventListener('foms:part-card-updated', function () {
      var b = window.FomsPartsBoard;
      if (b && b.onCardUpdated) { b.onCardUpdated(); }
    });
  }
})();
