/* 생산 PC — 공정 칸을 누르면 그 주문 · 그 파트의 도면 목록 창(사장님 2026-11-24 "PC 에서도 도면별로 체크, PC 는 감독 성격이 강해
 * 세세한 정보를"). 설계서 docs/specs/2026-11-23-production-self-claim-and-factory2_SPEC.md §4-2 · §4-5 · §4-7 · §4-11 · §5 · §8-4 에 더함,
 * 여러 명 같이 작업(2026-11-25 multi-holder §8-1 · §8-2 41 ~ 45): 줄 글은 서버가 사람마다 만든 r.lines 그대로, 이 파일은 단추 이름만.
 *  · 칸 = [data-foms-pc-sheet="<파트>"](확정 도면 1장 이상): PC 첫 화면 줄(home_pc_macros.pc_steps) · PC 로 연 작업 시트(sheet.html, pc_view —
 *    이 파일은 그때만 실린다). 누름 · Enter · Space. 누름은 붙잡는 단계에서 받아 작업 시트 JS 의 통째 손 체크까지 안 보내고, 창 안 누름도 밖으로 안 보낸다.
 *  · 열 때 GET 두 번: /api/production/part-sheet(상태 · 사람마다 줄 글 · 바뀜 · 막힘 — 서버 글 그대로) · /api/production/part-history(작업 시트와
 *    같은 글, sheet-parts renderLog). [고치기] 켬(data-edit) + 서버 can_write + 쓰기 파일이 있을 때만 단추([완료 처리] · [완료 취소] ·
 *    손 체크 [모두 완료 취소] · "제작 완료할까요?"). 누르면 다시 받아 바뀐 줄만 다시 그리고 뒤의 PC 줄 칸 · 상태 칸을 서버 매크로 HTML 로 바꿔 끼운다.
 *    엣지 창은 줄 맨 위에 색 이름표(서버 r.color — 사장님 12-02 답 239 (가), 아래 colorNode).
 *  · 창 = 공용 사유 시트 겉틀(home_pc_sheet.html). Esc · 초점 가둠 · 닫으면 누른 칸으로(손 체크 확인 창이 위면 키는 그 창 몫). 셸 조각 교체로
 *    다시 실행돼도 화면마다 한 번(data-foms-pc-sheet-bound), 문서 키 리스너는 한 번. 쓰고 닫으면 쓰기 파일이 작업 시트 공정 줄을 서버 값으로. */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]') || document.querySelector('[data-foms-prod-sheet-page]');
  var box = root && root.querySelector('[data-foms-pc-sheet-box]');
  if (!root || !box || root.getAttribute('data-foms-pc-sheet-bound') === '1') { return; }
  root.setAttribute('data-foms-pc-sheet-bound', '1');
  var G = window.__FOMS_PC_SHEET = window.__FOMS_PC_SHEET || {};

  var OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var WAIT = '불러오는 중…', SAVING = '저장하는 중…';
  var BUSY_MS = 10000; // 쓰는 중 닫기를 막는 가장 긴 시간 — 요청이 이보다 오래 안 끝나면 닫기 · 단추를 푼다
  var LABELS = { cut: '재단', edge: '엣지', assemble: '조립', inspect: '검수' };
  var S = { id: '', part: '', opener: null, data: null, seq: 0, busy: false, dirty: false, reload: false, busyTimer: 0, sig: {} };
  function toArr(list) { return [].slice.call(list || []); }
  function q(sel) { return box.querySelector(sel); }
  function el(tag, cls, text) { var n = document.createElement(tag); n.className = cls || ''; if (text != null) { n.textContent = text; } return n; } function raw(n) { var L = window.FomsProdLang; return L && L.raw ? L.raw(n) : n; }

  // ── 읽기(GET) — 늘 {status, body} 로 끝난다(try/catch · 받은 몸은 부르는 쪽이 success 를 본다) ──
  function getJson(url) {
    try {
      return fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
        .then(function (res) { return res.json().catch(function () { return null; }).then(function (body) { return { status: res.status, body: body }; }); })
        .catch(function () { return { status: 0, body: null }; });
    } catch (e) { return Promise.resolve({ status: 0, body: null }); }
  }
  function failText(r) { return !r || r.status === 0 ? OFFLINE : ((r.body && r.body.error) || '불러오지 못했어요. 다시 눌러 주세요.'); }
  function ok(r) { return !!(r && r.body && r.body.success === true && r.body.data); }

  function writer() { return box.getAttribute('data-edit') === '1' && !!(S.data && S.data.can_write) && !!window.FomsPcSheetWrite; }
  function actButton(text, kind, key, pri) {
    var b = el('button', 'foms-prod-home__btn fpc-sheet__btn' + (pri ? ' foms-prod-home__btn--pri' : ''), text);
    b.type = 'button';
    b.setAttribute('data-foms-pc-sheet-act', kind);
    b.setAttribute('data-label', text);
    if (key) { b.setAttribute('data-key', key); }
    return b;
  }

  // ── 그리기 — 서버 글을 textContent 로만(HTML 은 서버 매크로가 그린 줄 칸뿐) ──
  // 엣지 창만 줄 맨 위 색 이름표(사장님 12-02 답 239 (가)) — 판정은 서버 r.color(part_color, 태블릿 엣지 카드 pp_color 와 같은 자료 · 같은 글):
  // 네 색 밖은 빨간 글(is-rare), 색이 없으면 작은 회색 안내 글. 차례 · "같은 색 N장"은 없다
  function colorNode(c) {
    var p = el('p', 'fpc-sheet__color' + (c.segs.length ? '' : ' is-none'));
    var b = p.appendChild(el('b', '', c.segs.length ? null : '색은 도면에서 확인해 주세요'));
    c.segs.forEach(function (s, i) { if (i) { b.appendChild(document.createTextNode(' · ')); } b.appendChild(raw(el('span', s.rare ? 'is-rare' : '', s.text))); }); // 색 이름 = 사람 글 칸(영어 화면 표지)
    return p;
  }
  function picNode(r) {
    var pic = Object.assign(el('a', 'fpc-sheet__pic' + (r.thumb ? '' : ' is-file')), { href: r.view_url || '#', target: '_blank', rel: 'noopener' });
    pic.setAttribute('aria-label', r.label + ' 크게 보기');
    if (!r.thumb) {
      pic.appendChild(el('b', '', String(r.filename || r.key).split('.').pop().toUpperCase()));
      return pic;
    }
    var img = Object.assign(el('img'), { alt: '', loading: 'lazy', decoding: 'async' });
    img.addEventListener('error', function () { img.replaceWith(el('span', 'fpc-sheet__broken', '그림을 못 불러왔어요')); });
    img.src = r.thumb;
    pic.appendChild(img);
    return pic;
  }
  function rowNode(r) {
    var li = el('li', 'fpc-sheet__row is-' + r.state);
    li.setAttribute('data-key', r.key);
    li.appendChild(picNode(r));
    var main = el('div', 'fpc-sheet__main');
    if (r.color) { main.appendChild(colorNode(r.color)); }
    var nm = main.appendChild(el('p', 'fpc-sheet__nm'));
    nm.appendChild(el('b', '', r.label));
    nm.appendChild(raw(el('span', '', r.item))); // 품목 = 사람 글 칸
    if (r.factory_label) { nm.appendChild(el('em', 'foms-fac foms-fac--' + (r.factory === 2 ? 2 : 1), r.factory_label)); } if (r.hold) { nm.appendChild(el('span', 'foms-hold-tag', '보류')).title = r.hold; } // 섞인 주문의 공장 칩(foms-factory-chip.css) · 멈춘 제품의 도면(까닭은 마우스 글)
    var meta = r.lines || []; // "시작 김재단 · 11/25 08:10" · "완료 김재단 · 11/25 11:30" — 사람마다 한 조각(서버 글)
    var m = meta.length ? main.appendChild(el('p', 'fpc-sheet__meta')) : null;
    meta.forEach(function (t) { m.appendChild(el('span', '', t)); });
    if (r.handed) { main.appendChild(el('p', 'fpc-sheet__chg', r.handed)); }
    // 막힌 미완료 장 = 막힘 글(+ 까닭은 마우스 글)만 — 서버가 act 를 비워 단추가 없다(태블릿 판과 같은 뜻, 셋째 판)
    if (r.block) { main.appendChild(el('p', 'fpc-sheet__blk is-' + r.block.kind, r.block.text)).title = r.block.why || ''; }
    var err = main.appendChild(Object.assign(el('p', 'fpc-sheet__err'), { hidden: true }));
    err.setAttribute('role', 'alert');
    li.appendChild(main);
    var st = el('span', 'fpc-sheet__st is-' + r.state, r.word);
    if (r.note) { st.appendChild(el('small', '', r.note)); }
    li.appendChild(st);
    if (writer() && r.act) { li.appendChild(actButton(r.act === 'check' ? '완료 처리' : '완료 취소', r.act, r.key, r.act === 'check')); }
    return li;
  }
  function renderHead(d) {
    var w = writer();
    q('[data-foms-pc-sheet-title]').textContent = d.label + ' · 도면 ' + d.total + '장';
    q('[data-foms-pc-sheet-sub]').textContent = d.customer_name + ' #' + d.order_id + (d.hold ? ' · ' + d.hold : '');
    setNote('[data-foms-pc-sheet-note]', w && d.notice);
    setNote('[data-foms-pc-sheet-start]', w && d.start_note); // 제작 회차 없는 주문 — 첫 도면 체크 = 제작 시작(서버 글)
    var tools = q('[data-foms-pc-sheet-tools]');
    tools.textContent = '';
    if (w && d.hand_off) { tools.appendChild(actButton('모두 완료 취소', 'hand-off', '', false)); }
    box.setAttribute('data-order-id', String(d.order_id));
    q('[data-foms-sheet-parts]').setAttribute('data-foms-sheet-parts', JSON.stringify({ sheets: d.sheets, parts: d.parts, keys: d.keys, fix: d.fix })); // fix = 막힌 도면이 있을 때만
  }
  function renderRows(d) { // 바뀐 줄만 새로 그린다(안 바뀐 줄 · 그림은 그대로 둔다)
    var list = q('[data-foms-pc-sheet-rows]');
    var old = {};
    var sigs = {};
    var w = writer() ? '1' : '0';
    toArr(list.children).forEach(function (n) { old[n.getAttribute('data-key')] = n; });
    var nodes = d.rows.map(function (r) {
      sigs[r.key] = JSON.stringify(r) + w;
      return old[r.key] && S.sig[r.key] === sigs[r.key] ? old[r.key] : rowNode(r);
    });
    nodes.forEach(function (n, i) { if (list.children[i] !== n) { list.insertBefore(n, list.children[i] || null); } });
    while (list.children.length > nodes.length) { list.removeChild(list.lastChild); }
    S.sig = sigs;
  }
  function msg(text) { q('[data-foms-pc-sheet-msg]').textContent = text || ''; }
  function setNote(sel, text) { var n = q(sel); n.textContent = text || ''; n.hidden = !text; }
  function renderLog(r) {
    var list = q('[data-foms-pc-sheet-log]');
    var sp = window.FomsSheetParts;
    list.hidden = q('[data-foms-pc-sheet-loghead]').hidden = !(sp && sp.renderLog);
    if (list.hidden) { return; }
    if (ok(r)) { sp.renderLog(list, r.body.data.items || [], (S.data && S.data.keys) || [], (S.data && S.data.cancel_keys) || []); return; } // 취소된 도면 머리(답 235 (다))
    list.textContent = '';
    list.appendChild(el('li', '', r && r.status === 0 ? OFFLINE : '기록을 못 불러왔어요. 다시 눌러 주세요.'));
  }

  // 뒤의 PC 줄 — 서버가 첫 화면과 같은 매크로로 그린 공정 칸 · 상태 칸을 바꿔 끼운다(늦음 · 빠듯 테두리도)
  function applyRow(d) {
    if (!d.cells_html) { return; }
    toArr(root.querySelectorAll('[data-foms-home-dayrow="' + d.order_id + '"]')).forEach(function (row) {
      var steps = row.querySelector('.fpc-steps');
      var st = row.querySelector('.fpc-st'); if (!steps) { return; }
      var mat = steps.querySelector('[data-foms-mat-day]'); steps.outerHTML = d.cells_html; // 날짜 줄 자재 칸은 그 날 몫 그대로(받은 칸은 주문 전체 수)
      if (mat && row.querySelector('[data-foms-mat]')) { row.querySelector('[data-foms-mat]').replaceWith(mat); }
      if (st && d.status_html) { st.outerHTML = d.status_html; }
      row.classList.toggle('is-late', d.late === 'late');
      row.classList.toggle('is-tight', d.late === 'tight');
    });
  }

  // ── 받기 — 열 때 · 쓰기 뒤. 창이 닫혔거나 다른 칸을 열었으면 버린다(seq) ──
  function load(after) {
    var seq = S.seq;
    var base = 'order_id=' + encodeURIComponent(S.id) + '&part=' + encodeURIComponent(S.part);
    return Promise.all([getJson('/api/production/part-sheet?' + base), getJson('/api/production/part-history?' + base)]).then(function (got) {
      if (seq !== S.seq || box.hidden) { return; }
      if (!ok(got[0])) { msg(failText(got[0])); return; }
      S.data = got[0].body.data;
      msg('');
      renderHead(S.data);
      renderRows(S.data);
      renderLog(got[1]);
      if (after) { applyRow(S.data); }
    });
  }
  function open(cell) {
    var row = cell.closest('[data-foms-home-dayrow]') || root; // 작업 시트는 루트가 그 주문
    S.seq += 1;
    S.id = row.getAttribute('data-foms-home-dayrow') || root.getAttribute('data-order-id');
    S.part = cell.getAttribute('data-foms-pc-sheet');
    S.opener = cell;
    S.data = null;
    S.sig = {};
    S.busy = S.dirty = S.reload = false;
    window.clearTimeout(S.busyTimer);
    var name = row.querySelector('.fpc-nm b');
    q('[data-foms-pc-sheet-title]').textContent = LABELS[S.part] || S.part;
    q('[data-foms-pc-sheet-sub]').textContent = (name ? name.textContent : '') + ' #' + S.id;
    setNote('[data-foms-pc-sheet-note]', '');
    setNote('[data-foms-pc-sheet-start]', '');
    if (window.FomsPcSheetWrite) { window.FomsPcSheetWrite.hideAsk(box); }
    q('[data-foms-pc-sheet-tools]').textContent = '';
    q('[data-foms-pc-sheet-rows]').textContent = '';
    q('[data-foms-pc-sheet-log]').hidden = true;
    q('[data-foms-pc-sheet-loghead]').hidden = true;
    msg(WAIT);
    box.hidden = false;
    box.setAttribute('aria-hidden', 'false');
    q('[data-foms-pc-sheet-body]').scrollTop = 0;
    q('.fpc-sheet__x').focus();
    load(false);
  }
  function cellOf(id, part) {
    return root.querySelector((root.hasAttribute('data-foms-prod-home') ? '[data-foms-home-dayrow="' + id + '"] ' : '') + '[data-foms-pc-sheet="' + part + '"]');
  }
  function close() { // 쓰는 중(단추 · Esc · 바깥 누름 모두)에는 닫지 않는다 — 끝나야 뒤 줄 · 작업 시트 다시 그리기 · 물음이 이어진다(셋째 판 2)
    if (box.hidden || S.busy) { return; }
    S.seq += 1;
    box.hidden = true;
    box.setAttribute('aria-hidden', 'true');
    q('[data-foms-pc-sheet-tools]').textContent = ''; // [모두 완료 처리](data-foms-sheet-step)를 남기지 않는다
    if (S.dirty && window.FomsPcSheetWrite) { window.FomsPcSheetWrite.afterClose(root, S.reload); } // 작업 시트 공정 줄 · 제작 완료 뒤 첫 화면
    var back = S.opener && document.contains(S.opener) ? S.opener : cellOf(S.id, S.part); // 칸을 바꿔 끼웠으면 새 칸으로
    if (back) { back.focus(); }
  }

  // ── 쓰기 단추 — 쓰기는 foms-production-pc-sheet-write.js(있는 쓰기 길). 두 번 누름은 버리고, 끝나면 다시 받아 서버 모습으로 ──
  function setBusy(on, btn) {
    S.busy = on;
    window.clearTimeout(S.busyTimer);
    if (on) { S.busyTimer = window.setTimeout(function () { setBusy(false); }, BUSY_MS); }
    toArr(box.querySelectorAll('[data-foms-pc-sheet-act], .fpc-sheet__x')).forEach(function (b) {
      b.classList.toggle('is-wait', on);
      if (on) { b.setAttribute('aria-disabled', 'true'); } else { b.removeAttribute('aria-disabled'); b.textContent = b.getAttribute('data-label'); }
    });
    if (on && btn) { btn.textContent = SAVING; }
  }
  function rowOf(key) { return key ? toArr(q('[data-foms-pc-sheet-rows]').children).filter(function (n) { return n.getAttribute('data-key') === key; })[0] : null; }
  function showError(key, text) {
    var li = rowOf(key);
    var err = li && li.querySelector('.fpc-sheet__err');
    if (err) { err.textContent = text; err.hidden = false; } else { msg(text); }
  }
  function focusAfter(key) {
    var li = rowOf(key);
    var target = (li && li.querySelector('[data-foms-pc-sheet-act]')) || q('[data-foms-pc-sheet-act]') || q('.fpc-sheet__x');
    if (target) { target.focus(); }
  }
  function track(btn, key, promise) {
    toArr(box.querySelectorAll('.fpc-sheet__err')).forEach(function (n) { n.hidden = true; });
    msg('');
    setBusy(true, btn);
    var seq = S.seq;
    var W = window.FomsPcSheetWrite;
    return promise.then(function (res) {
      S.dirty = true;
      S.reload = S.reload || !!(res && res.reload); // 첫 화면에서 제작 완료 — 줄이 생산을 벗어나 닫을 때 [다시 받기] 길로
      return load(true).then(function () {
        if (seq !== S.seq) { return; }
        setBusy(false);
        if (!res || !res.ok) { showError(key, (res && res.message) || OFFLINE); } else if (res.notice) { msg(res.notice); }
        if (res && res.ok && res.data && res.data.order_ready && W.ask(box, S.data)) { return; } // 마지막 검수 → "제작 완료할까요?"
        focusAfter(key);
      });
    });
  }
  function act(btn) {
    var W = window.FomsPcSheetWrite;
    if (!W || !S.data || S.busy || btn.getAttribute('aria-disabled') === 'true') { return; }
    var kind = btn.getAttribute('data-foms-pc-sheet-act');
    var key = btn.getAttribute('data-key') || '';
    var r = S.data.rows.filter(function (x) { return x.key === key; })[0];
    if (kind === 'hand-off') { track(btn, '', W.stepSet(S.data, false)); return; }
    if (kind === 'ask-no') { W.hideAsk(box); focusAfter(''); return; }
    if (kind === 'ask-yes') { track(btn, '', W.complete(box, S.data)); return; }
    if (r) { track(btn, key, kind === 'check' ? W.check(S.data, r) : W.uncheck(S.data, r)); }
  }

  // ── 누름 · 키(이 화면 안 위임, 붙잡는 단계 — 작업 시트 JS 의 공정 칸 누름보다 먼저 받고 거기까지 안 보낸다) ──
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var cell = t.closest('[data-foms-pc-sheet]');
    if (cell && !box.contains(cell)) { e.preventDefault(); e.stopPropagation(); open(cell); return; }
    if (!box.contains(t)) { return; }
    e.stopPropagation();
    var b = t.closest('[data-foms-pc-sheet-act]');
    if (b) { act(b); return; }
    if (t.closest('[data-foms-pc-sheet-close]')) { close(); }
  }, true);
  root.addEventListener('keydown', function (e) {
    var cell = e.target && typeof e.target.closest === 'function' ? e.target.closest('[data-foms-pc-sheet]') : null;
    if (cell && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); open(cell); }
  });
  function confirmOpen() {
    var c = document.querySelector('[data-foms-sheet-confirm]');
    return !!c && !c.hidden;
  }
  function onKey(e) {
    if (box.hidden || !document.contains(box) || confirmOpen()) { return; } // 확인 창이 위면 그 창 몫(sheet-parts)
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') { return; }
    var list = toArr(box.querySelectorAll('a[href], button')).filter(function (n) { return n.offsetParent !== null && !n.disabled; });
    if (!list.length) { return; }
    var i = list.indexOf(document.activeElement);
    e.preventDefault();
    list[e.shiftKey ? (i <= 0 ? list.length - 1 : i - 1) : (i < 0 || i === list.length - 1 ? 0 : i + 1)].focus();
  }
  G.api = { key: onKey };
  if (!G.once) {
    G.once = true;
    document.addEventListener('keydown', function (e) { if (G.api) { G.api.key(e); } }, true); // 확인 창 Esc 보다 먼저 보고 비켜 준다
  }
  window.FomsPcSheet = { open: open, close: close };
  // '남은 공정' 막힘 칸에서 온 PC 날짜 탭(창 틀 data-foms-pc-sheet-open = 공정 — home_flow.pc_sheet_open_part)은 테두리 친 줄의 그 공정 칸을
  // 누른 것처럼 바로 연다(사장님 12-02 답 247 (가)). 한 기록에 한 번(history.state 표 — 닫고 뒤로 · 앞으로 · 새로 고침에 다시 안 뜸), 칸이 없으면 테두리만
  var autoPart = box.getAttribute('data-foms-pc-sheet-open'), H = window.history, autoRow = root.querySelector('[data-foms-home-dayrow].is-focus');
  var autoCell = autoPart && autoRow && !(H.state && H.state.fomsPcOpen) ? autoRow.querySelector('[data-foms-pc-sheet="' + autoPart + '"]') : null;
  if (autoCell) { try { H.replaceState(Object.assign({}, H.state, { fomsPcOpen: 1 }), ''); } catch (e) { /* 표를 못 남겨도 창은 연다 */ } open(autoCell); }
})();
