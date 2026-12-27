/** 화면이 들고 있는 마지막 보낸 기록으로 칩을 그리고, 카톡으로 갔는지 문자로 갔는지 아직 모르면 1분 뒤에 한 번 묻는다. */
import { buildChip, buildShareChip, parseWhen } from './trace_chip';
import type { SentRecord } from './trace_chip';

/** 주문 화면이 열릴 때 받아 둔 주문 내용. 여기 적은 것만 본다. */
interface OrderData {
  alimtalk_measurement?: SentRecord | null;
  alimtalk_share?: SentRecord | null;
  [key: string]: unknown;
}

declare global {
  interface Window { __erpLastStructuredData?: OrderData | null }
}

interface ChannelAnswer {
  success?: boolean;
  data?: { checked?: boolean; channel?: string | null } | null;
}

/** 카톡이 실패해야 문자로 바뀌므로 바로 물으면 알 수 없다. 서버도 같은 값을 쓰고, 더 일찍 물으면 too_early 로 답한다. */
const PROBE_DELAY_MS = 60 * 1000;

let probeTimer: ReturnType<typeof setTimeout> | null = null;
let isProbing = false;

/** 지금 주문 번호. 태블릿 실측 화면에는 ORDER_ID 가 없어 칩 자리에 적힌 번호를 읽는다. 아직 저장 전이면 0 이다. */
export function shownOrderId(): number {
  const global = parseInt(String(window.ORDER_ID || '0'), 10) || 0;
  if (global) return global;
  const slot = document.querySelector('[data-erp-alimtalk-trace-order]');
  const owned = slot ? slot.getAttribute('data-erp-alimtalk-trace-order') : '';
  return parseInt(String(owned || '0'), 10) || 0;
}

/** 마지막으로 보낸 실측 예약 안내. */
function sentRecord(): SentRecord | null {
  const sd = window.__erpLastStructuredData;
  if (!sd || typeof sd !== 'object') return null;
  const record = sd.alimtalk_measurement;
  return record && typeof record === 'object' ? record : null;
}

/** 마지막으로 보낸 공유 링크. */
function shareRecord(): SentRecord | null {
  const sd = window.__erpLastStructuredData;
  if (!sd || typeof sd !== 'object') return null;
  const record = sd.alimtalk_share;
  return record && typeof record === 'object' ? record : null;
}

/** 공유 링크 기록을 갈아 넣는다. null 이면 지운다. */
function storeShareRecord(record: SentRecord | null | undefined): void {
  if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
    window.__erpLastStructuredData = {}; // noqa: FOMS1 — 주문 화면의 다른 스크립트와 함께 보는 자리
  }
  if (record && typeof record === 'object') {
    window.__erpLastStructuredData.alimtalk_share = record;
  } else {
    delete window.__erpLastStructuredData.alimtalk_share;
  }
}

/** 예약 안내 기록을 갈아 넣는다. null 이면 지운다. 태블릿은 한 화면에서 주문을 바꾸므로, 안 지우면 앞 주문의 기록이 남는다. */
function storeRecord(record: SentRecord | null | undefined): void {
  if (!window.__erpLastStructuredData || typeof window.__erpLastStructuredData !== 'object') {
    window.__erpLastStructuredData = {}; // noqa: FOMS1 — 주문 화면의 다른 스크립트와 함께 보는 자리
  }
  if (record && typeof record === 'object') {
    window.__erpLastStructuredData.alimtalk_measurement = record;
  } else {
    delete window.__erpLastStructuredData.alimtalk_measurement;
  }
}

/** 보낸 뒤 지난 밀리초. 보낸 시각을 모르면 null 이다. */
function elapsedMs(record: SentRecord | null): number | null {
  if (!record || !record.sent_at) return null;
  const sent = parseWhen(record.sent_at);
  if (isNaN(sent)) return null;
  return Date.now() - sent;
}

/** 칩 자리를 모두 다시 그린다. */
export function renderChips(): void {
  // 주문 화면의 발송 기록 줄(erp-send-trace.js)도 같은 기록을 읽는다. 칩 자리가 없는 화면에서도 알려야 그 줄이 바뀐다.
  if (typeof document.dispatchEvent === 'function' && typeof CustomEvent === 'function') {
    document.dispatchEvent(new CustomEvent('foms:send-trace-refresh'));
  }
  const slots = document.querySelectorAll('[data-erp-alimtalk-trace]');
  if (!slots.length) return;
  const record = sentRecord();
  for (let i = 0; i < slots.length; i += 1) {
    const slot = slots[i]!;
    const compact = slot.getAttribute('data-erp-alimtalk-trace') === 'compact';
    slot.textContent = '';
    slot.appendChild(buildChip(record, compact));
    const shareChip = buildShareChip(shareRecord(), compact);
    if (shareChip) slot.appendChild(shareChip);
  }
}

/** 보내기는 했는데 카톡인지 문자인지 아직 묻지 않은 기록인지 본다. */
function needsProbe(record: SentRecord | null): boolean {
  if (!record || record.error || !record.message_id) return false;
  return !record.channel_checked_at;
}

/** 카톡으로 갔는지 문자로 갔는지 서버에 한 번 묻는다. 위조 요청을 막는 머리글은 바탕 화면이 fetch 에 붙인다. */
function probe(): void {
  const orderId = shownOrderId();
  const record = sentRecord();
  if (!orderId || isProbing || !needsProbe(record)) return;
  isProbing = true;
  fetch('/api/kakao/alimtalk/confirm-channel/' + orderId, {
    method: 'POST',
    credentials: 'same-origin',
  })
    .then(function (res) { return res.json(); })
    .then(function (body: ChannelAnswer | null) {
      if (!body || !body.success || !body.data || !body.data.checked) return;
      const current = sentRecord();
      if (!current) return;
      current.channel = body.data.channel || null;
      current.channel_checked_at = current.channel_checked_at || new Date().toISOString();
      storeRecord(current);
      renderChips();
    })
    .catch(function () { /* 못 물었으면 화면을 그대로 둔다. 주문을 다시 열 때 또 묻는다. */ })
    .finally(function () { isProbing = false; });
}

/** 보낸 지 1분이 되는 때에 묻도록 맞춰 둔다. 이미 맞춰 둔 것이 있으면 바꾼다. */
export function scheduleProbe(): void {
  const record = sentRecord();
  if (probeTimer) {
    clearTimeout(probeTimer);
    probeTimer = null;
  }
  if (!needsProbe(record)) return;
  const elapsed = elapsedMs(record);
  const wait = elapsed === null ? PROBE_DELAY_MS : Math.max(0, PROBE_DELAY_MS - elapsed);
  probeTimer = setTimeout(function () {
    probeTimer = null;
    probe();
  }, wait);
}

/** 보내기 스크립트가 방금 남은 기록을 실어 보낸다. 서버에 다시 묻지 않고 칩을 고친다. */
export function onTraceUpdate(ev: Event): void {
  storeRecord(ev && (ev as CustomEvent).detail ? (ev as CustomEvent).detail.record : null);
  renderChips();
  scheduleProbe();
}

/** 공유 링크 스크립트가 방금 남은 기록을 실어 보낸다. 기록이 비었으면 공유 칩을 지운다. */
export function onShareUpdate(ev: Event): void {
  storeShareRecord(ev && (ev as CustomEvent).detail ? (ev as CustomEvent).detail.record : null);
  renderChips();
}

/** 주문 내용이 화면보다 늦게 오므로 다 온 뒤에 다시 그린다. */
export function onDataLoaded(): void {
  renderChips();
  scheduleProbe();
}
