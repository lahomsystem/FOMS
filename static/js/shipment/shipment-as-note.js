/**
 * 출고 화면 AS 손보기(2026-12-08) — 문서 위임 싱글턴. 마크업 dashboard_main.html · 모양 dashboard-table-extras.css(.ship-as-*).
 * 1) AS 내용 칸 [입력] → 창(직접 쓰기 · 이번 AS 기록 눌러 붙이기) → POST /api/erp/shipment/update/<주문> { as_note }.
 * 2) AS 순서 ▲▼ · [AS 빠른 순](시공 시간) → 같은 시공자 묶음 AS 줄마다 { as_seq: {date, n} } 저장 뒤 새로 고침.
 * 3) [지도] → /map_view?dashboard=shipment&date=..&o=<주문>-<번호>[a],..(표 번호 그대로, a = AS 줄) 새 탭.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_AS_NOTE_BOUND) return;
  window.__FOMS_SHIP_AS_NOTE_BOUND = true;

  var modal = null, current = null;

  function toast(msg) {
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(msg);
    else window.alert(msg);
  }

  function newKey() {
    return 'as-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
  }

  function safeJsonParse(raw, fallback) {
    try { var v = JSON.parse(raw || ''); return v == null ? fallback : v; } catch (e) { return fallback; }
  }

  // 같은 주문의 앞 저장이 끝난 뒤에 보낸다(ship-save-line.js). 그 파일이 아직 안 실렸으면 바로 보낸다.
  function saveShipment(orderId, body) {
    var saves = window.FomsShipSaves;
    var send = function () { return sendShipment(orderId, body); };
    return saves ? saves.line(orderId, send) : send();
  }

  async function sendShipment(orderId, body) {
    try {
      var res = await fetch('/api/erp/shipment/update/' + encodeURIComponent(orderId), {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() },
        body: JSON.stringify(body),
      });
      var data = null;
      try { data = await res.json(); } catch (e) { data = null; }
      if (res.status === 403) return '고칠 권한이 없어요';
      if (!res.ok || !data || !data.success) return (data && (data.message || data.error)) || '저장하지 못했어요';
      if (window.FomsShipSaves) window.FomsShipSaves.saved(orderId, data.data);
      return '';
    } catch (e) {
      return '인터넷 연결을 확인해 주세요';
    }
  }

  // ── 1) AS 내용 창 ──────────────────────────────────────────────
  function buildModal() {
    var wrap = document.createElement('div');
    wrap.className = 'ship-as-modal';
    wrap.hidden = true;
    wrap.innerHTML =
      '<div class="ship-as-modal__back" data-as-note-close></div>' +
      '<div class="ship-as-modal__box" role="dialog" aria-modal="true" aria-labelledby="ship-as-modal-title">' +
      '<div class="ship-as-modal__head"><strong id="ship-as-modal-title" class="ship-as-modal__title"></strong>' +
      '<button type="button" class="ship-as-modal__x" data-as-note-close aria-label="닫기">✕</button></div>' +
      '<textarea class="ship-as-modal__text" rows="4" maxlength="2000" placeholder="AS 내용" aria-label="AS 내용"></textarea>' +
      '<div class="ship-as-modal__picks"></div>' +
      '<div class="ship-as-modal__foot"><button type="button" class="ship-as-modal__save" data-as-note-save>저장</button></div>' +
      '</div>';
    document.body.appendChild(wrap);
    return wrap;
  }

  function openNote(btn) {
    if (!modal || !document.body.contains(modal)) modal = buildModal();
    current = btn;
    modal.querySelector('.ship-as-modal__title').textContent = btn.getAttribute('data-customer') || 'AS 내용';
    var ta = modal.querySelector('.ship-as-modal__text');
    ta.value = btn.getAttribute('data-as-note-text') || '';
    var picks = modal.querySelector('.ship-as-modal__picks');
    picks.innerHTML = '';
    safeJsonParse(btn.getAttribute('data-as-note-choices'), []).forEach(function (c) {
      if (!c || !c.text) return;
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'ship-as-modal__pick';
      b.setAttribute('data-as-note-pick', '');
      var lbl = document.createElement('span');
      lbl.className = 'ship-as-modal__pick-lbl';
      lbl.textContent = c.label || '';
      var tx = document.createElement('span');
      tx.className = 'ship-as-modal__pick-text';
      tx.textContent = c.text;
      b.appendChild(lbl);
      b.appendChild(tx);
      b.dataset.text = c.text;
      picks.appendChild(b);
    });
    picks.hidden = !picks.children.length;
    modal.hidden = false;
    ta.focus();
  }

  function closeNote() {
    if (modal) modal.hidden = true;
    current = null;
  }

  async function saveNote(saveBtn) {
    if (!current) return;
    var btn = current;
    var text = modal.querySelector('.ship-as-modal__text').value.trim();
    saveBtn.disabled = true;
    var err = await saveShipment(btn.getAttribute('data-order-id'), { as_note: text });
    saveBtn.disabled = false;
    if (err) { toast(err); return; }
    btn.setAttribute('data-as-note-text', text);
    btn.textContent = text || '입력';
    btn.classList.toggle('has-text', !!text);
    closeNote();
  }

  // ── 2) AS 순서 ────────────────────────────────────────────────
  function table() { return document.getElementById('shipment-dashboard-table'); }

  function asRows(grp) {
    var t = table();
    if (!t) return [];
    return Array.prototype.filter.call(t.querySelectorAll('tr.shipment-row[data-as="1"]'), function (tr) {
      return grp == null || tr.getAttribute('data-as-grp') === grp;
    });
  }

  // "오후 2시 30분" · "14:30" · "10시" → 분. 못 읽으면 맨 뒤.
  function timeKey(raw) {
    var s = String(raw || '');
    var m = s.match(/(\d{1,2})\s*(?:[:시])\s*(\d{1,2})?/) || s.match(/(\d{1,2})/);
    if (!m) return 100000;
    var h = parseInt(m[1], 10), mi = m[2] ? parseInt(m[2], 10) : 0;
    if (s.indexOf('오후') >= 0 && h < 12) h += 12;
    return h * 60 + mi;
  }

  async function saveOrder(groups, date) {
    var fails = 0;
    for (var g = 0; g < groups.length; g++) {
      for (var i = 0; i < groups[g].length; i++) {
        var err = await saveShipment(groups[g][i].getAttribute('data-order-id'), { as_seq: { date: date, n: i + 1 } });
        if (err) fails += 1;
      }
    }
    if (fails) toast('AS 순서 ' + fails + '건을 저장하지 못했어요');
    window.location.reload();
  }

  function selectedDate() {
    var cfg = document.getElementById('shipment-dashboard-config');
    return cfg ? (cfg.getAttribute('data-selected-date') || '') : '';
  }

  function moveRow(btn) {
    var tr = btn.closest('tr.shipment-row');
    var date = selectedDate();
    if (!tr || !date) return;
    var rows = asRows(tr.getAttribute('data-as-grp'));
    var i = rows.indexOf(tr), j = i + parseInt(btn.getAttribute('data-as-seq-move'), 10);
    if (i < 0 || j < 0 || j >= rows.length) return;
    rows.splice(j, 0, rows.splice(i, 1)[0]);
    document.querySelectorAll('[data-as-seq-move]').forEach(function (b) { b.disabled = true; });
    saveOrder([rows], date);
  }

  function sortFast(btn) {
    var date = btn.getAttribute('data-date') || selectedDate();
    var byGrp = {}, order = [];
    asRows(null).forEach(function (tr, idx) {
      var k = tr.getAttribute('data-as-grp') || '';
      if (!byGrp[k]) { byGrp[k] = []; order.push(k); }
      byGrp[k].push({ tr: tr, t: timeKey(tr.getAttribute('data-ship-time')), idx: idx });
    });
    if (!order.length) { toast('이 날은 AS 가 없어요'); return; }
    btn.disabled = true;
    saveOrder(order.map(function (k) {
      return byGrp[k].sort(function (a, b) { return a.t - b.t || a.idx - b.idx; }).map(function (x) { return x.tr; });
    }), date);
  }

  // ── 3) 지도 ───────────────────────────────────────────────────
  function openMap(btn) {
    var marks = [];
    var t = table();
    if (t) {
      t.querySelectorAll('tr.shipment-row[data-order-id]').forEach(function (tr, idx) {
        var noEl = tr.querySelector('.shipment-card-no');
        var no = noEl ? parseInt(noEl.textContent, 10) : NaN;
        marks.push(tr.getAttribute('data-order-id') + '-' + (isNaN(no) ? idx + 1 : no) + (tr.getAttribute('data-as') === '1' ? 'a' : ''));
      });
    }
    var params = new URLSearchParams({ dashboard: 'shipment', date: btn.getAttribute('data-date') || selectedDate() });
    if (marks.length) params.set('o', marks.join(','));
    window.open('/map_view?' + params.toString(), '_blank', 'noopener');
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!(t instanceof Element)) return;
    var el;
    if ((el = t.closest('[data-as-note-open]'))) { e.preventDefault(); openNote(el); return; }
    if ((el = t.closest('[data-as-note-close]'))) { closeNote(); return; }
    if ((el = t.closest('[data-as-note-save]'))) { saveNote(el); return; }
    if ((el = t.closest('[data-as-note-pick]'))) {
      var ta = modal && modal.querySelector('.ship-as-modal__text');
      if (ta) {
        ta.value = ta.value.trim() ? ta.value.replace(/\s+$/, '') + '\n' + el.dataset.text : el.dataset.text;
        ta.focus();
      }
      return;
    }
    if ((el = t.closest('[data-as-seq-move]'))) { moveRow(el); return; }
    if ((el = t.closest('[data-as-seq-fast]'))) { sortFast(el); return; }
    if ((el = t.closest('[data-ship-map-open]'))) { openMap(el); }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && modal && !modal.hidden) closeNote();
  });
})();
