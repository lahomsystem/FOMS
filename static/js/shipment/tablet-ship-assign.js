/**
 * 태블릿 가로 출고 탭 — 시공자 칸 이름판 (설계서 2026-11-09-tablet-production-ui_SPEC §14.3, 시안 16n).
 * 하루치 출고표(tablet_ship_grid.html)의 시공자 칸 단추(button[data-ship-worker-cell])를 누르면 그 칸 왼쪽에
 * 이름판을 띄운다. 이름을 누르면 그 줄의 이름 배열에 넣거나 빼고 바로 저장한다(POST /api/erp/shipment/update/<id>
 * — 보낸 키만 바뀜, settings_version 으로 동시 수정 막기, Idempotency-Key 로 중복 막기, CSRF 머리글은
 * csrf_bootstrap 이 fetch 를 감싸 싣는다 — tablet-domain-sheets.js 의 shipment-save 와 같은 길).
 * 판을 닫을 때(바깥 누름 · 닫기 · Esc) 바뀐 것이 있으면 그날 화면을 다시 받아 묶음을 새로 그린다(묶음 · 색은 서버 한 곳).
 * 시트와 안 겹치는 이유: tablet-side-sheet.js 는 줄 안 button 누름을 시트 대상에서 뺀다. 판이 열린 동안의 바깥
 * 누름은 여기서 먼저(capture) 받아 판만 닫고 삼킨다. 문서 위임 + 싱글턴, 실리는 곳 = js_chains/shipment-entry.html.
 * '별도 시공' 묶음(설계서 2026-12-03-separate-install-count §8.1) 그리기 · 우리 이름 앞 줄 세우기 = tablet-ship-assign-sep.js.
 * 품목마다 고르기(설계서 2026-12-04-per-item-installer §8.2 — 체크 목록 · 한 요청 item_workers) · 태블릿 접힌 줄 펼치기 · 판 자리 잡기
 * (배율 나누기) = ship-item-workers.js(이 파일 300줄 래칫으로 뗐다). 이 파일은 갈고리만 둔다.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_ASSIGN_BOUND) return;
  window.__FOMS_SHIP_ASSIGN_BOUND = true;

  var MAX_WORKERS = 10;
  // pop = 열린 판, cell = 판을 연 시공자 칸 단추, people = 판 자료(data-ship-people), changed = 저장한 것이 있음
  var pop = null, cell = null, people = [], busy = false, changed = false;
  function I() { return window.FomsShipItems; } // 품목마다 고르기 · 판 자리 잡기(ship-item-workers.js)
  var ctx = { post: post, msg: setMsg, grid: function () { if (pop) renderGrid(); }, person: ensurePerson, people: function () { return people; } };

  function safeJsonParse(text, fallback) { try { var v = JSON.parse(text); return v == null ? fallback : v; } catch (e) { return fallback; } }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function newKey() {
    var c = window.crypto;
    return c && typeof c.randomUUID === 'function' ? c.randomUUID() : 'ship-' + Date.now() + '-' + Math.random().toString(16).slice(2);
  }
  function cellNames(btn) {
    var arr = safeJsonParse(btn.getAttribute('data-workers') || '[]', []);
    return Array.isArray(arr) ? arr.map(function (n) { return String(n || '').trim(); }).filter(Boolean) : [];
  }
  // 판에 없는 이름(직접 쓰기)은 다음 색으로 끝에 붙인다(닫으면 서버가 다시 정한다).
  function ensurePerson(name) {
    var p = people.filter(function (x) { return String(x.name).trim() === name; })[0];
    if (!p) {
      p = { name: name, count: 0, units: 0, capacity: null, over: false, off: false, color_index: people.length % 10 + 1 };
      people.push(p);
    }
    return p;
  }
  function personLine(p) {
    if (p.off) return '쉼';
    return p.count + '건' + (p.units > 0.05 ? ' · ' + (Math.round(p.units * 10) / 10).toFixed(1) + '자' : '');
  }
  // AS 줄은 AS 기사(출고 설정)를 먼저, 시공 줄은 AS 기사를 숨긴다(그 줄에 이미 들어 있는 이름은 보인다).
  function shownPeople(on) {
    var isAs = cell.getAttribute('data-is-as') === '1', sep = window.FomsShipAssignSep; // 별도 이름은 sep 묶음으로(AS 줄은 든 이름만)
    var list = people.filter(function (p) { return (isAs || !p.as_tech || on.indexOf(String(p.name).trim()) >= 0) && (!sep || sep.inMain(p, on, isAs)); });
    return isAs ? list.filter(function (p) { return p.as_tech; }).concat(list.filter(function (p) { return !p.as_tech; })) : list;
  }
  function renderGrid() {
    var on = cellNames(cell);
    var html = shownPeople(on).map(function (p) {
      var isOn = on.indexOf(String(p.name).trim()) >= 0;
      var off = p.off && !isOn;
      return '<button type="button" class="foms-ship-names__nb' + (isOn ? ' is-on' : '') + (off ? ' is-off' : '') +
        '" data-ship-name="' + esc(p.name) + '" data-ship-color="' + esc(p.color_index) + '"' +
        (off ? ' disabled' : '') + ' aria-pressed="' + (isOn ? 'true' : 'false') + '"><b>' + esc(p.name) +
        '</b><small' + (p.over && !p.off ? ' class="is-over"' : '') + '>' + esc(personLine(p)) + '</small></button>';
    }).join('');
    pop.querySelector('.foms-ship-names__grid').innerHTML = html;
    if (window.FomsShipAssignSep) window.FomsShipAssignSep.render(pop, people, on, cell.getAttribute('data-is-as') === '1');
  }
  function renderCell(btn, names) {
    btn.setAttribute('data-workers', JSON.stringify(names));
    btn.classList.add('is-top', 'is-bottom');
    btn.classList.toggle('is-empty', !names.length);
    if (!names.length) {
      btn.innerHTML = '<span class="foms-tablet-shipgrid__add">＋ 시공자</span>';
      return;
    }
    btn.innerHTML = names.slice(0, 2).map(function (n, i) {
      var p = ensurePerson(n);
      var more = i === 1 && names.length > 2 ? ' 외 ' + (names.length - 2) : '';
      return '<span class="foms-tablet-shipgrid__who" data-ship-color="' + esc(p.color_index) + '">' + esc(n) + more + '</span>';
    }).join('');
  }
  // 사람별 건수 · 자수를 고친다. 자수 = 줄 자수 ÷ 그 줄 우리 사람 수(D25 — 별도 이름은 건수만), AS 줄은 줄 자수가 0 이라 건수만(AS 로 다시 나가는 시공은 자수도).
  function applyCounts(btn, before, after) {
    var units = parseFloat(btn.getAttribute('data-units') || '0') || 0;
    function bump(list, sign) {
      var share = !list.length ? 0 : units / Math.max(1, list.filter(function (n) { return !ensurePerson(n).sep; }).length);
      list.forEach(function (n) {
        var p = ensurePerson(n);
        p.count = Math.max(0, p.count + sign);
        p.units = Math.max(0, p.units + sign * (p.sep ? 0 : share));
        p.over = p.capacity != null && p.units > p.capacity;
      });
    }
    bump(before, -1);
    bump(after, 1);
  }
  function setMsg(text) {
    var el = pop && pop.querySelector('.foms-ship-names__msg');
    if (el) el.textContent = text || '';
  }
  function setBusy(on) { busy = on; if (pop) pop.classList.toggle('is-busy', on); }
  // 저장을 줄 세우는 도우미(ship-save-line.js). 배포 전에 받아 둔 화면에는 없을 수 있으니, 없으면 바로 보낸다.
  function saves() { return window.FomsShipSaves || { line: function (id, send) { return send(false); }, saved: function () {} }; }
  function versionOf(btn) { var host = btn.closest('[data-version]'); return host && host.getAttribute('data-version'); }
  // 저장 한 번(보낸 칸만 바뀐다) — 같은 주문의 앞 저장(상차 · 현장주소 덧글)이 끝난 뒤에(ship-save-line.js) 판 번호를 칸(data-version)에서 읽어
  // 보낸다. 되면 같은 주문 칸 모두의 판 번호 · 품목 참조를 고치고(ship-item-workers.js synced) 응답 자료를, 안 되면 null 을 넘긴다.
  function post(btn, body) {
    var id = btn.closest('[data-order-id]').getAttribute('data-order-id'), seen = versionOf(btn); // 고를 때의 번호
    if (btn.closest('[data-ship-main-row]')) body.main_row = true; // 본 시공자 줄 — 본 시공자 칸만 고친다
    setBusy(true); setMsg('');
    return saves().line(id, function (early) { return send(id, btn, body, early ? seen : versionOf(btn)); }, true).catch(function (err) {
      setBusy(false);
      console.error('[tablet-ship-assign] 시공자 저장 실패:', err);
      setMsg('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
      return null;
    });
  }
  function send(id, btn, body, version) {
    if (version) body.settings_version = Number(version);
    return fetch('/api/erp/shipment/update/' + encodeURIComponent(id), {
      method: 'POST', credentials: 'same-origin', body: JSON.stringify(body),
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() }
    }).then(function (res) {
      return res.json().catch(function () { return { success: false, message: '서버 응답 형식 오류' }; }).then(function (data) { return { status: res.status, data: data || {} }; });
    }).then(function (result) {
      setBusy(false); var data = result.data;
      if (result.status === 409) {
        setMsg('다른 사람이 먼저 고쳤어요. 다시 받을게요');
        changed = true;
        var mine = pop; window.setTimeout(function () { if (pop === mine) close(); }, 1200);
        return null;
      }
      if (result.status === 403 || !data.success) {
        setMsg(result.status === 403 ? (data.message || '권한이 없습니다.') : '오류: ' + (data.message || '저장 실패'));
        return null;
      }
      changed = true;
      if (I()) I().synced(btn, data.data || {});
      saves().saved(id);
      return data.data || {};
    });
  }
  // 칸 하나 저장 — 그날 안 보이는 품목이 있는 주문(data-item-ref)은 그 품목만(item_workers, §2.3-6), 그 밖은 주문 시공자.
  function save(names) {
    if (busy || !cell) return;
    var btn = cell, before = cellNames(btn), ref = btn.getAttribute('data-item-ref'), body = {};
    if (before.join('|') === names.join('|')) return;
    if (ref) { body.item_workers = {}; body.item_workers[ref] = names; } else body.construction_workers = names;
    post(btn, body).then(function (d) {
      if (!d) return;
      applyCounts(btn, before, names);
      renderCell(btn, names);
      if (pop && cell === btn) renderGrid();
    });
  }
  function toggle(name) {
    if (I() && I().on(cell)) return I().pick(name); // 품목 칸 — 체크한 품목 모두에 한 요청
    var names = cellNames(cell);
    var at = names.indexOf(name);
    if (at >= 0) {
      names.splice(at, 1);
    } else if (names.length >= MAX_WORKERS) {
      return setMsg('한 줄에 ' + MAX_WORKERS + '명까지 넣을 수 있어요');
    } else {
      names = I() ? I().join(names, name, people, cell) : names.concat([name]); // 외주와 우리 시공자는 한쪽만(§2.3-8)
    }
    save(window.FomsShipAssignSep ? window.FomsShipAssignSep.order(names, people) : names); // 우리 이름을 앞에
  }
  function place() { if (pop && cell && I()) I().place(pop, cell); }
  function open(btn) {
    var wrap = btn.closest('[data-ship-people]'); // 태블릿 하루치 출고표 · PC 표(.shipment-table-wrapper) 둘 다 싣는다
    if (!wrap || wrap.getAttribute('data-ship-can-assign') !== 'true') return;
    var list = safeJsonParse(wrap.getAttribute('data-ship-people') || '[]', []);
    people = Array.isArray(list) ? list : [];
    if (I()) btn = I().expand(btn, ctx); // 태블릿 접힌 줄(품목 여럿 · 같은 사람)은 그 자리에서 품목 줄로 펼친다(§8.3)
    cell = btn;
    changed = false;
    var hold = btn.closest('[data-items]'), pre = hold ? 'data-iw-' : 'data-', head = hold || btn, pay = btn.closest('[data-ship-pay]'); // 품목 칸은 감싼 칸이 제목
    pop = document.createElement('div');
    pop.className = 'foms-ship-names' + (btn.closest('[data-ship-ph]') ? ' is-sheet' : ''); // 폰 세부 창에서 열면 아래에서 올라오는 시트
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', '시공자 고르기');
    pop.innerHTML =
      '<div class="foms-ship-names__top"><div class="foms-ship-names__head">' +
      '<div class="foms-ship-names__title">' + esc(head.getAttribute(pre + 'label') || '') + '</div>' +
      '<p class="foms-ship-names__hint">누르면 바로 저장돼요 · 한 명 더 누르면 함께 가요</p></div>' +
      '<button type="button" class="foms-ship-names__close" data-ship-act="close" aria-label="닫기">✕</button></div>' + (!pay ? '' : pay.getAttribute('data-ship-pay') === '1' ? // 잔금 안내(사장님 2026-12-24) — 배정은 막지 않는다
        '<p class="ship-pop-pay is-paid">잔금 완료</p>' : '<p class="ship-pop-pay is-not">아직 잔금 확인이 안 된 주문입니다</p>') +
      '<div class="foms-ship-names__grid"></div>' +
      '<div class="foms-ship-names__write" hidden><input type="text" class="foms-ship-names__input" maxlength="40"' +
      ' placeholder="이름이나 지역" aria-label="직접 쓰기"><button type="button" class="foms-ship-names__btn" data-ship-act="add">넣기</button></div>' +
      '<div class="foms-ship-names__foot"><button type="button" class="foms-ship-names__btn" data-ship-act="write">직접 쓰기</button>' +
      '<button type="button" class="foms-ship-names__btn" data-ship-act="clear">비우기</button></div>' +
      '<div class="foms-ship-names__msg" role="status" aria-live="polite"></div>';
    // PC(마우스)는 글자 입력 칸을 처음부터 열어 둔다(설계서 2026-11-23-pc-shipment-card-table — [직접 쓰기] 단추는 CSS 가 숨긴다).
    if (window.matchMedia && window.matchMedia('(min-width: 992px) and (pointer: fine)').matches) pop.querySelector('.foms-ship-names__write').hidden = false;
    document.body.appendChild(pop);
    btn.classList.add('is-open');
    if (I()) I().open(pop, btn, ctx);
    renderGrid();
    place();
  }
  function refreshDay() {
    if (document.querySelector('[data-ship-ph].is-drawer')) { document.dispatchEvent(new CustomEvent('foms:ship-phone-edit-saved')); return; } // 폰: 세부 창 닫고 화면 다시 받기(phone-ship-sheet.js)
    var shell = window.FOMS_ERP_SHELL;
    if (shell && typeof shell.navigateByShell === 'function') {
      shell.navigateByShell(window.location.pathname + window.location.search + window.location.hash, { bypassCache: true });
      return;
    }
    window.location.reload();
  }
  function close() {
    if (!pop) return;
    pop.remove();
    if (cell) cell.classList.remove('is-open');
    if (I()) I().close(changed); // 펼친 태블릿 줄은 바뀐 것이 없으면 다시 접는다
    pop = null;
    cell = null;
    busy = false;
    if (changed) {
      changed = false;
      refreshDay();
    }
  }
  function onPopClick(target) {
    var nb = target.closest('[data-ship-name]');
    if (nb) {
      if (!nb.disabled) toggle(nb.getAttribute('data-ship-name'));
      return;
    }
    var chk = target.closest('[data-iw-chk]');
    if (chk) return I().check(Number(chk.getAttribute('data-iw-chk')));
    var act = target.closest('[data-ship-act]');
    var kind = act && act.getAttribute('data-ship-act');
    if (kind === 'close') close();
    else if (kind === 'clear') { if (I() && I().on(cell)) I().pick(null); else save([]); }
    else if (kind === 'write') {
      var row = pop.querySelector('.foms-ship-names__write');
      row.hidden = false;
      row.querySelector('input').focus();
    } else if (kind === 'add') {
      var input = pop.querySelector('.foms-ship-names__input');
      var name = (input.value || '').trim();
      input.value = '';
      if (name && cellNames(cell).indexOf(name) < 0) toggle(name);
    }
  }
  // capture: 판이 열려 있으면 바깥 누름은 판만 닫고 삼킨다(뒤 줄의 시트가 열리지 않게).
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    if (pop && pop.contains(t)) {
      onPopClick(t);
      return;
    }
    var btn = t.closest('[data-ship-worker-cell]');
    if (pop) {
      var same = btn === cell;
      var willRefresh = changed;
      ev.preventDefault();
      ev.stopPropagation();
      close();
      if (btn && !same && !willRefresh) open(btn);
      return;
    }
    if (btn) {
      ev.preventDefault();
      ev.stopPropagation();
      open(btn);
    }
  }, true);

  document.addEventListener('keydown', function (ev) {
    if (!pop) return;
    if (ev.key === 'Escape') {
      ev.stopPropagation();
      close();
    } else if (ev.key === 'Enter' && ev.target && ev.target.classList.contains('foms-ship-names__input')) {
      ev.preventDefault();
      onPopClick(pop.querySelector('[data-ship-act="add"]'));
    }
  }, true);

  window.addEventListener('scroll', function (ev) {
    if (pop && !(ev.target && ev.target.nodeType === 1 && pop.contains(ev.target))) place();
  }, true);
  window.addEventListener('resize', place);

  // 다른 화면으로 바뀌어 칸이 사라지면 판만 치운다(다시 받기 없음 — 이미 새 화면이다).
  document.addEventListener('foms:erp-shell-fragment-swapped', function () {
    if (pop && cell && !document.body.contains(cell)) {
      changed = false;
      close();
    }
  });
})();
