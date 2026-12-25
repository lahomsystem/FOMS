/** 시공자 이름 줄을 그리고 저장한다. */
import { findInOrderScopes, orderIdOf } from './orders';
import { saveOrderFieldDirect } from './save-field';
import { showFeedback } from './state';

let asConstructionWorkerOptions = [];
let asConstructionWorkerOptionsLoaded = false;

function normalizeAsConstructionWorkers(value) {
  const rawValues = Array.isArray(value)
    ? value
    : String(value || '').replace(/\n/g, ',').split(',');
  const workers = [];
  rawValues.forEach((item) => {
    const rawName = item && typeof item === 'object'
      ? (item.name || item.text || item.value || '')
      : item;
    const name = String(rawName || '').trim();
    if (name && !workers.includes(name)) workers.push(name);
  });
  return workers;
}

export function formatAsConstructionWorkers(value) {
  return normalizeAsConstructionWorkers(value).join(', ');
}

function constructionWorkersEqual(left, right) {
  const a = normalizeAsConstructionWorkers(left);
  const b = normalizeAsConstructionWorkers(right);
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

function escapeAsConstructionWorkerHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function getConstructionWorkerList(node) {
  return node ? node.closest('.as-construction-worker-list') : null;
}

function getConstructionWorkerListsForOrder(orderId) {
  if (!orderId) return [];
  return findInOrderScopes(orderId, '.as-construction-worker-list');
}

function getConstructionWorkerRows(list) {
  return list ? Array.from(list.querySelectorAll('.as-construction-worker-row')) : [];
}

export function syncConstructionWorkerRowState(row) {
  if (!row) return '';
  const input = row.querySelector('.as-construction-worker-input');
  const view = row.querySelector('.as-construction-worker-view');
  const value = formatAsConstructionWorkers(input ? input.value : '');
  if (view) view.textContent = value;
  if (input) input.value = value;
  row.classList.toggle('has-value', !!value);
  row.classList.toggle('editing', !value);
  return value;
}

function getConstructionWorkerValuesFromList(list) {
  return normalizeAsConstructionWorkers(
    getConstructionWorkerRows(list).map((row) => {
      const input = row.querySelector('.as-construction-worker-input');
      const view = row.querySelector('.as-construction-worker-view');
      return input ? input.value : (view ? view.textContent : '');
    })
  );
}

export function buildAsConstructionWorkerRow(list, value, editing = false) {
  const orderId = orderIdOf(list);
  const datalistId = list && list.dataset ? (list.dataset.datalistId || '') : '';
  const placeholder = list && list.dataset ? (list.dataset.placeholder || '시공자') : '시공자';
  const normalizedValue = formatAsConstructionWorkers(value);
  const escapedValue = escapeAsConstructionWorkerHtml(normalizedValue);
  const li = document.createElement('li');
  li.className = 'as-construction-worker-row' + (normalizedValue && !editing ? ' has-value' : ' editing');
  li.innerHTML =
    '<span class="as-construction-worker-view">' + escapedValue + '</span>' +
    '<div class="as-construction-worker-edit">' +
    '<input type="text" class="form-control form-control-sm as-construction-worker-input"' +
    ' data-order-id="' + escapeAsConstructionWorkerHtml(orderId) + '"' +
    ' data-field="construction_workers"' +
    ' value="' + escapedValue + '"' +
    ' placeholder="' + escapeAsConstructionWorkerHtml(placeholder) + '"' +
    (datalistId ? ' list="' + escapeAsConstructionWorkerHtml(datalistId) + '"' : '') +
    ' lang="ko">' +
    '<div class="as-construction-worker-action-stack">' +
    '<button type="button" class="btn btn-sm btn-outline-secondary as-btn-load-saved-worker" title="저장된 값 불러오기"><i class="fas fa-list"></i></button>' +
    '<button type="button" class="btn btn-sm btn-outline-danger as-btn-remove-construction-worker" title="삭제">&times;</button>' +
    '</div></div>';
  return li;
}

function setConstructionWorkerLists(orderId, workers) {
  const normalizedWorkers = normalizeAsConstructionWorkers(workers);
  const savedText = formatAsConstructionWorkers(normalizedWorkers);
  getConstructionWorkerListsForOrder(orderId).forEach((list) => {
    getConstructionWorkerRows(list).forEach((row) => row.remove());
    const actionsRow = list.querySelector('.as-construction-worker-actions-row');
    normalizedWorkers.forEach((worker) => {
      list.insertBefore(buildAsConstructionWorkerRow(list, worker, false), actionsRow || null);
    });
    list.dataset.savedValue = savedText;
    list.classList.remove('show-add-actions');
  });
}

function updateConstructionWorkerDatalist() {
  const datalist = document.getElementById('datalist-construction-workers');
  if (!datalist) return;
  datalist.innerHTML = '';
  asConstructionWorkerOptions.forEach((name) => {
    const option = document.createElement('option');
    option.value = name;
    datalist.appendChild(option);
  });
}

export async function loadConstructionWorkerOptions() {
  if (asConstructionWorkerOptionsLoaded) return asConstructionWorkerOptions;
  const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
  const data = await res.json();
  if (!data.success) {
    throw new Error(data.message || '저장된 시공자 목록을 불러오지 못했습니다.');
  }
  // 고르기 목록 = 시공자 + AS 기사(출고 설정에 따로 둔 이름, 2026-11-23) — AS 는 둘 다 갈 수 있다.
  asConstructionWorkerOptions = normalizeAsConstructionWorkers(
    ((data.settings && data.settings.construction_workers) || [])
      .concat((data.settings && data.settings.as_technicians) || [])
  );
  asConstructionWorkerOptionsLoaded = true;
  updateConstructionWorkerDatalist();
  return asConstructionWorkerOptions;
}

export async function saveConstructionWorkersList(list) {
  const orderId = orderIdOf(list);
  if (!list || !orderId) return { success: false, skipped: true };
  const previousWorkers = normalizeAsConstructionWorkers(list.dataset.savedValue || '');
  const nextWorkers = getConstructionWorkerValuesFromList(list);
  if (constructionWorkersEqual(previousWorkers, nextWorkers)) {
    setConstructionWorkerLists(orderId, previousWorkers);
    return { success: true, skipped: true };
  }
  if (previousWorkers.length) {
    const nextLabel = nextWorkers.length ? nextWorkers.join(', ') : '공란';
    const confirmed = window.confirm(
      '현재 출고 대시보드 시공자: ' +
      previousWorkers.join(', ') +
      '. ' +
      nextLabel +
      '(으)로 변경하시겠습니까?'
    );
    if (!confirmed) {
      setConstructionWorkerLists(orderId, previousWorkers);
      return { success: false, cancelled: true };
    }
  }

  const relatedLists = getConstructionWorkerListsForOrder(orderId);
  relatedLists.forEach((targetList) => {
    targetList.querySelectorAll('input, button').forEach((el) => { el.disabled = true; });
  });
  try {
    const data = await saveOrderFieldDirect(orderId, 'construction_workers', nextWorkers);
    const savedWorkers = normalizeAsConstructionWorkers(
      Object.prototype.hasOwnProperty.call(data, 'construction_workers')
        ? data.construction_workers
        : (Object.prototype.hasOwnProperty.call(data, 'normalized_value') ? data.normalized_value : nextWorkers)
    );
    setConstructionWorkerLists(orderId, savedWorkers);
    showFeedback('시공자가 저장되었습니다.');
    return data;
  } catch (err) {
    setConstructionWorkerLists(orderId, previousWorkers);
    showFeedback('저장 실패: ' + String(err?.message || err || ''), true);
    throw err;
  } finally {
    relatedLists.forEach((targetList) => {
      targetList.querySelectorAll('input, button').forEach((el) => { el.disabled = false; });
    });
  }
}
