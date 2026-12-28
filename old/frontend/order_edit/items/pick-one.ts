/** 하나만 고르는 규격 창. */
import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import {
  PANEL_GAP,
  PANEL_MARGIN,
  PANEL_MIN_HEIGHT,
  PANEL_PREFERRED_MAX,
  expandCatGroup,
  getScrollParents,
  isMobile,
  makeOptRow,
} from './picker-place';

// ============================ 단일 선택(wd-cat-*) ============================
interface PickChoice {
  value: string | number;
  text: string;
}

export interface PickOneOptions {
  title?: string;
  anchor?: HTMLElement | null;
  current?: string | number | null;
  topItems?: PickChoice[];
  groups?: { label?: string; items?: PickChoice[] }[];
  onPick?: (value: string | number) => void;
}

interface SingleView {
  backdrop: HTMLDivElement;
  panel: HTMLDivElement;
  body: HTMLDivElement;
  titleEl: HTMLSpanElement;
  anchor: HTMLElement | null;
  onPick: ((value: string | number) => void) | null;
  _scrollParents?: (HTMLElement | Window)[] | null;
  _onReposition?: (() => void) | null;
}

export let single: SingleView | null = null;

function ensureSingleOverlay() {
  if (single) return single;
  const backdrop = document.createElement('div');
  backdrop.className = 'wd-cat-backdrop';
  backdrop.addEventListener('click', closeSingle);

  const panel = document.createElement('div');
  panel.className = 'wd-cat-panel';
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');

  const head = document.createElement('div');
  head.className = 'wd-cat-panel__head';
  const titleEl = document.createElement('span');
  titleEl.className = 'wd-cat-panel__title';
  const closeBtn = document.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'wd-cat-panel__close';
  closeBtn.setAttribute('aria-label', '닫기');
  closeBtn.textContent = '\u2715';
  closeBtn.addEventListener('click', closeSingle);
  head.appendChild(titleEl);
  head.appendChild(closeBtn);

  const body = document.createElement('div');
  body.className = 'wd-cat-panel__body';

  panel.appendChild(head);
  panel.appendChild(body);
  document.body.appendChild(backdrop);
  document.body.appendChild(panel);

  single = { backdrop: backdrop, panel: panel, body: body, titleEl: titleEl, anchor: null, onPick: null };

  window.addEventListener('resize', function () { // perf-ok: 고르는 창을 처음 만들 때 한 번만 묶는다
    if (!single || !single.panel.classList.contains('is-open')) return;
    single.panel.classList.toggle('wd-cat-panel--sheet', isMobile());
    single.panel.classList.toggle('wd-cat-panel--dropdown', !isMobile());
    positionSingle();
  });
  document.addEventListener('keydown', function (e) { // perf-ok: 고르는 창을 처음 만들 때 한 번만 묶는다
    if (e.key === 'Escape') closeSingle();
  });
  return single;
}

function bindReposition(anchor: HTMLElement | null) {
  unbindReposition();
  if (!single || !anchor) return;
  single._scrollParents = getScrollParents(anchor);
  single._onReposition = function () { positionSingle(); };
  for (let i = 0; i < single._scrollParents.length; i++) {
    single._scrollParents[i]!.addEventListener('scroll', single._onReposition, { passive: true });
  }
}

function unbindReposition() {
  if (!single || !single._scrollParents || !single._onReposition) return;
  for (let i = 0; i < single._scrollParents.length; i++) {
    single._scrollParents[i]!.removeEventListener('scroll', single._onReposition);
  }
  single._scrollParents = null;
  single._onReposition = null;
}

export function positionSingle() {
  if (!single || !single.anchor) return;
  const panel = single.panel;
  if (isMobile()) {
    panel.style.left = '';
    panel.style.top = '';
    panel.style.width = '';
    panel.style.maxHeight = '';
    panel.classList.remove('wd-cat-panel--above');
    return;
  }
  const r = single.anchor.getBoundingClientRect();
  const width = Math.max(r.width, 260);
  let left = Math.min(r.left, window.innerWidth - width - PANEL_MARGIN);
  left = Math.max(PANEL_MARGIN, left);
  const viewportH = window.innerHeight;
  const preferredMax = Math.min(viewportH * 0.6, PANEL_PREFERRED_MAX);
  const spaceBelow = viewportH - r.bottom - PANEL_GAP - PANEL_MARGIN;
  const spaceAbove = r.top - PANEL_GAP - PANEL_MARGIN;
  let placeAbove = (spaceBelow < PANEL_MIN_HEIGHT && spaceAbove > spaceBelow) ||
    (spaceAbove > spaceBelow && spaceBelow < preferredMax * 0.45);
  const available = placeAbove ? spaceAbove : spaceBelow;
  let maxHeight = Math.min(preferredMax, Math.max(0, available));
  let top;
  if (placeAbove) {
    top = r.top - PANEL_GAP - maxHeight;
    if (top < PANEL_MARGIN) {
      maxHeight = Math.min(preferredMax, r.top - PANEL_GAP - PANEL_MARGIN);
      top = PANEL_MARGIN;
    }
  } else {
    top = r.bottom + PANEL_GAP;
    if (top + maxHeight > viewportH - PANEL_MARGIN) maxHeight = viewportH - PANEL_MARGIN - top;
    if (maxHeight < PANEL_MIN_HEIGHT && spaceAbove > spaceBelow) {
      placeAbove = true;
      maxHeight = Math.min(preferredMax, spaceAbove);
      top = Math.max(PANEL_MARGIN, r.top - PANEL_GAP - maxHeight);
    }
  }
  // 화면 크기 배율: 위 계산은 보이는 px(rect · innerHeight), style 은 배율 전 px.
  const zoomOf = ask<() => number>('fomsUiZoom');
  const uiZoom = (zoomOf ? zoomOf() : 1);
  panel.style.width = (width / uiZoom) + 'px';
  panel.style.left = (left / uiZoom) + 'px';
  panel.style.top = (top / uiZoom) + 'px';
  panel.style.maxHeight = (Math.max(0, maxHeight) / uiZoom) + 'px';
  panel.classList.toggle('wd-cat-panel--above', placeAbove);
}

export function closeSingle() {
  if (!single) return;
  unbindReposition();
  single.backdrop.classList.remove('is-open');
  single.panel.classList.remove('is-open');
  single.panel.classList.remove('wd-cat-panel--above');
  document.body.classList.remove('wd-cat-open');
  single.anchor = null;
  single.onPick = null;
}

/**
 * 단일 선택 패널을 연다.
 * opts: { title, anchor(트리거 el), current,
 *         topItems:[{value,text}], groups:[{label, items:[{value,text}]}], onPick(value) }
 */
export function openSingle(opts: PickOneOptions) {
  opts = opts || {};
  const ov = ensureSingleOverlay();
  ov.anchor = opts.anchor || null;
  ov.onPick = typeof opts.onPick === 'function' ? opts.onPick : null;
  ov.titleEl.textContent = opts.title || '선택';
  const current = opts.current == null ? '' : String(opts.current);
  const body = ov.body;
  body.innerHTML = '';

  function commit(value: string | number) {
    // ov 는 위에서 늘 만들어져 있다. 함수 안에서는 형이 좁혀지지 않아 ! 를 붙인다.
    const cb = ov!.onPick;
    closeSingle();
    if (cb) cb(value);
  }

  (opts.topItems || []).forEach(function (it) {
    const row = makeOptRow(it.text, String(it.value) === current, function () { commit(it.value); });
    if (it.value === '') row.classList.add('wd-cat-opt--placeholder');
    body.appendChild(row);
  });

  (opts.groups || []).forEach(function (g) {
    const hasCurrent = (g.items || []).some(function (o) { return String(o.value) === current; });
    const groupEl = document.createElement('div');
    groupEl.className = 'wd-cat-group';
    const header = document.createElement('button');
    header.type = 'button';
    header.className = 'wd-cat-group__head';
    setHtml(header, html`
      <span class="wd-cat-group__name"></span>
      <span class="wd-cat-group__meta"><span class="wd-cat-group__count"></span>
      <span class="wd-cat-group__chev">▾</span></span>`);
    header.querySelector('.wd-cat-group__name')!.textContent = g.label || '';
    header.querySelector('.wd-cat-group__count')!.textContent = (g.items || []).length + '개';
    const list = document.createElement('div');
    list.className = 'wd-cat-group__list';
    (g.items || []).forEach(function (o) {
      list.appendChild(makeOptRow(o.text, String(o.value) === current, function () { commit(o.value); }));
    });
    header.addEventListener('click', function () {
      expandCatGroup(groupEl, list, !groupEl.classList.contains('is-open'));
    });
    groupEl.appendChild(header);
    groupEl.appendChild(list);
    body.appendChild(groupEl);
    expandCatGroup(groupEl, list, hasCurrent);
  });

  ov.backdrop.classList.add('is-open');
  ov.panel.classList.add('is-open');
  ov.panel.classList.toggle('wd-cat-panel--sheet', isMobile());
  ov.panel.classList.toggle('wd-cat-panel--dropdown', !isMobile());
  document.body.classList.add('wd-cat-open');
  bindReposition(ov.anchor);
  positionSingle();
  const openLists = ov.panel.querySelectorAll<HTMLElement>('.wd-cat-group.is-open .wd-cat-group__list');
  for (let k = 0; k < openLists.length; k++) openLists[k]!.style.maxHeight = openLists[k]!.scrollHeight + 'px';
  window.requestAnimationFrame(positionSingle);
}
