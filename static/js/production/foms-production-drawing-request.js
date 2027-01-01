/* 생산 도면 판 [도면 수정 요청] 창. 크게 보기 아래 줄의 [도면 수정 요청](data-pp-v-req)을 누르면 지금 장 카드의 표(data-pp-req — 숨김 = 막힘)로 연다.
 * 고를 수 있는 도면은 카드 표의 data-pp-req-opts(그 사람이 요청할 수 있는 그 주문 장). 사진은 고르는 즉시 한 장씩 올리고, 다시 고르면 바꿔 넣는다.
 * [요청 보내기] = {targets, note, photos} + 머리글 Idempotency-Key(같은 몸으로 다시 누르면 같은 열쇠 — 두 번 눌러도 한 건).
 * 되면 창을 닫고 보낸 도면 카드를 바로 '도면 고치는 중'으로 바꾼다. 안 되면 까닭을 창 안에 적는다(창은 그대로).
 * 셸 조각 교체로 다시 실행된다: 화면(root)마다 한 번(window.__FOMS_PROD_PARTS_BOUND.request). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var modal = root && root.querySelector('[data-pp-rq]');
  if (!root || !modal) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.request === root) { return; }
  bound.request = root;

  var MAX_PHOTOS = 3;
  var TEXT = {
    sent: '도면팀에 수정 요청을 보냈어요.',
    note: '사유를 적어 주세요.',
    pick: '수정할 도면을 골라 주세요.',
    tooMany: '사진은 3장까지 올릴 수 있어요.',
    photoBad: '사진을 다시 올려 주세요.',
    tooBig: '사진이 너무 커요. 크기를 줄여 올려 주세요.', // 서버 글(heic_convert ERR_PIXELS 는 다른 화면도 써서 그대로) — 413 받으면
    offline: '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.',
    slow: '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.'
  };
  var state = null;

  function q(sel) { return modal.querySelector(sel); }
  function toArr(list) { return [].slice.call(list || []); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }
  function safeJsonParse(value, fallback) {
    try { var text = String(value || '').trim(); return text ? JSON.parse(text) : fallback; } catch (e) { return fallback; }
  }
  function newKey() {
    var c = window.crypto;
    if (c && typeof c.randomUUID === 'function') { return c.randomUUID(); }
    return 'rq-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12);
  }
  // 본문까지 ms 안에 안 오면 끊고 {slow}. 아니면 {status, body}(JSON 이 아니면 body = null)
  function post(url, opts, ms) {
    var stop = window.AbortController ? new window.AbortController() : null, clock = 0;
    opts = Object.assign({ method: 'POST', credentials: 'same-origin' }, stop ? { signal: stop.signal } : {}, opts);
    var late = new Promise(function (ok) { clock = window.setTimeout(function () { ok({ slow: true }); if (stop) { stop.abort(); } }, ms); });
    var answer = new Promise(function (ok) { ok(fetch(url, opts)); }).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (body) { return { status: res.status, body: body }; }); });
    function end() { window.clearTimeout(clock); } answer.then(end, end);
    return Promise.race([answer, late]);
  }
  function showError(text) {
    var box = q('[data-pp-rq-err]');
    box.textContent = text || '';
    box.hidden = !text;
  }
  function setStatus(text) {
    var box = root.querySelector('[data-foms-home-status]');
    if (box) { box.textContent = text || ''; box.classList.remove('is-bad'); }
  }

  // ── 고르기 · 사진 칸 그리기 ──
  function renderPicks() {
    var box = q('[data-pp-rq-picks]');
    box.textContent = '';
    state.opts.forEach(function (opt) {
      var on = !!state.picked[opt.no];
      var btn = el('button', 'pp-rq__pick' + (on ? ' is-on' : ''), '도면 ' + opt.no);
      btn.type = 'button';
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      btn.setAttribute('data-pp-rq-no', String(opt.no));
      box.appendChild(btn);
    });
  }
  function renderThumbs() {
    var box = q('[data-pp-rq-thumbs]');
    box.textContent = '';
    state.photos.forEach(function (p) {
      var cell = el('span', 'pp-rq__thumb' + (p.key ? '' : ' is-wait'));
      if (p.url) { var img = el('img'); img.src = p.url; img.alt = p.filename || ''; cell.appendChild(img); }
      cell.appendChild(el('small', '', p.filename || ''));
      box.appendChild(cell);
    });
  }
  function setBusy(busy) {
    state.busy = busy;
    q('[data-pp-rq-send]').disabled = busy || state.uploading > 0;
  }

  // ── 열기 · 닫기(확인 창과 같은 꼴 — 열린 동안 판은 inert) ──
  function setInert(on) {
    if (on) {
      state.inert = toArr(modal.parentNode.children).filter(function (n) { return n !== modal && !n.inert; });
      state.inert.forEach(function (n) { n.inert = true; });
    } else if (state && state.inert) {
      state.inert.forEach(function (n) { n.inert = false; });
    }
  }
  // mark = 카드 표(data-pp-req — 고르기 · 그 카드) · from = 누른 단추(닫으면 초점이 돌아갈 곳 — 크게 보기 아래 줄)
  function open(mark, from) {
    var card = mark.closest('[data-pp-card], [data-pp-away]');
    if (!card) { return; }
    var opts = safeJsonParse(mark.getAttribute('data-pp-req-opts'), []) || [];
    var no = Number(card.getAttribute('data-no'));
    state = { orderId: card.getAttribute('data-order-id'), opts: opts, picked: {}, photos: [], uploading: 0, busy: false,
      key: '', sentBody: '', opener: from || mark };
    if (opts.length === 1) { state.picked[opts[0].no] = true; } else if (opts.some(function (o) { return o.no === no; })) { state.picked[no] = true; } // 고를 장이 하나면 늘 골라짐(시뮬 ⑤)
    var who = card.querySelector('.fph-dr__nm b');
    q('[data-pp-rq-who]').textContent = (who ? who.textContent + ' ' : '') + '#' + state.orderId;
    q('[data-pp-rq-note]').value = '';
    showError('');
    renderPicks();
    renderThumbs();
    setBusy(false);
    setInert(true);
    modal.hidden = false;
    modal.classList.add('is-open');
    var first = q('[data-pp-rq-picks] button');
    if (first) { first.focus(); }
  }
  function close() {
    if (!state || state.busy) { return; }
    var opener = state.opener;
    setInert(false);
    state = null;
    modal.classList.remove('is-open');
    modal.hidden = true;
    if (opener && document.contains(opener) && !opener.hidden) { opener.focus(); }
  }
  // 크게 보기 아래 줄 단추 → 지금 장 카드의 표. 그 사이 막혔으면(30초 받아 오기 setBlock) 열지 않고 단추를 숨긴다(서버도 409 로 막는다)
  function openFromViewer(btn) {
    var board = window.FomsPartsBoard;
    var card = board && typeof board.current === 'function' ? board.current() : null;
    var mark = card && card.querySelector('[data-pp-req]');
    if (mark && !mark.hidden) { open(mark, btn); } else { btn.hidden = true; }
  }

  // ── 사진(고르는 즉시 올림, 다시 고르면 바꿔 넣음) ──
  function shrink(file) { // 주문 화면과 같은 규칙으로 줄여 올린다(긴 변 1920px, 붙여넣은 큰 PNG 는 JPG)
    return typeof window.compressImageFile !== 'function' ? Promise.resolve(file) : window.compressImageFile(file, { quality: 0.8, pngToJpeg: true }).catch(function () { return file; });
  }
  function upload(original) {
    var url = '/api/orders/' + encodeURIComponent(state.orderId) + '/production/drawing-request/photo';
    return shrink(original).then(function (file) {
      var form = new FormData();
      form.append('file', file, file.name);
      return post(url, { body: form }, 60000);
    }).then(function (got) {
      if (got.slow || got.status === 413) { return { bad: got.slow ? 'slow' : 'tooBig' }; } // 413 = 몸 상한(success 칸 없는 답일 수 있다)
      var data = got.body;
      return data && data.success === true && data.data && data.data.file ? { file: data.data.file } : {};
    }).catch(function (e) {
      console.warn('[drawing-request] photo', e);
      return {};
    });
  }
  function onFiles(list) {
    var files = toArr(list);
    if (!files.length || !state) { return; }
    if (files.length > MAX_PHOTOS) { showError(TEXT.tooMany); return; }
    showError('');
    var mine = state;
    mine.photos = files.map(function (f) {
      var preview = window.URL && typeof window.URL.createObjectURL === 'function' ? window.URL.createObjectURL(f) : '';
      return { key: '', filename: f.name, url: preview };
    });
    mine.uploading = files.length;
    renderThumbs();
    setBusy(false);
    files.forEach(function (file, i) {
      upload(file).then(function (saved) {
        if (state !== mine) { return; }
        mine.uploading -= 1;
        if (saved.file) { mine.photos[i].key = saved.file.key; mine.photos[i].filename = saved.file.filename; } else { mine.photos[i].bad = saved.bad || 'photoBad'; }
        if (!mine.uploading && mine.photos.some(function (p) { return p.bad; })) {
          var why = ['tooBig', 'slow', 'photoBad'].filter(function (k) { return mine.photos.some(function (p) { return p.bad === k; }); })[0];
          mine.photos = mine.photos.filter(function (p) { return !p.bad; });
          showError(TEXT[why]);
        }
        renderThumbs();
        setBusy(false);
      });
    });
  }

  // ── 보내기 ──
  function body() {
    var targets = state.opts.filter(function (o) { return state.picked[o.no]; }).map(function (o) {
      return o.sheet_id ? { sheet_id: o.sheet_id } : { key: o.key };
    });
    var photos = state.photos.filter(function (p) { return p.key; }).map(function (p) { return { key: p.key, filename: p.filename }; });
    return Object.assign({ targets: targets, note: String(q('[data-pp-rq-note]').value || '').trim(), photos: photos }, window.FomsPenOwners ? window.FomsPenOwners.penNote(state) : null); // 내 펜 기록(pen-owners.js — 위쪽 [도면팀에 수정 요청]으로 열었을 때만)
  }
  function blockCards(orderId, keys, block) {
    var cards = window.FomsPartsCards || {};
    toArr(root.querySelectorAll('[data-pp-card]')).forEach(function (card) {
      if (card.getAttribute('data-order-id') !== String(orderId) || (keys || []).indexOf(card.getAttribute('data-key')) < 0) { return; }
      var bulk = card.getAttribute('data-state') === 'none' && !card.getAttribute('data-pp-block');
      if (block) {
        card.setAttribute('data-pp-block', block.kind);
        card.setAttribute('data-pp-block-text', block.text);
        card.setAttribute('data-pp-block-why', block.why);
        if (typeof cards.render === 'function') { cards.render(card); }
      }
      var pane = card.closest('[data-pp-pane]');
      if (!bulk || !block || !pane) { return; }
      // [남은 N장 모두 기본] 숫자 — 막힌 안 본 장은 빼고 센다(parts.js bulkable 과 같은 기준)
      toArr(pane.querySelectorAll('[data-pp-act="bulk"] [data-pp-count="unseen"]')).forEach(function (n) {
        var left = Math.max(0, Number(n.textContent || 0) - 1);
        n.textContent = String(left);
        var btn = n.closest('[data-pp-act="bulk"]');
        if (btn && !left) { btn.hidden = true; }
        var all = btn && btn.querySelector('[data-pp-all]'); // 한 장이면 "남은 1장 기본"('모두' 뺌 — D6 ①, parts.js 와 같은 규칙)
        if (all) { all.hidden = left === 1; }
      });
      var text = pane.querySelector('[data-pp-unseen-text]'); // '안 본 도면 N장'도 같은 기준(사장님 2026-11-26)
      if (text) {
        var look = Math.max(0, Number(text.getAttribute('data-pp-unseen-text') || 0) - 1);
        text.setAttribute('data-pp-unseen-text', String(look));
        var words = ((window.FomsPartsBoard || {}).cfg || {}).basic; // 재단 "안 본 도면" · 조립 "미정 도면"(서버 설정 글 — parts.js 와 같은 값)
        text.textContent = (words ? words.unseen : '안 본 도면') + (look ? ' ' : ' 없어요');
        if (look) { text.appendChild(document.createElement('b')).textContent = String(look); text.appendChild(document.createTextNode('장')); }
      }
    });
  }
  // 보낸 도면은 이제 막혔다 — 같은 주문 다른 카드 창 고르기에서도 빼고(서버 409 REQUEST_BLOCKED 와 같은 판정), 제 장이 빠진 카드 표는 숨긴다(아래 줄 단추가 따른다)
  function pruneOpts(orderId, numbers) {
    toArr(root.querySelectorAll('[data-pp-card]')).forEach(function (card) {
      var req = card.getAttribute('data-order-id') === String(orderId) && card.querySelector('[data-pp-req]');
      if (!req) { return; }
      var left = (safeJsonParse(req.getAttribute('data-pp-req-opts'), []) || []).filter(function (o) { return (numbers || []).indexOf(o.no) < 0; });
      req.setAttribute('data-pp-req-opts', JSON.stringify(left));
      if (!left.some(function (o) { return String(o.no) === card.getAttribute('data-no'); })) { req.hidden = true; }
    });
  }
  function send() {
    if (!state || state.busy || state.uploading > 0) { return Promise.resolve(); }
    var data = body();
    if (!data.targets.length) { showError(TEXT.pick); return Promise.resolve(); }
    if (!data.note) { showError(TEXT.note); q('[data-pp-rq-note]').focus(); return Promise.resolve(); }
    var text = JSON.stringify(data);
    if (text !== state.sentBody) { state.key = newKey(); state.sentBody = text; } // 같은 몸으로 다시 누르면 같은 열쇠(한 건)
    var mine = state;
    showError('');
    setBusy(true);
    var url = '/api/orders/' + encodeURIComponent(mine.orderId) + '/production/drawing-request';
    var head = { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': mine.key };
    return post(url, { body: text, headers: head }, 20000).then(function (answer) {
      if (state !== mine) { return; }
      var res = answer.body;
      setBusy(false);
      if (res && res.success === true) {
        var got = res.data || {};
        close();
        blockCards(mine.orderId, got.keys, got.block);
        pruneOpts(mine.orderId, (got.request && got.request.numbers) || []);
        var board = window.FomsPartsBoard; // 열린 크게 보기도 같은 모습으로(아래 줄 단추 숨김 · 파트 단추 '도면 고치는 중')
        if (board && typeof board.onCardUpdated === 'function') { board.onCardUpdated(); }
        setStatus(TEXT.sent);
        return;
      }
      showError((res && (res.error || res.message)) || (answer.slow ? TEXT.slow : TEXT.offline));
    }).catch(function (e) {
      console.warn('[drawing-request] send', e);
      if (state !== mine) { return; }
      setBusy(false);
      showError(TEXT.offline);
    });
  }

  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var opener = t.closest('[data-pp-v-req]');
    if (opener) { openFromViewer(opener); return; }
    if (!state) { return; }
    if (t === modal || t.closest('[data-pp-rq-close]')) { close(); return; }
    var pick = t.closest('[data-pp-rq-no]');
    if (pick) {
      var no = Number(pick.getAttribute('data-pp-rq-no'));
      state.picked = {}; state.picked[no] = true; // 누른 한 장만 골라진다(12-21 사장님 "2장 다 선택 되는 버그" · 시안 ⑤) — 눌러도 안 풀려 "수정할 도면을 골라 주세요."로 막히지 않는다
      renderPicks();
      showError('');
      return;
    }
    if (t.closest('[data-pp-rq-add]')) { q('[data-pp-rq-file]').click(); return; }
    if (t.closest('[data-pp-rq-send]')) { send(); }
  });
  q('[data-pp-rq-file]').addEventListener('change', function (e) {
    onFiles(e.target.files);
    e.target.value = '';
  });
  modal.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); close(); } }); // 뒤 크게 보기의 Esc(문서) 까지 안 간다

  window.FomsPartRequest = { open: open, close: close, send: send, onFiles: onFiles, state: function () { return state; } };
})();
