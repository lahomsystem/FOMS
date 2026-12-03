/**
 * 출고 세부 창 — 품목마다 [별도 시공] 켜기 (설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §6 안 A · §8.1 '세부 창',
 * 목업 docs/design/mockups/shipment-separate-install-count.html '서민재 줄 세부 창').
 * 마크업 = templates/shipment/partials/tablet_sheet.html([data-ship-sep-items] — 같이 든 주문이고 출고 편집 권한이 있을 때만).
 * - 켜고 끌 때: 종류 배지를 보이고 숨기며, 제목 "(우리 9.0 · 별도 7.0)" · 아래 "남은 자수에서 빼는 자수: 9.0자 (우리 품목만)"를 다시 쓴다.
 * - 값 모으기(collect): 바뀐 것이 있으면 [그날 안 보이는 품목의 표시 + 켠 품목 참조] — 저장 API(/api/erp/shipment/update/<id>)의
 *   separate_items 는 통째 바꾸기라 다른 날 품목 표시를 같이 보낸다. 바뀐 것이 없으면 null(보내지 않는다).
 * - PC 세부 창: pc-ship-sheet.js 가 [저장] 때 collect 로 시공시간과 한 요청에 싣는다.
 * - 태블릿 서랍: [저장](tablet-domain-sheets.js 의 shipment-save — 생산 화면도 싣는 공용 파일이라 건드리지 않는다)을 먼저(capture)
 *   받아 표시만 저장하고, 되면 같은 단추를 다시 눌러 지금 저장 길(시공시간 · 현장 메모 → 닫고 다시 받기)로 넘긴다.
 * 문서 위임 + 싱글턴, 실리는 곳 = shipment-entry.js CHAIN.
 */
(function () {
  'use strict';
  if (window.FomsShipSepItems) return;

  var ERR = '별도 시공 품목을 저장하지 못했어요. 화면을 새로 고친 뒤 다시 해 주세요.';
  var busy = false;

  function safeJsonParse(text, fallback) {
    try { var v = JSON.parse(text); return v == null ? fallback : v; } catch (e) { return fallback; }
  }
  function boxOf(root) { return root && root.querySelector ? root.querySelector('[data-ship-sep-items]') : null; }
  function inputs(box) { return Array.prototype.slice.call(box.querySelectorAll('input[data-ship-sep-item]')); }
  function fmt(n) { return (Math.round(n * 10) / 10).toFixed(1); }

  /**
   * 켠 품목 자수로 제목 꼬리 · 아래 줄 글을 다시 쓴다(서버가 처음 그린 글과 같은 셈 — dashboard.py erp_shipment_tablet_sheet).
   * @param {HTMLElement} box [data-ship-sep-items] 품목 칸
   */
  function redraw(box) {
    var total = parseFloat(box.getAttribute('data-units') || '0') || 0;
    var sep = 0;
    inputs(box).forEach(function (inp) {
      if (inp.checked) sep += parseFloat(inp.getAttribute('data-units') || '0') || 0;
      var row = inp.closest('.ship-sep-item');
      var kinds = row && row.querySelector('[data-ship-sep-kinds]');
      if (kinds) kinds.hidden = !inp.checked;
    });
    var ours = Math.max(total - sep, 0);
    var split = box.querySelector('[data-ship-sep-split]');
    if (split) split.textContent = sep > 0 ? ' (우리 ' + fmt(ours) + ' · 별도 ' + fmt(sep) + ')' : '';
    var sum = box.querySelector('[data-ship-sep-sum]');
    if (sum) sum.textContent = '남은 자수에서 빼는 자수: ' + fmt(ours) + '자' + (sep > 0 ? ' (우리 품목만)' : '');
  }

  /**
   * 저장할 separate_items — 바뀐 것이 없거나 켜기가 없으면 null.
   * @param {Element|Document} root 세부 창 본문(.foms-ship-sheet 를 품은 것)
   * @returns {Array<string>|null}
   */
  function collect(root) {
    var box = boxOf(root);
    if (!box) return null;
    var list = inputs(box);
    var changed = list.some(function (inp) { return inp.checked !== inp.defaultChecked; });
    if (!changed) return null;
    var keep = safeJsonParse(box.getAttribute('data-ship-sep-keep') || '[]', []);
    var on = list.filter(function (inp) { return inp.checked; }).map(function (inp) { return inp.value; });
    return (Array.isArray(keep) ? keep : []).concat(on);
  }

  /** 저장된 값을 새 처음 값으로 — 다시 누른 [저장]이 표시를 또 보내지 않게. */
  function markSaved(root) {
    var box = boxOf(root);
    if (box) inputs(box).forEach(function (inp) { inp.defaultChecked = inp.checked; });
  }

  function showError(sheet, text) {
    var msg = sheet.querySelector('.ship-sep-err');
    if (!msg) {
      msg = document.createElement('p');
      msg.className = 'ship-sep-err';
      msg.setAttribute('role', 'alert');
      var foot = sheet.querySelector('.foms-ship-sheet__foot');
      if (foot) foot.before(msg); else sheet.appendChild(msg);
    }
    msg.textContent = text;
  }

  // 태블릿 서랍 [저장] — 표시가 바뀌었으면 먼저 표시만 저장하고, 되면 지금 저장 길로 넘긴다(PC 세부 창은 pc-ship-sheet.js 몫).
  function onSaveClick(ev) {
    var t = ev.target;
    var btn = t && t.closest ? t.closest('[data-tablet-sheet-action="shipment-save"]') : null;
    if (!btn || btn.closest('.foms-pc-ship-drawer')) return;
    var sheet = btn.closest('.foms-ship-sheet');
    var items = sheet ? collect(sheet) : null;
    if (!items) return;
    ev.preventDefault();
    ev.stopPropagation();
    if (busy) return;
    busy = true;
    btn.disabled = true;
    var id = btn.getAttribute('data-order-id') || sheet.getAttribute('data-order-id') || '';
    fetch('/api/erp/shipment/update/' + encodeURIComponent(id), {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify({ separate_items: items })
    }).then(function (res) {
      return res.json().catch(function () { return null; }).then(function (data) { return { status: res.status, data: data }; });
    }).then(function (result) {
      busy = false;
      btn.disabled = false;
      if (result.status === 403) { showError(sheet, '고칠 권한이 없어요'); return; }
      if (!result.data || !result.data.success) { showError(sheet, ERR); return; }
      markSaved(sheet);
      btn.click();
    }).catch(function (err) {
      busy = false;
      btn.disabled = false;
      console.error('[ship-sep-items] 별도 시공 품목 저장 실패:', err);
      showError(sheet, ERR);
    });
  }

  document.addEventListener('change', function (ev) {
    var inp = ev.target;
    if (!inp || !inp.matches || !inp.matches('input[data-ship-sep-item]')) return;
    var box = inp.closest('[data-ship-sep-items]');
    if (box) redraw(box);
  });
  document.addEventListener('click', onSaveClick, true);

  window.FomsShipSepItems = { collect: collect, redraw: redraw, markSaved: markSaved };
})();
