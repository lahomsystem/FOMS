/**
 * 도면 전달 창 "어느 제품 도면인가요?" — 제품마다 시공일이 다른 주문만(시안 docs/design/mockups/drawing-item-link-mockup.html, 12-24 승인).
 *
 * - 물을 주문인지 · 제품 목록 · 지금 도면의 제품은 #erp-drawing-workbench-config 의 item_link(서버 drawing_item_link.item_link_view).
 *   null 이면 아무것도 안 한다(지금 창 그대로).
 * - 올린 파일 줄(#dw-transfer-preview)을 이 모양으로 그린다. 남는 지금 도면 가운데 제품이 안 정해진 것은 '지금 도면' 칸에 그린다.
 * - 바꾸는 도면의 제품이 하나면 이어받고, 없거나 여럿이면 묻는다. 생산 · 시공 단계는 파일마다 고른 '바꿀 도면'에서 이어받는다.
 * - 인라인 submitTransfer 가 check()(빠진 줄 표시) · links()(보낼 값)를 부른다.
 */
(function () {
  'use strict';

  if (window.FomsItemLink) { return; }   // ERP 셸 조각이 다시 읽어도 한 번만(G4)

  var IMAGE = /\.(jpe?g|png|gif|webp)$/i;
  var chosen = {};     // 줄 열쇠(u:파일 열쇠 · c:도면 key) → 사람이 고른 제품 참조[]
  var opened = {};     // '다른 제품이면 바꾸기'를 누른 줄
  var tried = false;   // [전달하기]를 눌러 봤다 — 빠진 줄을 빨갛게
  var urls = {};       // 올린 파일 열쇠 → 미리 보기 주소
  var drawn = {};      // 칸마다 마지막으로 그린 모양 — 같으면 다시 안 그린다

  function byId(id) { return document.getElementById(id); }
  function cfg() {
    try { return JSON.parse((byId('erp-drawing-workbench-config') || {}).textContent || '{}') || {}; } catch (e) { return {}; }
  }
  function active() { return !!(cfg().item_link && window.FomsFixPicks); }
  function mode() { var el = byId('dw-transfer-mode'); return el ? String(el.value).toUpperCase() : 'APPEND'; }   // 빈 글 = 아직 안 골랐다
  function uploads() {
    var input = byId('dw-transfer-files');
    return mode() === 'KEEP' || !input || !input.files ? [] : Array.prototype.slice.call(input.files);
  }
  function checked(selector) {
    return Array.prototype.map.call(document.querySelectorAll(selector), function (box) { return box.value; });
  }
  /** 생산 · 시공 단계에서 파일마다 고른 '바꿀 도면'(그 밖 단계는 null). */
  function fixPicks() {
    var fix = window.FomsWorkbenchFix;
    return fix && fix.active() ? fix.picked() : null;
  }
  function targets() { return mode() === 'REPLACE' ? checked('#dw-transfer-target-cards .drawing-target-checkbox:checked') : []; }

  /** 보낸 뒤에도 남는 지금 도면. */
  function remain(c) {
    var now = (c.drawing_files || []).filter(function (f) { return f && f.key; });
    var how = mode();
    if (how === 'KEEP') { return now; }
    if (how === 'REPLACE_ALL' || !how) { return []; }
    var sheets = checked('#dw-transfer-pending-cards .dw-pending-checkbox:checked');
    var picks = fixPicks();
    if (!picks && how === 'APPEND' && c.drawing_status === 'RETURNED' && now.length === 1) { return []; }   // 한 장뿐인 수정본 = 그 장을 바꾼다
    var gone = targets().concat(picks || []);
    return now.filter(function (f) { return gone.indexOf(f.key) < 0 && !(f.sheet_id && sheets.indexOf(f.sheet_id) >= 0); });
  }

  /** 바꾸는 도면의 제품 — 하나로 정해지면 그 하나, 아니면 빈 목록(묻는다). */
  function inherited(view, index) {
    var picks = fixPicks();
    var refs = [];
    (picks ? [picks[index]] : targets()).forEach(function (key) {
      (view.files[key] || []).forEach(function (ref) { if (refs.indexOf(ref) < 0) { refs.push(ref); } });
    });
    return refs.length === 1 ? refs : [];
  }

  /** 줄 목록 {id, name, src, refs, auto, up}. */
  function uploadRows(view) {
    var files = uploads();
    return window.FomsFixPicks.fileKeys(files).map(function (key, i) {
      var id = 'u:' + key;
      var base = inherited(view, i);
      if (!urls[key] && IMAGE.test(files[i].name) && window.URL && URL.createObjectURL) { urls[key] = URL.createObjectURL(files[i]); }
      return { id: id, name: files[i].name, src: urls[key] || '', refs: chosen[id] || base, auto: !chosen[id] && base.length === 1 && !opened[id], up: true, index: i };
    });
  }
  function currentRows(c) {
    return remain(c).filter(function (f) { return chosen['c:' + f.key] || !(c.item_link.files[f.key] || []).length; }).map(function (f) {
      var name = f.filename || String(f.key).split('/').pop();
      return { id: 'c:' + f.key, name: name, src: IMAGE.test(name) ? '/api/files/view/' + f.key : '', refs: chosen['c:' + f.key] || [] };
    });
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }

  function button(cls, text, onClick) {
    var btn = el('button', cls, text);
    btn.type = 'button';
    btn.addEventListener('click', onClick);
    return btn;
  }

  function thumb(row) {
    var box = el('span', 'dfx-thumb');
    if (!row.src) {
      box.textContent = (/\.([a-z0-9]+)$/i.exec(row.name) || [0, '파일'])[1].toUpperCase();
      return box;
    }
    var img = el('img');
    img.src = row.src;
    img.alt = row.name;
    box.appendChild(img);
    return box;
  }

  function drawRow(view, row) {
    var missing = tried && !row.refs.length;
    var line = el('div', 'dip-row' + (missing ? ' is-missing' : ''));
    var main = el('div', 'dip-main');
    main.appendChild(el('div', 'dip-name', row.name));
    if (row.auto) {
      var item = view.items.filter(function (it) { return it.ref === row.refs[0]; })[0];
      var ok = el('div', 'dip-ok', '바꾸는 도면과 같은 제품: ' + item.name + ' · 시공 ' + item.day);
      ok.appendChild(button('', '다른 제품이면 바꾸기', function () { opened[row.id] = true; render(); }));
      main.appendChild(ok);
    } else {
      main.appendChild(el('div', 'dip-ask', '어느 제품 도면인가요?'));
      var chips = el('div', 'dfx-pick-chips');
      view.items.forEach(function (it) {
        var on = row.refs.indexOf(it.ref) >= 0;
        var chip = button('dfx-chip dip-chip' + (on ? ' is-on' : ''), it.name, function () {
          chosen[row.id] = on ? row.refs.filter(function (r) { return r !== it.ref; }) : row.refs.concat(it.ref);
          render();
        });
        chip.setAttribute('aria-pressed', String(on));
        chip.appendChild(el('small', '', '시공 ' + it.day));
        chips.appendChild(chip);
      });
      main.appendChild(chips);
      if (missing) { main.appendChild(el('div', 'dfx-error', '제품을 골라 주세요.')); }
    }
    line.appendChild(thumb(row));
    line.appendChild(main);
    if (row.up) {   // data-file-index 는 workbench-transfer-fix.js 도 본다(파일을 빼면 바꿀 도면 줄을 다시 그린다)
      var del = button('btn btn-sm btn-outline-danger', '', function () { window.removeFileFromPreview(del, 'dw-transfer-preview', 'dw-transfer-files'); });
      del.setAttribute('data-file-index', String(row.index));
      del.setAttribute('aria-label', '파일 빼기');
      del.appendChild(el('i', 'fas fa-times'));
      line.appendChild(del);
    }
    return line;
  }

  function fill(name, box, view, rows, force) {
    var shape = JSON.stringify([tried, rows]);
    if (!box || (!force && drawn[name] === shape)) { return; }
    drawn[name] = shape;
    box.textContent = '';
    rows.forEach(function (row) { box.appendChild(drawRow(view, row)); });
  }

  /** 두 칸을 다시 그린다. force = 다른 코드가 파일 칸을 비웠을 때(renderFilePreview)도 꼭 그린다. */
  function render(force) {
    if (!active()) { return false; }
    var c = cfg();
    var ups = uploadRows(c.item_link);
    var now = currentRows(c);
    Object.keys(urls).forEach(function (key) {
      if (mode() !== 'KEEP' && !ups.some(function (row) { return row.id === 'u:' + key; })) { URL.revokeObjectURL(urls[key]); delete urls[key]; }
    });
    if (mode() !== 'KEEP') { fill('up', byId('dw-transfer-preview'), c.item_link, ups, force === true); }   // 기존 유지면 파일 칸이 숨는다
    var wrap = document.querySelector('#dwTransferModal [data-dip-current]');
    if (wrap) {
      fill('now', wrap.querySelector('[data-dip-current-rows]'), c.item_link, now, force === true);
      wrap.hidden = !now.length;
    }
    return true;
  }

  /** 보내기 전 검사 — 빠진 줄이 있으면 빨갛게 하고 그 줄로 옮긴 뒤 false. */
  function check() {
    if (!active()) { return true; }
    tried = true;
    render();
    var c = cfg();
    if (uploadRows(c.item_link).concat(currentRows(c)).every(function (row) { return row.refs.length; })) { return true; }
    var first = document.querySelector('#dwTransferModal .dip-row.is-missing');
    if (first) { first.scrollIntoView({ block: 'center' }); }
    return false;
  }

  /** 보낼 값 {도면 key: [제품 참조]} — 올린 파일은 올라간 뒤의 key 로(실패한 파일이 빠졌으면 이름으로 짝). 안 묻는 주문이면 undefined. */
  function links(created, originals) {
    if (!active()) { return undefined; }
    var c = cfg();
    var rows = uploadRows(c.item_link);
    var orig = Array.prototype.slice.call(originals || []);
    var used = {};
    var out = {};
    (created || []).forEach(function (f, i) {
      var at = created.length === orig.length ? i : orig.findIndex(function (o, j) { return !used[j] && f && o.name === f.filename; });
      if (at < 0 || !f || !rows[at]) { return; }
      used[at] = true;
      out[f.key] = rows[at].refs;
    });
    currentRows(c).forEach(function (row) { out[row.id.slice(2)] = row.refs; });
    return out;
  }

  function soon(e) {
    var path = e.composedPath ? e.composedPath() : [];
    if (path.some(function (n) { return n && n.id === 'dwTransferModal'; })) { window.setTimeout(render, 0); }
  }
  document.addEventListener('click', soon, true);
  document.addEventListener('change', soon, true);
  document.addEventListener('show.bs.modal', function (e) {
    if (!e.target || e.target.id !== 'dwTransferModal' || !active()) { return; }
    chosen = {};
    opened = {};
    tried = false;
    window.setTimeout(function () { render(true); }, 0);   // 방식 · 바꿀 도면 고름이 첫 모습으로 돌아간 뒤
  });

  window.FomsItemLink = { active: active, render: render, check: check, links: links };
})();
