/* 생산 도면 펜 기록 — 쓰는 상태. 보기 JS(parts-viewer.js)가 펜 파일들을 받은 뒤 start(ctx) 로 연다.
 * 길: 열 때 GET(기록 원본 · 버전) → [저장] = PUT multipart(payload JSON + ink 투명 PNG), 다 지우고 [저장] = DELETE(seen_version — 새 기록은 0).
 * 저장이 안 되면 쓴 것은 화면에 그대로 둔다. 쓰는 사이 도면이 바뀌었으면 서버가 이전 기록으로 받아 주고(replaced) 새 도면을 연다.
 * 쓰는 동안(editing)은 보기 JS 가 다시 그리지 않는다. 문서에 한 번만 돌고, 셸 조각 교체로 창이 바뀌어도 start(ctx) 가 받은 창에 그때 묶는다. */
(function () {
  'use strict';
  if (window.FomsPen) { return; }

  var NOTES = '/api/production/drawing-notes';
  var MAX_BYTES = 8000000, WAIT_MS = 20000; // 기록 원본 전체(서버 한도 8MB — 파일 칸으로 보낸다) · 답을 기다리는 시간
  var TEXT = { saved: "저장했어요. 주문 첨부 '생산'에도 들어갔어요.", cleared: '생산 기록을 지웠어요. 원본 도면만 남아요.', saving: '저장 중…', save: '저장',
    erase: '닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.', offline: '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.', tag: '생산 기록',
    slow: '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.', unread: '생산 기록을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.', nopic: '그림을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.',
    swapped: '도면이 바뀌었어요. 새 도면을 불러올게요.', toOld: '도면이 바뀌어서 이전 기록으로 저장했어요.' };
  var REFUSE = {
    PEN_FORBIDDEN: '펜 기록은 정해진 사람만 쓸 수 있어요.',
    NOTE_CHANGED: '다른 곳에서 먼저 저장했어요. 닫고 다시 열어 주세요.', // 서버 글(쓴 사람 이름)이 먼저 — 이것은 글이 없을 때만
    DRAWING_NOT_CURRENT: '도면이 바뀌었어요. [다시 받기]를 눌러 주세요.',
    NOT_AN_IMAGE: '그림 도면에만 적을 수 있어요.',
    NOTE_TOO_LARGE: '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.',
    BAD_REQUEST: '보낸 값이 올바르지 않아요.',
    SAVE_FAILED: '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.'
  };
  var cur = null, toastTimer = 0;

  function toArr(list) { return [].slice.call(list || []); }
  function attr(el, name) { return (el && el.getAttribute(name)) || ''; }
  function q(v, sel) { return v.querySelector(sel); }
  function zoom() { return window.FomsPartsZoom || null; }
  function say(v, text, stay) { // 머리 줄 아래 알림 한 줄 — 알림은 3초 뒤 사라지고, 거절 글은 다음 누름까지 남는다
    var box = q(v, '[data-pp-ptoast]');
    if (!box) { return; }
    box.textContent = text || '';
    box.hidden = !text;
    window.clearTimeout(toastTimer);
    if (text && !stay) { toastTimer = window.setTimeout(function () { box.hidden = true; }, 3200); }
  }
  function bars(v, mode) { // 'view' | 'edit' | 'ask' — 머리 줄 한 자리를 바꿔 쓴다, 아래 줄은 보는 상태에서만
    q(v, '[data-pp-pview]').hidden = mode !== 'view';
    q(v, '[data-pp-pedit]').hidden = mode !== 'edit';
    q(v, '[data-pp-pask]').hidden = mode !== 'ask';
    var bottom = q(v, '.pp-vbot');
    if (bottom) { bottom.hidden = mode !== 'view'; }
    v.classList.toggle('is-pen-edit', mode !== 'view');
  }
  function put(el, k, val) { if (el && el[k] !== val) { el[k] = val; } } // 값이 달라질 때만 쓴다(펜을 뗄 때마다 sync — 같은 값 쓰기도 화면을 다시 그리게 한다)
  function press(box, name, value) {
    toArr(box.querySelectorAll('[' + name + ']')).forEach(function (b) {
      var on = String(b.getAttribute(name) === String(value));
      if (b.getAttribute('aria-pressed') !== on) { b.setAttribute('aria-pressed', on); }
    });
  }
  function sync() { // 단추 상태 = 기록 상태(되돌리기 · 다시 하기 · [저장] 잠김 · 고른 도구 · 색 · 굵기 · 배율)
    if (!cur) { return; }
    var v = cur.viewer, ink = cur.ink, tool = ink.get('tool');
    var idle = cur.ready && !cur.busy;
    put(q(v, '[data-pp-pen="undo"]'), 'disabled', !idle || !ink.canUndo());
    put(q(v, '[data-pp-pen="redo"]'), 'disabled', !idle || !ink.canRedo());
    var save = q(v, '[data-pp-pen="save"]');
    put(save, 'disabled', !idle || !ink.dirty());
    put(save, 'textContent', cur.busy ? TEXT.saving : TEXT.save);
    put(q(v, '[data-pp-pen="cancel"]'), 'disabled', cur.busy);
    press(v, 'data-pp-tool', tool);
    press(v, 'data-pp-color', ink.get('color'));
    q(v, '[data-pp-colors]').classList.toggle('is-off', tool === 'erase' || tool === 'white'); // 형광펜은 색 단추 자리에 형광 세 색(pen-white.js)
    window.FomsPenErase.sync(v, tool, ink.get('eraser'), ink.get('wmode')); // 지우개면 굵기 밀대 자리에 크기 단추 셋 · 화이트면 붓 · 네모(밀대 범위가 먼저 바뀌게 굵기 앞)
    window.FomsPenErase.width(v, ink); // 굵기 밀대 값 · 옆 점 크기 — 본문은 pen-erase.js(도면팀 펜과 같이 쓴다)
    var z = zoom();
    put(q(v, '[data-pp-pen="fit"]'), 'textContent', Math.round(((z && z.state ? z.state().scale : 1) || 1) * 100) + '%');
  }

  function code(body) { return (body.data || {}).code || body.code || ''; } // 앞 층 거절은 data: null
  function why(body, other) { // 거절 글 — 서버 글(error 가 객체면 건너뛴다) → 코드의 글 → other
    return [body.error, body.message].filter(function (t) { return typeof t === 'string' && t; })[0] || REFUSE[code(body)] || other;
  }
  function load(card) { // 열 때 한 번 — {note} 또는 {bad: 못 연 까닭, code}
    var url = NOTES + '?order_id=' + encodeURIComponent(attr(card, 'data-order-id')) + '&drawing_key=' + encodeURIComponent(attr(card, 'data-key'));
    return new Promise(function (ok) { ok(fetch(url, { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } })); })
      .then(function (res) { return res.json().catch(function () { return null; }); })
      .then(function (got) {
        var body = got || {};
        return body.success === true && body.data ? { note: body.data.note || null } : { bad: why(body, TEXT.unread), code: code(body) };
      }, function () { return { bad: TEXT.offline }; });
  }
  function send(opts) { // foms-production-parts.js post() 와 같은 길 — 끊기면 network 꼴, JSON 이 아닌 몸(꺼짐 404 HTML)은 빈 몸
    var offline = { ok: false, kind: 'network', status: 0, data: {}, message: TEXT.offline };
    var call = window.fomsMutationFetch || function (u, o) {
      return fetch(u, o).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (d) { return { ok: res.ok, status: res.status, data: d || {}, message: '' }; });
      });
    };
    opts.headers = opts.headers || {};
    if (typeof window.fomsCsrfToken === 'function') { opts.headers['X-CSRFToken'] = window.fomsCsrfToken(); }
    try { return call(NOTES, opts).catch(function () { return offline; }); } catch (e) { return Promise.resolve(offline); }
  }
  // 저장 뒤 카드(같은 장이 여러 판에 있으면 모두) — data-note-* · 딱지 · 읽는 이름. 보기 JS 가 이 속성으로 장 묶음 점 · [생산 기록 | 원본]을 그린다
  function setNote(card, note) {
    var cards = window.FomsPartsCards && window.FomsPartsCards.find ? window.FomsPartsCards.find(attr(card, 'data-order-id'), attr(card, 'data-key')) : [];
    if (cards.indexOf(card) < 0) { cards.push(card); }
    var vals = note ? { id: note.id, v: note.version, by: note.by, at: note.at, url: note.view_url } : {};
    cards.forEach(function (c) {
      ['id', 'v', 'by', 'at', 'url'].forEach(function (k) {
        if (note) { c.setAttribute('data-note-' + k, vals[k] == null ? '' : String(vals[k])); } else { c.removeAttribute('data-note-' + k); }
      });
      var box = c.querySelector('[data-pp-open]'), tag = box && box.querySelector('[data-pp-ptag]');
      if (!box) { return; }
      var label = attr(box, 'aria-label').replace(' · ' + TEXT.tag, '');
      box.setAttribute('aria-label', note ? label + ' · ' + TEXT.tag : label);
      if (note && !tag) {
        tag = document.createElement('span');
        tag.className = 'pp-ptag'; tag.textContent = TEXT.tag;
        tag.setAttribute('data-pp-ptag', '');
        box.appendChild(tag);
      }
      if (!note && tag) { box.removeChild(tag); }
    });
  }

  function leave(show) {
    if (!cur) { return; }
    var c = cur;
    cur = null;
    c.stopWait(); c.ink.destroy();
    bars(c.viewer, 'view');
    if (zoom()) { zoom().reset(); }
    if (c.done) { c.done(show); } // 보기 JS 가 다시 그린다(장 묶음 · 점 · [생산 기록 | 원본] · 그림 주소)
    var back = q(c.viewer, '[data-pp-pen-open]');
    if (back && !back.hidden) { back.focus(); } // 초점은 숨은 쓰는 줄에 남지 않게
  }
  // 도면이 바뀌었다 — 크게 보기를 닫고 판을 다시 받아, 같은 번호의 새 도면이 오면 연다(12초까지. 그사이 다른 곳을 누르면 열지 않는다)
  function toNew(mine, text) {
    var b = window.FomsPartsBoard, bound = window.__FOMS_PROD_PARTS_BOUND || {}, L = window.FomsProdLang, left = 40;
    leave(null);
    if (!b || !b.root) { say(mine.viewer, text, true); return; }
    b.closeViewer();
    var box = b.root.querySelector('[data-foms-home-status]');
    if (box) { box.textContent = L && L.text ? L.text(text) : text; box.classList.remove('is-bad'); }
    var again = b.root.querySelector('[data-foms-home-reload]');
    if (!(bound.flowReload && bound.flowReload()) && again) { again.click(); }
    var stop = function () { window.clearInterval(timer); document.removeEventListener('pointerdown', stop, true); };
    var timer = window.setInterval(function () {
      var next = toArr(b.root.querySelectorAll('[data-pp-card]')).filter(function (c) {
        return ['data-order-id', 'data-no'].every(function (k) { return attr(c, k) === attr(mine.card, k); }) && attr(c, 'data-key') !== attr(mine.card, 'data-key') && q(c, '[data-pp-open]');
      })[0];
      left -= 1;
      if (next || !left || !document.contains(b.root)) { stop(); }
      if (next) { if (box) { box.textContent = ''; } q(next, '[data-pp-open]').click(); say(mine.viewer, text); } // 같은 글이 아래 단추를 가리지 않게
    }, 300);
    document.addEventListener('pointerdown', stop, true);
  }
  function cancel() {
    if (!cur || cur.busy) { return; }
    cur.ink.commitText();
    if (!cur.ink.dirty()) { leave(null); return; }
    bars(cur.viewer, 'ask'); // 창을 띄우지 않고 머리 줄이 묻는 줄로(§6-3)
    if (q(cur.viewer, '[data-pp-pen="keep"]')) { q(cur.viewer, '[data-pp-pen="keep"]').focus(); }
  }
  function done(mine, cleared, result) {
    if (cur !== mine) { return; }
    var body = result.data || {}, data = body.data || {};
    mine.busy = false;
    if (result.ok && body.success === true && (cleared || data.note)) {
      if (!data.replaced) { setNote(mine.card, cleared ? null : data.note); }
      document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action: cleared ? 'note-delete' : 'note-save', key: attr(mine.card, 'data-key') } }));
      if (data.replaced) { toNew(mine, TEXT.toOld); return; }
      leave(cleared ? 'orig' : 'note');
      say(mine.viewer, cleared ? TEXT.cleared : TEXT.saved);
      return;
    }
    if (cleared && code(body) === 'DRAWING_NOT_CURRENT') { toNew(mine, TEXT.swapped); return; } // 이전 기록은 지우지 않는다
    mine.ink.enable(true); // 쓴 것은 그대로 — 다시 [저장]을 누를 수 있다
    sync();
    var cut = result.status === 0 || result.kind === 'network' || result.kind === 'timeout';
    mine.lost = cut ? mine.sent : null;
    say(mine.viewer, result.kind === 'timeout' ? TEXT.slow : cut ? TEXT.offline : why(body, REFUSE.SAVE_FAILED), true);
  }
  function save() {
    if (!cur || cur.busy || !cur.ready) { return; }
    cur.ink.commitText();
    if (!cur.ink.dirty()) { sync(); return; }
    var mine = cur, objs = mine.ink.objects(), base = mine.ink.base(), text = JSON.stringify(objs), lost = mine.lost;
    var ids = { order_id: Number(attr(mine.card, 'data-order-id')), drawing_key: attr(mine.card, 'data-key') };
    if (text.length > MAX_BYTES) { say(mine.viewer, REFUSE.NOTE_TOO_LARGE, true); return; }
    mine.busy = true; mine.ink.enable(false); say(mine.viewer, ''); sync();
    function ask(opts) { mine.sent = { text: text, opts: opts }; return send(opts); }
    function fresh() {
      if (!objs.length) { return ask({ method: 'DELETE', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign(ids, { seen_version: mine.version })), timeoutMs: WAIT_MS }); } // 다 지우고 [저장]
      return mine.ink.toPng().then(function (blob) {
        if (!blob) { return { ok: false, kind: 'error', status: 500, data: {}, message: '' }; }
        var form = new FormData();
        form.append('payload', new Blob([JSON.stringify({ order_id: ids.order_id, drawing_key: ids.drawing_key, objects: objs, base_w: base.w, base_h: base.h, seen_version: mine.version })], { type: 'application/json' }), 'payload.json'); // 파일 칸 — 폼 칸 1 MiB 한도 밖
        form.append('ink', blob, 'ink.png');
        return ask({ method: 'PUT', credentials: 'same-origin', body: form, timeoutMs: 30000 }); // 합치기는 서버 몫이라 넉넉히
      });
    }
    // 답을 못 받은 저장이 있으면 그것부터 똑같이 다시 보내 번호를 맞춘다 — 그 뒤에 더 쓴 것이 '다른 곳에서 먼저 저장'으로 거절되지 않게
    (!lost ? fresh() : send(lost.opts).then(function (r) {
      if (!r.ok || (r.data || {}).success !== true || lost.text === text) { return r; }
      mine.version = Number(((r.data.data || {}).note || {}).version) || 0; return fresh();
    })).then(function (result) { done(mine, !objs.length, result || {}); }, function () { done(mine, !objs.length, { status: 500, data: {} }); });
  }

  // 보기 창마다 한 번 — 쓰는 줄 · 묻는 줄 누름, 글 칸 Enter · Esc, 배율 글(손가락 · 휠 확대 뒤)
  function bind(v) {
    if (v.__ppPenBound) { return; }
    v.__ppPenBound = true;
    v.addEventListener('click', function (e) {
      var t = e.target;
      if (!cur || cur.viewer !== v || !t || typeof t.closest !== 'function') { return; }
      var btn = t.closest('[data-pp-pen]'), act = attr(btn, 'data-pp-pen');
      var pick = t.closest('[data-pp-tool], [data-pp-color], [data-pp-eraser], [data-pp-wmode]');
      if (pick && !cur.busy) {
        ['tool', 'eraser', 'color', 'wmode'].forEach(function (k) { if (pick.hasAttribute('data-pp-' + k)) { cur.ink.set(k, pick.getAttribute('data-pp-' + k)); } }); // wmode = 화이트 붓 · 네모
        if (pick.getAttribute('data-pp-tool') === 'erase') { say(v, TEXT.erase); }
        sync();
        return;
      }
      if (!btn || btn.disabled) { return; }
      if (act === 'undo') { cur.ink.undo(); } else if (act === 'redo') { cur.ink.redo(); } else if (act === 'save') { save(); } else if (act === 'cancel') { cancel(); }
      if (act === 'drop') { leave(null); return; }
      if (act === 'keep') { bars(v, 'edit'); } else if (act === 'fit' && zoom()) { zoom().reset(); }
      sync();
    });
    v.addEventListener('input', function (e) { // 굵기 밀대
      var t = e.target;
      if (cur && cur.viewer === v && !cur.busy && t && t.hasAttribute && t.hasAttribute('data-pp-width-range')) { cur.ink.set('width', Number(t.value)); sync(); }
    });
    var box = q(v, '[data-pp-ptext]');
    if (box) {
      box.addEventListener('keydown', function (e) {
        if (cur && e.key === 'Enter') { e.preventDefault(); cur.ink.commitText(); }
        if (cur && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); cur.ink.dropText(); }
      });
      box.addEventListener('blur', function () { if (cur) { cur.ink.commitText(); } });
    }
    var stage = q(v, '[data-pp-v-zoom]');
    ['wheel', 'touchend'].forEach(function (name) { stage.addEventListener(name, function () { if (cur) { sync(); } }); });
  }

  // 쓰는 상태 열기 — ctx = {viewer, img, card, done(show)}. 원본 위에 쓴다(합친 그림이 아니라). 기록을 받기 전에는 쓰지 못한다
  function start(ctx) {
    if (cur && ctx && cur.viewer !== ctx.viewer) { cur.stopWait(); cur.ink.destroy(); cur = null; } // 쓰던 창이 셸 조각 교체로 사라졌다 — 남은 판이 새 창의 [내 기록 쓰기]를 막지 않게
    if (cur || !window.FomsPenInk || !ctx || !ctx.card || !ctx.viewer || !q(ctx.viewer, '[data-pp-pedit]')) { return false; }
    var v = ctx.viewer, card = ctx.card;
    bind(v);
    say(v, '');
    if (ctx.img.hidden && ctx.done) { ctx.done(null); } // 못 받아 숨은 그림 — 보기 JS 가 다시 그리면서 새로 받는다
    bars(v, 'edit');
    q(v, '[data-pp-pen-title]').textContent = '도면 ' + attr(card, 'data-no') + '/' + attr(card, 'data-of') + ' · 생산 기록';
    var url = attr(card, 'data-big-url') || attr(card, 'data-view-url');
    if (ctx.img.getAttribute('src') !== url) { ctx.img.src = url; }
    if (zoom()) { zoom().reset(); }
    var mine = { viewer: v, card: card, done: ctx.done, busy: false, ready: false, version: 0 };
    mine.ink = window.FomsPenInk.create({ stage: q(v, '[data-pp-v-zoom]'), img: ctx.img, text: q(v, '[data-pp-ptext]'), onChange: sync,
      onLimit: function () { say(v, REFUSE.NOTE_TOO_LARGE, true); } });
    var fail = function (text) { if (cur === mine && !mine.ready) { leave(null); say(v, text, true); } };
    var noPic = function () { fail(TEXT.nopic); }, late = window.setTimeout(function () { fail(TEXT.slow); }, WAIT_MS); // 안 오면 잠긴 채 두지 않는다
    mine.stopWait = function () { window.clearTimeout(late); ctx.img.removeEventListener('error', noPic); };
    ctx.img.addEventListener('error', noPic);
    cur = mine;
    sync();
    q(v, '[data-pp-pen="cancel"]').focus();
    load(card).then(function (got) {
      if (cur !== mine) { return null; }
      if (got.code === 'DRAWING_NOT_CURRENT') { toNew(mine, TEXT.swapped); return null; }
      if (got.bad) { fail(got.bad); return null; }
      mine.version = got.note ? Number(got.note.version) || 0 : 0;
      return mine.ink.mount(got.note ? got.note.objects : [], got.note).then(function (ok) {
        if (cur !== mine || !ok) { return; }
        mine.ready = true;
        mine.stopWait(); mine.ink.enable(true);
        sync();
      });
    });
    return true;
  }

  if (typeof window.addEventListener === 'function') { window.addEventListener('resize', function () { if (cur) { cur.ink.fit(); } }); } // 쓰는 층을 그림 자리에 다시(확대 파일의 resize 뒤)
  // 펜 진단 로그(?pendebug=1 만): pen-touch.js drain() 의 획 요약을 2초마다 서버 로그로(DB 에 안 쓴다). 못 보내면 버린다 — 쓰기 · 저장과 상관없다
  if (window.FomsPenTouch && window.FomsPenTouch.LOG && typeof window.setInterval === 'function') {
    window.setInterval(function () {
      var body = window.FomsPenTouch.drain();
      if (!body.strokes.length) { return; }
      var h = { 'Content-Type': 'application/json', Accept: 'application/json' }, call = window.fomsMutationFetch || window.fetch;
      if (typeof window.fomsCsrfToken === 'function') { h['X-CSRFToken'] = window.fomsCsrfToken(); }
      try { Promise.resolve(call('/api/production/pen-log', { method: 'POST', credentials: 'same-origin', headers: h, body: JSON.stringify(body) })).catch(function () {}); } catch (e) { /* 진단일 뿐 */ }
    }, 2000);
  }
  (window.fomsUnsaved = window.fomsUnsaved || {}).pen = function () { // 저장 안 한 것이 있나 — 알림 · 뒤로 가기가 옮기기 전에 묻는다
    var field = cur && q(cur.viewer, '[data-pp-ptext]');
    return !!cur && document.contains(cur.viewer) && (cur.ink.dirty() || !!(field && !field.hidden && field.value));
  };
  window.FomsPen = {
    start: start,
    cancel: cancel,
    editing: function (v) { return !!cur && (!v || cur.viewer === v); },
    inking: function () { return !!cur && cur.ink.inking(); }
  };
})();
