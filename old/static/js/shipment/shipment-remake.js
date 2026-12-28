/**
 * 출고 맨 위 재시공 띠(시안 https://claude.ai/artifact/75VwsQH2Bhvy9XqiHNXZAB '시안 A · 고른 안') — 문서 위임 싱글턴.
 * 마크업 templates/shipment/partials/remake_board.html · 모양 css/contexts/shipment/remake-board.css.
 * 한 건 = 한 줄: 달력으로 날짜 · 오전/오후를 고르고 [시공자 ▾] 작은 창에서 기사님을 골라 [저장]하면
 * POST /api/orders/<주문>/remake/visit {date, time, workers} 뒤 화면을 새로 읽는다. 시공팀 알림은 서버 몫이다.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_REMAKE_BOUND) return;
  window.__FOMS_SHIP_REMAKE_BOUND = true;

  function toast(msg) {
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(msg);
    else window.alert(msg);
  }

  function chosen(row) {
    var names = [];
    row.querySelectorAll('[data-rmk-pill].is-on').forEach(function (p) { names.push(p.getAttribute('data-rmk-pill')); });
    return names;
  }

  function closePops(except) {
    document.querySelectorAll('[data-ship-rmk] [data-rmk-pop]:not([hidden])').forEach(function (pop) {
      if (pop === except) return;
      pop.hidden = true;
      var btn = pop.parentNode && pop.parentNode.querySelector('[data-rmk-wk]');
      if (btn) btn.setAttribute('aria-expanded', 'false');
    });
  }

  function syncWorkerButton(row) {
    var btn = row.querySelector('[data-rmk-wk]');
    if (!btn) return;
    var names = chosen(row);
    btn.textContent = (names.length ? names.join(', ') : '시공자 미정') + ' ▾';
    btn.classList.toggle('is-none', !names.length);
  }

  async function save(row, btn) {
    var input = row.querySelector('[data-rmk-date]');
    var time = row.querySelector('[data-rmk-time]');
    if (!input) return;
    var day = String(input.value || '');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) {
      input.classList.add('is-bad');
      input.focus();
      toast('달력에서 재방문 날짜를 골라 주세요');
      return;
    }
    var workers = chosen(row);
    if (!workers.length) { toast('시공자를 한 명 이상 골라 주세요'); return; }
    btn.disabled = true;
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(row.getAttribute('data-order')) + '/remake/visit', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest',
                   'Idempotency-Key': 'rmk-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10) },
        body: JSON.stringify({ date: day, time: time ? time.value : '', workers: workers })
      });
      var data = null;
      try { data = await res.json(); } catch (e) { data = null; }
      if (!res.ok || !data || !data.success) {
        toast((data && (data.error || data.message)) || '저장하지 못했어요');
        btn.disabled = false;
        return;
      }
      toast('재방문을 저장했습니다');
      window.location.reload();
    } catch (e) {
      toast('인터넷 연결을 확인해 주세요');
      btn.disabled = false;
    }
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var wk = t.closest('[data-ship-rmk] [data-rmk-wk]');
    if (wk && !wk.disabled) {
      var pop = wk.parentNode.querySelector('[data-rmk-pop]');
      closePops(pop);
      if (pop) {
        pop.hidden = !pop.hidden;
        wk.setAttribute('aria-expanded', pop.hidden ? 'false' : 'true');
      }
      return;
    }
    var pill = t.closest('[data-ship-rmk] [data-rmk-pill]');
    if (pill) {
      var on = !pill.classList.contains('is-on');
      pill.classList.toggle('is-on', on);
      pill.setAttribute('aria-pressed', on ? 'true' : 'false');
      syncWorkerButton(pill.closest('[data-rmk-row]'));
      return;
    }
    if (!t.closest('[data-rmk-pop]')) closePops(null);
    var btn = t.closest('[data-ship-rmk] [data-rmk-save]');
    if (btn && !btn.disabled) save(btn.closest('[data-rmk-row]'), btn);
  });

  document.addEventListener('change', function (ev) {
    var t = ev.target;
    if (t && t.matches && t.matches('[data-ship-rmk] [data-rmk-date]')) t.classList.remove('is-bad');
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') closePops(null);
  });
})();
