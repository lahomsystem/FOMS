/** 추천받은 AS 를 카드로 그린다. */
import type { Html } from '../../shell/html';
import { NOTHING, html } from '../../shell/html';

interface Linked {
  as_order_id: number;
  as_info_id?: number | null;
  customer_name?: string;
  applied_date?: string;
}

interface Recommendation {
  as_order_id: number;
  as_info_id?: number | null;
  customer_name?: string;
  address?: string;
  lat?: number | null;
  lng?: number | null;
  current_visit_date?: string | null;
  score_text?: string;
  will_apply_workers?: string[];
  already_scheduled?: boolean;
  linked_from_shipment_order_id?: number | null;
  /** 서버가 안전하게 걸러 그린 AS 기록. */
  as_timeline_html?: string;
}

/** 추천의 기준이 된 시공 주문 하나. */
export interface Target {
  order_id: number;
  customer_name?: string;
  address?: string;
  lat?: number | null;
  lng?: number | null;
  message?: string;
  linked_as_schedules?: Linked[];
  recommendations?: Recommendation[];
}

export function linkedRows(targets: Target[]): Html[] {
  return targets.flatMap((target) => (target.linked_as_schedules ?? []).map((linked) => html`
    <div class="d-flex flex-wrap align-items-center gap-2 border rounded px-2 py-1 mb-1">
      <span>AS #${linked.as_order_id} ${linked.customer_name}</span>
      <span class="text-muted">${linked.applied_date}</span>
      <button type="button" class="btn btn-sm btn-outline-danger js-shipment-as-rec-cancel" data-shipment-order-id="${target.order_id}" data-as-order-id="${linked.as_order_id}" data-as-info-id="${linked.as_info_id}">삭제</button>
    </div>`));
}

function mapButton(target: Target, found: Recommendation): Html {
  const [refLat, refLng, lat, lng] = [target.lat, target.lng, found.lat, found.lng].map(Number);
  if (![refLat, refLng, lat, lng].every(Number.isFinite)) return NOTHING;
  return html`
    <button type="button" class="btn btn-sm btn-outline-info js-shipment-as-rec-map"
      data-ref-lat="${refLat}" data-ref-lng="${refLng}" data-ref-address="${target.address}" data-ref-name="${target.customer_name}"
      data-lat="${lat}" data-lng="${lng}" data-address="${found.address}" data-name="${found.customer_name}"
      data-score-text="${found.score_text}"><i class="fas fa-map"></i> 지도</button>`;
}

function applyButton(target: Target, found: Recommendation): Html {
  const linked = Boolean(found.linked_from_shipment_order_id);
  return html`
    <button type="button" class="btn btn-sm btn-primary js-shipment-as-rec-apply" ${linked ? 'disabled' : ''}
      data-shipment-order-id="${target.order_id}" data-as-order-id="${found.as_order_id}" data-as-info-id="${found.as_info_id}"
      data-already-scheduled="${found.already_scheduled ? '1' : '0'}">${linked ? '다른 출고에 연결됨' : '추가'}</button>`;
}

function card(target: Target, found: Recommendation): Html {
  const badge = found.linked_from_shipment_order_id ? html`<span class="badge bg-secondary ms-1">이미 추가됨</span>` : NOTHING;
  return html`
    <div class="border rounded p-2 mb-2 small js-asrec-card" data-as-order-id="${found.as_order_id}">
      <div class="row g-2 align-items-stretch">
        <div class="col-12 col-md-6 asrec-card-meta">
          <div class="fw-bold">AS #${found.as_order_id} ${found.customer_name}${badge}</div>
          <div class="text-muted">${found.address}</div>
          <div class="mt-2">현재 방문일: <span class="js-asrec-visit">${found.current_visit_date || '(없음)'}</span></div>
          <div>${found.score_text}</div>
          <div class="mt-1">적용 시 시공자: ${found.will_apply_workers?.join(', ') || '시공자 공란으로 적용'}</div>
          <div class="js-asrec-err text-danger mt-1"></div>
          <div class="d-flex flex-wrap align-items-center gap-2 mt-2">${applyButton(target, found)}${mapButton(target, found)}</div>
        </div>
        <div class="col-12 col-md-6 asrec-card-content">
          <div class="border rounded bg-light h-100 p-2">
            <div class="asrec-timeline-slot" role="region" aria-label="AS 기록 타임라인" data-asrec-timeline="${target.order_id}-${found.as_order_id}"></div>
          </div>
        </div>
      </div>
    </div>`;
}

/** 기준 주문 하나와 그 추천들. 좁은 화면에서는 접어 두고 머리를 눌러 편다. */
export function targetGroup(target: Target): Html {
  const found = target.recommendations ?? [];
  const bodyId = `asrec-m-${target.order_id}`;
  const warning = (className: string): Html => (target.message ? html`<div class="${className}">${target.message}</div>` : NOTHING);
  return html`
    <div class="card mb-3 asrec-target-group border">
      <button type="button" class="card-header py-2 px-3 d-lg-none btn btn-light w-100 text-start border-0 rounded-0 d-flex justify-content-between align-items-center" data-bs-toggle="collapse" data-bs-target="#${bodyId}" aria-expanded="false">
        <span class="text-primary"><strong>출고 #${target.order_id}</strong> · ${target.customer_name} · ${target.address} · 추천 ${found.length}건</span>
        <span class="text-muted small">펼침</span>
      </button>
      <div class="card-header py-2 d-none d-lg-block border-bottom-0 bg-white">
        <span class="text-primary"><strong>출고 #${target.order_id}</strong> ${target.customer_name} <span class="small">${target.address}</span></span>
        ${warning('small text-warning mt-1')}
      </div>
      <div id="${bodyId}" class="collapse asrec-target-detail">
        <div class="card-body py-2 border-top">
          ${warning('d-lg-none small text-warning mb-2')}
          <div class="text-muted small d-lg-none mb-2">${target.address}</div>
          ${found.length ? NOTHING : html`<div class="text-muted small">추천 후보가 없거나 주소/경로 조건을 만족하지 않습니다.</div>`}
          ${found.map((one) => card(target, one))}
        </div>
      </div>
    </div>`;
}

/** 카드마다 서버가 그려 준 AS 기록을 넣는다. */
export function fillTimelines(targets: Target[], groups: Element): void {
  for (const target of targets) {
    for (const found of target.recommendations ?? []) {
      const slot = groups.querySelector(`[data-asrec-timeline="${target.order_id}-${found.as_order_id}"]`);
      if (slot) slot.innerHTML = found.as_timeline_html || '<div class="text-muted small">기록 없음</div>';
    }
  }
}
