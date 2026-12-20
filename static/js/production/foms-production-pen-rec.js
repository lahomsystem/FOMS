/* 펜 녹화 띠(12-20, 설계서 docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md 4번) — 공장 태블릿 앱이 0.4.2 이상(ready 에 rec:1)이고,
 * 서버가 허락한 계정(GET /api/production/pen-rec/state)일 때만 기록 쓰기 머리 줄 밑에 얇은 띠를 붙인다.
 * 약속: 웹 → 앱 {t:'rec', op:'start'|'step'|'stop'|'pull'|'drop'} · 앱 → 웹 {t:'rec', op:'state'|'chunk'|'err'}.
 * pen-native.js 가 rec 글과 ready 를 recv(m, post) 로 넘겨 준다. 앱이 멈춘 뒤 조각을 하나씩 끌어(pull) 서버(POST /api/production/pen-rec)로 보낸다 —
 * 조각마다 3번까지 다시 해 보고, 끝내 못 보내면 [다시 보내기](앱 캐시는 다 보낸 뒤에만 지운다). */
(function () {
  'use strict';
  if (window.FomsPenRec) { return; }

  var STEPS = ['손날을 완전히 붙이고 가로줄 10줄', '손날을 떼고 짧고 빠르게 10번', '\'가구 도면\'을 손날 떼고 한 번, 붙이고 한 번'];
  var TRIES = 3;
  var PULL_WAIT_MS = 8000;
  var SID_RE = /^[a-z0-9]{12}$/;
  var st = { post: null, init: false, allowed: false, on: false, step: 1, ms: 0, sid: '', chunks: 0, sent: 0, sending: false, msg: '', failed: false, stopping: false, stopTimer: 0, wait: {} };
  var ui = null;

  function post(m) { if (st.post) { st.post(m); } }
  function headers() {
    var h = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (typeof window.fomsCsrfToken === 'function') { h['X-CSRFToken'] = window.fomsCsrfToken(); }
    return h;
  }
  // 항상 {ok, status, data, message} 로 풀린다. 쓰기도 맨 fetch(+CSRF) — fomsMutationFetch 는 끊기면 몸을 줄 세워 두는데, 160KB 조각을 쌓아 두지 않으려고 쓰지 않는다.
  function plain(url, opt) {
    return window.fetch(url, opt).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) { return { ok: !!r.ok, status: r.status, data: d || {}, message: '' }; });
    });
  }
  function call(url, opt) {
    opt.credentials = 'same-origin';
    opt.headers = headers();
    return Promise.resolve().then(function () { return plain(url, opt); }).catch(function () {
      return { ok: false, status: 0, data: {}, message: '' };
    });
  }
  function fail(code, fatal, why) { var e = new Error(code); e.code = code; e.fatal = !!fatal; e.why = why || ''; return e; }
  function later(ms) { return new Promise(function (ok) { window.setTimeout(ok, ms); }); }

  // ── 띠 ──
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text) { e.textContent = text; }
    return e;
  }
  function btn(text, cls, fn) {
    var b = el('button', 'pp-pb ' + cls, text);
    b.type = 'button';
    b.addEventListener('click', fn);
    return b;
  }
  function build() {
    var bar = document.querySelector('[data-pp-pbar]');
    if (ui || !bar || !bar.parentNode) { return; }
    ui = {
      box: el('div', 'pp-rec'),
      start: btn('펜 녹화', 'pp-rec__btn', start),
      badge: el('b', 'pp-rec__badge', '펜 녹화 중'),
      step: el('span', 'pp-rec__step'),
      next: btn('다음', 'pp-rec__btn', next),
      stop: btn('멈춤', 'pp-pb--danger', stop),
      sec: el('span', 'pp-rec__sec'),
      msg: el('span', 'pp-rec__msg'),
      again: btn('다시 보내기', 'pp-rec__btn', function () { send(true); })
    };
    ui.box.setAttribute('data-pp-rec', '');
    ['start', 'badge', 'step', 'next', 'stop', 'sec', 'msg', 'again'].forEach(function (k) { ui.box.appendChild(ui[k]); });
    bar.parentNode.insertBefore(ui.box, bar.nextSibling);
    var edit = bar.querySelector('[data-pp-pedit]');
    if (edit && typeof window.MutationObserver === 'function') { new window.MutationObserver(draw).observe(edit, { attributes: true, attributeFilter: ['hidden'] }); }
    draw();
  }
  function editing() {
    var e = document.querySelector('[data-pp-pbar] [data-pp-pedit]');
    return !!(e && !e.hidden);
  }
  function draw() {
    if (!ui) { return; }
    var busy = st.on || st.sending || st.failed || st.stopping;
    ui.box.hidden = !(st.allowed && (busy || st.msg || editing()));
    ui.start.hidden = st.on || st.sending || st.stopping;
    ui.badge.hidden = !st.on;
    ui.step.hidden = !st.on;
    ui.next.hidden = !st.on;
    ui.stop.hidden = !st.on;
    ui.sec.hidden = !st.on;
    ui.next.disabled = st.step >= STEPS.length;
    ui.step.textContent = st.step + '/' + STEPS.length + ' ' + STEPS[st.step - 1];
    ui.sec.textContent = Math.floor(st.ms / 1000) + '초';
    ui.msg.textContent = st.msg;
    ui.msg.hidden = !st.msg;
    ui.again.hidden = !st.failed || st.sending;
  }

  // ── 녹화 ──
  function start() {
    if (st.on || st.sending || st.stopping) { return; }
    st.sent = 0;
    st.on = true; st.step = 1; st.ms = 0; st.sid = ''; st.chunks = 0; st.msg = ''; st.failed = false;
    post({ t: 'rec', op: 'start', max_s: 120 });
    post({ t: 'rec', op: 'step', n: 1 });
    draw();
  }
  function next() {
    if (!st.on || st.step >= STEPS.length) { return; }
    st.step += 1;
    post({ t: 'rec', op: 'step', n: st.step });
    draw();
  }
  function stop() {
    if (!st.on) { return; }
    st.stopping = true; st.msg = '정리하는 중';
    window.clearTimeout(st.stopTimer);
    st.stopTimer = window.setTimeout(function () { if (st.stopping) { st.stopping = false; st.msg = ''; draw(); } }, 15000);
    post({ t: 'rec', op: 'stop' });
    draw();
  }

  // ── 보내기 ──
  function pull(seq) { // 앱에서 조각 하나를 끌어온다(8초 안에 안 오면 실패)
    return new Promise(function (ok, no) {
      var w = { ok: ok, no: no };
      w.timer = window.setTimeout(function () { delete st.wait[seq]; no(new Error('pull')); }, PULL_WAIT_MS);
      st.wait[seq] = w;
      post({ t: 'rec', op: 'pull', seq: seq });
    });
  }
  function upload(sid, seq, total, c) {
    var body = JSON.stringify({ sid: sid, seq: seq, total: total, rows: c.rows, dev: 'tablet', gz: c.gz });
    return call('/api/production/pen-rec', { method: 'POST', body: body }).then(function (r) {
      if (r.ok && r.data && r.data.success === true) { return; }
      var s = r.status;
      if (s === 400 || s === 403 || s === 413) { throw fail('upload', true, s === 413 ? '너무 큽니다' : s === 403 ? '권한이 없습니다' : '내용이 맞지 않습니다'); }
      throw fail('upload', false);
    });
  }
  function one(sid, seq, total, n) {
    return pull(seq).then(function (c) { return upload(sid, seq, total, c); }).catch(function (e) {
      if (e.fatal || n >= TRIES) { throw e; }
      return later(600 * n).then(function () { return one(sid, seq, total, n + 1); });
    });
  }
  function send(again) {
    if (st.sending || !SID_RE.test(st.sid) || st.chunks < 1) { return; }
    var sid = st.sid;
    var total = st.chunks;
    if (!again) { st.sent = 0; }
    st.sending = true; st.failed = false;
    var step = function () {
      if (st.sent >= total) { return Promise.resolve(); }
      st.msg = '보내는 중 ' + (st.sent + 1) + '/' + total;
      draw();
      return one(sid, st.sent, total, 1).then(function () { st.sent += 1; return step(); });
    };
    step().then(function () {
      st.sending = false;
      st.msg = '다 보냈습니다';
      post({ t: 'rec', op: 'drop' });
      st.chunks = 0;
      draw();
    }, function (e) {
      st.sending = false;
      if (e && e.code === 'no_chunk') { st.failed = false; st.chunks = 0; st.sid = ''; st.msg = '앱에 남은 녹화가 없습니다'; draw(); return; }
      st.failed = true;
      st.msg = '못 보냈습니다' + (e && e.why ? ' (' + e.why + ')' : '');
      draw();
    });
  }

  // ── 앱 → 웹 ──
  function onState(m) {
    var wasOn = st.on;
    st.on = !!m.on;
    st.ms = Number(m.ms) || 0;
    if (typeof m.sid === 'string' && SID_RE.test(m.sid)) { st.sid = m.sid; }
    if (st.on) { st.chunks = 0; st.msg = ''; }
    if (!st.on) {
      if (st.stopping) { st.stopping = false; window.clearTimeout(st.stopTimer); if (st.msg === '정리하는 중') { st.msg = ''; } }
      st.chunks = Number(m.chunks) || 0;
      if (wasOn && m.why === 'time') { st.msg = '시간이 다 되어 멈췄습니다'; } else if (wasOn && m.why === 'full') { st.msg = '기록이 가득 차 멈췄습니다'; }
      if (st.chunks > 0 && !st.sending && !st.failed && st.msg !== '다 보냈습니다') { draw(); send(false); return; }
    }
    draw();
  }
  function onChunk(m) {
    var w = st.wait[m.seq];
    if (!w || m.sid !== st.sid || typeof m.gz !== 'string') { return; }
    window.clearTimeout(w.timer);
    delete st.wait[m.seq];
    w.ok({ rows: Number(m.rows) || 0, gz: m.gz });
  }
  function onErr() {
    Object.keys(st.wait).forEach(function (k) {
      var w = st.wait[k];
      window.clearTimeout(w.timer);
      delete st.wait[k];
      w.no(fail('no_chunk', false));
    });
  }
  function boot() { // 앱이 rec 를 할 줄 알 때 한 번 — 허락된 계정이면 띠를 만든다
    if (st.init) { return; }
    st.init = true;
    call('/api/production/pen-rec/state', { method: 'GET' }).then(function (r) {
      var d = r.data || {};
      if (!r.ok && !r.status) { st.init = false; return; }
      st.allowed = !!(d.success === true && d.data && d.data.allowed === true);
      if (st.allowed) { build(); }
    });
  }
  function recv(m, poster) {
    if (typeof poster === 'function') { st.post = poster; }
    if (!m) { return; }
    if (m.t === 'ready') { if (m.rec === 1) { boot(); } return; }
    if (m.t !== 'rec' || !st.allowed) { return; }
    if (m.op === 'state') { onState(m); } else if (m.op === 'chunk') { onChunk(m); } else if (m.op === 'err') { onErr(); }
  }
  window.FomsPenRec = { recv: recv };
})();
