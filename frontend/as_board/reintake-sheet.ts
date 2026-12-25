/**
 * 휴대폰 카드의 AS 다시 접수 서랍. 누른 카드의 값으로 서랍을 채워 열고, 고르는 단추와 사진 칸을 맡는다.
 */
import { ask, oldScriptRan } from '../shell/hub';
import { kept } from './kept';
import { closestOf, listen } from './listen';
import { inSheet, setStatus, SHEET_ID, submitReintake, type ReintakeState } from './reintake-submit';

/** 옛 스크립트가 켜지며 적는 표시. 이것이 있으면 서랍은 옛 스크립트가 맡는다. */
const OLD_MARK = '__FOMS_AS_REINTAKE_SHEET_BOUND';

interface Offcanvas {
  getOrCreateInstance(element: Element): { show(): void };
}

interface Settings {
  construction_workers?: unknown[];
  as_technicians?: unknown[];
}

/** 지난 건의 머리 줄. 몇 번째인지와 접수일 · 완료일이다. */
function prevHead(data: DOMStringMap): string {
  const unknown = data.prevUnknown === '1';
  const ordinal = parseInt(data.prevOrdinal || '0', 10) || 0;
  const head = unknown ? '이력 시작 전' : (ordinal > 0 ? ordinal + '번째 AS' : '');
  const when: string[] = [];
  if (unknown) when.push('접수일 불명');
  else if (data.prevReceived) when.push(data.prevReceived + ' 접수');
  if (data.prevCompleted) when.push(data.prevCompleted + ' 완료');
  return [head, when.join(' · ')].filter(Boolean).join(' · ');
}

/** 지난 건 요약 줄들. 값이 없는 조각은 통째로 뺀다. 옛 건은 완료일과 비용이 아예 없을 수 있다. */
function prevLines(data: DOMStringMap): string[] {
  const lines = [prevHead(data)];
  if (data.prevBilling) lines.push('비용 ' + data.prevBilling);
  if (data.asMainNames || data.asAssigneeNames) {
    lines.push('본 시공자 ' + (data.asMainNames || '미정') + ' · AS 기사 ' + (data.asAssigneeNames || '미정'));
  }
  if (data.asHistoryLine) lines.push('시공자 이력 ' + data.asHistoryLine);
  return lines.filter(Boolean);
}

function fillPrev(data: DOMStringMap): void {
  const box = inSheet<HTMLDetailsElement>('[data-as-reintake-prev]');
  const body = inSheet('[data-as-reintake-prev-body]');
  if (!box || !body) return;
  const lines = prevLines(data);
  body.textContent = '';
  lines.forEach((line) => {
    const row = document.createElement('div');
    row.className = 'erp-as-reintake-sheet__prev-line';
    row.textContent = line;
    body.appendChild(row);
  });
  box.hidden = !lines.length;
  box.open = false;
}

function markBilling(isOn: (button: Element) => boolean): void {
  document.getElementById(SHEET_ID)?.querySelectorAll('[data-as-reintake-billing]').forEach((button) => {
    button.classList.toggle('is-on', isOn(button));
  });
}

function resetForm(state: ReintakeState): void {
  state.files = [];
  ['content', 'worker', 'files', 'amount'].forEach((name) => {
    const field = inSheet<HTMLInputElement>(`[data-as-reintake-${name}]`);
    if (field) field.value = '';
  });
  ['recurrence', 'fault'].forEach((name) => {
    const box = inSheet<HTMLInputElement>(`[data-as-reintake-${name}]`);
    if (box) box.checked = false;
  });
  const count = inSheet('[data-as-reintake-photo-count]');
  if (count) count.textContent = '0장';
  const amountWrap = inSheet('[data-as-reintake-amount-wrap]');
  if (amountWrap) amountWrap.hidden = true;
  markBilling((button) => button.getAttribute('data-as-reintake-billing') === 'free');
  setStatus('');
}

/** 설정의 시공자와 AS 기사 이름. 빈 것과 겹치는 것은 뺀다. */
function workerNames(settings: Settings): string[] {
  const names = (settings.construction_workers || []).concat(settings.as_technicians || [])
    .map((item) => String((item && (item as { name?: unknown }).name) || item || '').trim());
  return names.filter((name, i) => name && names.indexOf(name) === i);
}

/** AS 기사 고르기 목록. 표가 이미 채웠으면 그대로 쓰고, 못 불러와도 이름은 직접 적을 수 있다. */
async function fillWorkerOptions(): Promise<void> {
  const list = document.getElementById('datalist-construction-workers') as HTMLDataListElement | null;
  if (!inSheet('[data-as-reintake-worker]') || !list || list.options.length) return;
  try {
    const res = await fetch('/api/erp/shipment-settings', { headers: { Accept: 'application/json' } });
    const data = (await res.json()) as { success?: boolean; settings?: Settings } | null;
    if (!data || !data.success || list.options.length) return;
    workerNames(data.settings || {}).forEach((name) => {
      const option = document.createElement('option');
      option.value = name;
      list.appendChild(option);
    });
  } catch (err) {
    console.warn('AS 기사 목록을 불러오지 못했습니다.', err);
  }
}

/** 서랍 위의 제목과 주문 줄. */
function fillHead(state: ReintakeState, customerName: string): void {
  const title = inSheet('[data-as-reintake-title]');
  if (title) title.textContent = state.nextCycleNo > 1 ? state.nextCycleNo + '번째 AS 접수' : 'AS 접수';
  const sub = inSheet('[data-as-reintake-sub]');
  if (sub) sub.textContent = '주문 #' + (state.orderId || '') + (customerName ? ' · ' + customerName : '');
}

function openSheet(state: ReintakeState, opener: HTMLElement): void {
  const root = document.getElementById(SHEET_ID);
  const offcanvas = ask<{ Offcanvas?: Offcanvas }>('bootstrap')?.Offcanvas;
  if (!root || !offcanvas) return;
  const data = opener.dataset;
  state.orderId = data.orderId || null;
  state.nextCycleNo = parseInt(data.asNextCycleNo || '0', 10) || 0;
  resetForm(state);
  fillHead(state, (data.asCustomerName || '').trim());
  fillPrev(data);
  void fillWorkerOptions();
  offcanvas.getOrCreateInstance(root).show();
  const content = inSheet('[data-as-reintake-content]');
  // iOS 는 서랍이 움직이는 동안 초점을 주면 깜빡이가 화면 밖으로 튄다. 다 열린 뒤에 준다.
  if (content) window.setTimeout(() => content.focus(), 320);
}

function chooseBilling(chosen: Element): void {
  markBilling((button) => button === chosen);
  const wrap = inSheet('[data-as-reintake-amount-wrap]');
  if (wrap) wrap.hidden = chosen.getAttribute('data-as-reintake-billing') !== 'paid';
}

/** 서랍 안의 단추들. */
function onSheetClick(state: ReintakeState, e: MouseEvent): void {
  const billing = closestOf(e, '[data-as-reintake-billing]');
  if (billing) {
    e.preventDefault();
    chooseBilling(billing);
    return;
  }
  if (closestOf(e, '[data-as-reintake-photo]')) {
    e.preventDefault();
    inSheet('[data-as-reintake-files]')?.click();
    return;
  }
  if (closestOf(e, '[data-as-reintake-submit]')) {
    e.preventDefault();
    void submitReintake(state);
  }
}

function onClick(state: ReintakeState, e: MouseEvent): void {
  if (oldScriptRan(OLD_MARK)) return;
  const opener = closestOf(e, '[data-as-reintake-open]');
  if (opener) {
    e.preventDefault();
    openSheet(state, opener);
  } else if (closestOf(e, '#' + SHEET_ID)) {
    onSheetClick(state, e);
  }
}

function onChange(state: ReintakeState, e: Event): void {
  const input = closestOf<HTMLInputElement>(e, '[data-as-reintake-files]');
  if (!input || oldScriptRan(OLD_MARK)) return;
  state.files = input.files ? Array.from(input.files) : [];
  const count = inSheet('[data-as-reintake-photo-count]');
  if (count) count.textContent = state.files.length + '개';
}

export function listenReintakeSheet(): void {
  const state = kept<ReintakeState>('fomsAsReintakeState', () => ({ orderId: null, nextCycleNo: 0, files: [], submitting: false }));
  listen(document, 'click', (e) => onClick(state, e));
  listen(document, 'change', (e) => onChange(state, e));
}
