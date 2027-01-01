/* 도면별 자재 입력 — 카드 자재 칸을 누르면 창을 열고, 불러오고, 지금 장만 저장한다(설계서 docs/specs/2026-12-17-production-materials_SPEC.md §4 · §5).
 * 칸 = span[data-foms-mat="<주문 id>"](materials_macros.mat_cell). 태블릿 날짜 줄은 통째 <a> 라 document 잡기 단계(capture)에서 받아
 * preventDefault · stopPropagation — 줄 링크 이동 · 다른 위임이 돌지 않는다. 펜 탭(foms-production-stylus-tap.js)은 role=button 인 이 칸을
 * 바로 click() 하므로 같은 길로 온다. PC 도면 목록 창이 공정 칸을 다시 그려도(part_sheet.py) 위임이라 새 칸도 그대로 열린다.
 * 저장 = PUT 지금 장 하나. 장을 옮기거나 닫을 때 저장 안 한 것이 있으면 묻는다. 409(도면이 바뀜)면 안내하고 다시 불러온다.
 * 그리기 = foms-production-materials-view.js, 추가 칸 = foms-production-materials-picker.js(먼저 실린다). 셸 조각 교체로 다시 실행돼도 위임은 한 번. */
(function () {
  'use strict';

  var M = window.FomsMat = window.FomsMat || {};
  if (!M.render || !M.picker) { return; }
  var T = M.T;
  var mats = null;
  var ctx = null;
  var heads = window.__fomsMatHeads = window.__fomsMatHeads || {};
  var toastTimer = 0;
  var WAIT_MS = 20000; // 이만큼 기다려도 답이 없으면 그만두고 단추를 푼다

  function modal() { var all = document.querySelectorAll('[data-foms-mat-modal]'); return all.length ? all[all.length - 1] : null; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function emptyState(none) { return { v: {}, added: [], free: [], dup: [], none: !!none }; }

  function toast(text) {
    var box = ctx && ctx.root.querySelector('[data-mat-toast]');
    if (!box) { return; }
    window.clearTimeout(toastTimer);
    box.textContent = text;
    box.hidden = false;
    toastTimer = window.setTimeout(function () { box.hidden = true; }, 2600);
  }

  async function call(url, method, body) {
    var res, data = null, late = false, stop = new AbortController();
    var timer = window.setTimeout(function () { late = true; stop.abort(); }, WAIT_MS);
    try {
      res = await window.fetch(url, {
        method: method || 'GET', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined, signal: stop.signal
      });
      try { data = await res.json(); } catch (e) { if (late) { throw e; } }
    } catch (e) {
      return { ok: false, status: 0, error: late ? T('응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.') : T('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.') };
    } finally {
      window.clearTimeout(timer);
    }
    if (!data || !data.success) {
      return { ok: false, status: res.status, error: (data && data.error) ? String(data.error) : T('저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.') };
    }
    return { ok: true, data: data.data || {} };
  }
  M.call = call;

  /* 서버 장 → 창 상태: 첫 줄은 그 자재 칸, 같은 자재 둘째 줄부터는 '다른 번호' 줄, 목록 밖 줄은 직접 적은 줄 */
  function fromSheet(c, sh) {
    var s = emptyState(sh.state === 'NONE');
    (sh.lines || []).forEach(function (l) {
      if (l.material_id == null) { s.free.push({ name: l.name, unit: l.unit, model: l.model_no || '', n: l.qty }); return; }
      var p = M.P(c, l.material_id);
      if (!p) {
        p = { id: l.material_id, name: l.name, category: l.category, unit: l.unit, models: [], pinned: false, active: false };
        c.mats.push(p);
      }
      if (!s.v[p.id]) {
        s.v[p.id] = { model: l.model_no || (M.isEtc(p) ? null : ''), n: l.qty };
        if (!M.pinnedNow(p)) { s.added.push(p.id); }
      } else {
        s.dup.push({ pid: p.id, model: l.model_no || '', n: l.qty });
      }
    });
    return s;
  }
  /* 보낼 몸 — 수량 0 줄은 빼고 보낸다(서버가 같은 자재 · 같은 번호를 합친다) */
  function payload(c, i) {
    var s = c.st[i], lines = [];
    if (s.none) { return { lines: [], none: true }; }
    M.shown(c, i).forEach(function (p) { var v = s.v[p.id]; if (v && v.n > 0) { lines.push({ material_id: p.id, model_no: v.model || '', qty: v.n }); } });
    s.dup.forEach(function (x) { if (x.n > 0) { lines.push({ material_id: x.pid, model_no: x.model || '', qty: x.n }); } });
    s.free.forEach(function (e) { if (e.n > 0) { lines.push({ name: e.name, unit: e.unit, model_no: (e.model || '').trim(), qty: e.n }); } });
    return { lines: lines, none: false };
  }
  function sig(c, i) { return JSON.stringify(payload(c, i)); }
  function dirty(c) { return !!c && !!c.sheets.length && c.base[c.cur] !== sig(c, c.cur); }

  /* 저장을 보낸 뒤 더 고친 장(ident → 창 상태). 넘어가며 버린 장(back)은 고친 것이 아니다 */
  function editedSince(c, at, sent) {
    var keep = {};
    c.sheets.forEach(function (sh, i) {
      var now = sig(c, i);
      if (now !== (i === at ? sent : c.base[i]) && !(c.st[i].back && now === c.base[i])) { keep[sh.ident] = c.st[i]; }
    });
    return keep;
  }

  /* keep = 서버 값으로 덮지 않을 장. base 는 서버 값이라 저장 안 한 것으로 남는다 */
  function load(c, data, keep) {
    c.sheets = (data.sheets || []).map(function (sh) {
      sh.thumb = '/erp/production/parts/thumb/' + encodeURIComponent(c.oid) + '?key=' + encodeURIComponent(sh.key || '');
      return sh;
    });
    c.st = c.sheets.map(function (sh) { return fromSheet(c, sh); });
    c.base = c.st.map(function (_, i) { return sig(c, i); });
    c.sheets.forEach(function (sh, i) { if (keep && keep[sh.ident]) { c.st[i] = keep[sh.ident]; } });
    c.cur = Math.min(c.cur || 0, Math.max(0, c.sheets.length - 1));
    c.root.querySelector('[data-mat-list]').innerHTML = '';
    c.root.querySelector('[data-mat-count]').textContent = T('도면 {n}장 — 한 장씩 넣어 주세요', { n: c.sheets.length });
  }

  /* fresh = 목록을 새로 받는다(창을 열 때 · 409/404 뒤) — 그 사이 누가 끄거나 이름을 바꿨을 수 있다 */
  async function fetchAll(c, fresh) {
    var got = await Promise.all([(mats && !fresh) ? Promise.resolve({ ok: true, data: { materials: mats } }) : call('/api/production/materials'),
      call('/api/orders/' + encodeURIComponent(c.oid) + '/production/materials')]);
    if (!got[0].ok) { return got[0]; }
    if (!got[1].ok) { return got[1]; }
    mats = got[0].data.materials || [];
    c.mats = clone(mats);
    return got[1];
  }

  /* 답을 기다리는 동안 보일 빈 창 — 앞 주문의 내용을 지우고, 쓰기 단추는 보기 전용 꼴(is-ro)로 감춘다 */
  function showLoading(c, head) {
    var R = function (sel) { return c.root.querySelector(sel); };
    R('[data-mat-head]').textContent = head;
    R('[data-mat-count]').textContent = T('불러오는 중…');
    ['list', 'cur', 'rows', 'extras', 'sum'].forEach(function (k) { R('[data-mat-' + k + ']').textContent = ''; });
    R('[data-mat-toast]').hidden = true;
    M.picker.close(c);
    c.root.classList.add('is-ro');
    c.root.hidden = false;
    R('[data-mat-close]').focus();
  }
  function shut(c) { c.root.hidden = true; ctx = null; }

  async function open(oid, head, day) {
    var root = modal();
    if (!root) { return; }
    bindModal(root);
    var c = { root: root, oid: String(oid), write: root.getAttribute('data-foms-mat-write') === '1', cur: 0, sheets: [], toast: toast };
    ctx = c;
    head = head || ('#' + oid);
    showLoading(c, head);
    var got = await fetchAll(c, true);
    if (ctx !== c) { return; }
    if (!got.ok) { shut(c); window.alert(got.error); return; }
    if (!(got.data.sheets || []).length) { shut(c); window.alert(T('확정 도면이 아직 없어요')); return; }
    var facs = [];
    got.data.sheets.forEach(function (sh) { var w = T('{n}공장', { n: sh.factory || 1 }); if (facs.indexOf(w) < 0) { facs.push(w); } });
    root.querySelector('[data-mat-head]').textContent = head + ' · ' + facs.join(' · ');
    root.classList.toggle('is-ro', !c.write);
    c.cur = firstOf(got.data, day);
    load(c, got.data);
    M.render(c);
  }

  function leaveOk(c) {
    if (!dirty(c)) { return true; }
    if (!window.confirm(T('저장하지 않은 자재가 있어요. 저장하지 않고 넘어갈까요?'))) { return false; }
    c.st[c.cur] = fromSheet(c, c.sheets[c.cur]);
    c.st[c.cur].back = true;
    return true;
  }
  function close() {
    if (ctx && leaveOk(ctx)) { shut(ctx); }
  }

  function dayOf(data, day) { return (day && data.days && data.days[day]) || null; }
  /* 날짜 줄에서 열면 그 날 도면부터 — 아직 안 넣은 장이 있으면 그 장, 다 넣었으면 첫 장 */
  function firstOf(data, day) {
    var d = dayOf(data, day), sheets = data.sheets || [];
    if (!d) { return 0; }
    var mine = sheets.filter(function (sh) { return d.keys.indexOf(sh.key) >= 0; });
    var pick = mine.filter(function (sh) { return sh.state === 'EMPTY'; })[0] || mine[0];
    return Math.max(0, sheets.indexOf(pick));
  }
  /* 카드 칸 글 — 서버가 준 summary(카드 칸 계산과 같은 값)를 그대로 쓴다 */
  function paintCells(oid, data) {
    document.querySelectorAll('[data-foms-mat="' + oid + '"]').forEach(function (cell) {
      var v = dayOf(data, cell.getAttribute('data-foms-mat-day')) || data; // 날짜 줄 칸은 그 날 몫(서버가 날마다 준 값)
      var done = v.done || 0, total = v.total || 0, ok = done >= total;
      var text = ok ? (v.summary || T('다 넣음')) : (done ? T('도면 {k}/{n} 넣음', { k: done, n: total }) : T('미입력 · 도면 0/{n}', { n: total }));
      cell.classList.toggle('is-ok', ok);
      var small = cell.querySelector('small');
      if (small) { small.textContent = text; }
    });
  }

  async function save(c) {
    var sh = c.sheets[c.cur], at = c.cur, sent = sig(c, at);
    var btn = c.root.querySelector('[data-mat-save]');
    btn.disabled = true;
    var got = await call('/api/orders/' + encodeURIComponent(c.oid) + '/production/materials/' + encodeURIComponent(sh.ident), 'PUT', payload(c, c.cur));
    btn.disabled = false;
    if (ctx !== c) { return; }
    if (!got.ok) {
      toast(got.error);
      if (got.status === 409 || got.status === 404) {
        var again = await fetchAll(c, true);
        if (again.ok && ctx === c) { load(c, again.data); M.render(c); paintCells(c.oid, again.data); }
      }
      return;
    }
    var keep = editedSince(c, at, sent);
    load(c, got.data, keep);
    M.render(c);
    paintCells(c.oid, got.data);
    if (keep[sh.ident] && c.sheets[c.cur].ident === sh.ident && dirty(c)) { await save(c); return; } // 기다리는 동안 더 고쳤다 — 마저 저장한 뒤에 알린다
    var total = got.data.total || 0, left = total - (got.data.done || 0);
    toast(left ? T('저장했어요. 아직 안 넣은 도면이 {left}장 남아서 목록에 "도면 {k}/{n} 넣음"으로 보여요', { left: left, k: total - left, n: total })
      : T('저장했어요. 목록의 자재 칸이 민트색으로 바뀌어요'));
  }

  function bindModal(root) {
    if (root.getAttribute('data-foms-mat-bound') === '1') { return; }
    root.setAttribute('data-foms-mat-bound', '1');
    function on(sel, fn) { var el = root.querySelector(sel); if (el) { el.addEventListener('click', function () { if (ctx && ctx.sheets.length) { fn(ctx); } }); } }
    root.querySelector('[data-mat-close]').addEventListener('click', close);
    on('[data-mat-save]', function (c) { if (c.write) { save(c); } });
    on('[data-mat-add]', function (c) { M.picker.open(c); });
    on('[data-mat-copy]', function (c) {
      if (c.cur === 0) { toast(T('첫 도면이라 가져올 앞 도면이 없어요')); return; }
      c.st[c.cur] = clone(c.st[c.cur - 1]); M.render(c); toast(T('앞 도면과 똑같이 넣었어요. 다른 곳만 고치세요'));
    });
    on('[data-mat-none]', function (c) {
      c.st[c.cur] = emptyState(true); M.picker.close(c); M.render(c);
      toast(T('이 도면은 자재 없음으로 셀게요. 목록에서는 "넣음"으로 쳐요'));
    });
    M.picker.bind(root, function () { return ctx && ctx.sheets.length ? ctx : null; });
    root.querySelector('[data-mat-list]').addEventListener('click', function (ev) {
      var el = ev.target.closest('.dwg');
      if (!el || !ctx) { return; }
      var to = Number(el.getAttribute('data-d'));
      if (to === ctx.cur || !leaveOk(ctx)) { return; }
      ctx.cur = to; M.picker.close(ctx); M.render(ctx);
    });
    root.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') { ev.preventDefault(); close(); return; }
      var el = ev.target.closest && ev.target.closest('.dwg');
      if (el && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); el.click(); }
    });
    root.addEventListener('click', function (ev) { if (ev.target === root && ctx && ctx.sheets.length) { close(); } }); // 불러오는 중에는 두 번 누른 손이 바깥에 닿아도 닫지 않는다
  }

  function cellOf(ev) { return ev.target && ev.target.closest ? ev.target.closest('[data-foms-mat]') : null; }
  function hit(cell, ev) {
    ev.preventDefault();
    ev.stopPropagation();
    var oid = cell.getAttribute('data-foms-mat');
    var head = cell.getAttribute('data-foms-mat-head');
    if (head) { heads[oid] = head; }
    open(oid, head || heads[oid], cell.getAttribute('data-foms-mat-day'));
  }

  document.querySelectorAll('[data-foms-mat-head]').forEach(function (cell) { heads[cell.getAttribute('data-foms-mat')] = cell.getAttribute('data-foms-mat-head'); });
  if (window.__fomsMatBound) { return; }
  window.__fomsMatBound = true;
  (window.fomsUnsaved = window.fomsUnsaved || {}).materials = function () { return !!ctx && ctx.root.isConnected && dirty(ctx); };
  document.addEventListener('click', function (ev) { var cell = cellOf(ev); if (cell) { hit(cell, ev); } }, true);
  document.addEventListener('keydown', function (ev) {
    var cell = cellOf(ev);
    if (cell && (ev.key === 'Enter' || ev.key === ' ')) { hit(cell, ev); }
  }, true);
}());
