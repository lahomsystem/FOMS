/**
 * 출고 탭 상차지 고르기 — 제품마다 [1][2](PC · 태블릿 · 폰 시트 공용). 마크업 item_load_cells.html · 모양 foms-load-pick.css · 문서 위임 싱글턴.
 * - data-load-mode: "instant"(PC · 태블릿) 누르면 바로 저장 · "staged"(폰 시트) [data-load-save] 에서 바뀐 제품만 저장(안 되면 되돌림).
 * - 저장 = POST /api/erp/shipment/update/<주문> { item_load: {참조: 1|2}, settings_version } + Idempotency-Key. 저장 중 누른 것은 모아 이어 보낸다.
 * - 응답으로 같은 주문 단추 · 칩을 그날 제품(data-load-refs) 기준으로 다시 칠하고 'foms:ship-load-saved' 를 올린다. 요약 숫자는 recount().
 * - 글: 묶음 안 [data-load-msg](폰 시트), 없으면 window.fomsShowToast. 참조 바뀜은 'foms:ship-refs-changed' 로 시공자 칸과 주고받는다.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_LOAD_BOUND) return;
  window.__FOMS_SHIP_LOAD_BOUND = true;

  var ICO = '<i class="ship-load__ico is-s13" aria-hidden="true"></i>';
  var busy = {}, later = {};

  function newKey() {
    return window.crypto && window.crypto.randomUUID ? window.crypto.randomUUID() : 'load-' + Date.now() + '-' + Math.random().toString(16).slice(2);
  }
  function all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function sel(id, extra) { return '[data-order-id="' + String(id).replace(/"/g, '') + '"]' + (extra || ''); }
  function isOn(btn) { return btn.getAttribute('aria-pressed') === 'true'; }

  function modeOf(el) {
    var host = el.closest('[data-load-mode]');
    if (host) return host.getAttribute('data-load-mode') === 'staged' ? 'staged' : 'instant';
    var g = el.closest('[data-load-size]');
    return g && g.getAttribute('data-load-size') === 'phone' ? 'staged' : 'instant';
  }
  function boxOf(el) { return el.closest('[data-load-mode]') || el.closest('[data-order-id]') || document; }

  function toast(text) {
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(text);
    else console.warn('[ship-item-load]', text);
  }
  function say(el, text) {
    var box = el && el.closest('[data-load-mode]'), out = box && box.querySelector('[data-load-msg]');
    if (out) { out.textContent = text || ''; out.hidden = !text; }
    else if (text) toast(text);
  }

  function versionOf(el, id) {
    var host = el.closest('[data-version]') || document.querySelector(sel(id, '[data-version]'));
    return host && host.getAttribute('data-version') ? Number(host.getAttribute('data-version')) : null;
  }

  function chipsHtml(places) {
    return (places || []).map(function (p) {
      return '<span class="ship-load-chip is-f' + p + '" data-load-chip data-load-place="' + p + '" title="' + p + '공장에서 싣기">' + ICO + p + '</span>';
    }).join('');
  }

  function fixRefs(csv, moved) { return (csv || '').split(',').map(function (r) { return moved[r] || r; }).join(','); }

  /** 참조 목록이 들르는 상차지 — 화면은 그날 나가는 제품만 들고 있다(응답 load_places 는 다른 날 제품까지 센 주문 전체 값). */
  function placesOf(refs, map, fallback) {
    var seen = {};
    refs.forEach(function (r) { if (map[r] != null) seen[Number(map[r])] = true; });
    var out = [1, 2].filter(function (p) { return seen[p]; });
    return out.length ? out : fallback;
  }

  /** 응답으로 같은 주문의 단추 · 칩을 다시 칠한다(참조가 uid 로 바뀐 품목은 먼저 고친다). */
  function repaint(id, d) {
    var moved = d.item_refs || {}, map = d.item_load || {}, places = d.load_places || [];
    var allBtn = document.querySelector(sel(id, '[data-load-all]'));
    var dayRefs = allBtn ? fixRefs(allBtn.getAttribute('data-load-refs'), moved).split(',').filter(Boolean) : Object.keys(map);
    places = placesOf(dayRefs, map, places);
    all(sel(id, '[data-load-pick]')).forEach(function (b) {
      var ref = moved[b.getAttribute('data-load-ref')] || b.getAttribute('data-load-ref');
      b.setAttribute('data-load-ref', ref);
      if (map[ref] != null) b.setAttribute('aria-pressed', String(Number(b.getAttribute('data-load-val')) === Number(map[ref])));
      b.removeAttribute('data-load-orig');
    });
    all(sel(id, '[data-load-all]')).forEach(function (b) {
      b.setAttribute('data-load-refs', fixRefs(b.getAttribute('data-load-refs'), moved));
      b.setAttribute('aria-pressed', String(places.indexOf(Number(b.getAttribute('data-load-val'))) >= 0));
    });
    all(sel(id, '[data-load-chips]')).forEach(function (el) { el.innerHTML = chipsHtml(places); });
    all(sel(id)).forEach(function (el) {
      if (d.version != null && el.hasAttribute('data-version')) el.setAttribute('data-version', String(d.version));
      if (el.hasAttribute('data-load-places')) el.setAttribute('data-load-places', places.join(','));
      if (el.hasAttribute('data-load-n')) el.setAttribute('data-load-n', String(dayRefs.length));
    });
    all('[data-load-note]').forEach(function (n) { if (n.closest(sel(id))) n.hidden = true; });
  }

  /** 저장 한 번 — 성공하면 응답 data, 아니면 null(앞 저장 중이면 모아 두고 끝난 뒤 보낸다 — 빨리 두 번 누르면 두 번째가 사라지던 일). */
  function post(id, from, changes) {
    if (busy[id]) {
      var q = later[id] = later[id] || { changes: {} };
      Object.keys(changes).forEach(function (k) { q.changes[k] = changes[k]; });
      q.from = from; return Promise.resolve(null);
    }
    var body = { item_load: changes }, v = versionOf(from, id);
    if (v != null) body.settings_version = v;
    busy[id] = true;
    all(sel(id, '[data-load-pick]') + ', ' + sel(id, '[data-load-all]')).forEach(function (b) { b.classList.add('is-busy'); });
    say(from, '');
    return fetch('/api/erp/shipment/update/' + encodeURIComponent(id), {
      method: 'POST', credentials: 'same-origin', body: JSON.stringify(body),
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey() }
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) { return { status: res.status, data: data || {} }; });
    }).then(function (r) {
      if (r.status === 409) { say(from, '다른 사람이 먼저 바꿨어요. 새로 고친 뒤 다시 골라 주세요.'); return null; }
      if (r.status === 403) { say(from, '상차지를 바꿀 권한이 없어요.'); return null; }
      if (!r.data.success) { say(from, '저장하지 못했어요. ' + (r.data.message || '잠시 뒤 다시 해 주세요.')); return null; }
      var d = r.data.data || {};
      repaint(id, d);
      if (d.item_refs && Object.keys(d.item_refs).length) document.dispatchEvent(new CustomEvent('foms:ship-refs-changed', { detail: { orderId: id, refs: d.item_refs } }));
      document.dispatchEvent(new CustomEvent('foms:ship-load-saved', { detail: { orderId: id, data: d } }));
      return d;
    }).catch(function (err) {
      console.error('[ship-item-load] 저장 실패:', err);
      say(from, '연결이 끊겨 저장하지 못했어요. 연결을 확인하고 다시 눌러 주세요.');
      return null;
    }).then(function (d) {
      busy[id] = false;
      all(sel(id, '.is-busy')).forEach(function (b) { b.classList.remove('is-busy'); });
      var q = later[id]; delete later[id];
      if (q && d) post(id, q.from, q.changes);
      return d;
    });
  }

  /** 폰 시트 — 처음 바꾸기 전 값을 제품의 두 단추 모두에 적어 둔다(켜진 쪽이 바뀌어도 저장 때 달라진 품목만 보낸다). */
  function remember(box) {
    all('[data-load-pick][aria-pressed="true"]', box).forEach(function (b) {
      if (b.hasAttribute('data-load-orig')) return;
      var ref = b.getAttribute('data-load-ref'), v = b.getAttribute('data-load-val');
      all('[data-load-pick]', box).forEach(function (o) { if (o.getAttribute('data-load-ref') === ref) o.setAttribute('data-load-orig', v); });
    });
  }
  /** 저장이 안 되면 단추를 처음 값으로 되돌린다. */
  function revert(box) {
    all('[data-load-pick][data-load-orig]', box).forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-load-orig') === b.getAttribute('data-load-val')));
    });
    stagedSync(box);
  }
  function stagedSet(box, ref, val) {
    all('[data-load-pick]', box).forEach(function (b) {
      if (b.getAttribute('data-load-ref') === ref) b.setAttribute('aria-pressed', String(Number(b.getAttribute('data-load-val')) === val));
    });
  }
  function stagedSync(box) {
    var seen = {}, dirty = false;
    all('[data-load-pick][aria-pressed="true"]', box).forEach(function (b) {
      seen[b.getAttribute('data-load-val')] = true;
      if (b.getAttribute('data-load-orig') !== b.getAttribute('data-load-val')) dirty = true;
    });
    all('[data-load-all]', box).forEach(function (b) { b.setAttribute('aria-pressed', String(!!seen[b.getAttribute('data-load-val')])); });
    all('[data-load-note]', box).forEach(function (n) { n.hidden = !dirty; });
    all('[data-load-sum]', box).forEach(function (n) {
      n.textContent = seen[1] && seen[2] ? '두 곳 들러요' : (seen[1] ? '1공장 한 곳' : (seen[2] ? '2공장 한 곳' : ''));
    });
  }

  function onPick(btn) {
    var id = btn.getAttribute('data-order-id'), ref = btn.getAttribute('data-load-ref'), val = Number(btn.getAttribute('data-load-val'));
    if (isOn(btn)) return;
    if (modeOf(btn) === 'staged') {
      var box = boxOf(btn);
      remember(box);
      stagedSet(box, ref, val);
      stagedSync(box);
      return;
    }
    var ch = {}; ch[ref] = val;
    post(id, btn, ch);
  }

  function onAll(btn) {
    var id = btn.getAttribute('data-order-id'), val = Number(btn.getAttribute('data-load-val'));
    var refs = (btn.getAttribute('data-load-refs') || '').split(',').filter(Boolean);
    if (!refs.length) return;
    if (modeOf(btn) === 'staged') {
      var box = boxOf(btn);
      remember(box);
      refs.forEach(function (r) { stagedSet(box, r, val); });
      stagedSync(box);
      return;
    }
    var ch = {};
    refs.forEach(function (r) {
      var cur = document.querySelector(sel(id, '[data-load-pick][data-load-ref="' + r + '"][aria-pressed="true"]'));
      if (!cur || Number(cur.getAttribute('data-load-val')) !== val) ch[r] = val;
    });
    if (!Object.keys(ch).length) return;
    post(id, btn, ch);
  }

  function onSave(btn) {
    var box = boxOf(btn), id = btn.getAttribute('data-order-id') || (box.getAttribute && box.getAttribute('data-order-id'));
    var ch = {};
    all('[data-load-pick][aria-pressed="true"]', box).forEach(function (b) {
      if (b.hasAttribute('data-load-orig') && b.getAttribute('data-load-orig') !== b.getAttribute('data-load-val')) {
        ch[b.getAttribute('data-load-ref')] = Number(b.getAttribute('data-load-val'));
      }
    });
    if (!id || busy[id]) return;
    if (!Object.keys(ch).length) { closeSheet(box); return; }
    post(id, btn, ch).then(function (d) {
      if (!d) { revert(box); return; }
      toast('상차지를 바꿨어요');
      closeSheet(box);
    });
  }
  /** 폰 시트 닫기 — 시트의 [닫기]를 눌러 phone-ship-sheet.js 가 하는 대로(포커스 · 잠금까지) 닫는다. */
  function closeSheet(box) {
    var sheet = box.closest && box.closest('.ship-ph-sheet'), x = sheet && sheet.querySelector('[data-ship-ph-close]');
    if (x) x.click();
  }

  /** 화면에 있는 주문 줄(data-load-places)을 집마다 한 번씩 센다. 줄 자료가 없는 주문(AS · 제품 없음)은 뺀다. */
  function countRows(rows) {
    var seen = {}, s = { homes: 0, items: 0, one: 0, two: 0, both: 0 };
    rows.forEach(function (el) {
      var id = el.getAttribute('data-order-id'), p = (el.getAttribute('data-load-places') || '').split(',').filter(Boolean).map(Number);
      if (!p.length || seen[id]) return;
      seen[id] = true;
      s.homes += 1;
      s.items += Number(el.getAttribute('data-load-n')) || 0;
      if (p.indexOf(1) >= 0) s.one += 1;
      if (p.indexOf(2) >= 0) s.two += 1;
      if (p.length > 1) s.both += 1;
    });
    return s;
  }

  /** 저장 뒤 요약 줄 숫자 다시 세기 — PC 상차 요약 · 폰 하루 요약. (태블릿 표에는 요약 줄이 없다.) */
  function recount() {
    var pc = document.querySelector('[data-load-summary]');
    if (pc) {
      var s = countRows(all('tr.shipment-row[data-load-places]'));
      all('[data-ls]', pc).forEach(function (n) { n.textContent = String(s[n.getAttribute('data-ls')] || 0); });
    }
    var ph = document.querySelector('[data-ship-day-load]');
    if (ph) {
      var c = countRows(all('.ship-ph-row__ld[data-load-places]')), html = '상차';
      if (c.one) html += ' ' + chipsHtml([1]) + ' <b>' + c.one + '건</b>';
      if (c.one && c.two) html += '<i aria-hidden="true">·</i>';
      if (c.two) html += ' ' + chipsHtml([2]) + ' <b>' + c.two + '건</b>';
      if (c.both) html += '<i aria-hidden="true">·</i><span class="ship-ph-sum__mix"><span class="ship-ph-sum__dot" aria-hidden="true"></span>두 곳 <b>' + c.both + '</b></span>';
      ph.innerHTML = html;
    }
  }
  document.addEventListener('foms:ship-refs-changed', function (e) {
    var id = e.detail && e.detail.orderId, moved = (e.detail && e.detail.refs) || {};
    if (id == null) return;
    all(sel(id, '[data-load-pick]')).forEach(function (b) { b.setAttribute('data-load-ref', fixRefs(b.getAttribute('data-load-ref'), moved)); });
    all(sel(id, '[data-load-all]')).forEach(function (b) { b.setAttribute('data-load-refs', fixRefs(b.getAttribute('data-load-refs'), moved)); });
  });
  document.addEventListener('foms:ship-load-saved', function (e) { if (e.detail && e.detail.data) recount(); });

  /* 태블릿 제품명 단추(button[data-ship-expand]) — 누르면 시공자 칸과 같은 펼침(ship-item-workers.js expand), 펼친 뒤 제품명 칸 전체가
     다시 누르는 단추가 되어(줄 누름이 시트를 여는 것을 피하려고 <button>) 한 번 더 누르면 접는다(close(false) 가 처음 HTML 을 되돌린다). */
  function personOf(row) {
    var wrap = row.closest('[data-ship-people]'), list = [];
    try { list = JSON.parse((wrap && wrap.getAttribute('data-ship-people')) || '[]') || []; } catch (err) { list = []; }
    return function (name) {
      var key = String(name).trim();
      for (var i = 0; i < list.length; i++) if (String(list[i].name).trim() === key) return list[i];
      return { name: key, color_index: 0 };
    };
  }
  function collapse() { if (window.FomsShipItems) window.FomsShipItems.close(false); }
  function onExpand(btn) {
    var I = window.FomsShipItems, tr = btn.closest('tr'), cell = tr && tr.querySelector('td[data-items] [data-ship-worker-cell]');
    if (!I || !tr || !cell) return;
    collapse();
    I.expand(cell, { person: personOf(tr) });
    if (!tr.classList.contains('is-items')) return;
    var prod = tr.querySelector('.foms-tablet-shipgrid__product'), back = prod && document.createElement('button');
    if (!prod) return;
    back.type = 'button';
    back.className = 'foms-tablet-shipgrid__pname is-open';
    back.setAttribute('data-ship-collapse', '');
    back.setAttribute('aria-expanded', 'true');
    back.setAttribute('aria-label', '제품 줄 접기');
    while (prod.firstChild) back.appendChild(prod.firstChild);
    prod.appendChild(back);
  }

  document.addEventListener('click', function (e) {
    var x = e.target && e.target.closest ? e.target.closest('[data-ship-expand], [data-ship-collapse]') : null;
    if (x) {
      if (x.hasAttribute('data-ship-expand')) onExpand(x); else collapse();
      return;
    }
    var t = e.target && e.target.closest ? e.target.closest('[data-load-pick], [data-load-all], [data-load-save]') : null;
    if (!t) return;
    if (t.hasAttribute('data-load-pick')) onPick(t);
    else if (t.hasAttribute('data-load-all')) onAll(t);
    else onSave(t);
  });
})();
