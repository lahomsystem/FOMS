/** 휴대폰 카드의 날짜 칸에 요일과 남은 날을 적고, 두 곳의 날짜 칸을 맞춘다. */
import { getDateFieldSaveState } from './date-fields';
import { syncVisitPendingButtons } from './marks';
import { getDateInputsForOrder, orderIdOf } from './orders';

// ── 모바일 v2 날짜 타일(A안 2단 날짜) 표기 ─────────────────────────────
// 표기 규칙 SSOT = foms/services/as_dashboard_display.py build_as_mobile_date_view
// (첫 렌더). 여기는 저장 직후 같은 규칙으로 다시 그린다 — 한쪽만 바꾸면 새로고침 전후
// 글자가 달라진다. 'YYYY-MM-DD' 는 손으로 쪼갠다: new Date(iso) 는 UTC 자정으로 읽혀
// 기기 시간대에 따라 하루 밀린다. '오늘'은 브라우저 시계가 아니라 서버 KST 값
// (#as-dashboard-config[data-as-today])이다.
const AS_TILE_WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
const AS_TILE_DAY_MS = 86400000;

function parseAsIsoDate(value) {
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

function getAsTodayParsed() {
  const cfg = document.getElementById('as-dashboard-config');
  return parseAsIsoDate(cfg ? cfg.dataset.asToday : '');
}

function formatAsTileDate(parsed) {
  return `${parsed.m}월 ${parsed.d}일 (${AS_TILE_WEEKDAYS[new Date(parsed.utc).getUTCDay()]})`;
}

// 타일 머리 오른쪽 칸: 'N일 지남' 배지가 연도 꼬리표보다 우선(좁은 칸에 둘 다 못 넣는다).
function renderAsTileMeta(tile, input, overdueDays, yearTag) {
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

/**
 * 카드 한 장의 방문·완료 타일을 다시 그린다. 완료일이 바뀌면 방문 타일의 '지남' 배지도
 * 바뀌므로 두 타일을 함께 본다. overrideField/overrideValue = 방금 바뀐 필드의 값
 * (응답 동기화 경로는 입력값보다 서버값이 정답이다).
 */
function refreshAsCardDateTiles(card, overrideField, overrideValue) {
  if (!card) return;
  const today = getAsTodayParsed();
  const inputs = {};
  card.querySelectorAll('.erp-as-date-tile .editable-date-as').forEach((input) => {
    inputs[input.dataset.field] = input;
  });
  const valueOf = (field) => {
    if (field === overrideField) return overrideValue || '';
    return inputs[field] ? (inputs[field].value || '') : '';
  };
  const hasCompleted = !!valueOf('as_completed_date');
  ['as_visit_date', 'as_completed_date'].forEach((field) => {
    const input = inputs[field];
    const tile = input ? input.closest('.erp-as-date-tile') : null;
    if (!tile) return;
    const value = valueOf(field);
    const parsed = parseAsIsoDate(value);
    tile.classList.toggle('is-set', !!value);
    tile.classList.toggle('is-empty', !value);
    const textEl = tile.querySelector('.erp-as-date-tile__text');
    if (textEl) textEl.textContent = value ? (parsed ? formatAsTileDate(parsed) : value) : '날짜 선택';
    let overdueDays = 0;
    if (field === 'as_visit_date' && parsed && today && !hasCompleted && parsed.utc < today.utc) {
      overdueDays = Math.round((today.utc - parsed.utc) / AS_TILE_DAY_MS);
    }
    const yearTag = parsed && today && parsed.y !== today.y ? `${parsed.y}년` : '';
    renderAsTileMeta(tile, input, overdueDays, yearTag);
  });
}

export function syncDateFieldVisuals(orderId, field, value) {
  const hasValue = !!value;
  const tileCards = [];
  getDateInputsForOrder(orderId, field).forEach((input) => {
    // 모바일 v2 타일은 행 클래스(.erp-pro-order-card__row)가 없다 — 타일 경로로 따로 그린다.
    const tile = input.closest('.erp-as-date-tile');
    if (tile) {
      const card = tile.closest('.erp-as-mobile-card');
      if (card && tileCards.indexOf(card) === -1) tileCards.push(card);
      return;
    }
    const cell = input.closest('td');
    const cardRow = input.closest('.erp-pro-order-card__row');
    if (field === 'as_visit_date') {
      if (cell) cell.classList.toggle('erp-as-visit-cell--set', hasValue);
      if (cardRow) cardRow.classList.toggle('erp-as-visit-row--set', hasValue);
    }
    if (field === 'as_completed_date') {
      if (cell) {
        cell.classList.toggle('erp-as-complete-cell--set', hasValue);
        // "○○ 처리" 글은 그 완료일일 때만 맞다 — 비우거나 날짜를 바꾸면 지운다.
        const doneBy = cell.querySelector('.erp-as-done-by');
        if (doneBy && (!hasValue || doneBy.dataset.doneDate !== String(value))) doneBy.remove();
      }
      if (cardRow) cardRow.classList.toggle('erp-as-complete-row--set', hasValue);
    }
  });
  tileCards.forEach((card) => refreshAsCardDateTiles(card, field, value));
  if (field === 'as_visit_date') {
    syncVisitPendingButtons(orderId, hasValue);
  }
}

export function syncDateFieldInputs(orderId, field, value) {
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
