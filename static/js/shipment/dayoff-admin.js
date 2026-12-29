/* 출고 담당 휴무 신청 — 숫자 칠하기 · 목록 열기 · 받아 주기 · 안 됨 보내기 · 설정 달력 노랑(기다림).
   시안 docs/specs/2026-12-17-installer-dayoff_mockup.html ③(폰 297 · 309~328 · 334~346줄) · ④(PC 362 · 377~390줄) · ⑤(설정 404~418줄).
   그리기는 dayoff-admin-views.js(window.FomsDayoffViews). 표식이 있는 화면(출고 대시보드 · 출고 설정)에서만 일한다:
   [data-fdo-admin-open] PC 머리 단추 · [data-fdo-admin-bar] 폰 첫 화면 줄 · [data-fdo-admin-settings] 설정 시공자 칸. */
(function () {
  'use strict';
  if (window.__FOMS_DAYOFF_ADMIN_BOUND) return;
  window.__FOMS_DAYOFF_ADMIN_BOUND = true;

  var API = '/api/shipment/dayoff';
  var MARKS = '[data-fdo-admin-open],[data-fdo-admin-bar],[data-fdo-admin-settings]';
  var state = { ok: false, waiting: [], past: null, count: 0, at: 0 };
  var V = function () { return window.FomsDayoffViews; };

  async function getData(url) {
    try {
      var res = await fetch(url, { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' } });
      var body = await res.json();
      return body && body.success ? (body.data || {}) : null;
    } catch (e) {
      return null;
    }
  }

  async function post(url, payload) {
    try {
      var send = window.fomsWriteFetch || fetch;
      var res = await send(url, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
        body: JSON.stringify(payload || {})
      });
      var body = await res.json();
      if (body && body.success) return body;
      return { success: false, error: (body && body.error) || '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.' };
    } catch (e) {
      return { success: false, error: '연결이 끊겼습니다. 잠시 뒤 다시 해 주세요.' };
    }
  }

  function toast(msg, ms) {
    var old = document.querySelector('[data-fdo-admin-toast]');
    if (old) old.remove();
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-admin-toast', '');
    host.innerHTML = '<div class="fdo-toast" role="status">' + V().esc(msg) + '</div>';
    document.body.appendChild(host);
    setTimeout(function () { host.remove(); }, ms || 2200);
  }

  function find(id) {
    return state.waiting.concat(state.past || []).filter(function (r) { return String(r.id) === String(id); })[0] || null;
  }

  // ---- 칠하기 ----
  function paintCounts() {
    document.querySelectorAll('[data-fdo-admin-count]').forEach(function (el) {
      el.textContent = String(state.count);
      if (el.classList.contains('fdo-badge')) el.hidden = !state.count;
    });
    document.querySelectorAll('[data-fdo-admin-bar]').forEach(function (el) { el.hidden = !state.ok || !state.count; });
    document.querySelectorAll('[data-fdo-admin-open]').forEach(function (el) { el.hidden = !state.ok; });
  }

  function render() {
    if (!V()) return;
    paintCounts();
    var list = document.querySelector('[data-fdo-layer="admin-list"] [data-fdo-admin-main]');
    if (list) list.innerHTML = V().phoneList(state.waiting, state.past);
    var pop = document.querySelector('[data-fdo-pop]');
    if (pop) pop.innerHTML = V().pcPop(state.waiting, pop.getAttribute('data-fdo-settings-url') || '');
    var set = document.querySelector('[data-fdo-admin-settings]');
    if (set && state.ok) { set.innerHTML = V().settingsCard(state.waiting, state.past); set.hidden = false; }
    paintWaits();
  }

  async function load() {
    state.at = Date.now();
    var data = await getData(API + '?status=WAITING');
    state.ok = !!data;
    state.waiting = data ? (data.requests || []).filter(function (r) { return r.status === 'WAITING'; }) : [];
    state.count = data ? (+data.waiting_count || state.waiting.length) : 0;
    if (state.past) await loadPast();
    render();
  }

  async function loadPast() {
    var data = await getData(API + '?status=ALL');
    state.past = data ? (data.requests || []).filter(function (r) { return r.status !== 'WAITING'; }) : [];
  }

  // ⑤ 설정 시공자 달력 — 기다리는 날을 노랑으로, "휴무 n일" 뒤에 "· 기다림 n일"(시안 414~415줄). 칸을 다시 그리면 다시 칠한다.
  var observer = null;
  function norm(s) { return String(s || '').replace(/\s+/g, ' ').trim(); }
  function paintWaits() {
    var ul = document.getElementById('list-construction_workers');
    if (!ul || !document.querySelector('[data-fdo-admin-settings]')) return;
    if (observer) observer.disconnect();
    var byName = {};
    state.waiting.forEach(function (r) { byName[norm(r.worker_name)] = (byName[norm(r.worker_name)] || []).concat(r.dates || []); });
    ul.querySelectorAll('li').forEach(function (li) {
      var nameEl = li.querySelector('.setting-worker-name');
      var wait = byName[norm(nameEl && nameEl.value)] || [];
      var left = 0;
      li.querySelectorAll('.worker-cal-cell[data-date]').forEach(function (cell) {
        var on = wait.indexOf(cell.getAttribute('data-date')) >= 0 && !cell.classList.contains('is-off');
        cell.classList.toggle('fdo-cell-wait', on);
      });
      var offInp = li.querySelector('.setting-worker-off-dates');
      var offs = offInp ? offInp.value : '';
      // 화면에 보이는 달만 센다(달을 넘기면 칸을 다시 그리고 이 함수도 다시 돈다).
      var shown = (li.querySelector('.worker-cal-label') || {}).textContent || '';
      wait.forEach(function (d) { if (d.indexOf(shown + '-') === 0 && offs.indexOf(d) < 0) left += 1; });
      var cnt = li.querySelector('.worker-off-count');
      if (!cnt) return;
      var tail = cnt.querySelector('[data-fdo-wait-cnt]');
      if (tail) tail.remove();
      if (left) {
        tail = document.createElement('span');
        tail.setAttribute('data-fdo-wait-cnt', '');
        tail.innerHTML = ' · <span class="fdo-cnt-wait">기다림 ' + left + '일</span>';
        cnt.appendChild(tail);
      }
    });
    if (!observer && window.MutationObserver) {
      observer = new MutationObserver(function () { window.requestAnimationFrame(paintWaits); });
    }
    if (observer) observer.observe(ul, { childList: true, subtree: true });
  }

  // ---- 열고 닫기 ----
  function closeLayer(name) {
    document.querySelectorAll('[data-fdo-layer="' + name + '"]').forEach(function (el) { el.remove(); });
  }
  function openList() {
    closeLayer('admin-list');
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-layer', 'admin-list');
    host.innerHTML = '<div class="fdo-page" role="dialog" aria-modal="true" aria-label="휴무 신청">'
      + '<div class="fdo-hdr"><button type="button" class="fdo-ic" data-fdo-admin-back aria-label="뒤로">‹</button>'
      + '<span class="fdo-t">휴무 신청</span><span class="fdo-ic"></span></div>'
      + '<div class="fdo-body" data-fdo-admin-main></div></div>';
    document.body.appendChild(host);
    render();
  }
  function closePop() {
    var pop = document.querySelector('[data-fdo-pop]');
    if (pop) pop.remove();
  }
  function togglePop(btn) {
    if (document.querySelector('[data-fdo-pop]')) { closePop(); return; }
    var pop = document.createElement('div');
    pop.className = 'fdo-pc fdo-pop';
    pop.setAttribute('data-fdo-pop', '');
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', '휴무 신청');
    pop.setAttribute('data-fdo-settings-url', btn.getAttribute('data-fdo-settings-url') || '');
    var zoom = typeof window.fomsUiZoom === 'function' ? (window.fomsUiZoom() || 1) : 1;
    pop.style.setProperty('top', Math.round((btn.getBoundingClientRect().bottom + 8) / zoom) + 'px');
    document.body.appendChild(pop);
    render();
    if (Date.now() - state.at > 15000) load();
  }
  function openReject(id) {
    var r = find(id);
    if (!r) return;
    closeLayer('admin-reject');
    var host = document.createElement('div');
    host.className = 'fdo-layer';
    host.setAttribute('data-fdo-layer', 'admin-reject');
    host.innerHTML = V().rejectSheet(r);
    document.body.appendChild(host);
  }

  // ---- 받아 주기 · 안 됨 ----
  async function approve(btn) {
    if (btn.disabled) return;
    btn.disabled = true;
    var res = await post(API + '/' + encodeURIComponent(btn.getAttribute('data-fdo-approve')) + '/approve', {});
    if (!res.success) { btn.disabled = false; toast(res.error, 4000); return; }
    toast('받아 주었습니다. 기사님 달력에 휴무가 들어갑니다.');
    // 설정 화면은 받아 주면 설정 판 번호가 바뀐다 — 지금 판으로 저장하면 부딪히니 새로 읽는다.
    if (document.querySelector('[data-fdo-admin-settings]')) { setTimeout(function () { window.location.reload(); }, 900); return; }
    await load();
  }
  async function sendReject(btn) {
    if (btn.disabled) return;
    var sheet = btn.closest('[data-fdo-layer]');
    var input = sheet && sheet.querySelector('[data-fdo-reason]');
    var reason = input ? input.value.trim() : '';
    if (!reason) { if (input) input.focus(); return; }
    btn.disabled = true;
    var res = await post(API + '/' + encodeURIComponent(btn.getAttribute('data-fdo-send-reject')) + '/reject', { reason: reason });
    if (!res.success) { btn.disabled = false; toast(res.error, 4000); return; }
    closeLayer('admin-reject');
    toast('안 됨으로 보냈습니다. 기사님 화면에 까닭이 보입니다.');
    await load();
  }

  async function togglePast() {
    if (state.past) state.past = null;
    else await loadPast();
    render();
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var hit;
    if ((hit = t.closest('[data-fdo-admin-bar]'))) { openList(); return; }
    if ((hit = t.closest('[data-fdo-admin-open]'))) { togglePop(hit); return; }
    if (t.closest('[data-fdo-pop-close]')) { closePop(); return; }
    if (t.closest('[data-fdo-admin-back]')) { closeLayer('admin-list'); return; }
    if (t.closest('[data-fdo-reject-close]')) { closeLayer('admin-reject'); return; }
    if ((hit = t.closest('[data-fdo-chip]'))) {
      var input = hit.closest('[data-fdo-layer]').querySelector('[data-fdo-reason]');
      if (input) { input.value = hit.textContent; input.focus(); }
      return;
    }
    if ((hit = t.closest('[data-fdo-send-reject]'))) { sendReject(hit); return; }
    var zone = t.closest('[data-fdo-pop],[data-fdo-layer="admin-list"],[data-fdo-admin-settings]');
    if (zone) {
      if ((hit = t.closest('[data-fdo-approve]'))) { approve(hit); return; }
      if ((hit = t.closest('[data-fdo-reject]'))) { openReject(hit.getAttribute('data-fdo-reject')); return; }
      if (t.closest('[data-fdo-past]')) { togglePast(); return; }
      return;
    }
    if (!t.closest('[data-fdo-layer]')) closePop();
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape') return;
    if (document.querySelector('[data-fdo-layer="admin-reject"]')) closeLayer('admin-reject');
    else if (document.querySelector('[data-fdo-layer="admin-list"]')) closeLayer('admin-list');
    else closePop();
  });

  function openSettingsTab() {
    var url;
    try { url = new URL(window.location.href); } catch (e) { return; }
    var tab = document.getElementById('tab-workers');
    if (url.searchParams.get('tab') !== 'workers' || !tab || !window.bootstrap || !window.bootstrap.Tab) return;
    window.bootstrap.Tab.getOrCreateInstance(tab).show();
  }

  // 휴무 취소 알림에서 온 주소(?dayoff=past) — 지난 신청을 펼친다. 새로 고칠 때 또 열리지 않게 주소에서 지운다.
  function takePastWish() {
    var url;
    try { url = new URL(window.location.href); } catch (e) { return false; }
    if (url.searchParams.get('dayoff') !== 'past') return false;
    url.searchParams.delete('dayoff');
    try { window.history.replaceState(window.history.state, '', url.toString()); } catch (e) { /* 주소를 못 고쳐도 목록은 연다 */ }
    return true;
  }
  async function showPast() {
    state.past = [];
    await load();
    if (document.querySelector('[data-fdo-admin-settings]')) return;
    openList();
    // 기다리는 신청이 많아도 지난 신청부터 보이게 내린다.
    var past = document.querySelector('[data-fdo-layer="admin-list"] [data-fdo-past]');
    if (past && past.scrollIntoView) past.scrollIntoView({ block: 'start' });
  }

  function boot() {
    if (!document.querySelector(MARKS)) return;
    if (takePastWish()) { showPast(); return; }
    if (Date.now() - state.at < 60000) { render(); return; }
    load();
  }
  ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'].forEach(function (name) {
    document.addEventListener(name, function () { closePop(); boot(); openSettingsTab(); });
  });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { boot(); openSettingsTab(); });
  else { boot(); openSettingsTab(); }
  // bootstrap 이 defer 로 이 스크립트보다 늦게 실릴 수 있다 — 다 실린 뒤 한 번 더(역할극 12-17).
  window.addEventListener('load', openSettingsTab);
})();
