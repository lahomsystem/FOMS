/** 손님과 통화한 내용을 적는다. */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';
import { setMicStatus, stopRecognition, toggleMic } from './call-log-mic';

interface CallPayload {
  result: string;
  memo: string;
  measurement_date?: string;
}

interface SaveReply {
  success?: boolean;
  error?: unknown;
  message?: unknown;
}

interface Saved {
  ok: boolean;
  data: SaveReply | null;
}

declare global {
  interface Window {
    __FOMS_CALL_LOG_BOUND?: boolean;
  }
}

const SHEET_SEL = '[data-foms-call-log-sheet]';
const CHIP_SEL = '[data-foms-call-log-date-chip]';
const ACTIVE_CHIP = 'foms-call-log-date-chip--active';

// 함께 쓰는 쓰기 함수가 있으면 그것으로 보낸다(연결이 끊기면 모아 두고 상태 표시를 고친다).
function writeFetch(url: string, opts: RequestInit): Promise<Response> {
  return (ask<typeof fetch>('fomsWriteFetch') || fetch)(url, opts);
}

function getSheet(): HTMLElement | null {
  return document.querySelector<HTMLElement>(SHEET_SEL);
}

function setError(sheet: Element, msg: string): void {
  const err = sheet && sheet.querySelector<HTMLElement>('[data-foms-call-log-error]');
  if (!err) {
    return;
  }
  err.textContent = msg || '';
  err.hidden = !msg;
}

function pad2(n: number): string {
  return (n < 10 ? '0' : '') + n;
}

function toIsoDate(d: Date): string {
  return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
}

// 실측일 제안 칩(내일 · 모레 · 3일 뒤)의 날짜는 창을 여는 날을 기준으로 채운다.
function populateDateChips(sheet: Element): void {
  const chips = sheet.querySelectorAll(CHIP_SEL);
  const base = new Date();
  base.setHours(0, 0, 0, 0);
  Array.prototype.forEach.call(chips, function (chip: Element) {
    const offset = parseInt(chip.getAttribute('data-offset') || '', 10) || 0;
    const d = new Date(base.getTime());
    d.setDate(d.getDate() + offset);
    chip.setAttribute('data-value', toIsoDate(d));
    chip.classList.remove(ACTIVE_CHIP);
    chip.setAttribute('aria-pressed', 'false');
    const lbl = chip.querySelector('[data-foms-call-log-date-label]');
    if (lbl) {
      lbl.textContent = (d.getMonth() + 1) + '/' + d.getDate();
    }
  });
}

function applyDateChip(sheet: Element, chip: Element): void {
  const input = sheet.querySelector<HTMLInputElement>('[name="measurement_date"]');
  if (input) {
    input.value = chip.getAttribute('data-value') || '';
  }
  const chips = sheet.querySelectorAll(CHIP_SEL);
  Array.prototype.forEach.call(chips, function (c: Element) {
    const active = c === chip;
    c.classList.toggle(ACTIVE_CHIP, active);
    c.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
}

/** 지난번에 쓰던 저장 · 마이크 단추를 처음 모습으로 돌린다. */
function resetButtons(sheet: Element): void {
  const saveBtn = sheet.querySelector<HTMLButtonElement>('[data-foms-call-log-save]');
  if (saveBtn) {
    saveBtn.disabled = false;
  }
  const mic = sheet.querySelector<HTMLElement>('[data-foms-call-log-mic]');
  if (mic) {
    mic.hidden = !(window.SpeechRecognition || window.webkitSpeechRecognition);
    mic.setAttribute('aria-pressed', 'false');
  }
}

function openSheet(orderId: string | null, customerName: string | null): void {
  const sheet = getSheet();
  if (!sheet || !orderId) {
    return;
  }
  sheet.setAttribute('data-order-id', String(orderId));
  const cust = sheet.querySelector('[data-foms-call-log-customer]');
  if (cust) {
    cust.textContent = customerName || ('#' + orderId);
  }
  const form = sheet.querySelector<HTMLFormElement>('[data-foms-call-log-form]');
  if (form && typeof form.reset === 'function') {
    form.reset();
  }
  setError(sheet, '');
  resetButtons(sheet);
  setMicStatus(sheet, '');
  populateDateChips(sheet);
  sheet.hidden = false;
  sheet.setAttribute('aria-hidden', 'false');
  document.body.classList.add('foms-call-log-open');
}

function closeSheet(): void {
  const sheet = getSheet();
  if (!sheet) {
    return;
  }
  stopRecognition();
  sheet.hidden = true;
  sheet.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('foms-call-log-open');
}

function readValue(form: Element, selector: string): string {
  const el = form.querySelector<HTMLInputElement>(selector);
  return el ? (el.value || '') : '';
}

function payloadOf(form: Element, result: string): CallPayload {
  const payload: CallPayload = { result: result, memo: readValue(form, '[name="call_memo"]') };
  const measDate = readValue(form, '[name="measurement_date"]');
  if (measDate) {
    payload.measurement_date = measDate;
  }
  return payload;
}

function showSaveFailed(sheet: Element, saveBtn: HTMLButtonElement | null, msg: string): void {
  setError(sheet, msg);
  if (saveBtn) {
    saveBtn.disabled = false;
  }
}

/** JSON 이 아닌 답은 내용이 없는 것으로 본다. */
function readReply(resp: Response): Promise<Saved> {
  return resp.json().catch(function () { return {}; }).then(function (data: SaveReply | null) {
    return { ok: resp.ok, data: data };
  });
}

function finishSave(sheet: Element, saveBtn: HTMLButtonElement | null, res: Saved): void {
  if (!res.ok || !res.data || res.data.success !== true) {
    const reason = res.data && (res.data.error || res.data.message);
    showSaveFailed(sheet, saveBtn, reasonText(reason) || '저장에 실패했습니다.');
    return;
  }
  closeSheet();
  window.location.reload();
}

function submitSheet(sheet: Element): void {
  const orderId = sheet.getAttribute('data-order-id');
  const form = sheet.querySelector('[data-foms-call-log-form]');
  if (!orderId || !form) {
    return;
  }
  const checked = form.querySelector<HTMLInputElement>('input[name="call_result"]:checked');
  const result = checked ? checked.value : '';
  if (!result) {
    setError(sheet, '통화 결과를 선택하세요.');
    return;
  }

  const payload = payloadOf(form, result);
  const saveBtn = sheet.querySelector<HTMLButtonElement>('[data-foms-call-log-save]');
  if (saveBtn) {
    saveBtn.disabled = true;
  }
  setError(sheet, '');

  writeFetch('/api/orders/' + encodeURIComponent(orderId) + '/call-log', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
    .then(readReply)
    .then(function (res) { finishSave(sheet, saveBtn, res); })
    .catch(function () {
      showSaveFailed(sheet, saveBtn, '네트워크 오류로 저장하지 못했습니다.');
    });
}

/** 창 안의 날짜 칩 · 마이크 단추를 눌렀으면 처리하고 true. */
function onSheetControl(ev: Event, target: Element): boolean {
  const dateChip = target.closest(CHIP_SEL);
  if (dateChip) {
    ev.preventDefault();
    const dcSheet = dateChip.closest(SHEET_SEL);
    if (dcSheet) {
      applyDateChip(dcSheet, dateChip);
    }
    return true;
  }
  const mic = target.closest('[data-foms-call-log-mic]');
  if (mic) {
    ev.preventDefault();
    const micSheet = mic.closest(SHEET_SEL);
    if (micSheet) {
      toggleMic(micSheet, mic);
    }
    return true;
  }
  return false;
}

function onClick(ev: Event): void {
  const target = ev.target;
  if (!(target instanceof Element)) {
    return;
  }
  const opener = target.closest('[data-foms-call-log-open]');
  if (opener) {
    ev.preventDefault();
    openSheet(opener.getAttribute('data-order-id'), opener.getAttribute('data-customer-name'));
    return;
  }
  if (!onSheetControl(ev, target) && target.closest('[data-foms-call-log-close]')) {
    ev.preventDefault();
    closeSheet();
  }
}

function onSubmit(ev: Event): void {
  const form = ev.target instanceof Element ? ev.target.closest('[data-foms-call-log-form]') : null;
  if (!form) {
    return;
  }
  ev.preventDefault();
  const sheet = form.closest(SHEET_SEL);
  if (sheet) {
    submitSheet(sheet);
  }
}

function onKeydown(ev: KeyboardEvent): void {
  if (ev.key !== 'Escape') {
    return;
  }
  const sheet = getSheet();
  if (sheet && !sheet.hidden) {
    closeSheet();
  }
}

// 날짜를 손으로 바꾸면 제안 칩의 선택 표시를 푼다(값을 코드로 넣을 때는 change 가 나지 않는다).
function onChange(ev: Event): void {
  const input = ev.target instanceof Element ? ev.target.closest('[name="measurement_date"]') : null;
  if (!input) {
    return;
  }
  const sheet = input.closest(SHEET_SEL);
  if (!sheet) {
    return;
  }
  const chips = sheet.querySelectorAll(CHIP_SEL);
  Array.prototype.forEach.call(chips, function (c: Element) {
    c.classList.remove(ACTIVE_CHIP);
    c.setAttribute('aria-pressed', 'false');
  });
}

export function startCallLog(): void {
  if (window.__FOMS_CALL_LOG_BOUND) {
    return;
  }
  window.__FOMS_CALL_LOG_BOUND = true; // noqa: FOMS1 — 옛 스크립트도 이 이름을 보고 한 번만 묶는다
  document.addEventListener('click', onClick); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('submit', onSubmit); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('keydown', onKeydown); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('change', onChange); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}
