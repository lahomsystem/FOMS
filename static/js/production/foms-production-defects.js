/* 생산 '불량' 탭 [처리했어요] · [처리 취소] — 설계서 docs/specs/2026-12-01-production-defect-board_SPEC.md §2-1-5 · §2-1-6 · §4-1 · §4-3
 * (②단계, 사장님 답 131 "누르면 흐리게" · 140 "흐린 줄에 늘 [처리 취소]" · 142 "반장 누구나 · 관리자").
 * 누르면 다시 읽지 않고 그 줄 끝 칸을 바로 바꾼다 — [처리했어요] = 줄 흐림(is-done) + "<내 이름> 처리" / "M/D HH:MM" + [처리 취소],
 * [처리 취소] = 거꾸로. 그다음 POST /api/orders/<id>/production/defects/<defect_id>/resolve {done} 한 번 → 서버 값으로 다시 맞춘다
 * (먼저 처리한 사람이 있으면 그 이름 · 그 때). 실패하면 끝 칸 · 흐림을 원래대로 돌리고 상태 줄에 글(서버 글 그대로 · 끊김 글).
 * 탭 숫자(오늘 알린 수)는 건드리지 않는다(답 134). 끝 칸 꼴은 서버 조각(home_defects.html 의 fdf_end)과 같다 — 칸 안 자식 요소만 바꾼다.
 * ③단계(§2-1-3 · §3-5): 줄의 사진 작은 그림([data-foms-defect-photo] — 원본 링크)을 누르면 공용 크게 보기(GlobalImageViewer — 작업 시트 도면과
 * 같은 창). 크게 보기가 없으면 링크 그대로(원본을 새 창).
 * 서버는 '불량' 탭에서 처리할 수 있는 사람(반장 · 관리자 + 쓰기 단추 기기)이거나 사진 있는 줄이 있을 때만 이 파일을 싣는다(home_scripts.html).
 * 셸 조각 교체로 다시 실행된다 — 목록마다 한 번(data-foms-defects-bound). 리스너는 목록에만 단다(문서 · 창 리스너 없음). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var list = root && root.querySelector('[data-foms-defect-list]');
  if (!list || list.getAttribute('data-foms-defects-bound') === '1') { return; }
  list.setAttribute('data-foms-defects-bound', '1');

  var OFFLINE_TEXT = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var FAIL_TEXT = '처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
  var me = list.getAttribute('data-foms-defect-me') || '';
  var statusBox = root.querySelector('[data-foms-home-status]');
  var statusTimer = 0;

  function toArr(x) { return [].slice.call(x || []); }
  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); } // 영어 보기(설계서 2026-12-03 §4-4) — 표 없으면 받은 글 그대로
  function EN() { var L = window.FomsProdLang; return !!(L && L.on && L.on()); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }
  function two(n) { return (n < 10 ? '0' : '') + n; }
  function nowLabel() { // 서버 답이 오기 전 잠깐 보이는 때(기기 시각) — 답이 오면 서버 글("12/1 16:20", 한국 시각)로 바꾼다
    var d = new Date();
    return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + two(d.getHours()) + ':' + two(d.getMinutes());
  }

  // 상태 줄(화면 위 aria-live) — 잘되면 4초, 안되면 10초 뒤 지운다(그사이 다른 글이 오면 그 글을 둔다)
  function setStatus(text, bad) {
    if (!statusBox) { return; }
    window.clearTimeout(statusTimer);
    statusBox.classList.remove('is-undo');
    statusBox.textContent = text;
    statusBox.classList.toggle('is-bad', !!bad);
    statusTimer = window.setTimeout(function () {
      if (statusBox.textContent === text) { statusBox.textContent = ''; statusBox.classList.remove('is-bad'); }
    }, bad ? 10000 : 4000);
  }

  // ── 끝 칸 그리기 — state = {by, at}(처리됨) 또는 null(처리 전). 서버 조각과 같은 꼴 ──
  function actButton(done) {
    var b = el('button', done ? 'foms-prod-home__btn' : 'foms-prod-home__btn foms-prod-home__btn--pri', done ? T('처리 취소') : T('처리했어요'));
    b.setAttribute('type', 'button');
    b.setAttribute('data-foms-defect-act', done ? 'unresolve' : 'resolve');
    return b;
  }
  function endOf(row) {
    var end = row.querySelector('.fdf-end');
    if (!end) { end = el('span', 'fdf-end'); row.appendChild(end); }
    return end;
  }
  function clear(end) { toArr(end.children).forEach(function (c) { end.removeChild(c); }); }
  function paint(row, state) {
    var end = endOf(row);
    clear(end);
    row.classList.toggle('is-done', !!state);
    if (state) {
      var ok = el('span', 'fdf-ok');
      ok.appendChild(el('b', '', EN() ? (state.by ? T('{name} 처리', { name: state.by }) : T('처리')) : (state.by ? state.by + ' ' : '') + '처리'));
      ok.appendChild(el('small', '', state.at || ''));
      end.appendChild(ok);
    }
    end.appendChild(actButton(!!state));
  }
  // 바꾸기 전 끝 칸 자식 · 흐림을 들고 있다가 실패하면 그대로 돌린다(그 사람 · 그 때 글을 다시 만들지 않는다)
  function swap(row, state) {
    var old = toArr(endOf(row).children);
    var wasDone = row.classList.contains('is-done');
    paint(row, state);
    return function undo() {
      var end = endOf(row);
      clear(end);
      old.forEach(function (c) { end.appendChild(c); });
      row.classList.toggle('is-done', wasDone);
    };
  }
  function focusAct(row, on) {
    var b = on ? row.querySelector('[data-foms-defect-act]') : null;
    if (b && typeof b.focus === 'function') { b.focus(); }
  }

  // ── 보내기 — 공용 쓰기 래퍼(시간 초과 · 끊김 분류)가 있으면 그것, 없으면 fetch(try/catch) ──
  function mutate(orderId, defectId, done) {
    var url = '/api/orders/' + encodeURIComponent(orderId) + '/production/defects/' + encodeURIComponent(defectId) + '/resolve';
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ done: done }) };
    if (typeof window.fomsMutationFetch === 'function') { return window.fomsMutationFetch(url, opts); }
    try {
      return window.fetch(url, opts).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (data) {
          return { ok: !!data && res.ok, kind: res.ok ? 'ok' : 'error', status: res.status, data: data || {} };
        });
      }).catch(function () { return { ok: false, kind: 'network', status: 0, data: {} }; });
    } catch (err) {
      return Promise.resolve({ ok: false, kind: 'network', status: 0, data: {} });
    }
  }
  function succeeded(result) {
    return !!result && result.ok && (result.kind === 'queued' || (!!result.data && result.data.success === true));
  }
  function failText(result) {
    if (!result || result.kind === 'network' || result.kind === 'timeout' || result.status === 0) { return T(OFFLINE_TEXT); }
    var server = result.data && typeof result.data.error === 'string' ? result.data.error : '';
    return server || T(FAIL_TEXT); // 서버 글 그대로(해요체 · 영어 계정은 서버가 영어로) — 없으면 한 가지 글
  }

  function send(row, done, hadFocus) {
    var name = row.getAttribute('data-foms-defect-name') || '';
    var undo = swap(row, done ? { by: me, at: nowLabel() } : null);
    row.setAttribute('aria-busy', 'true');
    focusAct(row, hadFocus);
    mutate(row.getAttribute('data-order-id'), row.getAttribute('data-foms-defect'), done).then(function (result) {
      row.removeAttribute('aria-busy');
      if (!succeeded(result)) {
        undo();
        focusAct(row, hadFocus);
        setStatus(failText(result), true);
        return;
      }
      var d = result.data && result.data.data && result.data.data.defect;
      if (d && typeof d.resolved === 'boolean') { // 서버 값으로 맞춘다(먼저 처리한 사람이 있으면 그 이름 · 그 때)
        paint(row, d.resolved ? { by: d.by || '', at: d.at_label || '' } : null);
        focusAct(row, hadFocus);
      }
      var said = done ? (name ? T('{name} 불량을 처리했어요', { name: name }) : T('불량을 처리했어요'))
        : (name ? T('{name} 불량 처리를 취소했어요', { name: name }) : T('불량 처리를 취소했어요'));
      setStatus(said, false);
    });
  }

  function openPhoto(link) { // 사진 하나 — 크게 보기가 있으면 그 창(true), 없으면 링크 그대로(false)
    var viewer = window.GlobalImageViewer;
    if (!viewer || typeof viewer.open !== 'function') { return false; }
    viewer.open([{ view_url: link.getAttribute('href') || '', download_url: link.getAttribute('data-download-url') || '', filename: T('불량 사진') }], 0);
    return true;
  }

  list.addEventListener('click', function (e) {
    var photo = e.target && e.target.closest ? e.target.closest('[data-foms-defect-photo]') : null;
    if (photo && list.contains(photo)) {
      if (openPhoto(photo)) { e.preventDefault(); }
      return;
    }
    var btn = e.target && e.target.closest ? e.target.closest('[data-foms-defect-act]') : null;
    if (!btn || !list.contains(btn)) { return; }
    e.preventDefault();
    var row = btn.closest('[data-foms-defect]');
    if (!row || row.getAttribute('aria-busy') === 'true') { return; } // 답을 기다리는 줄의 두 번째 누름은 버린다
    send(row, btn.getAttribute('data-foms-defect-act') === 'resolve', document.activeElement === btn);
  });
})();
