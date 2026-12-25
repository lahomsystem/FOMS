/** 주문 상세를 불러와 그린다. */
import { CAN_EDIT_ERP, formatScheduleDateTimeDisplay } from './core';
import { __attachmentsCache, __attachmentsCacheAt, __drawingCurrentFilesByOrder, __orderDetailLoadGen } from './attachment-list';

/** API가 HTML(401/404/500)을 돌려주면 r.json()이 SyntaxError를 던짐. JSON일 때만 파싱 */
export async function safeJsonFetch(url, fallback) {
  const r = await fetch(url);
  const ct = r.headers.get('content-type') || '';
  if (!r.ok || !ct.includes('application/json')) {
    if (!r.ok) console.warn('Order detail API non-OK:', url, r.status);
    return fallback;
  }
  try {
    return await r.json();
  } catch (e) {
    console.error('JSON parse error for', url, e);
    return fallback;
  }
}

const __orderDetailPayloadCache = {};

/**
 * 상세 payload를 경량 JSON API에서 lazy fetch (첫 오픈 1회만 요청, 이후 메모리 캐시).
 * 서버 fragment에 50행분 payload를 선적재하던 것을 제거하고, 패널을 열 때만 가져온다.
 * 반환 shape는 기존 preload와 동일({success, structured_data, role_assignees}).
 */
async function fetchOrderDetailPayload(orderId) {
  if (__orderDetailPayloadCache[orderId]) {
    return __orderDetailPayloadCache[orderId];
  }
  const payload = await safeJsonFetch(`/api/orders/${orderId}/detail-payload`, null);
  if (payload && payload.success) {
    __orderDetailPayloadCache[orderId] = payload;
  }
  return payload;
}

export async function loadOrderDetail(orderId) {
  const container = document.getElementById(`order-detail-content-${orderId}`);
  if (!container) return;
  /** 2단 첨부까지 반영 완료 */
  if (container.dataset.loaded === '1') return;
  /** 1단 셸만 있고 첨부 API 진행 중이면 중복 페인트 방지 */
  if (container.dataset.shellLoaded === '1' && container.dataset.attachPhase === 'loading') return;
  /** 셸은 이미 있고 첨부만 에러 상태 → 셸/폼 상태를 보존한 채 첨부만 재시도 */
  if (container.dataset.shellLoaded === '1' && container.dataset.attachPhase === 'error') {
    const retryGen = (__orderDetailLoadGen[orderId] || 0) + 1;
    __orderDetailLoadGen[orderId] = retryGen;
    try {
      performance.mark('erp-detail-load-start:' + orderId);
      // 재시도 시 셸은 이미 렌더된 상태이므로 동일 시점 mark 로 shell-time 기준을 맞춘다.
      performance.mark('erp-detail-shell:' + orderId);
    } catch (e) {}
    container.dataset.attachPhase = 'loading';
    delete container.dataset.attachError;
    const itemCountStr = container.dataset.itemCount || '0';
    await window.patchOrderDetailAttachments(orderId, Number(itemCountStr), retryGen);
    return;
  }

  /** 가드 통과 후에만 세대 번호 증가: early return 경로는 건드리지 않음 */
  const gen = (__orderDetailLoadGen[orderId] || 0) + 1;
  __orderDetailLoadGen[orderId] = gen;
  try { performance.mark('erp-detail-load-start:' + orderId); } catch (e) {}

  try {
    /** 캐시 미스일 때만 로딩 표시(재오픈/캐시 히트 시 깜빡임 방지) */
    if (!__orderDetailPayloadCache[orderId]) {
      container.innerHTML = '<div class="text-muted small">로딩 중...</div>';
    }
    const preloaded = await fetchOrderDetailPayload(orderId);
    let structured = preloaded;
    /** true면 2단에서 GET /attachments 로 패치 */
    let attachmentsPending = true;
    let preloadedAttachmentsPayload = null;

    if (preloaded && preloaded.success && preloaded.attachments !== undefined) {
      attachmentsPending = false;
      preloadedAttachmentsPayload = preloaded.attachments;
    }

    if (!structured || !structured.success) {
      container.innerHTML = '<div class="text-danger small">상세 정보를 불러올 수 없습니다. 새로고침 후 다시 시도하세요.</div>';
      return;
    }

    const sd = (structured && structured.structured_data) || {};
    const customer = (((sd.parties || {}).customer || {}).name) || '-';
    const orderer = (((sd.parties || {}).orderer || {}).name) || '-';
    const phone = (((sd.parties || {}).customer || {}).phone) || '-';
    // 주소: address_full 우선, 없으면 address_main + address_detail 조합, 없으면 address_main만
    const site = sd.site || {};
    const addressFull = site.address_full || '';
    const addressMain = site.address_main || '';
    const addressDetail = site.address_detail || '';
    const address = addressFull || (addressMain && addressDetail ? `${addressMain} ${addressDetail}`.trim() : addressMain) || addressDetail || '-';
    // 특이사항: notes 객체에서 읽기 (erpbeta 저장 경로와 일치)
    const notes = sd.notes || {};
    const addressNote = (notes.address_note || '').trim();
    const phoneNote = (notes.phone_note || '').trim();
    const measureNote = (notes.measurement_note || '').trim();
    const measure = formatScheduleDateTimeDisplay(
      (((sd.schedule || {}).measurement || {}).date) || '',
      (((sd.schedule || {}).measurement || {}).time) || ''
    );
    const construct = formatScheduleDateTimeDisplay(
      (((sd.schedule || {}).construction || {}).date) || '',
      (((sd.schedule || {}).construction || {}).time) || ''
    );
    // MULTI-MGR-01: 담당자 여러 명(대표가 맨 앞) — 서버 order_manager_names 와 같은 규칙.
    const managerNames = (function (m) { m = m && typeof m === 'object' ? m : { name: m }; const p = String(m.name || '').split(/[,/\n]/).map(function (s) { return s.trim(); }).filter(Boolean); if (p.length === 1 && Array.isArray(m.names) && m.names.indexOf(p[0]) !== -1) { return [p[0]].concat(m.names.filter(function (n) { return n !== p[0]; })); } return p; })((sd.parties || {}).manager);
    const stage = (((sd.workflow || {}).stage)) || '-';
    __drawingCurrentFilesByOrder[orderId] = Array.isArray(sd.drawing_current_files) ? sd.drawing_current_files : [];

    // 첨부: 2단에서 채움. 프리로드에 attachments 가 있으면 즉시 파싱
    let aList = [];
    if (!attachmentsPending && preloadedAttachmentsPayload !== null) {
      aList = window.parseAttachmentsPayload(
        Array.isArray(preloadedAttachmentsPayload)
          ? { success: true, attachments: preloadedAttachmentsPayload }
          : preloadedAttachmentsPayload
      );
    }
    __attachmentsCache[orderId] = attachmentsPending ? [] : aList;
    if (!attachmentsPending) __attachmentsCacheAt[orderId] = Date.now();

    // 제품 항목: erporder 와 같은 목록+상세(Master-Detail). 왼쪽 목록에서 고르면 오른쪽에 그 제품만 보인다.
    // 1건이면 목록 없이 상세 카드만. 금액(출고가·예약금·잔금)은 주문 합계라 제품마다 반복하지 않고 한 번만 둔다.
    const items = (sd.items || []) || [];
    let itemsHtml = '';
    const safeValue = (val) => {
      if (val === null || val === undefined || val === '') return '';
      return String(val).trim();
    };
    // 목록+상세는 공용 도우미(static/js/foms/order-items-md.js). 없으면(로드 실패) 예전처럼 세로로 쌓는다.
    const itemsMd = window.FomsOrderItemsMD;
    const multiItems = items.length > 1 && !!itemsMd;
    if (items.length > 0) {
      if (typeof window.__orderDetailImageGroups === 'undefined') window.__orderDetailImageGroups = {};
      window.__orderDetailImageGroups[orderId] = [];
      const cards = [];
      items.forEach((item, idx) => {
        let specW = item.spec_width || '';
        let specD = item.spec_depth || '';
        let specH = item.spec_height || '';
        if (!specW && !specD && !specH && item.spec) {
          const specStr = String(item.spec || '').trim();
          const parts = specStr.split(/[xX*×]/).map(s => s.trim());
          if (parts.length >= 3) { specW = parts[0]; specD = parts[1]; specH = parts[2]; }
          else if (parts.length === 2) { specW = parts[0]; specD = parts[1]; }
          else if (parts.length === 1) { specW = parts[0]; }
        }
        const priceVal = item.price != null && item.price !== '' ? (Number(item.price) ? Number(item.price).toLocaleString('ko-KR') : String(item.price)) : '';
        const productName = window.escapeHtml(safeValue(item.product_name || item.name) || '-');
        const itemAtts = aList.filter(a => Number(a.item_index) === idx);
        let attachPanelHtml;
        if (attachmentsPending) {
          window.__orderDetailImageGroups[orderId][idx] = [];
          attachPanelHtml = '<div class="dw-attach-panel dw-attach-panel--loading" id="order-detail-item-attach-' + orderId + '-' + idx + '"><div class="small fw-semibold text-muted mb-2"><i class="fas fa-image"></i> 실측 첨부 파일</div><div class="text-muted small py-1"><span class="spinner-border spinner-border-sm me-1" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div></div>';
        } else {
          const imageAtts = itemAtts.filter(window.orderDetailIsImageFile);
          window.__orderDetailImageGroups[orderId][idx] = imageAtts;
          attachPanelHtml = window.buildDwAttachPanelHtml(orderId, idx, itemAtts);
        }

        const navHtml = multiItems
          ? itemsMd.nav(idx, items.length)
          : `<span class="badge bg-light text-dark border">항목 ${idx + 1}</span>`;

        cards.push(`
            <div class="dw-product-main-card">
              <div class="dw-product-main-head">
                <div class="dw-product-main-name">${productName}</div>
                ${navHtml}
              </div>
              <div class="dw-product-split">
                <div class="dw-product-info-form">
                  <div class="row g-2">
                    <div class="col-12">
                      <label class="form-label mb-1 small text-primary">제품명</label>
                      <input class="form-control form-control-sm" value="${productName}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-3">
                      <label class="form-label mb-1 small text-primary">규격 W(폭)</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(specW) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-3">
                      <label class="form-label mb-1 small text-primary">규격 D(깊이)</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(specD) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-3">
                      <label class="form-label mb-1 small text-primary">규격 H(높이)</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(specH) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">내부</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(item.internal) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">색상</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(item.color) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">옵션</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(item.option_detail || item.options) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">손잡이</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(item.handle) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">기타 / 설치위치</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(safeValue(item.misc) || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-md-6">
                      <label class="form-label mb-1 small text-primary">항목 금액(원)</label>
                      <input class="form-control form-control-sm" value="${window.escapeHtml(priceVal || '-')}" readonly title="클릭하면 값이 복사됩니다.">
                    </div>
                    <div class="col-12">
                      <label class="form-label mb-1 small text-primary">추가 입력</label>
                      <textarea class="form-control form-control-sm" rows="3" readonly title="클릭하면 값이 복사됩니다.">${window.escapeHtml(safeValue(item.extra_input))}</textarea>
                    </div>
                  </div>
                </div>
                ${attachPanelHtml}
              </div>
            </div>`);
      });

      const amountHtml = `
                  <div class="d-flex flex-column align-items-end gap-2 mt-3 erp-amount-block">
                    <div class="d-flex justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <span class="fw-bold text-nowrap">출고가</span>
                      <div class="badge bg-primary text-end erp-amount-value" id="erp-items-total-${orderId}">0원</div>
                    </div>
                    <div class="d-flex justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <label for="erp-deposit-amount-${orderId}" class="form-label mb-0 fw-bold text-nowrap">예약금(선금)</label>
                      <input type="text" id="erp-deposit-amount-${orderId}" inputmode="numeric" placeholder="0원" maxlength="24" readonly class="erp-amount-value erp-amount-value--deposit">
                    </div>
                    <div id="erp-remaining-section-${orderId}" class="d-none justify-content-between justify-content-md-end align-items-center gap-2 w-100 od-amount-row">
                      <label class="form-label mb-0 fw-bold text-nowrap">잔금</label>
                      <div class="erp-amount-value erp-amount-value--balance text-end" id="erp-remaining-amount-${orderId}">0원</div>
                    </div>
                  </div>`;

      itemsHtml = (multiItems ? itemsMd.render(items, cards) : `<div class="mt-2">${cards.join('')}</div>`) + amountHtml;
    } else {
      itemsHtml = '<div class="text-muted mt-3">제품 항목 없음</div>';
    }

    let attachmentsHtml = '';
    if (attachmentsPending) {
      attachmentsHtml = '<div class="order-detail-attach-loading gap-2 text-muted small py-2"><span class="spinner-border spinner-border-sm" role="status"></span><span class="visually-hidden">불러오는 중</span>불러오는 중…</div>';
    } else if (aList.length > 0) {
      attachmentsHtml = window.buildMainAttachThumbsHtml(orderId, aList);
    } else {
      attachmentsHtml = '<div class="text-muted small mt-2">첨부 없음</div>';
    }

    // 모바일 여부 확인 (992px 이하)
    const isMobile = window.innerWidth <= 992;

    const basicInfoHtml = isMobile ? '' : `
            <div class="col-md-6">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold"><i class="fas fa-info-circle text-primary"></i> 기본 정보</h5>
                  <div class="erp-detail-text">
                    <div class="mb-3"><strong class="erp-detail-label">고객명:</strong> <span class="erp-detail-value">${window.escapeHtml(customer)}</span></div>
                    <div class="mb-3"><strong class="erp-detail-label">발주사:</strong> <span class="erp-detail-value">${window.escapeHtml(orderer)}</span></div>
                    <div class="mb-3"><strong class="erp-detail-label">연락처:</strong> <span class="erp-detail-value">${window.escapeHtml(phone)}</span></div>
                    <div class="mb-3"><strong class="erp-detail-label">주소:</strong> <span class="erp-detail-value">${window.escapeHtml(address)}</span></div>
                  </div>
                </div>
              </div>
            </div>`;

    const notesHtml = [
      phoneNote && `<div class="mb-3"><strong class="erp-detail-label">연락특이:</strong> <span class="erp-detail-value">${window.escapeHtml(phoneNote)}</span></div>`,
      addressNote && `<div class="mb-3"><strong class="erp-detail-label">주소특이:</strong> <span class="erp-detail-value">${window.escapeHtml(addressNote)}</span></div>`,
      measureNote && `<div class="mb-3"><strong class="erp-detail-label">실측특이:</strong> <span class="erp-detail-value">${window.escapeHtml(measureNote)}</span></div>`
    ].filter(Boolean).join('');

    const scheduleHtml = `
            <div class="${isMobile ? 'col-12' : 'col-md-6'}">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold"><i class="fas fa-calendar text-primary"></i> 일정 및 특이사항</h5>
                  <div class="erp-detail-text">
                    ${isMobile ? '' : `<div class="mb-3"><strong class="erp-detail-label">실측일:</strong> <span class="erp-detail-value">${window.escapeHtml(measure)}</span></div>
                    <div class="mb-3"><strong class="erp-detail-label">시공일:</strong> <span class="erp-detail-value">${window.escapeHtml(construct)}</span></div>`}
                    ${notesHtml}
                  </div>
                </div>
              </div>
            </div>`;

    const roleAssigneesHtml = window.buildOrderRoleAssigneesHtml(
      window.resolveOrderRoleAssignees(structured, preloaded)
    );

    // 도면 전달 버튼 (DRAWING 단계일 때만)
    let actionHtml = '';
    if (stage === 'DRAWING') {
      const canEdit = typeof CAN_EDIT_ERP !== 'undefined' && CAN_EDIT_ERP;
      const drawingStatus = sd.drawing_status || 'PENDING'; // PENDING, TRANSFERRED, CONFIRMED
      const assignees = Array.isArray(sd.drawing_assignees) ? sd.drawing_assignees : [];
      const assignments = sd.assignments || {};
      const assigneeIds = Array.isArray(assignments.drawing_assignee_user_ids)
        ? assignments.drawing_assignee_user_ids.map(x => Number(x)).filter(x => Number.isFinite(x))
        : [];
      const hasAssignee = assignees.length > 0 || assigneeIds.length > 0;
      const isDrawingTeam = (window.MY_TEAM === 'DRAWING');
      const isSalesTeam = (window.MY_TEAM === 'SALES');
      // Manager matches current user name? or admin
      const isManager = managerNames.indexOf(window.MY_NAME) !== -1;
      const isAdmin = (window.MY_ROLE === 'ADMIN');
      const canDrawingAssign = canEdit || isDrawingTeam || isAdmin;

      // P0-21: User.name(자기수정 가능) 이 innerHTML 로 들어가므로 escape.
      const assigneeNames = window.escapeHtml(
        assignees.map(u => u.name).filter(Boolean).join(', ')
      ) || (assigneeIds.length ? `${assigneeIds.length}명 지정` : '');

      const drawHistory = Array.isArray(sd.drawing_transfer_history) ? sd.drawing_transfer_history : [];
      const revisionRequests = drawHistory
        .filter(h => h && h.action === 'REQUEST_REVISION')
        .slice()
        .reverse();
      const uncheckedRequestCount = revisionRequests.filter((h) => {
        const rc = (h && h.review_check && typeof h.review_check === 'object') ? h.review_check : {};
        return !rc.checked;
      }).length;

      // 1. 도면 담당자 지정 버튼 (수정 권한 + 영업/담당자/관리자/도면팀)
      let assignBtn = '';

      if (canDrawingAssign && (isSalesTeam || isManager || isAdmin || isDrawingTeam)) {
        assignBtn = '<button class="btn btn-outline-primary btn-sm" onclick="openDraftsmanAssignModal(' + orderId + ')"><i class="fas fa-user-plus"></' + 'i> 담당자 지정</' + 'button>';
      }

      let statusBadge = '<span class="badge bg-secondary ms-2">작업중</span>';
      if (drawingStatus === 'TRANSFERRED') {
        statusBadge = '<span class="badge bg-warning text-dark ms-2">확정 대기중</span>';
      } else if (drawingStatus === 'RETURNED') {
        statusBadge = '<span class="badge bg-danger ms-2">수정 요청됨</span>';
      }

      let currentTaskText = '도면 담당자가 도면 전달을 진행해 주세요.';
      if (!hasAssignee) currentTaskText = '도면 담당자를 먼저 지정해야 합니다.';
      else if (drawingStatus === 'TRANSFERRED') currentTaskText = '주문 담당자가 고객컨펌 완료 또는 수정 요청을 선택해야 합니다.';
      else if (drawingStatus === 'RETURNED') currentTaskText = '도면 담당자가 요청사항 반영 후 수정본을 전달해야 합니다.';
      else if (drawingStatus === 'CONFIRMED') currentTaskText = '고객컨펌 완료가 기록됐습니다. 다음 단계 진행을 확인해 주세요.';

      const latestEvent = drawHistory.length ? drawHistory[drawHistory.length - 1] : null;
      const latestAction = (latestEvent && latestEvent.action) || '';
      const latestActionLabels = { TRANSFER: '도면 전달', REQUEST_REVISION: '수정 요청', CANCEL_TRANSFER: '전달 취소',
        REVISION_CANCELLED: '수정요청 취소', CONFIRM_RECEIPT: '고객컨펌 완료', ERP_ORDER_CHANGED: '주문 변경' };
      const latestActionLabel = latestActionLabels[latestAction] || '이력 없음';
      const latestWho = latestEvent ? window.escapeHtml(latestEvent.by_user_name || '-') : '-';
      const latestWhen = latestEvent ? window.escapeHtml(latestEvent.transferred_at || latestEvent.at || '-') : '-';
      const requestSummary = uncheckedRequestCount > 0
        ? `미완료 요청 ${uncheckedRequestCount}건`
        : '미완료 요청 없음';
      const workbenchTab = drawingStatus === 'RETURNED' ? 'requests' : 'timeline';
      const workbenchUrl = `/erp/drawing-workbench/${orderId}?tab=${encodeURIComponent(workbenchTab)}`;

      actionHtml = `
            <div class="col-12">
              <div class="card bg-light border-primary">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-2">
                    <h5 class="card-title fw-bold text-primary mb-1">
                      <i class="fas fa-drafting-compass"></i> 도면 창구 요약
                      ${statusBadge}
                    </h5>
                    <p class="mb-0 text-muted small">
                      도면 담당: <strong>${assigneeNames || '미지정'}</strong>
                      ${assignBtn}
                      ${!canDrawingAssign ? '<span class="text-muted small ms-1">(수정 권한 없음)</span>' : ''}
                    </p>
                  </div>
                  <div class="bg-white border rounded p-2 mb-2">
                    <div class="small fw-semibold mb-1"><i class="fas fa-bolt text-primary"></i> 지금 필요한 작업</div>
                    <div class="small text-dark">${window.escapeHtml(currentTaskText)}</div>
                  </div>
                  <div class="bg-white border rounded p-2 mb-2">
                    <div class="small text-muted mb-1">최근 이벤트</div>
                    <div class="small fw-semibold">${latestActionLabel} · ${latestWho}</div>
                    <div class="small text-muted">${latestWhen}</div>
                    <div class="small mt-1"><span class="badge bg-light text-dark border">${requestSummary}</span></div>
                  </div>
                  <div class="d-flex flex-wrap gap-2">
                    <a class="btn btn-primary" href="${workbenchUrl}">
                      <i class="fas fa-comments"></i> 도면 창구 열기
                    </a>
                    ${drawingStatus === 'RETURNED'
              ? `<a class="btn btn-outline-danger" href="/erp/drawing-workbench/${orderId}?tab=requests">
                          <i class="fas fa-list-check"></i> 요청사항 바로보기
                        </a>`
              : ''}
                  </div>
                    </div>
                </div>
              </div>
            </div>`;
    } else if (stage === 'CONFIRM' && (sd.drawing_status || '') === 'CONFIRMED') {
      // 컨펌 후 수정요청 진입로 — 축약 블록: "도면 완료" 라벨 + [수정 요청](영업측만, TRANSFERRED
      // 분기와 동일 조건 canEdit && (sales/manager/admin)). 도면팀측 버튼은 렌더 안 함.
      const canEdit = typeof CAN_EDIT_ERP !== 'undefined' && CAN_EDIT_ERP;
      const isSalesTeam = (window.MY_TEAM === 'SALES');
      const isManager = managerNames.indexOf(window.MY_NAME) !== -1;
      const isAdmin = (window.MY_ROLE === 'ADMIN');
      const reviseBtn = (canEdit && (isSalesTeam || isManager || isAdmin))
        ? '<button class="btn btn-warning" onclick="openRevisionRequestModal(' + orderId + ')"><i class="fas fa-undo"></' + 'i> 수정 요청</' + 'button>'
        : '';
      actionHtml = `
            <div class="col-12">
              <div class="card bg-light border-success">
                <div class="card-body">
                  <div class="d-flex justify-content-between align-items-center flex-wrap gap-2">
                    <h5 class="card-title fw-bold text-success mb-0">
                      <i class="fas fa-drafting-compass"></i> 도면 완료
                      <span class="badge bg-success ms-2">도면 완료</span>
                    </h5>
                    ${reviseBtn}
                  </div>
                  ${reviseBtn ? '<div class="text-muted small mt-2"><i class="fas fa-info-circle"></' + 'i> 수정 요청 시 도면 전달 상태로 복귀하고 도면팀에 알림이 전달됩니다.</div>' : ''}
                </div>
              </div>
            </div>`;
    }

    container.innerHTML = `
          <div class="row g-3 erp-order-detail">
            ${basicInfoHtml}
            ${scheduleHtml}
            ${roleAssigneesHtml}
            ${actionHtml}
            <div class="col-12">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold mb-3"><i class="fas fa-box text-primary"></i> 제품 항목</h5>
                  ${itemsHtml}
                </div>
              </div>
            </div>
            <div class="col-12">
              <div class="card">
                <div class="card-body">
                  <h5 class="card-title fw-bold mb-3"><i class="fas fa-paperclip text-primary"></i> 첨부 파일 <span class="badge bg-secondary" style="font-size: 1rem;" id="order-detail-attachments-count-${orderId}">${attachmentsPending ? '…' : (aList.length + '개')}</span></h5>
                  <div id="order-detail-attachments-slot-${orderId}">${attachmentsHtml}</div>
                </div>
              </div>
            </div>
          </div>
        `;
    try { performance.mark('erp-detail-shell:' + orderId); } catch (e) {}
    /** 재시도 경로에서 items를 다시 알기 위해 행 개수를 컨테이너에 기록 */
    container.dataset.itemCount = String(items.length);

    // 출고가 / 예약금 / 잔금 금액 주입 (sd에서 계산)
    (() => {
      const coerceAmount = (value) => {
        if (value == null) return 0;
        if (typeof value === 'object') return coerceAmount(value.amount || value.raw || 0);
        if (typeof value === 'number') return Number.isFinite(value) && value > 0 ? Math.round(value) : 0;
        const digits = String(value || '').replace(/[^0-9]/g, '');
        return digits ? parseInt(digits, 10) : 0;
      };
      const sumFreeInputFromText = (text) => {
        const raw = String(text || '').trim();
        if (!raw) return 0;
        let sum = 0;
        raw.replace(/\r\n/g, '\n').split('\n').forEach((line) => {
          const trimmed = line.trim();
          if (!trimmed) return;
          let amountPart = trimmed;
          const m = trimmed.match(/^[^:：]+[:：]\s*(.+)$/);
          if (m) amountPart = m[1].trim();
          const n = coerceAmount(amountPart);
          if (n > 0) sum += n;
        });
        return sum;
      };
      const totals = sd.totals || {};
      const itemsTotal = coerceAmount(totals.items_total) || items.reduce((s, it) => s + coerceAmount(it.price), 0);
      const depositAmt = coerceAmount((sd.payment || {}).deposit) || coerceAmount((sd.payments || {}).deposit) || coerceAmount(totals.deposit_amount);
      const discountAmt = coerceAmount((sd.payment || {}).discount) || coerceAmount((sd.totals || {}).discount_amount);
      const freeInputRaw = (sd.payment || {}).free_input
        || (sd.payments || {}).free_input?.value
        || (sd.payments || {}).free_input?.raw
        || '';
      const freeInputAmt = coerceAmount(totals.free_input_amount) || sumFreeInputFromText(freeInputRaw);
      // 출고가 = max(0, 품목합 + 자유입력(배송) - 할인). 읽기전용 상세는 이 grand total만 노출.
      const shippingPrice = coerceAmount(totals.shipping_price) || Math.max(0, itemsTotal + freeInputAmt - discountAmt);
      let remainAmt = coerceAmount(totals.final_amount) || coerceAmount(totals.balance_amount);
      if (!remainAmt) {
        remainAmt = Math.max(0, itemsTotal + freeInputAmt - depositAmt - discountAmt);
      }
      const fmtKRW = (n) => n > 0 ? n.toLocaleString('ko-KR') + '원' : '0원';
      const totalEl = document.getElementById(`erp-items-total-${orderId}`);
      const depositEl = document.getElementById(`erp-deposit-amount-${orderId}`);
      const remainEl = document.getElementById(`erp-remaining-amount-${orderId}`);
      const remainSection = document.getElementById(`erp-remaining-section-${orderId}`);
      if (totalEl) totalEl.textContent = fmtKRW(shippingPrice);
      if (depositEl) depositEl.value = depositAmt > 0 ? fmtKRW(depositAmt) : '';
      if (remainEl) remainEl.textContent = fmtKRW(remainAmt);
      // 읽기전용 상세: 할인은 출고가에 흡수 — 별도 할인 줄은 그리지 않는다.
      if (remainSection) {
        remainSection.classList.toggle('d-flex', itemsTotal > 0);
        remainSection.classList.toggle('d-none', !(itemsTotal > 0));
      }
    })();

    // 이미지 뷰어용 그룹 등록 (첨부 2단 완료 후 다시 호출됨)
    window.registerOrderDetailDrawingViewerGroups(orderId);

    // 긴급 호출은 맨 위 줄 ⚡ 공용 창(urgent-call.js)이 펼쳐 둔 이 주문을 미리 고른다(SPEC 2026-10-01).

    if (attachmentsPending) {
      container.dataset.shellLoaded = '1';
      container.dataset.attachPhase = 'loading';
      await window.patchOrderDetailAttachments(orderId, items.length, gen);
    } else {
      container.dataset.loaded = '1';
      container.dataset.attachPhase = 'done';
    }

  } catch (err) {
    console.error('주문 상세 로드 실패:', err);
    container.innerHTML = '<div class="text-danger small">로드 실패: ' + window.escapeHtml(err.message) + '</div>';
  }
}
