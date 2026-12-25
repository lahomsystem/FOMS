/** 변경 기록 한 줄을 카드로 그린다. */
import { html, NOTHING, setHtml } from '../../shell/html';
import type { Html } from '../../shell/html';

export interface ChangeEvent {
  id: number;
  order_id: number;
  event_type: string;
  is_override?: boolean;
  customer_name?: string | null;
  when?: string | null;
  what_label?: string | null;
  how_text?: string | null;
  reason?: string | null;
}

export function cardOf(event: ChangeEvent, onRevert: (event: ChangeEvent) => void): Element {
  const isReverted = event.event_type === 'CHANGE_REVERTED';
  const card = elementOf(html`
    <div class="event-card card${isReverted ? ' reverted' : ''}${event.is_override ? ' override' : ''}">
      <div class="card-body">
        ${headOf(event, isReverted)}
        <div class="mb-2"><span class="badge bg-info">${event.what_label}</span></div>
        <div class="event-change mb-2">${event.how_text}</div>
        ${event.reason ? reasonOf(event.reason) : NOTHING}
        ${isReverted ? NOTHING : REVERT_BUTTON}
      </div>
    </div>
  `);
  card.querySelector('button')?.addEventListener('click', () => { onRevert(event); });
  return card;
}

/** 조각을 화면에 붙일 요소로 바꾼다. */
export function elementOf(content: Html): Element {
  const holder = document.createElement('div');
  setHtml(holder, content);
  return holder.firstElementChild ?? holder;
}

const REVERT_BUTTON = html`
  <div class="text-end">
    <button type="button" class="btn btn-sm btn-outline-warning"><i class="fas fa-undo"></i> 되돌리기</button>
  </div>
`;

function headOf(event: ChangeEvent, isReverted: boolean): Html {
  const order = `/edit/${encodeURIComponent(event.order_id)}?open=erp-order`;
  return html`
    <div class="d-flex justify-content-between align-items-start mb-2">
      <div>
        <strong class="text-primary"><a href="${order}" target="_blank">${event.customer_name}</a></strong>
        ${event.is_override ? html`<span class="badge badge-override ms-2">긴급 권한 사용</span>` : NOTHING}
        ${isReverted ? html`<span class="badge bg-secondary ms-2">되돌림</span>` : NOTHING}
      </div>
      <div class="event-meta"><i class="far fa-clock"></i> ${event.when}</div>
    </div>
  `;
}

function reasonOf(reason: string): Html {
  return html`<div class="event-reason"><strong><i class="fas fa-info-circle"></i> 사유:</strong> <span>${reason}</span></div>`;
}
