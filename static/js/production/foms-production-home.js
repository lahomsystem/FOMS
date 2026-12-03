/* 생산팀 첫 화면 — 탭(날짜·내 공정·바뀐 것·찾기) 공통 JS. 설계서 §12 (2026-11-09 · D18 11-10).
 * 날짜: 날 고르기(고른 날 장만 받아 끼우기, 11-14)는 foms-production-home-days.js. 여기는 제목 줄 높이 · 받은 시각 · 연결 표시.
 * [다시 받기]는 셸이 있으면 셸 조각을 캐시 없이 다시 받아 바꿔 끼운다. 화면 탭(날짜 · 도면 카드 · 내 공정 · 바뀐 것 · 찾기)은
 * 링크 · 셸 조각 교체가 옮기고, 여기서는 누르는 즉시 켜짐 표시만 먼저 바꾼다.
 * 전체 주문: 날짜 묶음 접기/펴기·보기 칸·찾기(보이기/숨기기만, 새 요청 없음). 접기/펴기는 모바일 실측 탭
 * (measurement/mobile-glance-tabs.js)과 같은 말: is-closed · aria-expanded · 모두 펼치기/접기.
 * 내 공정: 공정 탭(마지막 탭은 이 브라우저에 기억) · [<공정> 끝] = POST /api/orders/<id>/production/steps {key, done:true}
 * (도면 있는 주문만 먼저 한 번 묻기, 2026-11-25).
 * 바뀐 것의 [확인했어요] 는 tablet-domain-sheets.js(change-ack) 몫. 실패 글은 설계서 §8 한 가지.
 * 날짜 줄 [그 외 n건]은 그 줄 안에서 나머지 바뀐 것 펼치기 · 접기만(2026-12-01 — 요청 · 확인 처리 없음, 줄 링크 이동은 막는다).
 * 셸 조각 교체(레일 · 아래 메뉴, 11-14)로 다시 실행된다: 같은 화면에는 한 번만 묶고(data-foms-home-bound), 창 리스너 ·
 * 1분 타이머는 window.__FOMS_PROD_HOME 로 한 번만 달아 그때그때 지금 화면의 함수(G.api)를 부른다. */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root || root.getAttribute('data-foms-home-bound') === '1') { return; }
  root.setAttribute('data-foms-home-bound', '1');
  var G = window.__FOMS_PROD_HOME = window.__FOMS_PROD_HOME || {};
  // 영어 보기(설계서 2026-12-03 §4-4): 영어 계정만 몸통 data-foms-prod-words(JSON 표), 없으면 받은 글 그대로 · {n} 자리 · [하나, 여럿]은 n 으로(다른 파일은 부를 때 window.FomsProdLang.t)
  var L = window.FomsProdLang = window.FomsProdLang || { t: function (s, v) {
    var box = document.querySelector('[data-foms-prod-words]'), raw = box ? box.getAttribute('data-foms-prod-words') : '', w = null, out;
    try { w = raw ? JSON.parse(raw) : null; } catch (e) { w = null; } // safeJsonParse 와 같은 꼴(깨진 표 = 한글 그대로)
    out = w && Object.prototype.hasOwnProperty.call(w, s) ? w[s] : s; out = Array.isArray(out) ? out[v && v.n === 1 ? 0 : 1] : out;
    return String(out).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; });
  } };
  function T(s, v) { return L.t(s, v); }

  var OFFLINE_TEXT = T('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
  var STEP_TAB_KEY = 'foms-prod-step-tab';
  function toArr(list) { return [].slice.call(list); }

  var statusEl = root.querySelector('[data-foms-home-status]');
  function setStatus(text, bad) {
    if (!statusEl) { return; }
    statusEl.textContent = text || '';
    statusEl.classList.toggle('is-bad', !!bad);
  }

  // ── 전체 주문: 날짜 묶음 접기/펴기 + 보기 칸 + 찾기 ──
  var tabs = toArr(root.querySelectorAll('[data-foms-home-view]'));
  var jobs = toArr(root.querySelectorAll('[data-foms-home-job]'));
  var groups = toArr(root.querySelectorAll('[data-foms-home-grp]'));
  var search = root.querySelector('[data-foms-home-q]');
  var none = root.querySelector('[data-foms-home-none]');
  var view = 'all';
  var term = '';

  function setOpen(grp, open) {
    grp.classList.toggle('is-closed', !open);
    var tog = grp.querySelector('[data-foms-home-tog]');
    if (tog) { tog.setAttribute('aria-expanded', open ? 'true' : 'false'); }
  }
  function syncCtl() {
    var visible = groups.filter(function (g) { return !g.hidden; });
    var openCount = root.querySelector('[data-foms-home-open-count]');
    if (openCount) {
      openCount.textContent = String(visible.filter(function (g) { return !g.classList.contains('is-closed'); }).length);
    }
    var anyClosed = visible.some(function (g) { return g.classList.contains('is-closed'); });
    var all = root.querySelector('[data-foms-home-all]');
    if (all) { all.setAttribute('data-foms-home-all', anyClosed ? 'open' : 'close'); }
    var label = root.querySelector('[data-foms-home-all-label]');
    if (label) { label.textContent = anyClosed ? '모두 펼치기' : '모두 접기'; }
  }
  function matches(job) {
    if (view === 'prod' && job.getAttribute('data-view') !== 'prod') { return false; }
    if (view === 'changed' && job.getAttribute('data-changed') !== '1') { return false; }
    if (term && (job.getAttribute('data-q') || '').indexOf(term) < 0) { return false; }
    return true;
  }
  function apply() {
    var shown = 0;
    jobs.forEach(function (job) {
      var ok = matches(job);
      job.hidden = !ok;
      if (ok) { shown += 1; }
    });
    var filtering = view !== 'all' || !!term;
    groups.forEach(function (grp) {
      var hit = toArr(grp.querySelectorAll('[data-foms-home-job]')).filter(function (j) { return !j.hidden; }).length;
      grp.hidden = hit === 0;
      var count = grp.querySelector('[data-foms-home-grp-count]');
      if (count) { count.textContent = hit + '건'; }
      if (filtering && hit > 0) { setOpen(grp, true); } // 거르는 중엔 맞는 묶음을 펼쳐 둔다
    });
    if (none) { none.hidden = shown > 0 || jobs.length === 0; }
    syncCtl();
  }
  // 찾던 글은 주소(?tab=all&q=김)에 담아 둔다 — 주문을 열었다 뒤로 오면 같은 글 · 같은 목록으로 다시 거른다(2026-11-26, 고른 날과 같은 방식)
  function keepSearchUrl(raw) {
    try {
      var u = new URL(window.location.href);
      if (raw) { u.searchParams.set('q', raw); } else { u.searchParams.delete('q'); }
      var href = u.pathname + u.search + u.hash;
      window.history.replaceState(window.history.state, '', href);
      var shell = window.FOMS_ERP_SHELL;
      if (shell && typeof shell.syncRenderedUrl === 'function') { shell.syncRenderedUrl(); }
      var reload = root.querySelector('[data-foms-home-reload]');
      if (reload) { reload.setAttribute('href', href); }
    } catch (e) { /* 주소를 못 바꿔도 화면은 그대로 */ }
  }
  if (search) {
    search.addEventListener('input', function () {
      term = (search.value || '').trim().toLowerCase();
      apply();
      keepSearchUrl((search.value || '').trim().slice(0, 80));
    });
    try {
      var saved = (new URL(window.location.href).searchParams.get('q') || '').trim().slice(0, 80);
      if (saved) { search.value = saved; term = saved.toLowerCase(); apply(); }
    } catch (e) { /* 주소를 못 읽으면 빈 칸 그대로 */ }
  }

  // ── 날짜(안 3): 띠는 제목 줄 바로 아래에 붙는다 — 제목 줄 높이를 재서 CSS 변수로(줄이 접혀도 안 겹치게) ──
  var bar = root.querySelector('.foms-prod-home__bar');
  function syncBarHeight() { if (bar) { root.style.setProperty('--fph-bar-h', bar.offsetHeight + 'px'); } }
  syncBarHeight();
  if (G.ro) { G.ro.disconnect(); G.ro = null; } // 셸 교체로 떠난 옛 화면의 제목 줄은 그만 본다
  if (window.ResizeObserver && bar) { G.ro = new ResizeObserver(syncBarHeight); G.ro.observe(bar); }

  // ── 내 공정: 탭 기억 + [끝] ──
  var stepTabs = toArr(root.querySelectorAll('[data-foms-home-steptab]'));
  function selectStepTab(key) {
    if (!stepTabs.length) { return; }
    var known = stepTabs.some(function (t) { return t.getAttribute('data-foms-home-steptab') === key; });
    if (!known) { key = stepTabs[0].getAttribute('data-foms-home-steptab'); }
    stepTabs.forEach(function (t) {
      var on = t.getAttribute('data-foms-home-steptab') === key;
      t.classList.toggle('is-on', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    var panes = window.FomsProdStepPanes; // '남은 공정' 판 화면만(steppane.js): 판의 고른 줄이 목록 밖이면 그 줄로 굴린다(UI 평가 B3)
    toArr(root.querySelectorAll('[data-foms-home-stepq]')).forEach(function (q) {
      q.hidden = q.getAttribute('data-foms-home-stepq') !== key;
      if (!q.hidden && panes && typeof panes.reveal === 'function') { panes.reveal(q); }
    });
    try { window.localStorage.setItem(STEP_TAB_KEY, key); } catch (e) { /* 저장 못 해도 화면은 그대로 */ }
  }
  if (stepTabs.length) {
    var saved = null;
    try { saved = window.localStorage.getItem(STEP_TAB_KEY); } catch (e) { saved = null; }
    selectStepTab(saved || stepTabs[0].getAttribute('data-foms-home-steptab'));
  }
  function mutate(url, body) {
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) };
    if (window.fomsMutationFetch) { return window.fomsMutationFetch(url, opts); }
    return (window.fomsWriteFetch || fetch)(url, opts).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (data) {
        var ok = !!data && res.ok && data.success !== false;
        return { ok: ok, kind: ok ? 'ok' : 'error', status: res.status, data: data || {},
          message: (data && (data.error || data.message)) || (res.status === 409 ? '다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요.' : '') };
      });
    }).catch(function () { return { ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE_TEXT }; });
  }
  // [<공정> 끝]: 확정 도면이 있는 주문만 먼저 한 번 묻는다(사장님 2026-11-25) — 작업 시트와 같은 창 · 글 · 판정(sheet-parts.js
  // beforeToggle, 자료 = 서버가 단추에 실은 data-foms-sheet-parts). 도면 없는 주문 · 그 파일이 없는 화면은 지금처럼 바로 저장.
  var asking = false;
  function finishStep(btn) {
    if (btn.disabled || asking) { return; }
    var sp = window.FomsSheetParts;
    if (!sp || !btn.hasAttribute('data-foms-sheet-parts')) { saveStep(btn); return; }
    asking = true;
    sp.beforeToggle(btn, btn, true, function () { asking = false; if (document.contains(btn)) { saveStep(btn); } },
      function () { asking = false; });
  }
  function saveStep(btn) {
    var orderId = btn.getAttribute('data-order-id');
    var key = btn.getAttribute('data-step-key');
    btn.disabled = true;
    setStatus('저장하는 중…');
    mutate('/api/orders/' + encodeURIComponent(orderId) + '/production/steps', { key: key, done: true })
      .then(function (result) {
        if (!result.ok) {
          btn.disabled = false;
          setStatus(result.kind === 'network' || result.status === 0 ? OFFLINE_TEXT : (result.message || '처리하지 못했어요'), true);
          return;
        }
        setStatus('끝냈어요. 다음 공정으로 옮겨요');
        window.location.reload(); // 줄·숫자는 서버가 다시 그린다(탭은 기억됨)
      });
  }

  // ── 날짜 줄 [그 외 n건](사장님 2026-12-01): 그 줄 안에서 나머지 바뀐 것을 펼치기 · 접기. 글은 서버가 줄과 같이 실었다(새 요청 ·
  // 확인 처리 없음). 태블릿 줄은 작업 시트 링크라 이동을 막는다. 화면 위임이라 새로 받은 날 장도 같다(받은 장은 접힌 채로 온다). ──
  function toggleMore(btn) {
    var row = btn.closest('[data-foms-home-dayrow], [data-foms-home-qrow]');
    var list = row ? row.querySelector('[data-foms-home-more-list]') : null;
    if (!list) { return; }
    var open = btn.getAttribute('aria-expanded') !== 'true';
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    list.hidden = !open;
  }

  // ── 클릭 위임(이 화면 안) ──
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var more = t.closest('[data-foms-home-more]');
    if (more) { e.preventDefault(); toggleMore(more); return; }
    var tog = t.closest('[data-foms-home-tog]');
    if (tog) {
      var grp = tog.closest('[data-foms-home-grp]');
      if (grp) { setOpen(grp, grp.classList.contains('is-closed')); syncCtl(); }
      return;
    }
    var all = t.closest('[data-foms-home-all]');
    if (all) {
      var open = all.getAttribute('data-foms-home-all') === 'open';
      groups.forEach(function (g) { if (!g.hidden) { setOpen(g, open); } });
      syncCtl();
      return;
    }
    var tab = t.closest('[data-foms-home-view]');
    if (tab) {
      view = tab.getAttribute('data-foms-home-view') || 'all';
      tabs.forEach(function (other) {
        var on = other === tab;
        other.classList.toggle('is-on', on);
        other.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      apply();
      return;
    }
    var reload = t.closest('[data-foms-home-reload]');
    var shell = window.FOMS_ERP_SHELL;
    if (reload && shell && typeof shell.navigateByShell === 'function' && shell.isShellFragmentSwapUrl(reload.href)) {
      e.preventDefault(); // 다시 받기 = 셸 조각을 캐시 없이 다시 받아 바꿔 끼운다(스크립트 다시 받기 없음)
      shell.navigateByShell(reload.href, { bypassCache: true, replaceHistory: true });
      return;
    }
    // 화면 탭 · 파트 고르기: 이동은 링크(셸 조각 교체) 몫 — 누르는 즉시 켜짐 표시만 먼저(같은 줄 안에서)
    var navTab = t.closest('.foms-prod-home__navtab, .pp-part');
    if (navTab && !navTab.hasAttribute('data-foms-erp-no-shell') && navTab.parentNode) {
      toArr(navTab.parentNode.children).forEach(function (n) {
        if (n.hasAttribute('data-foms-erp-no-shell')) { return; }
        n.classList.toggle('is-on', n === navTab);
        if (n === navTab) { n.setAttribute('aria-current', 'page'); } else { n.removeAttribute('aria-current'); }
      });
    }
    var stepTab = t.closest('[data-foms-home-steptab]');
    if (stepTab) { selectStepTab(stepTab.getAttribute('data-foms-home-steptab')); return; }
    var done = t.closest('[data-foms-home-step-done]');
    if (done) { finishStep(done); }
  });

  // ── 받은 시각 — 1분마다 "N분 전에 받음". 10분 넘으면 점이 노랗게. ──
  // [한 | EN](설계서 2026-12-03 §4-5 · §4-7) — 누르면 내 계정 언어를 저장하고 화면을 다시 받는다(스위치가 꺼지면 단추가 없다)
  root.addEventListener('click', function (ev) {
    var btn = ev.target.closest ? ev.target.closest('[data-foms-prod-lang-set] [data-lang]') : null;
    if (!btn || btn.disabled || btn.getAttribute('aria-pressed') === 'true') { return; }
    btn.disabled = true;
    mutate(btn.parentNode.getAttribute('data-url'), { lang: btn.getAttribute('data-lang') }).then(function (result) {
      if (result.ok) { window.location.reload(); return; }
      btn.disabled = false; setStatus(result.kind === 'network' || result.status === 0 ? OFFLINE_TEXT : (result.message || T('처리하지 못했어요')), true);
    });
  });

  // 시각은 본문에 없다(셸 조각이 304 로 답하게, 11-22). 셸로 끼운 화면 = 셸이 #main-content 에 적은 때(그 본문을 받았거나
  // 서버가 '그대로'라고 확인한 때 — 복귀 재수혈 · 같은 탭 다시 받기가 304 면 새로 적고 foms:shell-fragment-checked 를 쏜다), 온전한 문서 = 문서를 연 때.
  // 도면 카드 30초 받아 오기가 받을 때마다(foms:prod-parts-synced) 그때로 새로 한다(비평 C06 — 카드는 새로운데 '11분 전'으로 낡아 보이지 않게).
  var sync = root.querySelector('[data-foms-home-sync]');
  var syncAt = root.querySelector('[data-foms-home-sync-at]');
  var openedAt = (window.performance && window.performance.timeOrigin) || Date.now();
  function loadedAt() {
    var main = document.getElementById('main-content');
    var stamped = main && main.contains(root) ? Number(main.getAttribute('data-foms-shell-checked-at')) : 0;
    return Math.max(stamped > 0 ? stamped : openedAt, G.syncedAt || 0);
  }
  // 끊김이면 '방금 받음' 자리에 받은 시각만("20:23") — 빨간 띠 '20:23에 받은 것'과 같은 시각(UI 평가 D1 · 폰 좁은 칸에서도 안 잘림)
  function tick() {
    if (!sync || !document.contains(root)) { return; }
    var at = loadedAt();
    var minutes = Math.max(0, Math.floor((Date.now() - at) / 60000));
    var d = new Date(at);
    var hm = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
    sync.textContent = !navigator.onLine ? hm : (minutes < 1 ? '방금 받음' : (minutes + '분 전에 받음'));
    if (navigator.onLine) { sync.textContent = minutes < 1 ? T('방금 받음') : T('{n}분 전에 받음', { n: minutes }); } // 영어 보기 — 한글이면 같은 글
    sync.classList.toggle('is-stale', minutes >= 10);
    if (syncAt) { syncAt.textContent = hm; }
  }
  tick();

  // ── 연결 끊김(D5) — 표시만(머리 줄 받은 글도 같이 바꾼다). ──
  function onlineState() { root.classList.toggle('is-offline', !navigator.onLine); tick(); }
  onlineState();

  // ── 창 리스너 · 타이머는 문서마다 한 번(셸 교체로 다시 실행돼도 쌓이지 않게) — 지금 화면 함수를 부른다 ──
  G.api = { syncBar: syncBarHeight, tick: tick, online: onlineState };
  if (!G.once) {
    G.once = true;
    window.addEventListener('resize', function () { G.api.syncBar(); });
    window.addEventListener('online', function () { G.api.online(); });
    window.addEventListener('offline', function () { G.api.online(); });
    window.setInterval(function () { G.api.tick(); }, 60000);
    document.addEventListener('foms:shell-fragment-checked', function () { G.api.tick(); });
    document.addEventListener('foms:prod-parts-synced', function () { G.syncedAt = Date.now(); G.api.tick(); });
  }
})();
