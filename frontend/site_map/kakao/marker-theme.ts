/** 핀의 색과 글, 같은 자리에 겹친 주문 표시. */
import { html } from '../../shell/html';
import type { Html } from '../../shell/html';
import { OVERLAP_COLOR, STATUS_COLORS, STATUS_FALLBACK_COLOR } from './state';
import type { MapOrder, MapPin } from './state';

export interface PillTheme {
  bg: string;
  border: string;
  text: string;
}

// AS 지도의 분류 색. 주문 카드의 분류 표시(.as-bucket-badge)와 같은 색이어야 한다.
const AS_BUCKET_COLORS: Record<string, string> = {
  visit_confirmed: '#2b8a3e', pending: '#d9480f',
  unassigned: '#495057', paid_unconfirmed: '#7048e8'
};

// AS 지도의 핀 색. 옅은 바탕끼리 지도 위에서 뭉개지지 않게 테두리를 같은 계열의 더 진한 색으로 두른다.
const AS_BUCKET_PILL_THEME: Record<string, PillTheme> = {
  visit_confirmed: { bg: '#b2f2bb', border: '#69db7c', text: '#2b8a3e' },   // 초록
  pending: { bg: '#ffd8a8', border: '#ffa94d', text: '#d9480f' },          // 주황
  unassigned: { bg: '#a5d8ff', border: '#4dabf7', text: '#1971c2' },       // 파랑. 회색은 지도에 묻힌다.
  paid_unconfirmed: { bg: '#d0bfff', border: '#9775fa', text: '#5f3dc4' }  // 보라
};

/** AS 지도에 찍는 주문인지. 분류는 서버가 AS 지도에만 넣어 준다. */
export function isAsPoint(m: MapOrder): boolean {
  return !!m && m.as_bucket != null;
}

export function asBucketColor(m: MapOrder): string {
  return AS_BUCKET_COLORS[String(m.as_bucket || '')] || '#495057';
}

export function statusColor(m: MapOrder): string {
  return STATUS_COLORS[String(m.status || '').toUpperCase()] || STATUS_FALLBACK_COLOR;
}

/** 방문일과 남은 날. 지났거나 사흘 안이면 빨갛게 보인다. 주문 카드와 같은 규칙이다. */
export function asVisitHtml(m: MapOrder): Html {
  if (!m.as_visit_date) return html`<span class="foms-kmap-as-undecided">미정</span>`;
  const dday = m.as_visit_dday;
  if (dday == null) return html`${m.as_visit_date}`;
  if (dday < 0) return html`${m.as_visit_date} <span class="foms-kmap-as-danger">${-dday}일 지남</span>`;
  const label = dday === 0 ? 'D-DAY' : 'D-' + dday;
  return html`${m.as_visit_date} <span class="${dday <= 3 ? 'foms-kmap-as-danger' : 'foms-kmap-as-dday'}">${label}</span>`;
}

/** 여러 건을 늘어놓을 때 쓰는 짧은 방문일. '월/일' 이나 '미정' 이다. */
export function asVisitShort(m: MapOrder): string {
  const parts = String(m.as_visit_date || '').slice(0, 10).split('-');
  if (parts.length === 3 && parts[0]?.length === 4) {
    return Number(parts[1]) + '/' + Number(parts[2]);
  }
  return m.as_visit_date ? String(m.as_visit_date) : '미정';
}

function managerTheme(m: MapOrder): PillTheme | null {
  const bg = String(m.manager_bg_color || '').trim();
  const source = String(m.manager_bg_source || '').trim();
  if (!bg || source !== 'palette') return null;
  return { bg, border: '#ffffff', text: String(m.manager_text_color || '#000000').trim() || '#000000' };
}

/** 핀 색. AS 분류 · 담당자 · 겹침 · 상태 차례로 먼저 맞는 것을 쓴다. 겹친 AS 주문은 xN 이 따로 보이므로 분류 색을 남긴다. */
export function markerTheme(m: MapPin): PillTheme {
  const asTheme = isAsPoint(m) ? AS_BUCKET_PILL_THEME[String(m.as_bucket || '')] : null;
  const theme = asTheme || managerTheme(m);
  if (theme) return theme;
  if (m.__dupSize > 1) {
    return { bg: OVERLAP_COLOR, border: '#e29ab7', text: '#6c2845' };
  }
  return { bg: statusColor(m), border: '#ffffff', text: '#ffffff' };
}

/** 같은 자리인지 가리는 열쇠. 서버가 준 것이 없으면 주소, 주소도 없으면 좌표로 만든다. */
function duplicateKey(m: MapOrder): string | null {
  const meta = m.duplicate_location_group_key || m.duplicate_address_group_key || m.duplicate_group_key;
  if (meta) return 'meta:' + meta;
  const addr = String(m.address || '').trim();
  if (addr && addr !== '-' && addr !== '주소없음') {
    return 'addr:' + addr.split(/\s+/).join(' ').toLowerCase();
  }
  if (m.latitude == null || m.longitude == null) return null;
  return 'coord:' + Number(m.latitude).toFixed(6) + ':' + Number(m.longitude).toFixed(6);
}

/** 주문마다 같은 자리에 몇 건이 있고 그중 몇째인지 적는다. */
export function annotateDuplicates(markers: MapOrder[]): asserts markers is MapPin[] {
  const pins = markers as MapPin[];
  const groups: Record<string, MapPin[]> = {};
  pins.forEach(function (m) {
    const key = duplicateKey(m);
    m.__dupKey = key;
    if (key) (groups[key] = groups[key] || []).push(m);
  });
  Object.values(groups).forEach(function (items) {
    items.forEach(function (m, i) {
      m.__dupSize = items.length;
      m.__dupIndex = i + 1;
    });
  });
  pins.forEach(function (m) {
    if (!m.__dupSize) { m.__dupSize = 1; m.__dupIndex = 1; }
  });
}
