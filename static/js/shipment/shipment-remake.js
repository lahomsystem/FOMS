/**
 * 출고 맨 위 재시공 묶음(설계서 2026-12-16-remake-one-item §출고 · 시안 ShipmentPC 22-47) — 문서 위임 싱글턴.
 * 마크업 templates/shipment/partials/remake_board.html · 모양 css/contexts/shipment/remake-board.css.
 * 줄을 누르면 오른쪽 '재방문 잡기' 판이 그 건으로 바뀌고, 시공자 알약을 골라 [저장]하면
 * POST /api/orders/<주문>/remake/visit {date, time, workers} 뒤 화면을 새로 읽는다. 시공팀에는 알림을 보내지 않는다(서버 몫).
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_REMAKE_BOUND) return;
  window.__FOMS_SHIP_REMAKE_BOUND = true;

  function toast(msg) {
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(msg);
    else window.alert(msg);
  }

  function safeJsonParse(raw, fallback) {
    try { var v = JSON.parse(raw || ''); return v == null ? fallback : v; } catch (e) { return fallback; }
  }

  function pad(n) { return (n < 10 ? '0' : '') + n; }

  /** '2026-12-19 (토) 오전' · '12/19 오후 2시' → {date:'2026-12-19', time:'오전'}. 날짜를 못 읽으면 null. */
  function parseWhen(text) {
    var s = String(text || '').trim();
    var y, m, d, rest;
    var full = s.match(/(\d{4})[-./](\d{1,2})[-./](\d{1,2})/);
    var short = full ? null : s.match(/(\d{1,2})\s*[/.월]\s*(\d{1,2})\s*일?/);
    if (full) { y = +full[1]; m = +full[2]; d = +full[3]; rest = s.replace(full[0], ''); }
    else if (short) { y = new Date().getFullYear(); m = +short[1]; d = +short[2]; rest = s.replace(short[0], ''); }
    else return null;
    var day = new Date(y, m - 1, d);
    if (day.getMonth() !== m - 1 || day.getDate() !== d) return null;
    rest = rest.replace(/\([월화수목금토일]\)/, '').replace(/\s+/g, ' ').trim();
    return { date: y + '-' + pad(m) + '-' + pad(d), time: rest };
  }

  function board(node) { return node && node.closest ? node.closest('[data-ship-rmk]') : null; }

  function fillPanel(root, row) {
    var pills = safeJsonParse(row.getAttribute('data-pills'), []);
    var chosen = safeJsonParse(row.getAttribute('data-chosen'), []);
    var first = safeJsonParse(row.getAttribute('data-first'), []);
    var sub = root.querySelector('[data-rmk-sub]');
    var date = root.querySelector('[data-rmk-date]');
    var box = root.querySelector('[data-rmk-pills]');
    var locked = !!(date && date.disabled);
    if (sub) sub.textContent = row.getAttribute('data-customer') + ' 고객 · ' + row.getAttribute('data-items') +
      ' · 재시공 ' + row.getAttribute('data-no') + '회';
    if (date) { date.value = row.getAttribute('data-when') || ''; date.classList.remove('is-bad'); }
    if (!box) return;
    box.textContent = '';
    pills.forEach(function (name) {
      var b = document.createElement('button');
      var on = chosen.indexOf(name) >= 0;
      b.type = 'button';
      b.className = 'ship-rmk__pill' + (on ? ' is-on' : '');
      b.setAttribute('data-rmk-pill', name);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.disabled = locked;
      b.textContent = name + (first.indexOf(name) >= 0 ? ' (처음 시공)' : '');
      box.appendChild(b);
    });
  }

  function pick(row) {
    var root = board(row);
    if (!root) return;
    root.querySelectorAll('[data-rmk-row].is-picked').forEach(function (r) { r.classList.remove('is-picked'); });
    row.classList.add('is-picked');
    root.classList.remove('is-closed');
    fillPanel(root, row);
  }

  async function save(root, btn) {
    var row = root.querySelector('[data-rmk-row].is-picked');
    var input = root.querySelector('[data-rmk-date]');
    if (!row || !input) return;
    var when = parseWhen(input.value);
    if (!when) {
      input.classList.add('is-bad');
      input.focus();
      toast('재방문 날짜를 2026-12-19 처럼 적어 주세요');
      return;
    }
    var workers = [];
    root.querySelectorAll('[data-rmk-pill].is-on').forEach(function (p) { workers.push(p.getAttribute('data-rmk-pill')); });
    if (!workers.length) { toast('시공자를 한 명 이상 골라 주세요'); return; }
    btn.disabled = true;
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(row.getAttribute('data-order')) + '/remake/visit', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest',
                   'Idempotency-Key': 'rmk-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10) },
        body: JSON.stringify({ date: when.date, time: when.time, workers: workers })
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
    var row = t.closest('[data-rmk-row]');
    if (row) { pick(row); return; }
    var pill = t.closest('[data-rmk-pill]');
    if (pill && !pill.disabled) {
      var on = !pill.classList.contains('is-on');
      pill.classList.toggle('is-on', on);
      pill.setAttribute('aria-pressed', on ? 'true' : 'false');
      return;
    }
    var close = t.closest('[data-rmk-close]');
    if (close) {
      var root = board(close);
      if (!root) return;
      root.classList.add('is-closed');
      root.querySelectorAll('[data-rmk-row].is-picked').forEach(function (r) { r.classList.remove('is-picked'); });
      return;
    }
    var btn = t.closest('[data-rmk-save]');
    if (btn && !btn.disabled) save(board(btn), btn);
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Enter' || !ev.target || !ev.target.matches || !ev.target.matches('[data-rmk-date]')) return;
    var root = board(ev.target);
    var btn = root && root.querySelector('[data-rmk-save]');
    if (btn && !btn.disabled) { ev.preventDefault(); save(root, btn); }
  });
})();
