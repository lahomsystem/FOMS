/** 품목을 왼쪽 목록과 오른쪽 칸으로 나눠 보여 준다. */
import { erpBindAutosizeTextareas, erpGetItemRows } from '../shared/item-rows';
import { erpIsMobileFormContext } from '../shared/item-row-parts';
import { offer } from '../../shell/hub';
import { emptyStateHtml, escapeHtml, pipClass, rowIsEmpty, rowPriceText, rowSpecText, rowStatus } from './row-words';

let selectedIdx = 0;
let searchQuery = '';

/** 두 번 걸지 않으려고 window 에 남기는 표시. 옛 스크립트와 이름이 같아 어느 한쪽만 걸린다. */
type FlagPage = Window & {
  __ERP_ITEMS_MD_BOUND?: boolean;
  __ERP_ITEMS_MD_KEYDOWN?: boolean;
  __ERP_ITEMS_MD_HEIGHT_OBS?: ResizeObserver;
};

function shell() {
  return document.querySelector('.erp-items-master-detail-shell');
}

function isActive() {
  return !!shell() && typeof erpIsMobileFormContext === 'function' && !erpIsMobileFormContext();
}

function rows() {
  return typeof erpGetItemRows === 'function' ? erpGetItemRows() : [];
}

function railListEl() {
  return document.getElementById('erp-md-rail-list');
}

function clampIndex(idx: number) {
  const list = rows();
  if (!list.length) return 0;
  return Math.max(0, Math.min(idx, list.length - 1));
}

function shouldShowEmptyState(list: HTMLElement[]) {
  return list.length === 1 && rowIsEmpty(list[0]!) && !searchQuery.trim();
}

function syncRailHeight() {
  if (!isActive()) return;
  const rail = shell()?.querySelector<HTMLElement>('.item-rail');
  const detail = shell()?.querySelector<HTMLElement>('.item-detail');
  if (!rail || !detail) return;
  const h = detail.offsetHeight;
  if (h > 0) rail.style.minHeight = h + 'px';
}

function syncRailTotal() {
  const totalEl = document.getElementById('erp-items-total');
  const railTotal = document.getElementById('erp-md-rail-total');
  if (totalEl && railTotal) {
    railTotal.textContent = totalEl.textContent || '0원';
  }
}

function syncNavPos() {
  const navPos = document.getElementById('erp-md-nav-pos');
  const list = rows();
  if (navPos) {
    navPos.textContent = list.length ? (selectedIdx + 1) + ' / ' + list.length : '0 / 0';
  }
  const countEl = document.getElementById('erp-md-rail-count');
  if (countEl) countEl.textContent = String(list.length);
}

function applyVisibility() {
  if (!isActive()) return;
  const list = rows();
  list.forEach(function (row, i) {
    row.classList.toggle('erp-item-row--md-hidden', i !== selectedIdx);
  });
  const active = list[selectedIdx];
  if (active && typeof erpBindAutosizeTextareas === 'function') {
    erpBindAutosizeTextareas(active);
  }
}

function renderRail() {
  if (!isActive()) return;
  const listEl = railListEl();
  if (!listEl) return;
  const list = rows();
  listEl.innerHTML = '';
  const q = searchQuery.trim().toLowerCase();

  if (shouldShowEmptyState(list)) {
    listEl.classList.add('is-empty-state');
    listEl.innerHTML = emptyStateHtml();
    syncNavPos();
    syncRailTotal();
    syncRailHeight();
    return;
  }

  listEl.classList.remove('is-empty-state');

  list.forEach(function (row, i) {
    const nameRaw = String(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim();
    const isEmpty = rowIsEmpty(row);
    const name = nameRaw || '미입력';
    const spec = rowSpecText(row);
    const price = rowPriceText(row);
    const status = rowStatus(row);
    const filtered = q && nameRaw.toLowerCase().indexOf(q) === -1;

    const el = document.createElement('div');
    el.className =
      'rail-item' +
      (i === selectedIdx ? ' is-selected' : '') +
      (filtered ? ' is-filtered-out' : '') +
      (isEmpty ? ' rail-item--ghost' : '');
    el.setAttribute('role', 'option');
    el.setAttribute('aria-selected', i === selectedIdx ? 'true' : 'false');
    el.dataset.itemIndex = String(i);

    const specHtml = spec ? '<span class="rail-item__spec">' + escapeHtml(spec) + '</span>' : '';
    const pipHtml = isEmpty ? '' : '<span class="status-pip ' + pipClass(status) + '"></span>';
    const priceHtml = price ? '<span class="rail-item__price">' + escapeHtml(price) + '</span>' : '';

    el.innerHTML =
      '<span class="rail-item__index">' + (i + 1) + '</span>' +
      '<div class="rail-item__main">' +
      '<span class="rail-item__name">' + escapeHtml(name) + '</span>' +
      specHtml +
      '</div>' +
      '<div class="rail-item__right">' + pipHtml + priceHtml + '</div>';

    el.addEventListener('click', function () {
      selectItem(i);
    });
    listEl.appendChild(el);
  });

  syncNavPos();
  syncRailTotal();
  syncRailHeight();
}

function selectItem(idx: number) {
  if (!isActive()) return;
  const list = rows();
  if (!list.length) {
    selectedIdx = 0;
    renderRail();
    return;
  }
  selectedIdx = clampIndex(idx);
  applyVisibility();
  renderRail();
  const sel = railListEl()?.querySelector('.rail-item.is-selected');
  const listBox = railListEl();
  if (sel && listBox) {
    // scrollIntoView 는 창 전체를 굴려 화면이 밀린다. 목록 칸만 굴린다.
    const lr = listBox.getBoundingClientRect();
    const sr = sel.getBoundingClientRect();
    const dy = sr.top < lr.top ? sr.top - lr.top : (sr.bottom > lr.bottom ? sr.bottom - lr.bottom : 0);
    if (dy) listBox.scrollTo({ top: listBox.scrollTop + dy, behavior: 'smooth' });
  }
}

function refresh() {
  if (!isActive()) return;
  selectedIdx = clampIndex(selectedIdx);
  applyVisibility();
  renderRail();
}

function afterRemove(removedIndex: number) {
  if (!isActive()) return;
  const list = rows();
  if (!list.length) {
    selectedIdx = 0;
  } else if (removedIndex <= selectedIdx) {
    selectedIdx = Math.max(0, selectedIdx - 1);
  }
  refresh();
}

function bindHeightSync() {
  const page = window as FlagPage;
  if (page.__ERP_ITEMS_MD_HEIGHT_OBS) return;
  const detail = shell()?.querySelector('.item-detail');
  if (!detail || typeof ResizeObserver === 'undefined') return;
  page.__ERP_ITEMS_MD_HEIGHT_OBS = new ResizeObserver(function () { // noqa: FOMS1 — 옛 스크립트와 함께 보는 감시기
    syncRailHeight();
  });
  page.__ERP_ITEMS_MD_HEIGHT_OBS.observe(detail);
}

function bindControls() {
  const root = shell() as HTMLElement | null;
  if (!root || root.dataset.erpMdControlsBound === '1') return;
  root.dataset.erpMdControlsBound = '1';

  document.getElementById('erp-md-rail-add-item')?.addEventListener('click', function () {
    document.getElementById('erp-add-item-btn')?.click();
  });

  document.getElementById('erp-md-rail-search')?.addEventListener('input', function (e) {
    searchQuery = (e.target as HTMLInputElement).value || '';
    renderRail();
  });

  document.getElementById('erp-md-btn-prev')?.addEventListener('click', function () {
    selectItem(selectedIdx - 1);
  });

  document.getElementById('erp-md-btn-next')?.addEventListener('click', function () {
    const list = rows();
    if (selectedIdx < list.length - 1) selectItem(selectedIdx + 1);
    else selectItem(0);
  });

  document.getElementById('erp-md-rail-summary-btn')?.addEventListener('click', function () {
    const lines = rows().map(function (row, i) {
      const name = String(row.querySelector<HTMLInputElement>('[data-erp="product_name"]')?.value || '').trim() || '(미입력)';
      return (i + 1) + '. ' + name + ' · ' + (rowSpecText(row) || '—') + ' · ' + (rowPriceText(row) || '—');
    });
    if (lines.length && typeof window.alert === 'function') {
      window.alert('전체 항목 요약\n\n' + lines.join('\n'));
    }
  });
}

function bindKeyboard() {
  const page = window as FlagPage;
  if (page.__ERP_ITEMS_MD_KEYDOWN) return;
  page.__ERP_ITEMS_MD_KEYDOWN = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
  document.addEventListener('keydown', function (e) { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
    if (!isActive()) return;
    const target = e.target as HTMLElement | null;
    const tag = (target && target.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target?.isContentEditable) return;
    if (!e.ctrlKey) return;
    if (e.key === 'ArrowUp') {
      e.preventDefault();
      selectItem(selectedIdx - 1);
    }
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      selectItem(selectedIdx + 1);
    }
  });
}

function init() {
  if (!shell()) return;
  if (typeof erpIsMobileFormContext === 'function' && erpIsMobileFormContext()) return;
  bindControls();
  bindKeyboard();
  bindHeightSync();
  selectedIdx = 0;
  refresh();
}

function tryInit() {
  setTimeout(init, 0);
}

export function startItemsMaster(): void {
  const page = window as FlagPage;
  if (page.__ERP_ITEMS_MD_BOUND) return;
  page.__ERP_ITEMS_MD_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  offer('ErpItemsMasterDetail', {
    isActive: isActive,
    init: init,
    refresh: refresh,
    selectItem: selectItem,
    afterRemove: afterRemove,
    syncRailTotal: syncRailTotal,
    syncRailHeight: syncRailHeight
  }, { forOldScripts: true });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', tryInit); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    tryInit();
  }
  document.addEventListener('foms:main-content-swapped', tryInit); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
}
