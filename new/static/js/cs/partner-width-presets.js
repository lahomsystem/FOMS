/**
 * 빼는 폭 단추 관리(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §6.2).
 * GET {api}/<협력사> → 단추 줄 · 단가표 제품 이름. 저장 = POST {presets, version}. 협력사를 바꾸면 그 협력사 것을 다시 읽는다.
 */
(function () {
  'use strict';

  var root = document.querySelector('[data-pwp-root]');
  if (!root) return;
  var api = root.getAttribute('data-api');
  var page = root.getAttribute('data-page');
  var orgSelect = root.querySelector('[data-pwp-org]');
  var body = root.querySelector('[data-pwp-rows]');
  var statusEl = root.querySelector('[data-pwp-status]');
  var addBtn = root.querySelector('[data-pwp-add]');
  var saveBtn = root.querySelector('[data-pwp-save]');
  if (!orgSelect || !body || !addBtn || !saveBtn) return; // 협력사 0곳 — 화면에 안내만 있다
  var version = 0;
  var loadedOrg = null; // 마지막으로 성공해서 읽은 협력사 — 저장은 이 협력사로만 보낸다
  var shownOrg = orgSelect.value; // 지금 화면이 가리키는 협력사(불러오는 중 포함)
  var seq = 0;          // 불러오기 번호 — 늦게 온 옛 응답을 버린다
  var dirty = false;    // 저장 안 한 줄이 있는가
  var products = [];

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = String(text);
    return node;
  }

  function status(text) { statusEl.textContent = text || ''; }

  async function call(method, org, payload) {
    var res;
    try {
      res = await fetch(api + '/' + org, {
        method: method, credentials: 'same-origin',
        headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
        body: payload ? JSON.stringify(payload) : undefined });
    } catch (_) {
      return { ok: false, error: '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.' };
    }
    var data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (!data || !data.success) return { ok: false, error: (data && data.error) || '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.' };
    return { ok: true, data: data.data || {} };
  }

  function productSelect(value) {
    var select = el('select', 'foms-pse__input');
    select.setAttribute('data-pwp-product', '');
    select.setAttribute('aria-label', '어느 품목에');
    select.appendChild(new Option('모든 자 단가 품목', ''));
    var known = products.indexOf(value) >= 0;
    products.forEach(function (name) { select.appendChild(new Option(name, name)); });
    if (value && !known) select.appendChild(new Option(value + ' (단가표에 없는 이름)', value));
    select.value = value || '';
    return select;
  }

  function input(attr, value, label, extra) {
    var node = el('input', 'foms-pse__input' + (extra || ''));
    node.type = 'text';
    node.setAttribute(attr, '');
    node.setAttribute('aria-label', label);
    node.value = value;
    return node;
  }

  function addRow(preset) {
    var row = el('tr');
    var name = input('data-pwp-name', preset.name || '', '단추 이름');
    name.maxLength = 20;
    var minus = input('data-pwp-minus', preset.minus || '', '빼는 폭(mm)', ' foms-pse__amount');
    minus.inputMode = 'numeric';
    var drop = el('button', 'foms-ps__btn foms-ps__btn--danger');
    drop.type = 'button';
    drop.title = (preset.name || '이 단추') + ' 지우기';
    drop.setAttribute('aria-label', drop.title);
    drop.appendChild(el('i', 'fas fa-trash-can')).setAttribute('aria-hidden', 'true');
    drop.addEventListener('click', function () { row.remove(); dirty = true; });
    [name, minus, productSelect(preset.product || ''), drop].forEach(function (node, i) {
      row.appendChild(el('td', i === 1 ? 'foms-ps__num' : '')).appendChild(node);
    });
    body.appendChild(row);
  }

  function lock(on) { saveBtn.disabled = on; addBtn.disabled = on; }

  function draw(data) {
    version = data.version;
    dirty = false;
    products = data.product_names || [];
    body.replaceChildren();
    (data.presets || []).forEach(addRow);
    if (!body.children.length) {
      var empty = body.appendChild(el('tr', 'foms-pwp__empty'));
      empty.appendChild(el('td', 'text-muted small', '만든 단추가 없습니다. [단추 더하기]를 눌러 주세요.')).colSpan = 4;
    }
  }

  function collect() {
    return Array.prototype.map.call(body.querySelectorAll('tr:not(.foms-pwp__empty)'), function (row) {
      return { name: row.querySelector('[data-pwp-name]').value,
               minus: row.querySelector('[data-pwp-minus]').value,
               product: row.querySelector('[data-pwp-product]').value };
    });
  }

  async function load() {
    var mine = ++seq;
    var org = orgSelect.value;
    loadedOrg = null;
    lock(true);
    body.replaceChildren();
    dirty = false; // 비우면서 생기는 change 는 고친 것이 아니다
    status('불러오는 중…');
    var res = await call('GET', org);
    if (mine !== seq) return;
    if (!res.ok) { status(res.error + ' 협력사를 다시 고르면 다시 불러옵니다.'); return; }
    loadedOrg = org;
    draw(res.data);
    lock(false);
    status('');
  }

  addBtn.addEventListener('click', function () {
    var empty = body.querySelector('.foms-pwp__empty');
    if (empty) empty.remove();
    addRow({});
    dirty = true;
  });

  body.addEventListener('input', function () { dirty = true; });
  body.addEventListener('change', function () { dirty = true; });

  saveBtn.addEventListener('click', async function () {
    if (!loadedOrg) return;
    var mine = seq;
    var org = loadedOrg;
    lock(true);
    status('저장하는 중…');
    var res = await call('POST', org, { presets: collect(), version: version });
    if (mine !== seq) return; // 저장하는 사이 협력사를 바꿨다 — 새 협력사 불러오기가 화면을 맡는다
    lock(false);
    if (!res.ok) { status(res.error); return; }
    draw(res.data);
    status('✓ 저장했습니다.');
  });

  var pendingOrg = null;
  orgSelect.addEventListener('change', function () {
    var next = orgSelect.value;
    if (dirty && pendingOrg !== next) {
      pendingOrg = next;
      orgSelect.value = shownOrg;
      status('저장 안 한 줄이 있습니다. 저장하거나, 넘어가려면 같은 협력사를 다시 골라 주세요.');
      return;
    }
    pendingOrg = null;
    dirty = false;
    shownOrg = next;
    history.replaceState(null, '', page + '?org=' + encodeURIComponent(next));
    load();
  });

  load();
})();
