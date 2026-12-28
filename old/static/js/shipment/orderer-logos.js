/**
 * 출고 설정 '발주사 로고' 탭 — 발주사 이름 + 로고 그림을 등록한다(도면 마법사가 주문에 맞는 로고를 고른다).
 *
 * 마크업 = templates/shipment/partials/orderer_logos_tab.html, 서버 = foms/api/shipment/orderer_logos.py.
 * 등록 · 이름 바꾸기 · 그림 바꾸기 · 지우기는 누르는 즉시 저장한다(위 '저장' 단추와 따로).
 * 리스너는 탭 뿌리 요소에만 걸어, 셸이 조각을 갈아 끼워도 쌓이지 않는다.
 */
(function () {
  'use strict';

  var root = document.getElementById('orderer-logos-root');
  if (!root) { return; }
  var list = root.querySelector('[data-ol-list]');
  var statusEl = root.querySelector('[data-ol-status]');
  var canEdit = root.getAttribute('data-can-edit') === '1';
  var API = '/api/erp/orderer-logos';

  function say(text, bad) {
    statusEl.textContent = text || '';
    statusEl.classList.toggle('text-danger', !!bad);
    statusEl.classList.toggle('text-muted', !bad);
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text != null) { node.textContent = text; }
    return node;
  }

  async function call(url, options) {
    try {
      var res = await fetch(url, options);
      var data = await res.json();
      if (!res.ok || !data.success) { say(data.error || data.message || '처리하지 못했습니다.', true); return null; }
      return data.data;
    } catch (err) {
      say('네트워크 오류로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.', true);
      return null;
    }
  }

  function send(url, method, form) {
    return call(url, { method: method, body: form || null, headers: { 'X-Requested-With': 'XMLHttpRequest' }, credentials: 'same-origin' });
  }

  function fileButton(label, onPick) {
    var wrap = el('label', 'btn btn-sm btn-outline-secondary mb-0', label);
    var input = el('input');
    input.type = 'file';
    input.accept = '.png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp';
    input.hidden = true;
    input.addEventListener('change', function () {
      if (input.files && input.files[0]) { onPick(input.files[0]); }
      input.value = '';
    });
    wrap.appendChild(input);
    return wrap;
  }

  function renderRow(item) {
    var row = el('li', 'list-group-item d-flex gap-2 align-items-center px-0 orderer-logo-row');
    row.setAttribute('data-ol-id', item.id);
    var img = el('img', 'orderer-logo-thumb');
    img.alt = item.name + ' 로고';
    img.src = item.src;
    row.appendChild(img);
    var name = el('input', 'form-control form-control-sm orderer-logo-name');
    name.type = 'text';
    name.value = item.name;
    name.maxLength = 40;
    name.disabled = !canEdit;
    name.setAttribute('aria-label', '발주사 이름');
    name.addEventListener('change', function () { rename(item, name); });
    row.appendChild(name);
    if (canEdit) {
      row.appendChild(fileButton('그림 바꾸기', function (file) { swapImage(item, file); }));
      var del = el('button', 'btn btn-sm btn-outline-danger', '지우기');
      del.type = 'button';
      del.addEventListener('click', function () { remove(item); });
      row.appendChild(del);
    }
    return row;
  }

  function render(items) {
    list.textContent = '';
    if (!items.length) { list.appendChild(el('li', 'list-group-item text-muted px-0', '등록된 발주사가 없습니다.')); }
    items.forEach(function (item) { list.appendChild(renderRow(item)); });
  }

  async function refresh(data) {
    if (data) { render(data.items || []); return; }
    var loaded = await call(API, { credentials: 'same-origin' });
    if (loaded) { render(loaded.items || []); }
  }

  async function rename(item, input) {
    var form = new FormData();
    form.append('name', input.value);
    var data = await send(API + '/' + encodeURIComponent(item.id), 'POST', form);
    if (data) { say('이름을 바꿨습니다.'); }
    refresh(data);
  }

  async function swapImage(item, file) {
    var form = new FormData();
    form.append('file', file);
    var data = await send(API + '/' + encodeURIComponent(item.id), 'POST', form);
    if (data) { say('그림을 바꿨습니다.'); }
    refresh(data);
  }

  async function remove(item) {
    if (!window.confirm("'" + item.name + "' 로고를 지울까요?")) { return; }
    var data = await send(API + '/' + encodeURIComponent(item.id), 'DELETE');
    if (data) { say('지웠습니다.'); }
    refresh(data);
  }

  function bindAdd() {
    var form = root.querySelector('[data-ol-add]');
    if (!form) { return; }
    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var body = new FormData(form);
      var data = await send(API, 'POST', body);
      if (data) { form.reset(); say('추가했습니다.'); render(data.items || []); }
    });
  }

  bindAdd();
  refresh();
})();
