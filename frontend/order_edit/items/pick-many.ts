/** 여러 개를 고르는 규격 창. */
import { html, setHtml } from '../../shell/html';
import { offer } from '../../shell/hub';
import { closeSingle, openSingle } from './pick-one';
import { isMobile } from './picker-place';

// ============================ 다중 선택(wd-madd-*) ============================
interface PickEntry {
  key: string;
  label?: string;
  meta?: string;
  payload?: unknown;
}

interface PickEntryGroup {
  label?: string;
  items?: PickEntry[];
}

export interface PickManyOptions {
  title?: string;
  groups?: PickEntryGroup[];
  selectedKeys?: string[];
  onConfirm?: (payloads: unknown[]) => void;
}

interface MultiView {
  backdrop: HTMLDivElement;
  panel: HTMLDivElement;
  body: HTMLDivElement;
  titleEl: HTMLSpanElement;
  searchInput: HTMLInputElement;
  addBtn: HTMLButtonElement;
  selected: Map<string, unknown> | null;
  onConfirm: ((payloads: unknown[]) => void) | null;
}

let multi: MultiView | null = null;

function ensureMultiOverlay() {
  if (multi) return multi;
  const backdrop = document.createElement('div');
  backdrop.className = 'wd-madd-backdrop';
  backdrop.addEventListener('click', closeMulti);

  const panel = document.createElement('div');
  panel.className = 'wd-madd-panel';
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');

  const head = document.createElement('div');
  head.className = 'wd-madd-panel__head';
  const titleEl = document.createElement('span');
  titleEl.className = 'wd-madd-panel__title';
  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'wd-madd-panel__close';
  closeBtn.setAttribute('aria-label', '닫기');
  closeBtn.textContent = '\u2715';
  closeBtn.addEventListener('click', closeMulti);
  head.appendChild(titleEl);
  head.appendChild(closeBtn);

  const searchWrap = document.createElement('div');
  searchWrap.className = 'wd-madd-panel__search';
  const searchInput = document.createElement('input');
  searchInput.type = 'text';
  searchInput.className = 'wd-madd-search-input';
  searchInput.setAttribute('placeholder', '검색…');
  searchInput.addEventListener('input', function () { applyMultiFilter(searchInput.value); });
  searchWrap.appendChild(searchInput);

  const body = document.createElement('div');
  body.className = 'wd-madd-panel__body';

  const footer = document.createElement('div');
  footer.className = 'wd-madd-panel__foot';
  const addBtn = document.createElement('button');
  addBtn.type = 'button';
  addBtn.className = 'wd-madd-btn wd-madd-btn--primary';
  addBtn.addEventListener('click', confirmMulti);
  footer.appendChild(addBtn);

  panel.appendChild(head);
  panel.appendChild(searchWrap);
  panel.appendChild(body);
  panel.appendChild(footer);
  document.body.appendChild(backdrop);
  document.body.appendChild(panel);

  multi = { backdrop: backdrop, panel: panel, body: body, titleEl: titleEl, searchInput: searchInput, addBtn: addBtn, selected: null, onConfirm: null };

  document.addEventListener('keydown', function (e) { // perf-ok: 고르는 창을 처음 만들 때 한 번만 묶는다
    if (e.key === 'Escape' && multi && multi.panel.classList.contains('is-open')) closeMulti();
  });
  return multi;
}

// 아래 함수들의 multi! · selected! 는 창이 열려 있는 동안 늘 있다.
function makeCheckRow(item: PickEntry) {
  const row = document.createElement('label');
  row.className = 'wd-madd-opt';
  row.setAttribute('data-search', ((item.label || '') + ' ' + (item.meta || '')).toLowerCase());
  const cb = document.createElement('input');
  cb.type = 'checkbox';
  cb.className = 'wd-madd-opt__cb';
  cb.checked = multi!.selected!.has(item.key);
  const text = document.createElement('span');
  text.className = 'wd-madd-opt__label';
  text.textContent = item.label || '';
  const meta = document.createElement('span');
  meta.className = 'wd-madd-opt__meta';
  meta.textContent = item.meta || '';
  cb.addEventListener('change', function () {
    if (cb.checked) { multi!.selected!.set(item.key, item.payload); row.classList.add('is-checked'); }
    else { multi!.selected!.delete(item.key); row.classList.remove('is-checked'); }
    updateMultiFooter();
  });
  if (cb.checked) row.classList.add('is-checked');
  row.appendChild(cb);
  row.appendChild(text);
  row.appendChild(meta);
  return row;
}

function expandMaddGroup(groupEl: HTMLElement, listEl: HTMLElement, open: boolean) {
  groupEl.classList.toggle('is-open', open);
  listEl.style.maxHeight = open ? listEl.scrollHeight + 'px' : '0px';
}

function renderMultiGroups(groups: PickEntryGroup[]) {
  const body = multi!.body;
  body.innerHTML = '';
  if (!groups || !groups.length) {
    const empty = document.createElement('div');
    empty.className = 'wd-madd-empty';
    empty.textContent = '등록된 옵션이 없습니다. 제품 설정에서 추가하세요.';
    body.appendChild(empty);
    return;
  }
  groups.forEach(function (g) {
    const groupEl = document.createElement('div');
    groupEl.className = 'wd-madd-group';
    const header = document.createElement('button');
    header.type = 'button';
    header.className = 'wd-madd-group__head';
    setHtml(header, html`
      <span class="wd-madd-group__name"></span>
      <span class="wd-madd-group__meta"><span class="wd-madd-group__count"></span>
      <span class="wd-madd-group__chev">▾</span></span>`);
    header.querySelector('.wd-madd-group__name')!.textContent = g.label || '';
    header.querySelector('.wd-madd-group__count')!.textContent = (g.items || []).length + '개';
    const list = document.createElement('div');
    list.className = 'wd-madd-group__list';
    (g.items || []).forEach(function (item) { list.appendChild(makeCheckRow(item)); });
    header.addEventListener('click', function () {
      expandMaddGroup(groupEl, list, !groupEl.classList.contains('is-open'));
    });
    groupEl.appendChild(header);
    groupEl.appendChild(list);
    body.appendChild(groupEl);
    // 이미 선택된 항목이 있는 그룹은 펼쳐서 보이게
    const hasChecked = (g.items || []).some(function (it) { return multi!.selected!.has(it.key); });
    expandMaddGroup(groupEl, list, hasChecked);
  });
}

function applyMultiFilter(query: string) {
  if (!multi) return;
  const q = (query || '').trim().toLowerCase();
  const groups = multi.body.querySelectorAll<HTMLElement>('.wd-madd-group');
  for (let i = 0; i < groups.length; i++) {
    const group = groups[i]!;
    const rows = group.querySelectorAll<HTMLElement>('.wd-madd-opt');
    let visible = 0;
    for (let j = 0; j < rows.length; j++) {
      const match = !q || rows[j]!.getAttribute('data-search')!.indexOf(q) !== -1;
      rows[j]!.style.display = match ? '' : 'none';
      if (match) visible++;
    }
    group.style.display = visible ? '' : 'none';
    const list = group.querySelector<HTMLElement>('.wd-madd-group__list')!;
    if (q) expandMaddGroup(group, list, visible > 0);
    else expandMaddGroup(group, list, (group.querySelectorAll('.wd-madd-opt.is-checked').length > 0));
  }
}

function updateMultiFooter() {
  if (!multi) return;
  const n = multi.selected!.size;
  multi.addBtn.textContent = n > 0 ? ('적용 (' + n + ')') : '적용';
}

function confirmMulti() {
  if (!multi) return;
  const payloads: unknown[] = [];
  multi.selected!.forEach(function (p) { payloads.push(p); });
  const cb = multi.onConfirm;
  closeMulti();
  if (cb) cb(payloads);
}

function closeMulti() {
  if (!multi) return;
  multi.backdrop.classList.remove('is-open');
  multi.panel.classList.remove('is-open');
  document.body.classList.remove('wd-madd-open');
  multi.selected = null;
  multi.onConfirm = null;
}

/**
 * 다중 선택 패널을 연다.
 * opts: { title, groups:[{label, items:[{key,label,meta,payload}]}],
 *         selectedKeys:[key...], onConfirm(payloads[]) }
 */
function openMulti(opts: PickManyOptions) {
  opts = opts || {};
  const ov = ensureMultiOverlay();
  ov.onConfirm = typeof opts.onConfirm === 'function' ? opts.onConfirm : null;
  ov.selected = new Map();
  (opts.selectedKeys || []).forEach(function (k) { ov.selected!.set(k, { __preselect: true, key: k }); });
  // 사전선택 payload는 groups에서 실제 payload로 교체(렌더 전 보정)
  (opts.groups || []).forEach(function (g) {
    (g.items || []).forEach(function (it) {
      if (ov.selected!.has(it.key)) ov.selected!.set(it.key, it.payload);
    });
  });
  ov.titleEl.textContent = opts.title || '옵션 선택';
  ov.searchInput.value = '';
  renderMultiGroups(opts.groups || []);
  updateMultiFooter();
  ov.backdrop.classList.add('is-open');
  ov.panel.classList.add('is-open');
  ov.panel.classList.toggle('wd-madd-panel--sheet', isMobile());
  ov.panel.classList.toggle('wd-madd-panel--modal', !isMobile());
  document.body.classList.add('wd-madd-open');
}

export function startSpecPicker(): void {
  const page = window as Window & { __erpSpecPickerBound?: boolean };
  if (page.__erpSpecPickerBound) return;
  page.__erpSpecPickerBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  offer('ErpSpecPicker', { openSingle: openSingle, openMulti: openMulti, closeSingle: closeSingle, closeMulti: closeMulti }, { forOldScripts: true });
}
