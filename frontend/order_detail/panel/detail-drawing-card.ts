/** 상세의 도면 카드. 도면 단계에서는 지금 할 일을, 컨펌이 끝난 뒤에는 수정 요청 단추를 보여 준다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { CAN_EDIT_ERP } from './core';
import { managerNames } from './detail-info';
import type { DrawingEvent, OrderData } from './detail-types';
import { htmlAsWritten } from './html-as-written';
import type { Labels, OrderId } from './types';

type PageWithMe = Window & { MY_TEAM?: string; MY_NAME?: string; MY_ROLE?: string };

/** 보는 사람이 이 주문에서 할 수 있는 일. */
function viewerOf(sd: OrderData) {
  const { MY_TEAM, MY_NAME, MY_ROLE } = window as PageWithMe;
  const isAdmin = MY_ROLE === 'ADMIN';
  const isDrawingTeam = MY_TEAM === 'DRAWING';
  const isManager = (managerNames(sd.parties?.manager) as unknown[]).includes(MY_NAME);
  const isSalesSide = MY_TEAM === 'SALES' || isManager || isAdmin;
  const mayAssign = CAN_EDIT_ERP || isDrawingTeam || isAdmin;
  return {
    mayAssign,
    seesAssignButton: mayAssign && (isSalesSide || isDrawingTeam),
    mayAskRevision: CAN_EDIT_ERP && isSalesSide,
  };
}

function assigneesOf(sd: OrderData): string {
  const people = Array.isArray(sd.drawing_assignees) ? sd.drawing_assignees : [];
  const saved = sd.assignments?.drawing_assignee_user_ids;
  const ids = (Array.isArray(saved) ? saved : []).map(Number).filter(Number.isFinite);
  const names = people.map((one) => one.name).filter(Boolean).join(', ');
  return names || (ids.length ? `${ids.length}명 지정` : '') || (people.length ? '미지정' : '');
}

const BADGES: Record<string, Html> = {
  TRANSFERRED: html`<span class="badge bg-warning text-dark ms-2">확정 대기중</span>`,
  RETURNED: html`<span class="badge bg-danger ms-2">수정 요청됨</span>`,
};

const TASKS: Labels = {
  TRANSFERRED: '주문 담당자가 고객컨펌 완료 또는 수정 요청을 선택해야 합니다.',
  RETURNED: '도면 담당자가 요청사항 반영 후 수정본을 전달해야 합니다.',
  CONFIRMED: '고객컨펌 완료가 기록됐습니다. 다음 단계 진행을 확인해 주세요.',
};

const EVENTS: Labels = {
  TRANSFER: '도면 전달',
  REQUEST_REVISION: '수정 요청',
  CANCEL_TRANSFER: '전달 취소',
  REVISION_CANCELLED: '수정요청 취소',
  CONFIRM_RECEIPT: '고객컨펌 완료',
  ERP_ORDER_CHANGED: '주문 변경',
};

/** 도면팀이 아직 확인했다고 표시하지 않은 수정 요청의 수. */
const uncheckedCount = (history: (DrawingEvent | null)[]): number =>
  history.filter((one) => one?.action === 'REQUEST_REVISION' && !one.review_check?.checked).length;

function latestHtml(history: (DrawingEvent | null)[]): Html {
  const latest = history[history.length - 1];
  const waiting = uncheckedCount(history);
  return htmlAsWritten`
                  <div class="bg-white border rounded p-2 mb-2">
                    <div class="small text-muted mb-1">최근 이벤트</div>
                    <div class="small fw-semibold">${EVENTS[latest?.action || ''] || '이력 없음'} · ${latest?.by_user_name || '-'}</div>
                    <div class="small text-muted">${latest?.transferred_at || latest?.at || '-'}</div>
                    <div class="small mt-1"><span class="badge bg-light text-dark border">${waiting > 0 ? `미완료 요청 ${waiting}건` : '미완료 요청 없음'}</span></div>
                  </div>`;
}

function linksHtml(orderId: OrderId, returned: boolean): Html {
  const requests = returned
    ? htmlAsWritten`<a class="btn btn-outline-danger" href="/erp/drawing-workbench/${orderId}?tab=requests">
                          <i class="fas fa-list-check"></i> 요청사항 바로보기
                        </a>`
    : '';
  return htmlAsWritten`
                  <div class="d-flex flex-wrap gap-2">
                    <a class="btn btn-primary" href="/erp/drawing-workbench/${orderId}?tab=${returned ? 'requests' : 'timeline'}">
                      <i class="fas fa-comments"></i> 도면 창구 열기
                    </a>
                    ${requests}
                  </div>`;
}

function summaryHtml(orderId: OrderId, sd: OrderData): Html {
  const { mayAssign, seesAssignButton } = viewerOf(sd);
  const status = sd.drawing_status || 'PENDING';
  const assignees = assigneesOf(sd);
  const history = Array.isArray(sd.drawing_transfer_history) ? sd.drawing_transfer_history : [];
  const task = assignees ? TASKS[status] || '도면 담당자가 도면 전달을 진행해 주세요.' : '도면 담당자를 먼저 지정해야 합니다.';
  const assignBtn = seesAssignButton
    ? html`<button class="btn btn-outline-primary btn-sm" onclick="openDraftsmanAssignModal(${orderId})"><i class="fas fa-user-plus"></i> 담당자 지정</button>`
    : '';
  return htmlAsWritten`
            <div class="col-12">
              <div class="card bg-light border-primary">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-2">
                    <h5 class="card-title fw-bold text-primary mb-1">
                      <i class="fas fa-drafting-compass"></i> 도면 창구 요약
                      ${BADGES[status] || html`<span class="badge bg-secondary ms-2">작업중</span>`}
                    </h5>
                    <p class="mb-0 text-muted small">
                      도면 담당: <strong>${assignees || '미지정'}</strong>
                      ${assignBtn}
                      ${mayAssign ? '' : html`<span class="text-muted small ms-1">(수정 권한 없음)</span>`}
                    </p>
                  </div>
                  <div class="bg-white border rounded p-2 mb-2">
                    <div class="small fw-semibold mb-1"><i class="fas fa-bolt text-primary"></i> 지금 필요한 작업</div>
                    <div class="small text-dark">${task}</div>
                  </div>${latestHtml(history)}${linksHtml(orderId, status === 'RETURNED')}
                    </div>
                </div>
              </div>
            </div>`;
}

/** 컨펌이 끝난 도면. 수정 요청 단추는 영업 쪽에만 보인다. */
function doneHtml(orderId: OrderId, sd: OrderData): Html {
  const { mayAskRevision } = viewerOf(sd);
  const reviseBtn = html`<button class="btn btn-warning" onclick="openRevisionRequestModal(${orderId})"><i class="fas fa-undo"></i> 수정 요청</button>`;
  const hint = html`<div class="text-muted small mt-2"><i class="fas fa-info-circle"></i> 수정 요청 시 도면 전달 상태로 복귀하고 도면팀에 알림이 전달됩니다.</div>`;
  return htmlAsWritten`
            <div class="col-12">
              <div class="card bg-light border-success">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-center flex-wrap gap-2">
                    <h5 class="card-title fw-bold text-success mb-0">
                      <i class="fas fa-drafting-compass"></i> 도면 완료
                      <span class="badge bg-success ms-2">도면 완료</span>
                    </h5>
                    ${mayAskRevision ? reviseBtn : ''}
                  </div>
                  ${mayAskRevision ? hint : ''}
                </div>
              </div>
            </div>`;
}

export function drawingCardHtml(orderId: OrderId, sd: OrderData): Html {
  const stage = sd.workflow?.stage;
  if (stage === 'DRAWING') return summaryHtml(orderId, sd);
  return stage === 'CONFIRM' && sd.drawing_status === 'CONFIRMED' ? doneHtml(orderId, sd) : NOTHING;
}
