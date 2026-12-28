/* 도면팀 펜 최종 확인(설계서 2026-12-19 태블릿 펜 §5, 시안 ② tablet-pen-final-multi-2-drawing-pen.html 22-41줄).
 * 단추(data-handover-pen)를 처음 누를 때 생산 펜의 CSS 두 장과 엔진 JS 를 받는다. 이 파일은 머리 줄 단추 · 장 고르기 · 저장 길만 맡는다.
 * 길: GET /api/orders/<id>/final-pen(장 목록) → PUT multipart(payload JSON + ink 투명 PNG). 다시 열면 처음 원본 위에 전에 쓴 기록을 얹는다(note.js). 저장하면 다음 안 한 장을 열고, 다 저장했으면 화면을 다시 읽는다. PDF 장은 단추를 꺼 두고 안내 글을 띄운다. 장을 바꿀 때는 묻지 않고 저장 안 한 기록을 장마다(cur.drafts) 들고 있는다. [취소]만 [계속 쓰기 · 버리기]를 묻는다.
 * 생산 · 시공 단계(data-pen-fix)는 단추가 가리킨 한 장(data-pen-key)만 열고, 저장 = 메모를 받아 공장에 보내기(…-final-pen-fix.js).
 * window.FomsPen(editing · inking)은 pen-touch.js 가 손바닥 · 길게 누르기를 거를 때 본다. 이 파일은 문서에 한 번만 돈다. */
(function () {
  'use strict';
  if (window.FomsDrawingFinalPen) { return; }

  var TEXT = { save: '최종 도면으로 저장', saving: '저장 중…', saved: '최종 도면으로 저장했어요.', allDone: '모든 도면을 저장했어요. 화면을 새로 읽어요.',
    pdf: '그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.', offline: '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.',
    loadFail: '도면을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.', noteFail: '전에 쓴 기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.', erase: '닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.' };
  var REFUSE = { PEN_FORBIDDEN: '도면팀만 최종 도면을 저장할 수 있어요.',
    NOT_FINAL_STEP: '지금은 최종 도면을 저장하는 단계가 아니에요. 화면을 새로 읽어 주세요.', NOTE_CHANGED: '다른 곳에서 도면이 바뀌었어요. 화면을 새로 읽어 주세요.',
    DRAWING_NOT_CURRENT: '도면이 바뀌었어요. 화면을 새로 읽어 주세요.', NOT_AN_IMAGE: TEXT.pdf, BAD_REQUEST: '보낸 값이 올바르지 않아요.',
    NOTE_TOO_LARGE: '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.', SAVE_FAILED: '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.' };
  var JS_KEYS = ['data-js-live', 'data-js-erase', 'data-js-white', 'data-js-ink', 'data-js-touch', 'data-js-mag', 'data-js-mag-fwd', 'data-js-native', 'data-js-zoom', 'data-js-note', 'data-js-fix'];
  var cur = null; // {host, v, img, order, sheets, idx, ink, busy, ready, seen, drafts: {장 번호: 저장 안 한 기록}}
  var loading = null, toastTimer = 0;

  function q(v, sel) { return v.querySelector(sel); }
  function toArr(list) { return [].slice.call(list || []); }
  function put(el, k, val) { if (el && el[k] !== val) { el[k] = val; } }
  function zoom() { var z = window.FomsPartsZoom; return z && z.attach ? z : null; } // 이 화면 확대(생산 확대 파일이 아닌 것만)
  function fixing(host) { return host.hasAttribute('data-pen-fix'); }
  function notes() { return window.FomsFinalPenNote; } // 다시 연 장의 원본 · 전에 쓴 기록(foms-drawing-final-pen-note.js)
  function say(text, stay) {
    var box = cur && q(cur.v, '[data-pp-ptoast]');
    if (!box) { return; }
    box.textContent = text || '';
    box.hidden = !text;
    window.clearTimeout(toastTimer);
    if (text && !stay) { toastTimer = window.setTimeout(function () { box.hidden = true; }, 3200); }
  }
  function addCss(href) {
    if (!href || document.querySelector('link[href="' + href + '"]')) { return; }
    var link = document.head.appendChild(document.createElement('link'));
    link.rel = 'stylesheet'; link.href = href;
  }
  function addScript(src) {
    return new Promise(function (ok, bad) {
      if (!src || document.querySelector('script[src="' + src + '"]')) { ok(); return; }
      var tag = document.createElement('script');
      tag.src = src;
      tag.addEventListener('load', ok);
      tag.addEventListener('error', bad);
      document.head.appendChild(tag);
    });
  }
  function engines(host) { // 엔진을 차례로(live → erase → ink → touch → mag → mag-fwd → native → zoom → note) — 못 받으면 다음 누름에 다시
    if (window.FomsPenInk && window.FomsPenErase && zoom() && notes() && (window.FomsFinalPenFix || !fixing(host))) { return Promise.resolve(); }
    loading = loading || JS_KEYS.reduce(function (p, k) { return p.then(function () { return addScript(host.getAttribute(k)); }); }, Promise.resolve());
    return loading.then(function () { loading = null; }, function (err) { loading = null; throw err; });
  }
  function send(url, opts) { // 공용 window.fomsMutationFetch(생산 펜과 같은 길) — 없으면 fetch. 끊기면 network 꼴
    var offline = { ok: false, kind: 'network', status: 0, data: {} };
    var call = window.fomsMutationFetch || function (u, o) {
      return fetch(u, o).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (d) { return { ok: res.ok, status: res.status, data: d || {} }; });
      });
    };
    opts.headers = opts.headers || {};
    if (typeof window.fomsCsrfToken === 'function') { opts.headers['X-CSRFToken'] = window.fomsCsrfToken(); }
    try { return call(url, opts).catch(function () { return offline; }); } catch (e) { return Promise.resolve(offline); }
  }
  function load(orderId) { // {sheets: 장 목록, blocked: 고쳐도 못 보내는 까닭} — 못 받으면 null
    try {
      return fetch('/api/orders/' + encodeURIComponent(orderId) + '/final-pen', { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })
        .then(function (res) { return res.json().catch(function () { return null; }); })
        .then(function (body) { return body && body.success === true && body.data && Array.isArray(body.data.sheets) ? body.data : null; })
        .catch(function () { return null; });
    } catch (e) { return Promise.resolve(null); }
  }

  function press(name, value) {
    toArr(cur.v.querySelectorAll('[' + name + ']')).forEach(function (b) {
      var on = String(b.getAttribute(name) === String(value));
      if (b.getAttribute('aria-pressed') !== on) { b.setAttribute('aria-pressed', on); }
    });
  }
  function sync() { // 단추 상태 = 기록 상태
    if (!cur || !cur.ink) { return; }
    var v = cur.v, ink = cur.ink, sheet = cur.sheets[cur.idx] || {};
    var idle = cur.ready && !cur.busy, tool = ink.get('tool');
    put(q(v, '[data-pp-pen="undo"]'), 'disabled', !idle || !ink.canUndo());
    put(q(v, '[data-pp-pen="redo"]'), 'disabled', !idle || !ink.canRedo());
    var save = q(v, '[data-pp-pen="save"]');
    put(save, 'disabled', !idle || !sheet.is_image);
    put(save, 'textContent', cur.busy ? TEXT.saving : (cur.host.getAttribute('data-save-text') || TEXT.save));
    put(q(v, '[data-pp-pen="cancel"]'), 'disabled', cur.busy);
    press('data-pp-tool', tool);
    press('data-pp-color', ink.get('color'));
    q(v, '[data-pp-colors]').classList.toggle('is-off', tool === 'erase' || tool === 'white'); // 형광펜은 색 단추 자리에 형광 세 색(pen-white.js)
    if (window.FomsPenErase) { window.FomsPenErase.sync(v, tool, ink.get('eraser'), ink.get('wmode')); } // 밀대 범위가 먼저 바뀌게 값 앞
    if (window.FomsPenErase) { window.FomsPenErase.width(v, ink); } // 밀대 값 · 옆 점 크기(생산 펜과 같은 길)
  }
  function drawSheets() { // [도면 1 · 도면 2 · 도면 3] — 저장한 장에는 점
    var box = q(cur.v, '[data-dw-fp-sheets]');
    box.textContent = '';
    cur.sheets.forEach(function (sheet, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('data-dw-fp-sheet', String(i));
      b.setAttribute('aria-pressed', String(i === cur.idx));
      b.textContent = '도면 ' + sheet.n;
      if (sheet.saved) {
        var dot = b.appendChild(document.createElement('i'));
        dot.className = 'pp-pdot';
        dot.setAttribute('aria-hidden', 'true');
        b.setAttribute('aria-label', '도면 ' + sheet.n + ' · 최종 저장함');
      }
      box.appendChild(b);
    });
  }
  function bars(mode) { q(cur.v, '[data-pp-pedit]').hidden = mode !== 'edit'; q(cur.v, '[data-pp-pask]').hidden = mode !== 'ask'; }

  function stash() { // 지금 장의 저장 안 한 기록을 들고 있는다(다 지웠으면 내려놓는다) — 다 얹기 전이면 들고 있던 것을 그대로 둔다
    if (!cur.ink || !cur.ready) { return; }
    cur.ink.commitText();
    var objs = cur.ink.objects(), pen = cur.sheets[cur.idx].pen;
    if (pen && !(cur.idx in cur.drafts) && !cur.ink.dirty()) { return; } // 다시 연 장을 손대지 않았다 — 전에 쓴 기록뿐
    if (objs.length || pen) { cur.drafts[cur.idx] = objs; } else { delete cur.drafts[cur.idx]; } // 다시 연 장은 다 지운 것도 고친 것
  }
  function openSheet(i) { // 한 장 열기 — 들고 있던 기록 · 없으면 전에 저장한 기록을 다시 얹는다(저장한 장은 처음 원본이 바탕)
    if (cur.ink) { cur.ink.destroy(); cur.ink = null; }
    var sheet = cur.sheets[i];
    cur.idx = i; cur.ready = false; cur.seen = sheet.key;
    drawSheets();
    bars('edit');
    if (zoom()) { zoom().reset(); }
    say(sheet.is_image ? '' : TEXT.pdf, !sheet.is_image);
    if (cur.img.getAttribute('src') !== (sheet.base_url || sheet.url)) { cur.img.src = sheet.base_url || sheet.url; }
    var mine = cur;
    var ink = window.FomsPenInk.create({ stage: q(cur.v, '[data-pp-v-zoom]'), img: cur.img, text: q(cur.v, '[data-pp-ptext]'), onChange: sync,
      onLimit: function () { say(REFUSE.NOTE_TOO_LARGE, true); } });
    cur.ink = ink;
    sync();
    notes().get(mine.order, sheet).then(function (note) { // 못 받은 장은 쓰지 못하게 둔다 — 빈 기록으로 저장하면 전에 쓴 것이 사라진다
      if (cur !== mine || mine.ink !== ink) { return false; }
      if (!note) { say(TEXT.noteFail, true); return false; }
      return ink.mount(mine.drafts[i] || note.objects, note);
    }).then(function (ok) {
      if (cur !== mine || mine.ink !== ink || !ok) { return; }
      mine.ready = true;
      ink.enable(!!sheet.is_image);
      sync();
    });
  }
  function firstTodo() {
    for (var i = 0; i < cur.sheets.length; i += 1) { if (!cur.sheets[i].saved && cur.sheets[i].is_image) { return i; } }
    return 0;
  }
  function close() {
    if (!cur) { return; }
    var c = cur;
    if (c.ink) { c.ink.destroy(); }
    cur = null; // 들고 있던 장마다 기록(drafts)도 같이 버린다
    if (zoom()) { zoom().reset(); }
    c.host.hidden = true;
    document.documentElement.classList.remove('dw-fp-open');
    if (c.btn) { c.btn.focus(); }
  }
  function cancel() { // 생산 펜과 같이 — 어느 장이든 저장 안 한 기록이 있으면 [계속 쓰기 · 버리기]를 묻고, 없으면 바로 닫는다
    if (!cur || cur.busy) { return; }
    stash();
    if (!Object.keys(cur.drafts).length) { close(); return; }
    bars('ask');
    var keep = q(cur.v, '[data-pp-pen="keep"]');
    if (keep) { keep.focus(); }
  }
  function pick(i) { // 다른 장 — 묻지 않는다(시안 ②). 지금 장 기록은 들고 있다가 돌아오면 다시 얹는다
    if (!cur || cur.busy || i === cur.idx || !cur.sheets[i]) { return; }
    stash();
    openSheet(i);
  }

  function done(mine, result, sent) {
    if (cur !== mine) { return; }
    var body = result.data || {}, data = body.data || {};
    mine.busy = false;
    if (result.ok && body.success === true) {
      var sheet = mine.sheets[mine.idx];
      sheet.saved = true;
      delete mine.drafts[mine.idx]; // 저장한 기록은 합친 그림 · 그 장 기록(sheet.note)에 들어갔다
      notes().saved(sheet, sent, data.current_key);
      var left = mine.sheets.filter(function (s) { return !s.saved && s.is_image; }).length;
      if (!left || (data.handover && data.handover.ready)) { say(fixing(mine.host) ? window.FomsFinalPenFix.SENT : TEXT.allDone, true); window.location.reload(); return; }
      openSheet(firstTodo());
      say(TEXT.saved);
      return;
    }
    mine.ink.enable(true);
    sync();
    if (fixing(mine.host) && data.warnings) { askFactory(mine, data.warnings); return; } // 그사이 공장 작업이 나아갔다 — 그 글로 다시 묻는다
    if (result.status === 0 || result.kind === 'network' || result.kind === 'timeout') { say(TEXT.offline, true); return; }
    var text = [body.error, body.message].filter(function (t) { return typeof t === 'string' && t; })[0];
    say(text || REFUSE[data.code || body.code] || REFUSE.SAVE_FAILED, true);
  }
  function askFactory(mine, warnings) { // 메모를 받고 보내겠다고 하면 저장한다
    window.FomsFinalPenFix.ask(mine, mine.sheets[mine.idx].key, warnings).then(function (extra) { if (extra && cur === mine) { save(extra); } });
  }
  function save(extra) { // extra = 공장에 보낼 때 함께 싣는 메모 · 물어본 것
    if (!cur || cur.busy || !cur.ready || !cur.ink) { return; }
    var mine = cur, sheet = mine.sheets[mine.idx];
    if (!sheet.is_image) { say(TEXT.pdf, true); return; }
    if (fixing(mine.host) && !extra) { askFactory(mine); return; }
    mine.ink.commitText(); mine.busy = true; mine.ink.enable(false);
    say('');
    sync();
    var sent = Object.assign(notes().body(sheet, mine.seen, mine.ink), extra); // 기록 원본도 같이 — 다시 열면 이것을 얹는다
    mine.ink.toPng().then(function (blob) {
      if (!blob) { return { ok: false, kind: 'error', status: 500, data: {} }; }
      var form = new FormData();
      form.append('payload', new Blob([JSON.stringify(sent)], { type: 'application/json' }), 'payload.json'); // 파일 칸 — 폼 칸 1 MiB 한도 밖
      form.append('ink', blob, 'ink.png');
      return send('/api/orders/' + encodeURIComponent(mine.order) + '/final-pen', { method: 'PUT', credentials: 'same-origin', body: form, timeoutMs: 30000 });
    }).then(function (result) { done(mine, result || {}, sent); }, function () { done(mine, { status: 500, data: {} }, sent); });
  }

  function bind(host) { // 펜 화면마다 한 번 — 머리 줄 누름 · 굵기 밀대 · 글 칸 Enter · Esc
    if (host.__dwFpBound) { return; }
    host.__dwFpBound = true;
    host.addEventListener('click', function (e) {
      var t = e.target;
      if (!cur || cur.host !== host || !t || typeof t.closest !== 'function') { return; }
      var sheetBtn = t.closest('[data-dw-fp-sheet]');
      if (sheetBtn) { pick(Number(sheetBtn.getAttribute('data-dw-fp-sheet'))); return; }
      var choose = t.closest('[data-pp-tool], [data-pp-color], [data-pp-eraser], [data-pp-wmode]');
      if (choose && cur.ink && !cur.busy) {
        if (choose.hasAttribute('data-pp-tool')) { cur.ink.set('tool', choose.getAttribute('data-pp-tool')); }
        if (choose.hasAttribute('data-pp-eraser')) { cur.ink.set('eraser', choose.getAttribute('data-pp-eraser')); }
        if (choose.hasAttribute('data-pp-color')) { cur.ink.set('color', choose.getAttribute('data-pp-color')); }
        if (choose.hasAttribute('data-pp-wmode')) { cur.ink.set('wmode', choose.getAttribute('data-pp-wmode')); } // 화이트 붓 · 네모
        if (choose.getAttribute('data-pp-tool') === 'erase') { say(TEXT.erase); }
        sync();
        return;
      }
      var btn = t.closest('[data-pp-pen]');
      var act = btn && !btn.disabled ? btn.getAttribute('data-pp-pen') : '';
      if (!act || !cur.ink) { return; }
      if (act === 'undo') { cur.ink.undo(); } else if (act === 'redo') { cur.ink.redo(); } else if (act === 'save') { save(); } else if (act === 'cancel') { cancel(); }
      if (act === 'fit' && zoom()) { zoom().reset(); } // [180%] → 100%
      if (act === 'keep') { bars('edit'); }
      if (act === 'drop') { close(); return; }
      sync();
    });
    host.addEventListener('input', function (e) {
      var t = e.target;
      if (cur && cur.ink && !cur.busy && t && t.hasAttribute && t.hasAttribute('data-pp-width-range')) { cur.ink.set('width', Number(t.value)); sync(); }
    });
    var box = q(host, '[data-pp-ptext]');
    if (box) {
      box.addEventListener('keydown', function (e) {
        if (!cur || !cur.ink) { return; }
        if (e.key === 'Enter') { e.preventDefault(); cur.ink.commitText(); }
        if (e.key === 'Escape') { e.preventDefault(); if (e.stopPropagation) { e.stopPropagation(); } cur.ink.dropText(); }
      });
      box.addEventListener('blur', function () { if (cur && cur.ink) { cur.ink.commitText(); } });
    }
  }

  function start(btn) {
    var orderId = btn.getAttribute('data-order-id');
    var host = document.querySelector('[data-dw-final-pen][data-order-id="' + orderId + '"]');
    if (cur || !host || btn.disabled) { return; }
    btn.disabled = true;
    addCss(host.getAttribute('data-css-parts'));
    addCss(host.getAttribute('data-css-pen'));
    Promise.all([engines(host), load(orderId)]).then(function (got) {
      btn.disabled = false;
      var data = got[1] || {}, only = btn.getAttribute('data-pen-key'), list = data.sheets;
      if (only && data.blocked) { window.alert(data.blocked); return; }
      if (only && list) { list = list.filter(function (s) { return s.key === only; }).map(function (s) { return Object.assign(s, { saved: false }); }); }
      if (!list || !list.length || !window.FomsPenInk) { window.alert(TEXT.loadFail); return; }
      cur = { host: host, btn: btn, v: q(host, '[data-pp-viewer]'), img: q(host, '[data-pp-v-img]'), order: orderId, sheets: list, idx: 0,
        ink: null, busy: false, ready: false, seen: '', drafts: {} };
      bind(host);
      host.hidden = false;
      document.documentElement.classList.add('dw-fp-open');
      if (zoom()) { zoom().attach(cur.v); }
      openSheet(firstTodo());
      q(cur.v, '[data-pp-pen="cancel"]').focus();
    }, function () { btn.disabled = false; window.alert(TEXT.loadFail); });
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    var btn = t && typeof t.closest === 'function' ? t.closest('[data-handover-pen]') : null;
    if (btn) { e.preventDefault(); start(btn); }
  });
  window.addEventListener('resize', function () { if (cur && cur.ink) { cur.ink.fit(); } });
  document.addEventListener('keydown', function (e) { if (cur && e.key === 'Escape' && !document.querySelector('dialog[open]') && !(e.target && e.target.hasAttribute && e.target.hasAttribute('data-pp-ptext'))) { cancel(); } });

  window.FomsDrawingFinalPen = { start: start, cancel: cancel };
  if (!window.FomsPen) { // pen-touch.js · pen-mag.js 가 보는 이름(생산 펜 JS 가 없는 도면 화면에서만)
    window.FomsPen = { start: function () { return false; }, cancel: cancel,
      editing: function (v) { return !!cur && !!cur.ink && (!v || cur.v === v); }, inking: function () { return !!cur && !!cur.ink && cur.ink.inking(); } };
  }
})();
