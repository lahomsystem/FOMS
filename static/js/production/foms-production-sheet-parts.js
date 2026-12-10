/* 생산 작업 시트 — 파트 카드 3판 칸(설계서 2026-11-23 §4-2 · §8-3, 승인 때 고친 것 2 · 3). 루트 = [data-foms-prod-sheet-page].
 * foms-production-sheet-page.js 가 이 파일(window.FomsSheetParts)이 있을 때만 부른다 — 없으면 시트는 지금 그대로다.
 *  · beforeToggle: 반장 · 관리자가 공정 칸 · '내 공정' [<공정> 완료](옛 [<공정> 끝])를 **켤 때**(끌 때는 바로 보낸다). 도면이 있는 주문(서버 자료
 *    per_sheet — 사장님 2026-11-27 "도면이 주, 작업 시트는 보기")은 요청 없이 칸 아래에 서버 글만(새 화면은 보기 줄이라 칸이 없다 — 낡은
 *    화면 몫). 카드를 쓴 파트 · 도면 0장 · 자료 없음은 묻지 않고 보낸다(서버가 판정 — 409 PART_USES_CARDS 가 먼저). 옛 "도면 1장이
 *    모두 재단 완료로 처리돼요" 확인 창은 탈 길이 없어 뺐다(도면 0장 주문은 예전에도 묻지 않았다). 자료는 화면에 실린 것만 읽는다(공정
 *    GET 없음 — 그 GET 을 쓰던 옆 시트는 2026-11-27 지웠다). 막힌 장을 빼고 풀어 쓴 응답(expanded) 글도 탈 길이 없어 뺐다(2026-11-27).
 *    손으로 켜 둔 옛 칸(보기 줄 자리의 체크 칸)을 끄면 render 가 그 칸 대신 서버가 그려 둔 줄(data-foms-sheet-hand-after)을 보인다.
 *  · refused: 서버 거절 글(PART_USES_CARDS · STEP_SET_BY_CARDS · STEP_PER_SHEET)을 공정 칸 아래 .fpp-stepmsg 에(글 = 서버 글 그대로).
 *  · why: 회색 [제작 완료] 누름 — 카드를 쓴 주문은 서버의 남은 장 수(parts.left_n)로 "미완료가 있어요 — 재단 1장 · 검수 3장".
 *    카드를 안 쓴 주문은 null(시트 JS 가 지금 글을 그대로 쓴다).
 *  · [바뀐 기록 보기]: 처음 누를 때 GET /api/production/part-history 한 번, 공정 · 장마다 한 줄. 쓰기 요청은 POST 0(공정 POST 는 시트 JS).
 *    머리 번호 자료(keys · cancel_keys)는 목록 칸 data-foms-sheet-log-keys — 읽기만 하는 사람도 같은 머리(사장님 12-02 답 239 (나)).
 * 창 겉모양은 공용 사유 시트(foms-reason-sheet.css) — 초점 가두기 · Esc · 닫으면 누른 칸으로 초점. */
(function () {
  'use strict';

  var LABELS = { cut: '재단', edge: '엣지', assemble: '조립', inspect: '검수' };
  var ORDER = ['cut', 'edge', 'assemble', 'inspect'];
  var WORK = ['cut', 'assemble', 'inspect']; // 막는 공정 — 엣지는 보기만(2026-12-10, 서버 WORK_PART_KEYS 와 같다)
  // 바뀐 기록 낱말(multi-holder §8-1 · §8-2 24, 사장님 11-27 "단추 말과 맞추기" — 줄 머리에 공정 이름) — check = PC [완료 처리], remove = 남의 시작 취소
  var KIND = { take: '시작', join: '같이 작업', basic: '기본', done: '완료', check: '완료', undo: '완료 취소', release: '시작 취소',
    remove: '시작 취소', step_on: '완료', step_off: '완료 취소' };
  function toArr(list) { return [].slice.call(list || []); }
  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); } // 영어 보기(설계서 2026-12-03 §4-4) — 표 없으면 한글
  function EN() { return !!(window.FomsProdLang && window.FomsProdLang.on && window.FomsProdLang.on()); }
  // 바뀐 기록 영어 줄 낱말(한글은 아래 KIND 그대로 — 조사를 붙여 잇는 글이라 영어는 문장째 따로 짓는다)
  var KIND_EN = { take: '시작함', join: '같이 작업함', basic: '기본', done: '완료함', check: '완료함', undo: '완료 취소함', release: '시작 취소함',
    remove: '시작 취소함', step_on: '완료함', step_off: '완료 취소함' };
  function safeJsonParse(value, fallback) {
    try { var text = String(value || '').trim(); return text ? JSON.parse(text) : fallback; } catch (e) { return fallback; }
  }
  function toward(name) { var c = name.charCodeAt(name.length - 1) - 0xAC00; var f = c >= 0 && c < 11172 ? c % 28 : -1; return name + (f === 0 || f === 8 ? '로' : '으로'); }
  function kst(iso) { var t = Date.parse(iso || ''); return isNaN(t) ? null : new Date(t + 9 * 36e5); }
  function stamp(d, prev) {
    var hm = ('0' + d.getUTCHours()).slice(-2) + ':' + ('0' + d.getUTCMinutes()).slice(-2);
    var day = (d.getUTCMonth() + 1) + '/' + d.getUTCDate();
    return prev && prev.getUTCDate() === d.getUTCDate() && prev.getUTCMonth() === d.getUTCMonth() ? hm : day + ' ' + hm;
  }
  function holder(page) { return page.hasAttribute('data-foms-sheet-parts') ? page : page.querySelector('[data-foms-sheet-parts]'); }
  function data(page) { var h = holder(page); return h ? safeJsonParse(h.getAttribute('data-foms-sheet-parts'), null) : null; }

  // ── 반장 손 체크 확인 창 ──
  // 창 상태 · 문서 리스너는 문서에 하나 — 셸 조각 교체로 이 파일이 다시 돌아도 리스너(한 번)는 마지막으로 돈 함수(S.api)와 같은 창 상태를
  // 본다(예전엔 리스너가 첫 실행의 창 상태만 봐서, 조각 교체 뒤 연 창의 [작업 완료] · [취소]가 먹지 않았다 — 2026-11-25 찾음).
  var S = window.__FOMS_SHEET_PARTS = window.__FOMS_SHEET_PARTS || { dlg: { box: null, yes: null, no: null, opener: null, at: 0 } };
  var dlg = S.dlg;
  var OPEN_GUARD_MS = 400;
  function closeDialog(run) {
    var box = dlg.box;
    if (!box || box.hidden) { return; }
    box.hidden = true;
    box.setAttribute('aria-hidden', 'true');
    var yes = dlg.yes;
    var no = dlg.no;
    var opener = dlg.opener;
    dlg.yes = null;
    dlg.no = null;
    if (opener && document.contains(opener)) { opener.focus(); }
    if (run && yes) { yes(); } else if (!run && no) { no(); }
  }
  // 글 + 단추 둘 창 하나 — 작업 시트 생산 단추(tablet-domain-sheets.js · sheet-factory.js, 사장님 2026-11-27 "앱 창으로 바꾸기")가 쓴다. o = {title, body, yes, no, opener, go, cancel}. 창 조각이 없으면 false(부른 쪽이 지금 길로). 본문이 없으면 숨김
  function open(o) {
    var box = document.querySelector('[data-foms-sheet-confirm]');
    if (!box) { return false; }
    dlg.box = box;
    dlg.yes = o.go;
    dlg.no = o.cancel || null;
    dlg.opener = o.opener || null;
    dlg.at = Date.now();
    box.querySelector('[data-foms-sheet-confirm-title]').textContent = o.title;
    box.querySelector('[data-foms-sheet-confirm-yes]').textContent = o.yes;
    var text = box.querySelector('[data-foms-sheet-confirm-body]');
    text.textContent = o.body || '';
    text.hidden = !o.body;
    var no = box.querySelector('[data-foms-sheet-confirm-no].foms-btn');
    if (no) { no.textContent = o.no || '취소'; }
    if (no && EN()) { no.textContent = T(o.no || '닫기'); } // 영어 갈래(한글 원문은 위 그대로)
    box.hidden = false;
    box.setAttribute('aria-hidden', 'false');
    if (no) { no.focus(); }
    return true;
  }
  function beforeToggle(page, btn, done, go, no) {
    if (!done) { go(); return; }
    var key = btn.getAttribute('data-foms-sheet-step') || btn.getAttribute('data-step-key'); // 공정 칸 · '내 공정' [<공정> 완료]
    var info = data(page);
    var part = info && info.parts ? info.parts[key] : null;
    // 도면이 있는 주문(서버 글 per_sheet) = 묻지 않고 칸 아래에 까닭만 · 요청 0. 카드 쓴 파트 · 글 칸이 없는 화면은 서버가 답한다
    if (info && info.per_sheet && !(part && part.uses_cards) && stepMsg(page, info.per_sheet)) { if (no) { no(); } return; }
    go();
  }

  // ── 서버 거절 글 · 응답 뒤 자료 ──
  function stepMsg(page, text) {
    var box = page.querySelector('[data-foms-sheet-stepmsg]');
    if (!box) { return false; }
    box.textContent = text || '';
    box.hidden = !text;
    return true;
  }
  function refused(page, result) {
    var body = (result && result.data) || {};
    var code = (body.data && body.data.code) || body.code;
    if (code !== 'PART_USES_CARDS' && code !== 'STEP_SET_BY_CARDS' && code !== 'STEP_PER_SHEET') { return false; }
    return stepMsg(page, body.error || body.message || result.message);
  }
  function render(page, payload) {
    page.dispatchEvent(new CustomEvent('foms:sheet-steps', { detail: payload || {} })); // 공정 응답 — 공장 단추(sheet-factory)가 다시 그린다
    stepMsg(page, '');
    var h = holder(page);
    var info = data(page);
    if (!h || !info || !payload || !payload.parts) { return; }
    info.parts = payload.parts;
    if (payload.sheets != null) { info.sheets = payload.sheets; }
    if (payload.fix) { info.fix = payload.fix; } else { delete info.fix; }
    if (payload.per_sheet) { info.per_sheet = payload.per_sheet; } else { delete info.per_sheet; }
    h.setAttribute('data-foms-sheet-parts', JSON.stringify(info));
    handOff(page, payload.steps || []);
  }
  function handOff(page, steps) { // 끈 손 체크 칸 = 그 자리에 서버가 그려 둔 보기 줄("엣지 미정"), 칸은 숨기고 공정 칸 셈에서 뺀다
    toArr(page.querySelectorAll('[data-foms-sheet-hand-after]')).forEach(function (line) {
      var key = line.getAttribute('data-foms-sheet-hand-after');
      var s = steps.filter(function (x) { return x && x.key === key; })[0];
      var btn = page.querySelector('[data-foms-sheet-step="' + key + '"]');
      if (!s || s.done || !btn) { return; }
      btn.hidden = true;
      btn.removeAttribute('data-foms-sheet-step');
      line.hidden = false;
    });
  }
  function why(page) {
    var info = data(page);
    var cards = !!(info && info.parts) && ORDER.some(function (k) { return info.parts[k] && info.parts[k].uses_cards; });
    if (!cards && !(info && info.parts && info.per_sheet)) { return null; } // 도면 0장 · 자료 없음 = 시트 JS 지금 글(칸 이름)
    var anySheet = info.sheets || ORDER.some(function (k) { return info.parts[k] && info.parts[k].total_n; }); // '도면 없음' 카드 주문 = 장 @order 한 장(서버 글과 같게, 11-28)
    if (cards && !anySheet) { return '도면이 없어요 — 공정 칸을 완료로 처리하거나 관리자에게 말해 주세요.'; } // 띄울 때 setStatus 가 글을 바꾼다
    var notDone = WORK.filter(function (k) { return info.parts[k] && !info.parts[k].done; });
    if (!cards) { // 도면 있는 주문의 보기 줄 — 칸 이름이 없으니 서버 막힘 글(production_complete_block_body)과 같은 글을 서버 자료로
      return notDone.length ? T('검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: {steps})', { steps: notDone.map(function (k) { return T(LABELS[k]); }).join(' · ') }) : null;
    }
    var left = notDone.map(function (k) { return LABELS[k] + ' ' + info.parts[k].left_n + '장'; });
    if (left.length && EN()) { return T('미완료가 있어요 — {left}', { left: notDone.map(function (k) { return T('{part} {n}장', { part: T(LABELS[k]), n: info.parts[k].left_n }); }).join(' · ') }); }
    return left.length ? '미완료가 있어요 — ' + left.join(' · ') : null;
  }
  function showWhy(statusEl, text) {
    if (!statusEl) { return; }
    statusEl.textContent = '';
    statusEl.classList.remove('is-ok');
    statusEl.classList.add('is-bad');
    var span = document.createElement('span');
    span.className = 'fpp-why';
    span.textContent = text;
    statusEl.appendChild(span);
  }

  // ── 바뀐 기록 ──
  function lineEn(item, who, t) { // 영어 화면 한 줄 — 이름 · 때는 그대로, 우리 낱말만 영어
    if (item.kind === 'takeover') {
      var to = item.to_name || who, gave = to !== who && who ? who + ': ' + (item.from_name ? item.from_name + ' → ' : '') : '';
      return gave + (to ? T('{name}에게 바뀜', { name: to }) : T('바뀜')) + t;
    }
    if (item.kind === 'step_on' && item.via === 'part_marks') { return T('도면 모두 완료') + t; }
    if (item.kind === 'step_off' && item.via === 'part_marks') { return T('도면 미완료 — 완료 취소 처리') + t; }
    if ((item.kind === 'remove' || item.kind === 'release') && item.target_name && item.target_name !== who) {
      return T('{name} 시작 취소했어요', { name: item.target_name }) + (who ? ' (' + who + ')' : '') + t;
    }
    var holder = item.holder_name && item.holder_name !== who ? '(' + T('{name} 대신', { name: item.holder_name }) + ')' : '';
    var word = item.word && / 취소$/.test(item.word) ? item.word + '했어요' : item.word; // '조립 없음 취소' 기록 = 'No assembly cancelled'(단추 글 아님)
    return [who, holder, T(word || KIND_EN[item.kind] || item.kind)].filter(Boolean).join(' ') + t;
  }
  function line(item, prev) {
    var d = kst(item.at);
    var who = item.by_name || '';
    var t = d ? ' ' + stamp(d, prev) : '';
    if (EN()) { return lineEn(item, who, t); }
    if (item.kind === 'takeover') { // 받은 사람 이름으로("오재단으로 바뀜"). 반장 · 관리자가 남에게 줬으면 "박반장: 김재단 → 오재단으로 바뀜"(11-28)
      var to = item.to_name || who;
      var gave = to !== who && who ? who + ': ' + (item.from_name ? item.from_name + ' → ' : '') : '';
      return gave + (to ? toward(to) + ' ' : '') + '바뀜' + t;
    }
    if (item.kind === 'step_on' && item.via === 'part_marks') { return '도면 모두 완료' + t; } // 카드 동기화(사람 이름 없음)
    if (item.kind === 'step_off' && item.via === 'part_marks') { return '도면 미완료 — ' + KIND.step_off + ' 처리' + t; }
    if ((item.kind === 'remove' || item.kind === 'release') && item.target_name && item.target_name !== who) { // "김재단 시작 취소 (박반장)"
      return item.target_name + ' ' + KIND[item.kind] + (who ? ' (' + who + ')' : '') + t;
    }
    var holderName = item.holder_name && item.holder_name !== who ? '(' + item.holder_name + ' 대신)' : '';
    return [who, holderName, item.word || KIND[item.kind] || item.kind].filter(Boolean).join(' ') + t; // word = 서버가 준 낱말(조립 없음 · 조립 없음 취소 · 수정 제작)
  }
  // gone = 품목 취소로 확정 도면에서 빠진 장 key(서버 cancel_keys) — 머리 '취소된 도면', 그 밖 지금 도면에 없는 장은 '옛 도면'(사장님 12-02 답 235 (다))
  function renderLog(list, items, keys, gone) {
    var groups = {};
    var order = [];
    items.forEach(function (it) {
      var g = (it.part || '') + '|' + (it.drawing_key || '');
      if (!groups[g]) { groups[g] = []; order.push(g); }
      groups[g].push(it);
    });
    order.sort(function (a, b) {
      var pa = a.split('|');
      var pb = b.split('|');
      return (ORDER.indexOf(pa[0]) - ORDER.indexOf(pb[0])) || (keys.indexOf(pa[1]) - keys.indexOf(pb[1]));
    });
    list.textContent = '';
    order.forEach(function (g) {
      var parts = g.split('|');
      var no = keys.indexOf(parts[1]);
      var head = (LABELS[parts[0]] || parts[0]) + (parts[1] === '@order' ? ' 도면 없음' // '도면 없음' 카드(key @order — 카드 글 그대로)
        : parts[1] ? (no >= 0 ? ' 도면 ' + (no + 1) + '/' + keys.length : (gone || []).indexOf(parts[1]) >= 0 ? ' 취소된 도면' : ' 옛 도면') : ' 칸');
      if (EN()) { // 영어 머리 "Cutting · Drawing 1/3" · "Cutting · Cancelled drawing"
        head = T(LABELS[parts[0]] || parts[0]) + ' · ' + (parts[1] === '@order' ? T('도면 없음') : parts[1] ? (no >= 0 ? T('도면 {no}/{n}', { no: no + 1, n: keys.length })
          : T((gone || []).indexOf(parts[1]) >= 0 ? '취소된 도면' : '옛 도면')) : T('공정 칸'));
      }
      var prev = null;
      var text = groups[g].map(function (it) { var s = line(it, prev); prev = kst(it.at) || prev; return s; }).join(' → ');
      var li = document.createElement('li');
      var b = document.createElement('b');
      b.textContent = head;
      li.appendChild(b);
      li.appendChild(document.createTextNode(': ' + text));
      if (window.FomsProdLang && window.FomsProdLang.raw) { window.FomsProdLang.raw(li); } // 이름이 든 줄 — 지켜보는 글 바꾸기가 다시 건드리지 않게(영어만)
      list.appendChild(li);
    });
    if (!order.length) { var none = document.createElement('li'); none.textContent = T('아직 기록이 없어요.'); list.appendChild(none); }
  }
  function toggleLog(page, btn) {
    var list = page.querySelector('[data-foms-sheet-log]');
    if (!list) { return; }
    var open = list.hidden;
    list.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (!open || list.getAttribute('data-loaded') === '1') { return; }
    list.textContent = '';
    var wait = document.createElement('li');
    wait.textContent = T('불러오는 중…');
    list.appendChild(wait);
    var url = '/api/production/part-history?order_id=' + encodeURIComponent(page.getAttribute('data-order-id') || '');
    var d = safeJsonParse(list.getAttribute('data-foms-sheet-log-keys'), null) || {}; // 손 체크 자료(쓰는 사람만)가 아니라 목록 칸 — 답 239 (나)
    try {
      fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
        .then(function (res) { return res.json().catch(function () { return null; }); })
        .then(function (body) {
          if (!body || body.success !== true) { wait.textContent = (body && body.error) || T('기록을 못 불러왔어요. 다시 눌러 주세요.'); return; }
          list.setAttribute('data-loaded', '1');
          renderLog(list, (body.data && body.data.items) || [], d.keys || [], d.cancel_keys || []);
        })
        .catch(function () { wait.textContent = T('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'); });
    } catch (e) { wait.textContent = T('기록을 못 불러왔어요. 다시 눌러 주세요.'); }
  }

  S.api = { close: closeDialog, toggleLog: toggleLog };
  if (!S.bound) {
    S.bound = true;
    document.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || typeof t.closest !== 'function') { return; }
      var hit = t.closest('[data-foms-sheet-confirm-yes], [data-foms-sheet-confirm-no]');
      if (hit) { // 지금 연 창의 단추만 · 연 뒤 OPEN_GUARD_MS 안 누름은 버린다(두 번 누름)
        if (dlg.box && dlg.box.contains(hit) && Date.now() - dlg.at >= OPEN_GUARD_MS) { S.api.close(hit.hasAttribute('data-foms-sheet-confirm-yes')); }
        return;
      }
      var log = t.closest('[data-foms-sheet-loglink]');
      var page = log && log.closest('[data-foms-prod-sheet-page]');
      if (page) { S.api.toggleLog(page, log); }
    });
    document.addEventListener('keydown', function (e) {
      var box = dlg.box;
      if (!box || box.hidden || !document.contains(box)) { return; } // 조각 교체로 떠난 창은 키를 가두지 않는다
      if (e.key === 'Escape') { S.api.close(false); return; }
      if (e.key !== 'Tab') { return; }
      var btns = toArr(box.querySelectorAll('button.foms-btn'));
      if (!btns.length) { return; }
      var i = btns.indexOf(document.activeElement);
      e.preventDefault();
      btns[(i + (e.shiftKey ? -1 : 1) + btns.length) % btns.length].focus();
    });
  }
  // renderLog: PC 도면 목록 창(foms-production-pc-sheet.js, 2026-11-24)이 바뀐 기록을 작업 시트와 같은 글로 그린다
  // confirm: 작업 시트 · 생산 첫 화면의 [제작 시작] · [제작 완료] · [완료 취소] · [보류 해제] · 공장 단추 확인(위 open)
  window.FomsSheetParts = { beforeToggle: beforeToggle, refused: refused, render: render, why: why, showWhy: showWhy, renderLog: renderLog,
    confirm: open };
})();
