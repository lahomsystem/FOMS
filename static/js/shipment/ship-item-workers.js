/**
 * 출고 시공자 칸 이름판 — 품목마다 시공자 고르기 (설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §8.2 · §8.3,
 * 목업 docs/design/mockups/shipment-item-installer-c-rows.html ② · ③).
 * 이름판 본체(tablet-ship-assign.js — PC · 태블릿 공용)가 JS 300줄 래칫에 걸려 품목 일 · 판 자리 잡기를 여기로 뗐다.
 * 자료 = 품목 줄 칸을 감싼 칸(td)의 data-items([[참조, 제품 이름, 자수, [이름…]], …] — 그날 품목만, §2.3-6) · data-order-id ·
 * data-version. 품목 단추는 data-item-index(그 목록의 자리) · data-workers(그 품목 이름)만 싣는다
 * (templates/shipment/partials/item_worker_cells.html 과 같은 모양을 여기서도 그린다).
 * - 판 맨 위 체크 목록: 첫 품목 칸 = 첫 품목 + 비어 있거나 첫 칸과 같던 품목 미리 체크(답 6), 둘째부터 = 누른 품목만(§2.3-1).
 *   다섯 줄을 넘으면 목록 안에서만 굴린다(§2.3-5 — CSS max-height).
 * - 이름을 누르면 체크한 품목 모두가 같은 목록(누른 칸 목록에서 그 이름을 넣거나 뺀 것) — 요청 한 번(item_workers).
 *   바로 위 품목과 같아 합쳐 보이던 칸은 처음 누른 이름으로 바꾼다(§2.3-2 — 같이 가려면 한 명 더).
 * - 외주 · 협력사 이름을 고르면 그 품목의 우리 시공자가 빠지고, 우리 시공자를 고르면 외주 · 협력사 이름이 빠진다(§2.3-8 · 승인 때 답).
 * - 체크를 더하면 그 품목에도 누른 칸 이름이 바로 들어가고, 빼면 그 품목 이름은 그대로(§2.3-3). 하나는 남긴다.
 * - 태블릿 접힌 줄(품목 여럿 · 같은 사람)은 누르면 그 자리에서 품목 줄로 펼치고, 바뀐 것 없이 닫으면 다시 접는다(§8.3).
 * 저장 · 409 · 오류 글은 본체(ctx.post)가 한다. 실리는 곳 = js_chains/shipment-entry.html(본체 앞). 문서 위임 없음(본체가 부른다).
 */
(function () {
  'use strict';
  if (window.FomsShipItems) return;

  var KIND = { partner: '협력사 시공', outsource: '외주 시공' }; // 서버 KIND_LABELS 와 같은 글
  var MAX = 10;
  var S = null; // 열린 판 { pop, cell, td, items, i, checked, replace, ctx }
  var folded = null; // 태블릿에서 펼친 접힌 줄 { tr, keep: [[칸, 처음 HTML], …] }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function parse(text) { try { var v = JSON.parse(text || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } }
  function fmt(n) { return (Math.round((Number(n) || 0) * 10) / 10).toFixed(1); }
  function keyOf(list) { return list.map(function (n) { return String(n).trim().toLowerCase(); }).sort().join('|'); }
  function sameSet(a, b) { return keyOf(a) === keyOf(b); }
  function holder(btn) { return btn && btn.closest ? btn.closest('[data-items]') : null; }
  function btns(td) { return td ? Array.prototype.slice.call(td.querySelectorAll('[data-item-index]')) : []; }
  function itemsOf(td) {
    return parse(td.getAttribute('data-items')).map(function (x) {
      return { ref: String(x[0] || ''), name: String(x[1] || ''), units: Number(x[2]) || 0, who: Array.isArray(x[3]) ? x[3].slice() : [] };
    });
  }
  function isSep(name, people) {
    return (people || []).some(function (p) { return String(p.name).trim() === name && !!p.sep; });
  }
  function ordered(names, people) { return window.FomsShipAssignSep ? window.FomsShipAssignSep.order(names, people) : names; }
  // §2.3-8 — 외주 · 협력사 이름을 넣으면 우리 시공자를 빼고, 우리 시공자를 넣으면 외주 · 협력사 이름을 뺀다(외주끼리 · 우리끼리는 같이 간다).
  function mix(list, name, people) {
    var sep = isSep(name, people);
    return list.filter(function (n) { return isSep(n, people) === sep; }).concat([name]);
  }

  // 미리 체크(답 6 · §2.3-1) — 첫 품목 칸 = 첫 품목 + 비어 있거나 첫 칸과 같던 품목, 둘째부터 = 누른 품목만.
  function prechecked(items, i) {
    var out = [i];
    if (i === 0) items.forEach(function (x, k) { if (k > 0 && (!x.who.length || sameSet(x.who, items[0].who))) out.push(k); });
    return out;
  }
  // 바로 위 품목과 사람이 같아 합쳐 보이던 아래 품목 칸인가 — 처음 누른 이름은 그 이름으로 바꾼다(§2.3-2).
  function merged(items, i) { return i > 0 && items[i].who.length > 0 && sameSet(items[i].who, items[i - 1].who); }
  // 이름을 눌렀을 때 체크한 품목이 받을 목록 — 누른 칸 목록에서 그 이름을 빼거나(이미 있음) 바꾸거나(합쳐 보이던 칸) 넣는다.
  function nextList(cur, name, replace, people) {
    if (name == null) return [];
    if (cur.indexOf(name) >= 0) return cur.filter(function (n) { return n !== name; });
    return replace ? [name] : mix(cur, name, people);
  }
  // 체크를 더할 때 그 품목에 바로 넣을 목록(§2.3-3 "더하면 넣고") — 누른 칸이 체크돼 있고 이름이 있을 때만, 아니면 null.
  function onAdd(st, k) {
    var cur = st.items[st.i].who;
    return !st.replace && cur.length && st.checked.indexOf(st.i) >= 0 && !sameSet(st.items[k].who, cur) ? cur.slice() : null;
  }

  /** 품목 칸 단추인가(감싼 칸에 품목 자료가 있다). */
  function on(btn) { return !!(btn && holder(btn) && btn.hasAttribute('data-item-index')); }

  /** 칸 하나짜리 이름 더하기 — AS 줄은 지금처럼 그냥 더하고, 시공 줄은 §2.3-8 규칙(품목 하나인 주문도 같은 규칙). */
  function join(names, name, people, cell) {
    return cell && cell.getAttribute('data-is-as') === '1' ? names.concat([name]) : mix(names, name, people);
  }

  // 품목 단추 속 — item_worker_cells.html iw_inner 와 같은 모양(이름 두 명까지 · 외주 종류 배지 · 위 품목과 같으면 이어진 칸 글).
  function inner(x, prev, ctx, tab) {
    var cont = !!prev && sameSet(x.who, prev.who);
    var html = x.who.length ? '<span class="ship-iw__blob">' : (cont ? '' : '<span class="foms-tablet-shipgrid__add">＋ 시공자</span>');
    x.who.slice(0, 2).forEach(function (n, k) {
      var p = ctx.person(n), more = k === 1 && x.who.length > 2 ? ' 외 ' + (x.who.length - 2) : '';
      html += '<span class="foms-tablet-shipgrid__who" data-ship-color="' + esc(p.color_index) + '"><span class="ship-iw__n">' + esc(n + more) +
        '</span>' + (KIND[p.sep] ? '<span class="ship-sep-kb" data-sep-kind="' + esc(p.sep) + '">' + KIND[p.sep] + '</span>' : '') + '</span>';
    });
    if (x.who.length) html += '</span>';
    return html + (cont ? '<span class="ship-iw__same">' + (tab ? '위와 같음 · 이 품목만 바꾸기' : '이 품목만 바꾸기') + '</span>' : '');
  }
  function paintBtn(b, items, k, ctx, tab) {
    var x = items[k], prev = k > 0 ? items[k - 1] : null, next = items[k + 1];
    b.setAttribute('data-workers', JSON.stringify(x.who));
    b.classList.toggle('is-cont', !!prev && sameSet(x.who, prev.who));
    b.classList.toggle('is-run', !!next && sameSet(x.who, next.who));
    b.classList.toggle('is-empty', !x.who.length);
    b.setAttribute('aria-label', x.name + ' 시공자' + (x.who.length ? ' — 지금 ' + x.who.join(', ') : ' — 비어 있음'));
    b.innerHTML = inner(x, prev, ctx, tab);
  }
  // 같은 주문의 품목 칸(PC 표 · 태블릿 표 둘 다 문서에 있다)의 자료와 단추를 다시 그린다.
  function paint(id, items, ctx) {
    var json = JSON.stringify(items.map(function (x) { return [x.ref, x.name, x.units, x.who]; }));
    document.querySelectorAll('[data-items][data-order-id="' + id + '"]').forEach(function (td) {
      td.setAttribute('data-items', json);
      var tab = !!td.closest('.foms-tablet-shipgrid-wrap');
      btns(td).forEach(function (b) { paintBtn(b, items, Number(b.getAttribute('data-item-index')), ctx, tab); });
    });
  }

  /**
   * 태블릿 접힌 줄이면 그 자리에서 제품 · 규격 · 시공자 칸을 품목 줄로 펼치고 첫 품목 단추를 돌려준다(아니면 받은 단추 그대로).
   * @param {HTMLElement} btn 누른 시공자 칸 단추
   * @param {Object} ctx 본체 갈고리(person)
   * @returns {HTMLElement}
   */
  function expand(btn, ctx) {
    var td = holder(btn);
    if (!td || on(btn) || !td.closest('.foms-tablet-shipgrid-wrap')) return btn;
    var tr = td.closest('tr'), items = itemsOf(td);
    var prod = tr && tr.querySelector('.foms-tablet-shipgrid__product'), spec = tr && tr.querySelector('.foms-tablet-shipgrid__spec');
    if (items.length < 2 || !prod || !spec) return btn;
    folded = { tr: tr, keep: [[prod, prod.innerHTML], [spec, spec.innerHTML], [td, td.innerHTML]] };
    var split = Array.prototype.map.call(prod.querySelectorAll('.spl-b, .spl-note'), function (m) { return m.outerHTML; }).join(''); // 분할시공 배지와 다른 차수 한 줄
    prod.innerHTML = items.map(function (x) { return '<div class="ship-iw-line">' + esc(x.name) + '</div>'; }).join('') + (split && '<div class="spl-cell">' + split + '</div>');
    spec.innerHTML = items.map(function (x) { return '<div class="ship-iw-line">' + (x.units ? fmt(x.units) : '-') + '</div>'; }).join('');
    td.innerHTML = '<div class="ship-iw">' + items.map(function (x, k) {
      return '<button type="button" class="ship-iw__btn" data-ship-worker-cell data-item-index="' + k + '"></button>';
    }).join('') + '</div>';
    btns(td).forEach(function (b, k) { paintBtn(b, items, k, ctx, true); });
    tr.classList.add('is-items');
    return btns(td)[0];
  }

  // 체크 목록 · 안내 글 · 표에서 체크한 품목 칸 테두리(목업에 없는 설계서 §8.2 제안)를 다시 그린다.
  function draw() {
    var units = 0, box = S.pop.querySelector('.ship-iw-chks');
    box.innerHTML = S.items.map(function (x, k) {
      var c = S.checked.indexOf(k) >= 0;
      if (c) units += x.units;
      return '<button type="button" class="ship-iw-chk" role="checkbox" aria-checked="' + c + '" data-iw-chk="' + k + '">' +
        '<span class="ship-iw-chk__box" aria-hidden="true">' + (c ? '✓' : '') + '</span><span class="ship-iw-chk__p">' + esc(x.name) +
        '</span><b class="ship-iw-chk__w">' + fmt(x.units) + '자</b><span class="ship-iw-chk__who">' +
        esc(x.who.length ? x.who.join(', ') : '미정') + '</span></button>';
    }).join('');
    var all = S.checked.length === S.items.length, hint = S.pop.querySelector('.foms-ship-names__hint');
    hint.textContent = (all ? '품목 ' + S.items.length + '개 모두' : '품목 ' + S.checked.length + '개') + ' · ' + fmt(units) + '자에 넣어요';
    hint.classList.toggle('is-item', !all);
    btns(S.td).forEach(function (b) { b.classList.toggle('is-picked', S.checked.indexOf(Number(b.getAttribute('data-item-index'))) >= 0); });
  }

  /**
   * 판을 열 때 — 품목 칸이면 체크 목록을 판 맨 위(이름 판 앞)에 넣는다. 품목 하나인 칸 · AS 줄은 아무것도 안 한다.
   * @param {HTMLElement} pop 열린 이름판
   * @param {HTMLElement} cell 판을 연 칸 단추
   * @param {Object} ctx 본체 갈고리 { post, msg, grid, person, people }
   */
  function open(pop, cell, ctx) {
    S = null;
    if (!on(cell)) return;
    var td = holder(cell), items = itemsOf(td), i = Number(cell.getAttribute('data-item-index')) || 0;
    if (items.length < 2 || !items[i]) return;
    S = { pop: pop, cell: cell, td: td, items: items, i: i, checked: prechecked(items, i), ctx: ctx, replace: merged(items, i) };
    var box = document.createElement('div');
    box.className = 'ship-iw-chks';
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', '넣을 품목');
    var grid = pop.querySelector('.foms-ship-names__grid');
    grid.parentNode.insertBefore(box, grid);
    draw();
  }

  // 체크한 품목(targets)을 같은 목록(next)으로 — 요청 한 번. 되면 서버 값으로 품목 자료 · 사람 숫자 · 표 칸을 고친다.
  function send(targets, next) {
    var mine = S, body = { item_workers: {} }, before = S.items.map(function (x) { return x.who.slice(); });
    targets.forEach(function (k) { body.item_workers[S.items[k].ref] = next; });
    S.ctx.post(S.cell, body).then(function (d) {
      if (!d || S !== mine) return;
      S.replace = false;
      var got = d.item_workers || {};
      S.items.forEach(function (x, k) {
        if (Array.isArray(got[x.ref])) x.who = got[x.ref].slice();
        else if (targets.indexOf(k) >= 0) x.who = next.slice();
      });
      tally(before, -1);
      tally(S.items.map(function (x) { return x.who; }), 1);
      paint((S.td.closest('[data-order-id]') || S.td).getAttribute('data-order-id'), S.items, S.ctx);
      S.ctx.grid();
      draw();
    });
  }
  // 이름판 사람 숫자 — 사람마다 그 주문 1건(답 8), 자수 = 품목마다 (품목 자수 ÷ 그 품목 우리 시공자 수)의 합(답 2 · 3).
  function tally(lists, sign) {
    var seen = {};
    lists.forEach(function (who, k) {
      var ours = who.filter(function (n) { return !S.ctx.person(n).sep; });
      who.forEach(function (n) {
        var p = S.ctx.person(n);
        if (!seen[n]) { seen[n] = true; p.count = Math.max(0, p.count + sign); }
        if (ours.indexOf(n) >= 0) p.units = Math.max(0, p.units + sign * S.items[k].units / ours.length);
        p.over = p.capacity != null && p.units > p.capacity;
      });
    });
  }

  /** 이름을 눌렀을 때(null = [비우기]) — 체크한 품목 모두에 같은 목록. */
  function pick(name) {
    if (!S) return;
    var people = S.ctx.people(), next = nextList(S.items[S.i].who, name, S.replace, people);
    if (next.length > MAX) return S.ctx.msg('한 품목에 ' + MAX + '명까지 넣을 수 있어요');
    send(S.checked.slice(), ordered(next, people));
  }

  /** 체크 목록 줄을 눌렀을 때 — 더하면 누른 칸 이름이 바로 들어가고(§2.3-3), 빼면 그 품목 이름은 그대로. */
  function check(k) {
    if (!S || !S.items[k]) return;
    S.ctx.msg('');
    var at = S.checked.indexOf(k);
    if (at >= 0) {
      if (S.checked.length === 1) return S.ctx.msg('품목을 하나는 골라야 해요.');
      S.checked.splice(at, 1);
      return draw();
    }
    S.checked.push(k);
    S.checked.sort(function (a, b) { return a - b; });
    draw();
    var names = onAdd(S, k);
    if (names) send([k], names);
  }

  /** 판을 닫을 때 — 표 칸 테두리를 지우고, 바뀐 것 없이 닫은 태블릿 펼침은 다시 접는다(바뀌었으면 본체가 그날 화면을 다시 받는다). */
  function close(changed) {
    if (S) btns(S.td).forEach(function (b) { b.classList.remove('is-picked'); });
    S = null;
    if (folded && !changed && folded.tr.isConnected) {
      folded.keep.forEach(function (pair) { pair[0].innerHTML = pair[1]; });
      folded.tr.classList.remove('is-items');
    }
    folded = null;
  }

  /** 같은 주문의 시공자 칸 참조를 고친다(idx:n → uid) — 품목 단추 · 감싼 칸 자료 · 열린 판. */
  function fixRefs(id, moved) {
    document.querySelectorAll('[data-order-id="' + id + '"]').forEach(function (el) {
      var ref = el.getAttribute('data-item-ref');
      if (ref && moved[ref]) el.setAttribute('data-item-ref', moved[ref]);
      if (el.hasAttribute('data-items')) {
        el.setAttribute('data-items', JSON.stringify(parse(el.getAttribute('data-items')).map(function (x) {
          if (moved[x[0]]) x[0] = moved[x[0]];
          return x;
        })));
      }
    });
    if (S) S.items.forEach(function (x) { if (moved[x.ref]) x.ref = moved[x.ref]; });
  }
  // 상차지 저장(ship-item-load.js)이 참조를 바꿨다고 알리면 같은 주문 칸 참조를 따라 고친다.
  if (document.addEventListener) { // node 규칙 시험의 가짜 document 에는 없다
    document.addEventListener('foms:ship-refs-changed', function (e) { if (e.detail && e.detail.orderId != null) fixRefs(e.detail.orderId, e.detail.refs || {}); });
  }

  /**
   * 저장 뒤 — 같은 주문 칸 모두(PC 표 · 태블릿 표)의 판 번호를 응답 값으로 맞추고(안 하면 다음 저장이 409), uid 를 새로 단 옛 품목의
   * 참조(idx:n → uid, 응답 item_refs)를 고친 뒤 'foms:ship-refs-changed' 로 상차 단추에도 알린다.
   * @param {HTMLElement} btn 저장한 칸 단추
   * @param {Object} d 응답 data
   */
  function synced(btn, d) {
    var id = (btn.closest('[data-order-id]') || btn).getAttribute('data-order-id'), moved = d.item_refs || {};
    document.querySelectorAll('[data-order-id="' + id + '"][data-version]:not([data-names-old])').forEach(function (el) { if (d.version != null) el.setAttribute('data-version', String(d.version)); });
    fixRefs(id, moved);
    if (Object.keys(moved).length) document.dispatchEvent(new CustomEvent('foms:ship-refs-changed', { detail: { orderId: id, refs: moved } }));
  }

  // 화면 크기(--foms-ui-zoom)가 붙으면 rect · scroll · innerWidth 는 보이는 px, style 은 배율 전 px 다.
  function uiZoom() {
    var z = typeof window.fomsUiZoom === 'function' ? Number(window.fomsUiZoom()) : 1;
    return z > 0 ? z : 1;
  }
  /** 칸 왼쪽에 판을 둔다. 자리가 모자라면 오른쪽, 위아래는 화면 안으로 당긴다(본체에서 옮겼다). */
  function place(pop, cell) {
    if (pop.classList.contains('is-sheet')) return; // 폰 시트는 CSS 가 아래에 붙인다
    var z = uiZoom(), r = cell.getBoundingClientRect();
    var w = pop.offsetWidth * z, h = pop.offsetHeight * z;
    var left = r.left - w - 12;
    if (left < 8) left = Math.min(r.right + 12, window.innerWidth - w - 8);
    left = Math.max(8, left);
    var top = Math.max(8, Math.min(r.top - 24, window.innerHeight - h - 8));
    pop.style.left = ((window.scrollX + left) / z) + 'px';
    pop.style.top = ((window.scrollY + top) / z) + 'px';
  }

  window.FomsShipItems = {
    on: on, join: join, expand: expand, open: open, pick: pick, check: check, close: close, synced: synced, place: place,
    // 고르기 규칙(순수 함수 — node 시험이 부른다)
    rules: { prechecked: prechecked, merged: merged, nextList: nextList, onAdd: onAdd, mix: mix }
  };
})();
