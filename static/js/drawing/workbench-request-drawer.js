/* 도면 작업실 "요청 · 알림" 서랍 — 받아 오기 · 정렬 · 거르기 · 묶음 · 그리기(설계서 2026-12-20-drawing-request-drawer §2 · §3 · §6).
 * 시안 docs/design/mockups/2026-12-20-drawing-request-drawer-mockup.html 272-421줄을 dwrd- 이름으로 옮겼다.
 * 묶음 순서 = 시공일 변경(-date.js) → 긴급 상자 → AS 칸(-as.js) → 시공일 지남(미완료만) → 시공일별(가까운 순) → 시공일 미정. 같은 날은 받은 시각 새것부터.
 * 순수 함수는 module.exports 로도 내보낸다(node 시험). 새 신호를 듣는 일은 workbench-request-drawer-live.js, [확인]은 -dismiss.js 몫. */
(function (root, factory) {
  'use strict';
  var node = typeof module === 'object' && module.exports;
  var api = factory(node ? require('./workbench-request-drawer-as.js') : root.FOMSRequestDrawerAS, node ? require('./workbench-request-drawer-date.js') : root.FOMSRequestDrawerDate);
  if (node) { module.exports = api; return; }
  root.FOMSRequestDrawer = api;
  api.boot();
})(typeof window !== 'undefined' ? window : this, function (AS, DATE) {
  'use strict';
  var WEEK = ['일', '월', '화', '수', '목', '금', '토'];
  var SRC = { urgent: '긴급', factory: '공장', sales: '영업', partner: '협력사', as: 'AS', remake: '재시공', deadline: '마감', date: '시공일' };
  var CHIPS = ['all', 'urgent', 'factory', 'sales', 'partner', 'as', 'remake', 'done']; // 마감 알림은 뺐고, 끝난 요청은 '끝남' 칩에만(사장님 12-21)
  var ST = { open: '미완료', done: '반영 완료', cancel: '요청 취소됨', 'new': '확인 전', seen: '확인함' };
  var REQ_SRC = { factory: 1, sales: 1, partner: 1, remake: 1 };

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function dayMs(ymd) { var p = String(ymd || '').split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
  function unfinished(it) { return it.status === 'open' || it.status === 'new'; }
  // 반영 완료 · 요청 취소됨 · 반려(상태 글 없음) = 끝난 요청 — 기본 목록에서 빼고 '끝남' 칩에서만 본다. 막 끝낸 AS 는 AS 칸에 남는다
  function finished(it) { return (it.status === 'done' && !AS.kept(it)) || it.status === 'cancel' || it.status === ''; }
  function isLate(it) { return !!it.late && unfinished(it); }

  // "시공 12/21(월) · D-1" — 서버가 영업일 D-day(dday)를 주면 그 숫자를, 없으면 달력 날 수를 쓴다.
  function dueLabel(it, today) {
    var t = dayMs(it.due), d = new Date(t);
    var n = typeof it.dday === 'number' ? it.dday : Math.round((t - dayMs(today)) / 86400000);
    var tail = n === 0 ? '오늘' : (n < 0 ? (-n) + '일 지남' : 'D-' + n);
    return '시공 ' + (d.getUTCMonth() + 1) + '/' + d.getUTCDate() + '(' + WEEK[d.getUTCDay()] + ') · ' + tail;
  }

  // 시공일 가까운 순 · 같은 날은 받은 시각 새것부터 · 시공일 없는 것 맨 아래(시안 336-343줄)
  function byDue(a, b) {
    if (a.due !== b.due) {
      if (!a.due) return 1;
      if (!b.due) return -1;
      return a.due < b.due ? -1 : 1;
    }
    if (a.at !== b.at) return a.at < b.at ? 1 : -1;
    return (b.id || 0) - (a.id || 0);
  }

  function visible(it, st) {
    if ((st.src === 'done') !== finished(it)) return false;
    if (st.src === 'urgent' && !it.urgent) return false;
    if (st.src !== 'all' && st.src !== 'urgent' && st.src !== 'done' && it.src !== st.src) return false;
    if (st.unseen && !it.unseen) return false;
    if (st.open && !unfinished(it)) return false;
    if (st.mine && !it.mine) return false;
    return true;
  }

  // [{kind:'urgent'|'as'|'as-done'|'late'|'due'|'none', due, items}] — 긴급이 먼저, 그다음 AS, 지난 것은 미완료만
  function groups(items, st) {
    var list = items.filter(function (it) { return visible(it, st) && (!it.late || unfinished(it)); }).slice().sort(byDue);
    var out = [], urg = [], late = [], last = null, as = AS.group(list, st), dates = list.filter(DATE.isDate);
    list = list.filter(function (it) { return !AS.isAs(it) && !DATE.isDate(it); });
    list.forEach(function (it) {
      if (it.urgent) urg.push(it);
      else if (isLate(it)) late.push(it);
    });
    if (dates.length) out.push({ kind: 'date', items: dates });
    if (urg.length) out.push({ kind: 'urgent', items: urg });
    if (as) out.push(as);
    if (late.length) out.push({ kind: 'late', items: late });
    list.forEach(function (it) {
      if (it.urgent || isLate(it)) return;
      var key = it.due || '';
      if (!last || last.due !== key) { last = { kind: key ? 'due' : 'none', due: key, items: [] }; out.push(last); }
      last.items.push(it);
    });
    return out;
  }

  // 탭 · 칩 · 머리 줄 숫자는 줄에서 센다(시안 374 · 402-407줄)
  function counts(items) {
    var c = { unseen: 0, urgent: 0, open: 0, chips: {} };
    CHIPS.forEach(function (k) { c.chips[k] = 0; });
    items.forEach(function (it) {
      if (unfinished(it)) c.open += 1;
      if (!it.unseen) return;
      if (finished(it)) { c.chips.done += 1; return; } // 끝난 요청은 탭 숫자에 넣지 않는다
      c.unseen += 1;
      c.chips.all += 1;
      if (it.urgent) { c.urgent += 1; c.chips.urgent += 1; }
      if (c.chips[it.src] !== undefined && it.src !== 'urgent') c.chips[it.src] += 1;
    });
    return c;
  }

  function isFreshRequest(it, afterId) {
    return !!REQ_SRC[it.src] && it.unseen && (it.id || 0) > (afterId || 0);
  }

  function card(it, today, showDue) {
    var as = AS.isAs(it), st = as && it.status === 'done' ? '완료' : ST[it.status];
    var head = '<div class="dwrd-it-top"><span class="dwrd-src dwrd-src--' + esc(it.src) + '">' + esc(SRC[it.src] || '') + '</span>' +
      '<span class="dwrd-it-title">' + esc(it.title) + '</span>' +
      (st ? '<span class="dwrd-it-st"><span class="dwrd-st dwrd-st--' + it.status + '">' + st + '</span></span>' : '') + '</div>';
    var who = [esc(it.who), esc(it.at_text)].filter(Boolean).join(' · ');
    var ordName = it.order_id != null ? '<b>#' + esc(it.order_id) + (it.customer ? ' ' + esc(it.customer) : '') + '</b> · ' : '';
    var ord = '<div class="dwrd-it-ord">' + ordName + who +
      (as ? AS.visitHtml(it) : showDue && it.due ? ' · <span class="dwrd-due">' + esc(dueLabel(it, today)) + '</span>' : '') + '</div>';
    var txt = (it.target || it.text) ? '<div class="dwrd-it-txt">' +
      (it.target ? '<span class="dwrd-target">대상: ' + esc(it.target) + '</span>' : '') + esc(it.text || '') + '</div>' : '';
    var sub = it.sub && it.sub[1] ? '<div class="dwrd-it-sub' + (it.sub[0] === 'ok' ? ' is-ok' : ' is-note') + '">' + esc(it.sub[1]) + '</div>' : '';
    var acts = '<div class="dwrd-it-acts"><button type="button" class="dwrd-ab dwrd-ab--open" data-dwrd-open="' + esc(it.id) + '">작업실에서 열기 →</button>' +
      (isLate(it) || AS.confirmable(it) || DATE.isDate(it) ? '<button type="button" class="dwrd-ab dwrd-ab--ok" data-dwrd-dismiss="' + esc(it.id) + '" title="' + AS.okTitle(it) + '">확인</button>' : '') + '</div>';
    var pen = '';
    if (it.pen && it.pen.url) {
      var by = it.pen.by ? ' · ' + esc(it.pen.by) : '';
      pen = '<a class="dwrd-pen" href="' + esc(it.pen.url) + '" target="_blank" rel="noopener" title="펜 기록' + by + ' 크게 보기">' +
        '<div class="dwrd-pen-thumb"><img src="' + esc(it.pen.thumb || it.pen.url) + '" alt="펜 기록' + by + '" loading="lazy"></div>' +
        '<span class="dwrd-pen-tag">펜 기록</span><div class="dwrd-pen-nm">펜 기록' + by + '</div></a>';
    }
    var main = '<div class="dwrd-it-main">' + head + ord + txt + sub + acts + '</div>';
    return '<div class="dwrd-it' + (it.unseen ? ' is-unseen' : '') + '" data-dwrd-item="' + esc(it.id) + '">' +
      (pen ? '<div class="dwrd-it-row">' + main + pen + '</div>' : main) + '</div>';
  }

  function listHtml(items, st, today) {
    var h = groups(items, st).map(function (g) {
      if (g.kind === 'date') return DATE.boxHtml(g.items, function (it) { return card(it, today, true); });
      if (g.kind === 'urgent') {
        return '<div class="dwrd-urgent-box"><div class="dwrd-ub-head">⚠ 긴급 ' + g.items.length + '건 — 먼저 봐 주세요</div>' +
          g.items.map(function (it) { return card(it, today, true); }).join('') + '</div>';
      }
      if (g.kind === 'as') return '<div class="dwrd-as-box">' + AS.headHtml(g.items) + g.items.map(function (it) { return card(it, today); }).join('') + '</div>';
      var head = g.kind === 'as-done' ? '' : g.kind === 'late' ? '<div class="dwrd-sec dwrd-sec--late">시공일 지남</div>'
        : '<div class="dwrd-sec">' + (g.kind === 'due' ? esc(dueLabel(g.items[0], today)) : '시공일 미정') + '</div>';
      return head + g.items.map(function (it) { return card(it, today, g.kind === 'late'); }).join('');
    }).join('');
    return h || '<div class="dwrd-empty">볼 요청 · 알림이 없어요.</div>';
  }

  // ---------------------------------------------------------------- 화면(브라우저에서만)
  var S = { items: [], today: '', src: 'all', unseen: false, open: false, mine: false, isOpen: false, inFlight: null, again: false, againReason: '', flashId: '', flashEnd: 0 };
  var FLASH_MS = 2400; // 반짝임 1.2초 × 2번(CSS .dwrd-it.is-flash 와 같은 값)
  var NARROW = '(max-width: 767.98px)'; // 휴대폰 폭 — 서랍을 감추는 폭(CSS 와 같은 값). 태블릿 세로(800px)는 PC 화면이라 보인다
  function q(sel) { return document.querySelector(sel); }
  function rootEl() { return q('[data-dwrd-root]'); }
  function narrow() { return !!(window.matchMedia && window.matchMedia(NARROW).matches); }

  function render() {
    var r = rootEl();
    if (!r) return;
    var c = counts(S.items);
    var cnt = r.querySelector('[data-dwrd-cnt]'), urg = r.querySelector('[data-dwrd-urg]');
    cnt.textContent = String(c.unseen); cnt.hidden = !c.unseen;
    urg.innerHTML = '긴급<br>' + c.urgent; urg.hidden = !c.urgent;
    r.querySelector('[data-dwrd-sum]').textContent = '안 본 것 ' + c.unseen + ' · 미완료 ' + c.open;
    var tab = r.querySelector('[data-dwrd-tab]');
    tab.classList.toggle('is-open', S.isOpen);
    tab.setAttribute('aria-expanded', String(S.isOpen));
    r.querySelector('[data-dwrd-drawer]').hidden = !S.isOpen;
    if (!S.isOpen) return;
    r.querySelector('[data-dwrd-chips]').innerHTML = CHIPS.map(function (k) {
      var n = c.chips[k];
      return '<button type="button" class="dwrd-chip' + (k === 'urgent' ? ' dwrd-chip--urgent' : '') + '" data-dwrd-src="' + k +
        '" aria-pressed="' + (S.src === k) + '">' + (k === 'all' ? '전체' : k === 'done' ? '끝남' : SRC[k]) + (n ? '<i>' + n + '</i>' : '') + '</button>';
    }).join('');
    r.querySelector('[data-dwrd-body]').innerHTML = listHtml(S.items, S, S.today);
    paintFlash();
  }

  function setOpen(on) { S.isOpen = !!on; render(); }

  function emit(reason) {
    try { document.dispatchEvent(new CustomEvent('foms:dwrd-loaded', { detail: { items: S.items, reason: reason } })); } catch (e) { /* 옛 브라우저 */ }
  }

  // 받아 오기 — 한 번에 하나만, 도는 중에 또 부르면 끝난 뒤 한 번 더
  async function reload(reason) {
    var r = rootEl();
    if (!r || narrow()) return null; // 감춘 화면에서는 받아 오지 않는다
    if (S.inFlight) {
      // 도는 중에 온 신호는 이유를 따로 담아 둔다 — 소켓 신호('socket')가 나중 신호에 덮여 서랍이 안 열리는 일을 막는다
      S.again = true;
      if (S.againReason !== 'socket') S.againReason = reason || 'load';
      return S.inFlight;
    }
    S.inFlight = (async function () {
      try {
        var res = await fetch(r.getAttribute('data-dwrd-url'), { credentials: 'same-origin', headers: { Accept: 'application/json' } });
        if (res.status === 404 || res.status === 403) { r.hidden = true; S.isOpen = false; return null; } // 꺼짐 · 대상 아님 = 아무것도 안 그림
        var data = await res.json();
        if (!data || !data.success || !data.data) return null;
        S.items = Array.isArray(data.data.items) ? data.data.items : [];
        S.today = data.data.today || '';
        S.watch = !!data.data.watch;  // 관리자 보기 = 도면팀이 받은 알림 — 관리자가 열어도 읽음을 적지 않는다
        render();
        emit(reason || 'load');
        return S.items;
      } catch (err) {
        return null; // 서랍은 덤 — 못 받아 와도 작업실은 그대로 쓴다
      } finally {
        S.inFlight = null;
        if (S.again) { var why = S.againReason; S.again = false; S.againReason = ''; reload(why); }
      }
    })();
    return S.inFlight;
  }

  // 반짝임 — 목록을 다시 그려도(종 숫자 변화로 또 받아 올 때 등) 끝 시각 전이면 같은 줄에 다시 붙이고, 남은 시간만큼만 둔다
  function paintFlash() {
    var left = S.flashEnd - Date.now();
    var el = S.flashId && left > 0 ? q('[data-dwrd-item="' + S.flashId + '"]') : null;
    if (!el) return null;
    el.classList.remove('is-flash'); void el.offsetWidth; el.classList.add('is-flash');
    window.setTimeout(function () { if (Date.now() >= S.flashEnd - 30) el.classList.remove('is-flash'); }, left);
    return el;
  }

  function flash(id) {
    S.flashId = String(id).replace(/[^0-9]/g, ''); S.flashEnd = Date.now() + FLASH_MS;
    var el = paintFlash();
    if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' });
  }

  async function openItem(id) {
    var it = S.items.filter(function (x) { return String(x.id) === String(id); })[0];
    if (!it) return;
    if (it.unseen && !S.watch) {
      // 합쳐진 줄(처음 알림 + 고침 알림 · 취소로 감춘 알림)은 알림이 여럿이다 — 읽음 길은 하나씩만 받아서 모두 적는다
      var ids = Array.isArray(it.note_ids) && it.note_ids.length ? it.note_ids : [it.id];
      var W = window.FOMSNotificationWrite, okAll = true;
      for (var i = 0; i < ids.length; i++) {
        var url = '/erp/api/notifications/' + encodeURIComponent(ids[i]) + '/read';
        try {
          var res = W && typeof W.fetch === 'function' ? await W.fetch(url, { method: 'POST' })
            : await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'X-FOMS-Notification-Write': '1' } });
          var data = res && res.json ? await res.json().catch(function () { return null; }) : null;
          if (!(data && data.success)) okAll = false;
        } catch (err) { okAll = false; /* 읽음을 못 적어도 주문은 연다 */ }
      }
      if (okAll) it.unseen = false;
    }
    if (it.open_url) window.location.assign(it.open_url);
  }

  function onClick(e) {
    var t = e.target;
    if (!t || !t.closest) return;
    // 서랍 바깥 빈 곳을 누르면 닫는다(사장님 12-20). 그리다 떨어져 나간 글자 조각은 바깥으로 치지 않는다.
    if (!t.closest('[data-dwrd-root]')) { if (S.isOpen && document.contains(t)) setOpen(false); return; }
    if (t.closest('[data-dwrd-tab]')) { setOpen(!S.isOpen); return; }
    if (t.closest('[data-dwrd-close]')) { setOpen(false); return; }
    var chip = t.closest('[data-dwrd-src]');
    if (chip) { S.src = chip.getAttribute('data-dwrd-src'); render(); return; }
    var open = t.closest('[data-dwrd-open]');
    if (open) { openItem(open.getAttribute('data-dwrd-open')); return; }
    if (t.closest('[data-dwrd-bell]')) {
      e.preventDefault();
      setOpen(false);
      var C = window.FOMSNotificationCenter; // 위쪽 종(알림) 목록 — mobile-notification.js
      if (C && typeof C.open === 'function') C.open();
    }
  }
  function onChange(e) {
    var opt = e.target && e.target.getAttribute && e.target.getAttribute('data-dwrd-opt');
    if (!opt || !e.target.closest('[data-dwrd-root]')) return;
    S[opt] = !!e.target.checked;
    render();
  }

  // 화면이 뜰 때 · 조각 화면이 바뀔 때 — 닫힌 채 시작하고 거르기는 처음으로
  function init() {
    S.isOpen = false; S.src = 'all'; S.unseen = false; S.open = false; S.mine = false;
    if (!rootEl()) return;
    render();
    reload('init');
  }

  function boot() {
    if (typeof document === 'undefined' || window.__FOMS_REQUEST_DRAWER_BOUND) return;
    window.__FOMS_REQUEST_DRAWER_BOUND = true;
    document.addEventListener('click', onClick);
    document.addEventListener('change', onChange);
    document.addEventListener('foms:erp-shell-fragment-swapped', init);
    var mq = window.matchMedia ? window.matchMedia(NARROW) : null; // 폭이 넓어지면(화면 돌림) 못 받아 온 자료를 받아 온다
    if (mq && mq.addEventListener) mq.addEventListener('change', function () { if (!mq.matches && rootEl()) reload('init'); });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
  }

  return {
    esc: esc, finished: finished, dueLabel: dueLabel, byDue: byDue, visible: visible, groups: groups, counts: counts,
    isFreshRequest: isFreshRequest, listHtml: listHtml,
    boot: boot, reload: reload, open: function () { setOpen(true); }, close: function () { setOpen(false); },
    isOpen: function () { return S.isOpen; }, flash: flash, items: function () { return S.items; }
  };
});
