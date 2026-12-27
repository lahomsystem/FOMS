/** 휴대폰 카드의 날짜 칸에 요일과 남은 날을 적고, 두 곳의 날짜 칸을 맞춘다. */
import { getDateFieldSaveState } from './date-fields';
import { syncVisitPendingButtons } from './marks';
import { getDateInputsForOrder, orderIdOf } from './orders';

// 글자 규칙은 처음 그릴 때 서버가 쓰는 규칙(foms/areas/as_board 의 build_as_mobile_date_view)과 같아야 한다.
// 다르면 새로 읽기 전과 뒤의 글자가 달라진다.
const AS_TILE_WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
const AS_TILE_DAY_MS = 86400000;

interface Day {
  y: number;
  m: number;
  d: number;
  utc: number;
}

/** 'YYYY-MM-DD' 를 손으로 쪼갠다. new Date(글자) 는 UTC 자정으로 읽어 기기 시간대에 따라 하루 밀린다. */
function parseAsIsoDate(value: unknown): Day | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || '').trim());
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const utc = Date.UTC(y, mo - 1, d);
  const check = new Date(utc);
  if (check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== d) return null;
  return { y, m: mo, d, utc };
}

/** 오늘은 기기 시계가 아니라 서버가 적어 준 날이다. */
function getAsTodayParsed(): Day | null {
  const cfg = document.getElementById('as-dashboard-config');
  return parseAsIsoDate(cfg ? cfg.dataset.asToday : '');
}

function formatAsTileDate(parsed: Day): string {
  return `${parsed.m}월 ${parsed.d}일 (${AS_TILE_WEEKDAYS[new Date(parsed.utc).getUTCDay()]})`;
}

/** 칸 머리의 오른쪽. 좁아서 'N일 지남' 과 연도 가운데 앞의 것만 적는다. */
function renderAsTileMeta(tile: Element, input: HTMLInputElement, overdueDays: number, yearTag: string): void {
  const meta = tile.querySelector('.erp-as-date-tile__meta');
  if (!meta) return;
  meta.textContent = '';
  if (overdueDays > 0) {
    const badge = document.createElement('span');
    badge.className = 'erp-as-date-tile__overdue';
    badge.id = `as-visit-overdue-${orderIdOf(input)}`;
    badge.textContent = `${overdueDays}일 지남`;
    meta.appendChild(badge);
    input.setAttribute('aria-describedby', badge.id);
    return;
  }
  input.removeAttribute('aria-describedby');
  if (yearTag) {
    const tag = document.createElement('span');
    tag.className = 'erp-as-date-tile__year';
    tag.textContent = yearTag;
    meta.appendChild(tag);
  }
}

function tileText(value: string, parsed: Day | null): string {
  if (!value) return '날짜 선택';
  return parsed ? formatAsTileDate(parsed) : value;
}

function daysPast(visit: Day | null, today: Day | null): number {
  if (!visit || !today || visit.utc >= today.utc) return 0;
  return Math.round((today.utc - visit.utc) / AS_TILE_DAY_MS);
}

function paintTile(input: HTMLInputElement, value: string, isVisitOpen: boolean, today: Day | null): void {
  const tile = input.closest('.erp-as-date-tile');
  if (!tile) return;
  const parsed = parseAsIsoDate(value);
  tile.classList.toggle('is-set', !!value);
  tile.classList.toggle('is-empty', !value);
  const textEl = tile.querySelector('.erp-as-date-tile__text');
  if (textEl) textEl.textContent = tileText(value, parsed);
  const yearTag = parsed && today && parsed.y !== today.y ? `${parsed.y}년` : '';
  renderAsTileMeta(tile, input, isVisitOpen ? daysPast(parsed, today) : 0, yearTag);
}

/**
 * 카드 한 장의 방문 · 완료 칸을 다시 그린다. 완료일이 바뀌면 방문 칸의 '지남' 도 바뀌므로 둘을 함께 본다.
 * 방금 바뀐 칸은 칸에 적힌 값 대신 `overrideValue` 를 쓴다.
 */
function refreshAsCardDateTiles(card: Element, overrideField: string, overrideValue: string): void {
  const today = getAsTodayParsed();
  const inputs = new Map<string, HTMLInputElement>();
  card.querySelectorAll<HTMLInputElement>('.erp-as-date-tile .editable-date-as').forEach((input) => {
    inputs.set(input.dataset.field || '', input);
  });
  const valueOf = (field: string): string =>
    field === overrideField ? overrideValue || '' : inputs.get(field)?.value || '';
  const hasCompleted = !!valueOf('as_completed_date');
  ['as_visit_date', 'as_completed_date'].forEach((field) => {
    const input = inputs.get(field);
    if (input) paintTile(input, valueOf(field), field === 'as_visit_date' && !hasCompleted, today);
  });
}

function paintVisitPlace(input: HTMLInputElement, hasValue: boolean): void {
  input.closest('td')?.classList.toggle('erp-as-visit-cell--set', hasValue);
  input.closest('.erp-pro-order-card__row')?.classList.toggle('erp-as-visit-row--set', hasValue);
}

function paintCompletedPlace(input: HTMLInputElement, value: string): void {
  const cell = input.closest('td');
  if (cell) {
    cell.classList.toggle('erp-as-complete-cell--set', !!value);
    // "○○ 처리" 글은 그 완료일일 때만 맞다. 비우거나 날짜를 바꾸면 지운다.
    const doneBy = cell.querySelector<HTMLElement>('.erp-as-done-by');
    if (doneBy && (!value || doneBy.dataset.doneDate !== String(value))) doneBy.remove();
  }
  input.closest('.erp-pro-order-card__row')?.classList.toggle('erp-as-complete-row--set', !!value);
}

export function syncDateFieldVisuals(orderId: string, field: string, value: string): void {
  const tileCards = new Set<Element>();
  getDateInputsForOrder(orderId, field).forEach((input) => {
    const tile = input.closest('.erp-as-date-tile');
    if (tile) {
      const card = tile.closest('.erp-as-mobile-card');
      if (card) tileCards.add(card);
      return;
    }
    if (field === 'as_visit_date') paintVisitPlace(input, !!value);
    if (field === 'as_completed_date') paintCompletedPlace(input, value);
  });
  tileCards.forEach((card) => refreshAsCardDateTiles(card, field, value));
  if (field === 'as_visit_date') syncVisitPendingButtons(orderId, !!value);
}

export function syncDateFieldInputs(orderId: string, field: string, value: string): void {
  const normalizedValue = value || '';
  getDateInputsForOrder(orderId, field).forEach((input) => {
    input.value = normalizedValue;
    const state = getDateFieldSaveState(input);
    state.savedValue = normalizedValue;
    if (state.pendingValue === normalizedValue) {
      state.pendingValue = null;
    }
  });
  syncDateFieldVisuals(orderId, field, normalizedValue);
}
