/**
 * 출고 패킹 체크리스트 (B6).
 * 카드의 [data-foms-packing-trigger] 클릭 → 바텀시트 열고 GET 로드 →
 * 체크/항목 추가는 POST → 카운터·배지 갱신.
 * fragment 재실행 시 리스너 중복 바인딩 방지: window.__FOMS_PACKING_BOUND 싱글톤.
 */
(function () {
  'use strict';

  if (window.__FOMS_PACKING_BOUND) return;
  window.__FOMS_PACKING_BOUND = true;

  // 쓰던 자리 지키기 — 줄을 새로 그리거나 누른 단추를 끄면 초점이 창 밖으로 빠져, 부트스트랩이 Esc 를 듣지 못하고 창이 닫히지 않는다.
  // 공장마다 나눈 창(foms-packing-factory.js)도 함께 쓴다. held = 꺼지거나 사라져 잠시 창에 맡겨 둔 자리.
  var held = null;

  // 새로 그린 창에서 같은 일을 하는 자리. 누락 까닭은 다시 그리면 접히므로 펴는 단추로 간다.
  function sameSpot(sheet, node) {
    if (node.isConnected) return node;
    var row = node.closest('.foms-packing-row');
    if (row) {
      var keyOf = function (li) { return li.dataset.key || li.dataset.pfKey; };
      var again = Array.from(sheet.querySelectorAll('.foms-packing-row')).find(function (li) { return keyOf(li) === keyOf(row); });
      return q(again, node.matches('.foms-packing-row__check') ? '.foms-packing-row__check' : '.foms-packing-row__issue-btn');
    }
    var load = node.getAttribute('data-pf-load');
    if (load) return q(sheet, '[data-pf-load="' + load + '"]');
    var name = node.getAttribute('name');
    return q(sheet, '[data-pf-add] ' + (name ? '[name="' + name + '"]' : '[type="submit"]'));
  }

  // 창 안에 초점이 있을 때만 지킨다. 창을 닫았거나 다른 곳으로 옮겼으면 초점을 빼앗지 않는다.
  function keepFocus(sheet, draw) {
    var active = document.activeElement;
    var inside = sheet.contains(active);
    var node = active === sheet ? held : active;
    draw();
    if (!inside) return;
    var spot = node && sameSpot(sheet, node);
    var usable = spot && !spot.matches(':disabled') && !spot.closest('.d-none');
    held = usable ? null : node;  // 쓸 수 없으면 창에 두고, 다시 쓸 수 있게 되면 돌아간다
    (usable ? spot : sheet).focus({ preventScroll: true });
  }

  // 누른 단추를 끄기 바로 전에 부른다. 꺼진 단추에서는 초점이 빠진다.
  function holdFocus(sheet, button) {
    if (!sheet || !button || document.activeElement !== button) return;
    held = button;
    sheet.focus({ preventScroll: true });
  }

  window.FomsPackingFocus = { keep: keepFocus, hold: holdFocus, forget: function () { held = null; } };

  // canCheck: 창을 열 때마다 false("아직 모름")로 시작 — GET/POST 의 can_check(체크할 수 있는 공장들)가 빈 목록이 아니어야 켠다
  // (2026-11-25 보기만: 출고 · CS · 영업 · 매니저 등). 칸이 없는 응답은 지금처럼 쓰기. GET 이 실패하면 쓰기 칸 없이 오류 글만.
  // turn: 다른 주문(또는 같은 주문의 다른 날)을 열 때마다 오른다. 누른 단추와 적던 칸을 되돌릴 때 본다. 달라졌으면 이제 다른 주문의 것이다.
  // rowsOf: 지금 그려 둔 줄이 어느 주문의 것인지. 저장할 때 함께 보내 서버도 견준다(줄 열쇠는 주문이 달라도 같다).
  var state = { orderId: null, trigger: null, items: [], date: '', canCheck: false, turn: 0, rowsOf: null, counts: null };
  var ISSUE_LABELS = { missing: '미입고', damaged: '파손', short: '수량 부족' };
  // P6: 상차 완료 → 출발 보고 2단 확인. 1탭 arm → DEPART_ARM_MS 내 재탭 확정(미확정 시 자동 해제).
  var DEPART_ARM_MS = 3200;
  var DEPART_LABEL = '상차 완료 → 출발 보고';
  var departTimer = null;
  // 생산 작업 시트 영어 보기(사장님 답 265 "패킹 칸도 영어로"): 생산 화면 영어 표(FomsProdLang)가 켜졌을 때만 — 사람이 적은 글 칸(줄 이름 ·
  // 체크한 사람)에 표지(translate="no" — 몸통 글 바꾸기가 건너뛴다), 때는 24시 꼴(오전 · 오후 없이). 출고 화면 · 한글은 그대로(표가 없다).
  function raw(n) { var L = window.FomsProdLang; return L && L.raw ? L.raw(n) : n; }
  function en() { var L = window.FomsProdLang; return !!(L && L.on && L.on()); }

  function sheetEl() {
    return document.querySelector('[data-foms-packing-sheet]');
  }

  function q(root, sel) {
    return root ? root.querySelector(sel) : null;
  }

  function getSheetInstance(el) {
    if (!el || typeof bootstrap === 'undefined' || !bootstrap.Offcanvas) return null;
    return bootstrap.Offcanvas.getOrCreateInstance(el);
  }

  function setError(el, message) {
    var box = q(el, '[data-foms-packing-error]');
    if (!box) return;
    box.textContent = message || '';
    box.classList.toggle('d-none', !message);
  }

  // 로딩 스켈레톤(3행 + 텍스트 폴백) — createElement 조립. loader 표시 시 스켈레톤을
  // 채우고, 숨길 때 비운다(정적 템플릿 텍스트는 JS 실행 전 폴백).
  function renderPackingSkeleton(loader) {
    loader.textContent = '';
    loader.setAttribute('role', 'status');
    loader.setAttribute('aria-label', '불러오는 중');
    for (var i = 0; i < 3; i++) {
      var row = document.createElement('div');
      row.className = 'foms-packing-skeleton';
      row.setAttribute('aria-hidden', 'true');
      var box = document.createElement('span');
      box.className = 'foms-packing-skeleton__box';
      var lines = document.createElement('span');
      lines.className = 'foms-packing-skeleton__lines';
      var a = document.createElement('span');
      a.className = 'foms-packing-skeleton__sk foms-packing-skeleton__sk--a';
      var b = document.createElement('span');
      b.className = 'foms-packing-skeleton__sk foms-packing-skeleton__sk--b';
      lines.appendChild(a);
      lines.appendChild(b);
      row.appendChild(box);
      row.appendChild(lines);
      loader.appendChild(row);
    }
    var text = document.createElement('span');
    text.className = 'foms-packing-loading__text';
    text.textContent = '불러오는 중...';
    loader.appendChild(text);
  }

  function setLoading(el, isLoading) {
    var loader = q(el, '[data-foms-packing-loading]');
    if (!loader) return;
    loader.hidden = !isLoading;
    if (isLoading) renderPackingSkeleton(loader);
    else loader.textContent = '';
  }

  function apiUrl(orderId) {
    return '/api/erp/shipment/packing/' + encodeURIComponent(orderId) + (state.date ? '?date=' + encodeURIComponent(state.date) : '');
  }

  // 답이 왔을 때 그 주문의 그 날 목록이 열려 있는지. 아니면 앞 주문의 답이라 버린다.
  function isShowing(url) {
    return !!state.orderId && apiUrl(state.orderId) === url;
  }

  function updateBadge(trigger, checked, total) {
    if (!trigger) return;
    var badge = trigger.querySelector('[data-foms-packing-badge]');
    if (!badge) return;
    badge.textContent = checked + '/' + total;
    badge.hidden = total === 0;
    badge.classList.toggle('foms-packing-badge--done', total > 0 && checked === total);
  }

  function renderSummary(el, checked, total) {
    var count = q(el, '[data-foms-packing-count]');
    if (count) count.textContent = checked + ' / ' + total;
    var done = q(el, '[data-foms-packing-done]');
    if (done) done.hidden = !(total > 0 && checked === total);
  }

  // P6: departed_at ISO → "YYYY. M. D. HH:MM" (ko-KR). 무효 시 빈 문자열.
  function fmtDepartWhen(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return d.toLocaleDateString('ko-KR', { timeZone: 'Asia/Seoul' }) + ' ' +
      d.toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', hourCycle: en() ? 'h23' : undefined });
  }

  function setDepartLabel(btn, text) {
    var label = btn && btn.querySelector('[data-foms-packing-depart-label]');
    if (label) label.textContent = text;
  }

  // arm 해제(타이머 clear + armed 표식 제거). 라벨은 renderDepart/호출부가 세팅.
  function resetDepartArm(btn) {
    if (departTimer) { clearTimeout(departTimer); departTimer = null; }
    if (!btn) return;
    btn.setAttribute('data-armed', 'false');
    btn.classList.remove('foms-packing-depart--armed');
  }

  // 헤더 출발 보고 상태 + sticky 버튼 상태를 데이터로 렌더(전 항목 체크 시에만 활성).
  function renderDepart(el, checked, total, departedAt, departedByName) {
    var status = q(el, '[data-foms-packing-departed]');
    if (status) {
      if (departedAt) {
        var when = fmtDepartWhen(departedAt);
        status.textContent = '출발 보고됨' + (when ? ' · ' + when : '') +
          (departedByName && !en() ? ' · ' + departedByName : '');
        if (departedByName && en()) raw(status.appendChild(document.createElement('span'))).textContent = ' · ' + departedByName; // 영어: 이름은 표지 칸
        status.hidden = false;
      } else {
        status.textContent = '';
        status.hidden = true;
      }
    }
    var btn = q(el, '[data-foms-packing-depart]');
    if (!btn) return;
    resetDepartArm(btn);
    if (departedAt) {
      btn.disabled = true;
      btn.classList.add('foms-packing-depart--done');
      setDepartLabel(btn, '출발 보고 완료');
    } else {
      btn.disabled = !state.canCheck || !(total > 0 && checked === total);
      btn.classList.remove('foms-packing-depart--done');
      setDepartLabel(btn, DEPART_LABEL);
    }
  }

  function armDepart(btn) {
    if (btn.disabled) return;
    if (btn.getAttribute('data-armed') === 'true') {
      submitDepart(btn);
      return;
    }
    btn.setAttribute('data-armed', 'true');
    btn.classList.add('foms-packing-depart--armed');
    setDepartLabel(btn, '한 번 더 탭해 확정');
    if (departTimer) clearTimeout(departTimer);
    departTimer = setTimeout(function () {
      resetDepartArm(btn);
      setDepartLabel(btn, DEPART_LABEL);
    }, DEPART_ARM_MS);
  }

  async function submitDepart(btn) {
    var el = sheetEl();
    resetDepartArm(btn);
    holdFocus(el, btn);
    btn.disabled = true;
    setDepartLabel(btn, '보고 중...');
    var turn = state.turn;
    var ok = await postPacking({ departed: true });
    // 성공 시 applyData→renderDepart 가 완료 상태로 전환. 실패 시 재시도 가능하게 복구.
    // 그새 다른 주문을 열었으면 그 단추는 이제 새 주문의 것이다. 같은 주문이면 마지막으로 받은 개수를 보고 켠다.
    if (ok || !el || turn !== state.turn) return;
    keepFocus(el, function () { drawCounts(el); });
  }

  function rowMeta(item) {
    if (!item.checked || !item.by_name) return '';
    var when = '';
    if (item.at) {
      var d = new Date(item.at);
      if (!isNaN(d.getTime())) {
        when = ' · ' + d.toLocaleDateString('ko-KR', { timeZone: 'Asia/Seoul' }) + ' ' +
          d.toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', hourCycle: en() ? 'h23' : undefined });
      }
    }
    return item.by_name + when;
  }

  function issueTemplateContent(el) {
    var tpl = q(el, '[data-foms-packing-issue-template]');
    return tpl && tpl.content ? tpl.content : null;
  }

  function renderRows(el, items) {
    var list = q(el, '[data-foms-packing-list]');
    if (!list) return;
    var tplContent = issueTemplateContent(el);
    list.textContent = '';
    items.forEach(function (item) {
      var li = document.createElement('li');
      li.className = 'foms-packing-row'
        + (item.checked ? ' foms-packing-row--checked' : '')
        + (item.issue ? ' foms-packing-row--issue' : '');
      li.dataset.key = item.key;

      var main = document.createElement('div');
      main.className = 'foms-packing-row__main';

      var input = document.createElement('input');
      input.type = 'checkbox';
      input.className = 'foms-packing-row__check';
      input.checked = !!item.checked;
      input.disabled = !state.canCheck;
      input.setAttribute('data-foms-packing-check', '');
      raw(input).setAttribute('aria-label', item.label);

      var body = document.createElement('div');
      body.className = 'foms-packing-row__body';
      var label = raw(document.createElement('span'));
      label.className = 'foms-packing-row__label';
      label.textContent = item.label;
      body.appendChild(label);
      if (item.issue && ISSUE_LABELS[item.issue]) {
        var issueLabel = document.createElement('span');
        issueLabel.className = 'foms-packing-row__issue-label';
        issueLabel.textContent = '누락 · ' + ISSUE_LABELS[item.issue];
        body.appendChild(issueLabel);
      }
      var metaText = rowMeta(item);
      if (metaText) {
        var meta = raw(document.createElement('span'));
        meta.className = 'foms-packing-row__meta';
        meta.textContent = metaText;
        body.appendChild(meta);
      }

      var qty = document.createElement('span');
      qty.className = 'foms-packing-row__qty';
      qty.textContent = '×' + (item.qty || 1);

      main.appendChild(input);
      main.appendChild(body);
      main.appendChild(qty);
      li.appendChild(main);

      if (tplContent && state.canCheck) {
        var frag = tplContent.cloneNode(true);
        if (item.issue) {
          var activeChip = frag.querySelector('[data-foms-packing-issue-chip="' + item.issue + '"]');
          if (activeChip) activeChip.classList.add('foms-packing-issue-chip--active');
        }
        li.appendChild(frag);
      }

      list.appendChild(li);
    });
  }

  // 쓰기 칸 켜기/끄기 — 줄 더하기 칸은 여기서, 체크칸 · 누락 신고 · 출발 보고 단추는 state.canCheck 를 보고 그린다.
  function setCanCheck(el, on) {
    state.canCheck = on;
    var addForm = q(el, '[data-foms-packing-add]');
    if (addForm) addForm.classList.toggle('d-none', !on);
  }

  // 합계와 출발 보고 단추. 아직 받은 것이 없으면 0 으로 그린다.
  function drawCounts(el) {
    var c = state.counts || { checked: 0, total: 0 };
    renderSummary(el, c.checked, c.total);
    renderDepart(el, c.checked, c.total, c.departedAt, c.departedByName);
  }

  function applyData(el, data) {
    setCanCheck(el, !Array.isArray(data.can_check) || data.can_check.length > 0);
    state.items = Array.isArray(data.items) ? data.items : [];
    var total = typeof data.total === 'number' ? data.total : state.items.length;
    var checked = typeof data.checked_count === 'number'
      ? data.checked_count
      : state.items.filter(function (it) { return it.checked; }).length;
    state.counts = { checked: checked, total: total, departedAt: data.departed_at, departedByName: data.departed_by_name };
    keepFocus(el, function () {
      renderRows(el, state.items);
      updateBadge(state.trigger, checked, total);
      drawCounts(el);
    });
  }

  async function request(orderId, options) {
    options = options || {};
    // B7: 쓰기(POST 등)만 공용 래퍼 경유 → 오프라인 시 큐 적재 + sync 배지 갱신. GET은 기존 fetch.
    var isWrite = (options.method || 'GET').toUpperCase() !== 'GET';
    var doFetch = (isWrite && window.fomsWriteFetch) ? window.fomsWriteFetch : fetch;
    var res = await doFetch(apiUrl(orderId), Object.assign({
      credentials: 'same-origin',
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    }, options)).catch(function () { throw new Error('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'); });
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok || !data.success) {
      throw new Error(data.error || data.message || '요청에 실패했습니다.');
    }
    return data.data || {};
  }

  async function loadPacking(orderId) {
    var el = sheetEl();
    if (!el) return;
    var url = apiUrl(orderId);
    setError(el, '');
    setLoading(el, true);
    try {
      var data = await request(orderId, { method: 'GET' });
      if (!isShowing(url)) return;  // 그새 다른 주문을 열었으면 앞 주문 값은 버린다
      state.rowsOf = orderId;
      applyData(el, data);
    } catch (error) {
      if (isShowing(url)) setError(el, String((error && error.message) || error));
    } finally {
      if (isShowing(url)) setLoading(el, false);
    }
  }

  async function postPacking(payload) {
    var el = sheetEl();
    if (!el || !state.orderId) return;
    var orderId = state.orderId;
    var url = apiUrl(orderId);
    setError(el, '');
    try {
      var data = await request(orderId, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify(Object.assign({ order_id: state.rowsOf }, payload))
      });
      if (isShowing(url)) {
        state.rowsOf = orderId;
        applyData(el, data);
      }
      return true;
    } catch (error) {
      if (isShowing(url)) setError(el, String((error && error.message) || error));
      return false;
    }
  }

  // 적던 항목과 '보내는 중' 표시는 앞 주문의 것이라 비운다.
  function resetAddForm(el) {
    var form = q(el, '[data-foms-packing-add]');
    if (!form) return;
    form.dataset.submitting = '';
    var label = q(form, '[name="label"]');
    var qty = q(form, '[name="qty"]');
    var submitBtn = q(form, '[type="submit"]');
    if (label) label.value = '';
    if (qty) qty.value = '1';
    if (submitBtn) submitBtn.disabled = false;
  }

  // 공장마다 나눈 창이 이 창을 이어 쓴다. 앞 주문의 답이 늦게 와도 그 창의 머리(출발 보고 때)에 적지 않게 한다.
  function leaveList() {
    state.orderId = null;
    state.turn += 1;
  }

  function openSheet(trigger) {
    var orderId = trigger.dataset.orderId;
    if (!orderId) return;
    var date = trigger.dataset.date || '';
    var el = sheetEl();
    if (orderId !== state.orderId || date !== state.date) {
      state.turn += 1;
      resetAddForm(el);
    }
    state.orderId = orderId; state.date = date;
    state.trigger = trigger;
    state.items = []; state.rowsOf = null; state.counts = null;
    held = null;
    if (el) {
      var sub = q(el, '[data-foms-packing-subtitle]');
      if (sub) sub.textContent = '주문 #' + orderId + ' · 제품별 패킹 항목을 체크하세요.';
      var list = q(el, '[data-foms-packing-list]');
      if (list) list.textContent = '';
      // 이전 주문의 합계 · 출발 보고 상태 · 쓰기 칸이 로드 전까지 잔상으로 남지 않게 초기화("아직 모름" — 쓰기 칸 없음).
      setCanCheck(el, false);
      drawCounts(el);
      var instance = getSheetInstance(el);
      if (instance) instance.show();
    }
    loadPacking(orderId);
  }

  document.addEventListener('click', function (event) {
    var trigger = event.target.closest('[data-foms-packing-trigger]');
    if (trigger) {
      event.preventDefault();
      openSheet(trigger);
      return;
    }
    if (event.target.closest('[data-foms-pf-trigger]')) { leaveList(); return; }
    var departBtn = event.target.closest('[data-foms-packing-depart]');
    if (departBtn) {
      event.preventDefault();
      armDepart(departBtn);
      return;
    }
    var issueToggle = event.target.closest('[data-foms-packing-issue-toggle]');
    if (issueToggle) {
      event.preventDefault();
      var toggleRow = issueToggle.closest('.foms-packing-row');
      var chips = toggleRow ? toggleRow.querySelector('[data-foms-packing-issue-chips]') : null;
      if (chips) {
        var show = chips.hidden;
        chips.hidden = !show;
        issueToggle.setAttribute('aria-expanded', show ? 'true' : 'false');
      }
      return;
    }
    var issueChip = event.target.closest('[data-foms-packing-issue-chip]');
    if (issueChip) {
      event.preventDefault();
      var chipRow = issueChip.closest('.foms-packing-row');
      if (!chipRow) return;
      // 활성 칩 재클릭 → 해제(null), 그 외 → 해당 사유로 표기.
      var isActive = issueChip.classList.contains('foms-packing-issue-chip--active');
      var value = isActive ? null : issueChip.getAttribute('data-foms-packing-issue-chip');
      postPacking({ updates: [{ key: chipRow.dataset.key, issue: value }] });
      return;
    }
  });

  document.addEventListener('change', function (event) {
    var check = event.target.closest('[data-foms-packing-check]');
    if (!check) return;
    var row = check.closest('.foms-packing-row');
    if (!row) return;
    var turn = state.turn;
    row.classList.toggle('foms-packing-row--checked', check.checked);
    postPacking({ updates: [{ key: row.dataset.key, checked: check.checked }] }).then(function (ok) {
      // 저장하지 못하면 서버가 마지막으로 알려 준 줄로 되돌린다. 그새 다른 주문을 열었으면 그대로 둔다.
      var el = sheetEl();
      if (!ok && el && turn === state.turn) keepFocus(el, function () { renderRows(el, state.items); });
    });
  });

  document.addEventListener('submit', function (event) {
    var form = event.target.closest('[data-foms-packing-add]');
    if (!form) return;
    event.preventDefault();
    // submit 1회 = POST 1: 제출 진행 중이면 더블탭·Enter 재제출을 무시(중복 항목 방지).
    if (form.dataset.submitting === '1') return;
    var labelInput = form.querySelector('[name="label"]');
    var qtyInput = form.querySelector('[name="qty"]');
    var label = labelInput ? labelInput.value.trim() : '';
    if (!label) {
      if (labelInput) labelInput.focus();
      return;
    }
    var qty = qtyInput ? parseInt(qtyInput.value, 10) : 1;
    if (!qty || qty < 1) qty = 1;
    var submitBtn = form.querySelector('[type="submit"]');
    form.dataset.submitting = '1';
    var el = sheetEl();
    holdFocus(el, submitBtn);
    if (submitBtn) submitBtn.disabled = true;
    var turn = state.turn;
    postPacking({ add: { label: label, qty: qty } }).then(function (ok) {
      if (turn !== state.turn) return;  // 이 칸은 이제 다른 주문의 것이다
      form.dataset.submitting = '';
      if (el) keepFocus(el, function () { if (submitBtn) submitBtn.disabled = false; });
      if (ok && labelInput) {
        labelInput.value = '';
        if (qtyInput) qtyInput.value = '1';
        labelInput.focus();
      }
    });
  });

  // 누르고 있는 Enter 는 처음 한 번만 듣는다. 저장이 거절되면 초점이 누른 단추로 돌아와, 그대로 두면 저장을 거듭 보낸다.
  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' || !event.repeat || !event.target.closest) return;
    if (event.target.closest('[data-foms-packing-sheet]')) event.preventDefault();
  });
})();
