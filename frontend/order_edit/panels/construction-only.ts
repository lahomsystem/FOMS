/** 출고팀 화면이다. 시공일과 시공 시간만 바꿀 수 있게 하고 나머지 칸은 잠근다. */
import { html, setHtml } from '../../shell/html';
import { erpReadScheduleTimeValue } from '../shared/times';

declare global {
  interface Window {
    __fomsErpConstructionOnly?: boolean;
  }
}

/** 화면이 시공일 칸에 붙여 둔 달력. */
type PickerPage = Window & {
  _erpConstructionDatePicker?: { setDate?: (dates: string[]) => void } | null;
};

/** 서버에 보내는 값. */
interface Payload {
  date: string;
  time: string;
  from_date?: string;
}

/** 저장 서버의 답. */
interface SaveReply {
  success?: boolean;
  error?: string;
  message?: string;
  data?: Saved;
}

interface Saved {
  date?: string;
  time?: string;
  split?: boolean;
  all_construction_dates?: unknown;
  change_reason_required?: boolean;
  change_set?: unknown;
}

const OPEN_IDS = ['erp-construction-date', 'erp-construction-date-open', 'erp-construction-time-select', 'erp-construction-time', 'erp-construction-only-save', 'erp-construction-only-from'];
const TIMES = ['', '오전', '오후', '종일'];

let config: HTMLElement | null = null;
let orderId: string | null = null;
/** 이 주문의 시공일(YYYY-MM-DD). 둘 이상일 때만 옮길 날을 고른다. */
let knownDates: string[] = [];

function safeJsonParse(val: string | null, fb: unknown): unknown {
  try {
    const v: unknown = JSON.parse(val ?? 'null');
    return v == null ? fb : v;
  } catch (e) {
    return fb;
  }
}

function splitDates(text: unknown): string[] {
  return String(text || '').split(',').map((s) => s.trim()).filter(Boolean);
}

function todayIso(): string {
  const d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}

function shortLabel(iso: string): string {
  const p = iso.split('-');
  return p.length === 3 ? Number(p[1]) + '/' + Number(p[2]) : iso;
}

/** 고르기 칸을 날 목록으로 다시 채운다. 처음 고른 날은 오늘 이후 가장 가까운 날이고, 모두 지났으면 마지막 날이다. */
function fillFromSelect(sel: Element): void {
  const today = todayIso();
  const upcoming = knownDates.filter((d) => d >= today);
  const pick = upcoming.length ? upcoming[0] : knownDates[knownDates.length - 1];
  sel.innerHTML = '';
  knownDates.forEach((d) => {
    const o = document.createElement('option');
    o.value = d;
    o.textContent = shortLabel(d) + ' (' + d + ')';
    if (d === pick) o.selected = true;
    sel.appendChild(o);
  });
}

function fromBox(): HTMLSelectElement | null {
  const wrap = document.getElementById('erp-construction-only-from-wrap');
  if (wrap) wrap.classList.toggle('d-none', knownDates.length < 2);
  return knownDates.length >= 2 ? document.getElementById('erp-construction-only-from') as HTMLSelectElement | null : null;
}

/** 저장한 뒤 서버가 준 날 목록으로 고르기 칸과 달력을 다시 맞춘다. */
function syncDates(all: string[], split: boolean): void {
  knownDates = split ? all.slice() : [];
  const picker = (window as PickerPage)._erpConstructionDatePicker;
  if (picker && typeof picker.setDate === 'function') picker.setDate(all);
  else {
    const dateEl = document.getElementById('erp-construction-date') as HTMLInputElement | null;
    if (dateEl) dateEl.value = all.join(', ');
  }
  const sel = fromBox();
  if (sel) fillFromSelect(sel);
}

/** 달력 글에서 아는 날 가운데 빠진 날과 새로 더한 날. */
function dateDiff(dates: string[]): { added: string[]; removed: string[] } {
  return {
    added: dates.filter((d) => knownDates.indexOf(d) < 0),
    removed: knownDates.filter((d) => dates.indexOf(d) < 0)
  };
}

/** 달력에서 아는 날 하나를 빼면 그 날이 옮길 날이다. 고르기 칸을 그 날로 맞춘다. */
function syncFromPick(): void {
  const sel = fromBox();
  const dateEl = document.getElementById('erp-construction-date') as HTMLInputElement | null;
  if (!sel || !dateEl) return;
  const diff = dateDiff(splitDates(dateEl.value));
  if (diff.removed.length === 1) sel.value = diff.removed[0] ?? '';
}

function root(): Element {
  return config?.closest('.card') || document.getElementById('main-content') || document.body;
}

function isOpen(el: Element): boolean {
  if (OPEN_IDS.indexOf(el.id) >= 0) return true;
  // 탭과 접기 단추는 보려고 누르는 것이라 그대로 둔다.
  return !!el.closest('[data-bs-toggle="tab"], [data-bs-toggle="pill"], [data-bs-toggle="collapse"], .nav-link, .flatpickr-calendar');
}

function lock(scope?: ParentNode | null): void {
  (scope || root()).querySelectorAll<HTMLInputElement>('input, select, textarea, button').forEach((el) => {
    if (isOpen(el) || el.hasAttribute('data-erp-co-locked')) return;
    el.setAttribute('data-erp-co-locked', '');
    el.disabled = true;
  });
  (scope || root()).querySelectorAll('[contenteditable="true"]').forEach((el) => el.setAttribute('contenteditable', 'false'));
  const saveBtn = document.getElementById('erp-save-btn');
  if (saveBtn) saveBtn.classList.add('d-none');
}

function note(text: string, isError: boolean): void {
  const el = document.getElementById('erp-construction-only-msg');
  if (!el) return;
  el.textContent = text;
  el.className = 'small mt-1 ' + (isError ? 'text-danger' : 'text-muted');
}

function readTime(): string {
  return erpReadScheduleTimeValue('erp-construction-time-select', 'erp-construction-time');
}

/**
 * 나눠 시공하는 주문에서는 달력에 새로 더한 날 하나가 옮길 새 날이다. 새로 더한 날이 없으면 날은 두고 시간만 바꾼다.
 * 아는 날 하나가 빠지고 새 날 하나가 더해졌으면 빠진 날이 옮길 날이다(고르기 칸보다 달력이 먼저다).
 */
function pickDates(dates: string[], fromSel: HTMLSelectElement): { dates: string[]; sendFrom: boolean } {
  const diff = dateDiff(dates);
  if (diff.added.length === 1) {
    if (diff.removed.length === 1) fromSel.value = diff.removed[0] ?? '';
    return { dates: diff.added, sendFrom: true };
  }
  if (diff.added.length === 0 && dates.length) return { dates: dates.slice(0, 1), sendFrom: false };
  return { dates, sendFrom: false };
}

function dateError(count: number, split: boolean): string {
  if (!count) return '시공일을 골라 주세요.';
  return split ? '새 시공일을 하루만 골라 주세요.' : '여기서는 시공일을 하루만 정할 수 있어요. 여러 날은 CS팀에 말해 주세요.';
}

/** 화면에 적은 값으로 보낼 것을 만든다. 보낼 수 없으면 까닭을 알리고 null. */
function readPayload(fromSel: HTMLSelectElement | null): Payload | null {
  const dateEl = document.getElementById('erp-construction-date') as HTMLInputElement | null;
  const written = splitDates(dateEl && dateEl.value);
  const picked = fromSel ? pickDates(written, fromSel) : { dates: written, sendFrom: false };
  if (picked.dates.length !== 1) {
    note(dateError(picked.dates.length, !!fromSel), true);
    return null;
  }
  const payload: Payload = { date: picked.dates[0] ?? '', time: '' };
  if (picked.sendFrom && fromSel?.value) payload.from_date = fromSel.value;
  const time = String(readTime() || '').trim();
  if (TIMES.indexOf(time) < 0) {
    note('시간은 오전 · 오후 · 종일 중에서 골라 주세요.', true);
    return null;
  }
  payload.time = time;
  return payload;
}

function applySaved(saved: Saved, fromSel: HTMLSelectElement | null): void {
  note('저장했어요 — 시공일 ' + saved.date + (saved.time ? ' ' + saved.time : ''), false);
  if (fromSel && Array.isArray(saved.all_construction_dates)) {
    syncDates(saved.all_construction_dates as string[], saved.split === true);
  }
  if (saved.change_reason_required === true && saved.change_set) {
    document.dispatchEvent(new CustomEvent('foms:change-reason-required', {
      detail: { orderId: orderId, changeSet: saved.change_set, mode: 'full' }
    }));
  }
}

function send(payload: Payload, btn: HTMLButtonElement, fromSel: HTMLSelectElement | null): void {
  btn.disabled = true;
  note('저장하는 중이에요…', false);
  fetch('/api/orders/' + encodeURIComponent(orderId ?? 'null') + '/construction-schedule', {
    method: 'POST', credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(payload)
  })
    .then((res) => res.json() as Promise<SaveReply | null>)
    .then((data) => {
      btn.disabled = false;
      if (!data || data.success !== true) {
        note((data && (data.error || data.message)) || '저장하지 못했어요.', true);
        return;
      }
      applySaved(data.data || {}, fromSel);
    })
    .catch(() => {
      btn.disabled = false;
      note('저장하지 못했어요. 인터넷 연결을 확인해 주세요.', true);
    });
}

function save(): void {
  const fromSel = fromBox();
  const payload = readPayload(fromSel);
  if (!payload) return;
  // 이 함수는 저장 단추를 눌러야 불리니 단추는 늘 있다.
  send(payload, document.getElementById('erp-construction-only-save') as HTMLButtonElement, fromSel);
}

function addSave(): void {
  const timeSel = document.getElementById('erp-construction-time-select') as HTMLSelectElement | null;
  if (!timeSel || document.getElementById('erp-construction-only-save')) return;
  Array.from(timeSel.options).forEach((o) => { if (o.value === '__direct__') o.remove(); });
  const wrap = document.createElement('div');
  wrap.className = 'mt-2';
  setHtml(wrap, html`<div id="erp-construction-only-from-wrap" class="mb-2 d-none">
    <label class="form-label small mb-1" for="erp-construction-only-from">어느 날을 옮길까요</label>
    <select class="form-select form-select-sm" id="erp-construction-only-from"></select></div>
    <button type="button" class="btn btn-sm btn-primary" id="erp-construction-only-save">시공일 저장</button>
    <div id="erp-construction-only-msg" class="small mt-1 text-muted">출고팀은 시공일 · 시공시간만 바꿀 수 있어요. 다른 칸은 CS · 영업팀이 고쳐요.</div>`);
  const field = timeSel.closest('.col-md-6') || (timeSel.parentNode as Element); // 문서에 붙은 칸이라 부모가 있다.
  field.appendChild(wrap);
  wrap.querySelector('#erp-construction-only-save')?.addEventListener('click', save);
  const fromSel = fromBox();
  if (fromSel) fillFromSelect(fromSel);
  const dateEl = document.getElementById('erp-construction-date');
  if (dateEl) dateEl.addEventListener('change', syncFromPick); // 달력이 바뀌면 고르기 칸도 맞춘다.
}

function start(): void {
  addSave();
  lock();
  new MutationObserver((records) => {
    records.forEach((r) => {
      r.addedNodes.forEach((n) => { if (n.nodeType === 1) lock(n.parentNode || (n as Element)); });
    });
  }).observe(root(), { childList: true, subtree: true });
}

export function startConstructionOnly(): void {
  const found = document.getElementById('erp-order-config');
  if (!found || found.getAttribute('data-erp-construction-only') !== 'true') return;
  if (window.__fomsErpConstructionOnly) return; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
  window.__fomsErpConstructionOnly = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시

  config = found;
  orderId = found.getAttribute('data-order-id');
  const dates = safeJsonParse(found.getAttribute('data-erp-construction-dates'), []);
  knownDates = Array.isArray(dates) ? (dates as string[]) : [];

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  else start();
}
