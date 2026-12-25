/** 사진 · 메모 · 일정 · 주문 정보 · 금액 칸을 그린다. */
import { escapeHtml, formatWon, recomputeTotals } from './amounts';
import {
  ATTACHMENT_CATEGORY_OPTIONS,
  CONSTRUCTION_TYPE_OPTIONS,
  WORKFLOW_STAGE_OPTIONS,
  ordererSelectOptions,
} from './choices';
import { amountField, checkboxField, selectField, textAreaField, textField, timeControlGroup } from './fields';
import { factory2Contract, orderFlagLock } from './order-flags';
import {
  constructionWorkersSplit,
  constructionWorkersText,
  flagValue,
  notesValue,
  partyValue,
  scheduleValue,
  workflowStage,
} from './order-values';
import { formEl, state } from './state';

/** 사진을 올리는 단추와 올린 사진이 놓일 자리. 사진은 나중에 불러와 채운다. */
export function renderPhotosCard(): string {
  return (
    '<section class="foms-tmf__section">' +
    '<h5 class="foms-tmf__title">현장 사진</h5>' +
    '<div class="foms-tmf__uploads">' +
    '<select class="foms-tmf__finput foms-tmf__uploadcat" data-tmf-photo-cat aria-label="첨부 분류">' +
    ATTACHMENT_CATEGORY_OPTIONS.map(function (o) {
      return '<option value="' + escapeHtml(o[0]) + '">' + escapeHtml(o[1]) + "</option>";
    }).join("") +
    "</select>" +
    '<label class="foms-tmf__uploadbtn"><i class="fas fa-camera" aria-hidden="true"></i><span>카메라 촬영</span>' +
    '<input type="file" accept="image/*" capture="environment" data-tmf-upload="scene" hidden></label>' +
    '<label class="foms-tmf__uploadbtn"><i class="fas fa-images" aria-hidden="true"></i><span>갤러리 선택</span>' +
    '<input type="file" accept="image/*,video/*" multiple data-foms-no-capture data-tmf-upload="scene" hidden></label>' +
    "</div>" +
    '<div class="foms-tmf__photos" data-tmf-photos><div class="foms-tmf__photo-loading">사진 불러오는 중…</div></div>' +
    "</section>"
  );
}

/** 특이사항 셋과 비고 가운데 적혀 있는 칸의 수. 접어 두었을 때 배지로 보인다. */
function notesFilledCount(): number {
  let n = 0;
  ["phone_note", "address_note", "measurement_note"].forEach(function (k) {
    if (String(notesValue(k)).trim()) n += 1;
  });
  if (String(state && state.notes ? state.notes : "").trim()) n += 1;
  return n;
}

function renderNotesBadge(): string {
  const n = notesFilledCount();
  if (n > 0) return '<span class="foms-tmf__badge">작성 ' + n + "</span>";
  return '<span class="foms-tmf__badge-none">없음</span>';
}

export function refreshNotesBadge(): void {
  const host = formEl()?.querySelector("[data-tmf-notes-badge]");
  if (host) host.innerHTML = renderNotesBadge();
}

export function renderNotesCard(): string {
  return (
    '<details class="foms-tmf__section foms-tmf__acc" data-tmf-notes-acc>' +
    '<summary class="foms-tmf__acc-summary"><span class="foms-tmf__title">특이사항 · 비고</span>' +
    '<span class="foms-tmf__acc-summary-right">' +
    '<span class="foms-tmf__acc-badge" data-tmf-notes-badge>' +
    renderNotesBadge() +
    "</span>" +
    '<i class="fas fa-chevron-down foms-tmf__acc-chev" aria-hidden="true"></i>' +
    "</span></summary>" +
    '<div class="foms-tmf__acc-body">' +
    '<div class="foms-tmf__formgrid">' +
    textAreaField("연락처 특이사항", "phone_note", notesValue("phone_note"), { full: true, rows: 2 }) +
    textAreaField("주소 특이사항", "address_note", notesValue("address_note"), { full: true, rows: 2 }) +
    textAreaField("실측 특이사항", "measurement_note", notesValue("measurement_note"), { full: true, rows: 2 }) +
    textAreaField("비고 (현장 메모)", "notes", state.notes || "", {
      full: true,
      rows: 3,
      placeholder: "현장 특이사항 · 시공 참고 메모",
    }) +
    "</div></div></details>"
  );
}

export function renderScheduleCard(): string {
  return (
    '<section class="foms-tmf__section">' +
    '<h5 class="foms-tmf__title">일정</h5>' +
    '<div class="foms-tmf__formgrid">' +
    textField("실측일", "measurement_date", scheduleValue("measurement", "date"), {
      placeholder: "예: 2026-07-11 (여러 날짜는 쉼표로)",
    }) +
    timeControlGroup("실측시간", "measurement_time_select", "measurement_time", "measurement") +
    textField("시공일", "construction_date", scheduleValue("construction", "date"), {
      placeholder: "예: 2026-07-24",
    }) +
    timeControlGroup("시공시간", "construction_time_select", "construction_time", "construction") +
    "</div></section>"
  );
}

/** 긴급이면 긴급 사유 칸이, 지방이면 지방주문 구분 칸이 함께 열린다. */
function renderOrderFlags(): string {
  const urgent = !!flagValue("urgent");
  const regional = !!state.top.is_regional;
  return (
    '<div class="foms-tmf__checkrow">' +
    checkboxField("긴급 발주", "urgent", urgent) +
    checkboxField("자가 실측", "self_measurement", !!state.top.is_self_measurement) +
    checkboxField("지방 주문", "regional", regional, orderFlagLock("regional")) +
    checkboxField(factory2Contract(), "factory2", !!flagValue("factory2"), orderFlagLock("factory2")) +
    "</div>" +
    '<div class="foms-tmf__ffield foms-tmf__ffield--full" data-tmf-urgent-field' +
    (urgent ? "" : " hidden") +
    '><label class="foms-tmf__flabel">긴급 사유</label>' +
    '<input class="foms-tmf__finput" type="text" autocomplete="off" data-tmf-field="urgent_reason" value="' +
    escapeHtml(flagValue("urgent_reason") || "") +
    '" placeholder="예: 시공일 임박/현장 변경/자재 이슈"></div>' +
    '<div data-tmf-ctype-field' +
    (regional ? "" : " hidden") +
    ">" +
    selectField(
      "지방주문 구분",
      "construction_type",
      state.top.construction_type,
      CONSTRUCTION_TYPE_OPTIONS,
      { full: true, disabled: !regional }
    ) +
    "</div>"
  );
}

/** 발주사 칸 둘. 목록에서 고르거나 직접 적는다. 쓰지 않는 쪽은 숨긴다. */
function renderOrderer(): string {
  const ordererName = partyValue("orderer", "name");
  const direct = state.ordererDirect;
  const selectVal = direct ? "" : ordererName;
  return (
    '<div class="foms-tmf__ffield" data-tmf-orderer-wrap="select"' +
    (direct ? " hidden" : "") +
    '><label class="foms-tmf__flabel">발주사</label>' +
    '<select class="foms-tmf__finput" data-tmf-field="orderer_select">' +
    ordererSelectOptions().map(function (o) {
      const sel = String(o[0]) === String(selectVal) ? " selected" : "";
      return '<option value="' + escapeHtml(o[0]) + '"' + sel + ">" + escapeHtml(o[1]) + "</option>";
    }).join("") +
    "</select></div>" +
    '<div class="foms-tmf__ffield" data-tmf-orderer-wrap="direct"' +
    (direct ? "" : " hidden") +
    '><label class="foms-tmf__flabel">발주사 직접 입력값</label>' +
    '<input class="foms-tmf__finput" type="text" autocomplete="off" data-tmf-field="orderer" value="' +
    escapeHtml(direct ? ordererName : "") +
    '" placeholder="발주사 직접 입력"></div>'
  );
}

function renderConstructionWorkers(): string {
  return textAreaField("시공 담당자 (여러 명은 줄바꿈/쉼표)", "construction_workers", constructionWorkersText(), {
    full: true,
    rows: 2,
    placeholder: "예: 홍길동, 김철수",
    readonly: constructionWorkersSplit(),
    note: constructionWorkersSplit() ? "품목마다 다르게 정한 주문이에요. 출고표에서 고쳐 주세요" : "",
  });
}

/** 접어 두는 주문 정보. 접수 · 표시 · 발주사 · 담당 · 단계를 모두 고칠 수 있다. */
export function renderOrderInfoCard(): string {
  return (
    '<details class="foms-tmf__section foms-tmf__acc">' +
    '<summary class="foms-tmf__acc-summary"><span class="foms-tmf__title">주문 정보 (접수·발주·담당·단계)</span>' +
    '<i class="fas fa-chevron-down foms-tmf__acc-chev" aria-hidden="true"></i></summary>' +
    '<div class="foms-tmf__acc-body">' +
    '<div class="foms-tmf__formgrid">' +
    textField("접수일", "received_date", state.top.received_date, { type: "date" }) +
    textField("접수시간", "received_time", state.top.received_time, { type: "time" }) +
    "</div>" +
    renderOrderFlags() +
    '<div class="foms-tmf__checkrow">' +
    checkboxField("발주사 직접 입력", "orderer_direct", state.ordererDirect) +
    "</div>" +
    '<div class="foms-tmf__formgrid">' +
    renderOrderer() +
    textField("담당자", "manager", partyValue("manager", "name")) +
    selectField("단계 (Workflow)", "workflow_stage", workflowStage(), WORKFLOW_STAGE_OPTIONS) +
    "</div>" +
    renderConstructionWorkers() +
    "</div></details>"
  );
}

export function renderAmountsCard(): string {
  const t = recomputeTotals();
  const a = state.amounts;
  return (
    '<section class="foms-tmf__section">' +
    '<h5 class="foms-tmf__title">금액</h5>' +
    '<div class="foms-tmf__kvgrid">' +
    '<div class="foms-tmf__kv"><b>출고가 (품목+배송−할인)</b><span data-tmf-derived="shipping">' +
    formatWon(t.shipping_price) +
    "</span></div>" +
    '<div class="foms-tmf__kv foms-tmf__kv--accent"><b>잔금 = 출고가 − 예약금</b><span data-tmf-derived="balance">' +
    formatWon(t.balance_amount) +
    "</span></div>" +
    "</div>" +
    '<div class="foms-tmf__formgrid">' +
    amountField("예약금 (선금)", "deposit", a.deposit, { placeholder: "0" }) +
    amountField("할인", "discount", a.discount, { placeholder: "0" }) +
    textField("자유입력 항목명", "__free_text__", a.freeText, { placeholder: "예: 배송비" }) +
    amountField("자유입력 금액 (배송비)", "free_amount", a.freeAmount, { placeholder: "0" }) +
    textField("현금영수증", "__cash_receipt__", a.cashReceipt, { placeholder: "발행 정보/번호" }) +
    "</div>" +
    textAreaField("잔금 메모", "__balance_note__", a.balanceNote, { full: true, rows: 2 }) +
    '<p class="foms-tmf__amount-note">출고가·잔금은 항목 금액·예약금·자유입력·할인으로 자동 계산됩니다.</p>' +
    "</section>"
  );
}

/** 채널톡으로 보낼 글을 만들고 보내는 단추들. */
export function renderConversionCard(): string {
  return (
    '<section class="foms-tmf__section">' +
    '<h5 class="foms-tmf__title">변환 텍스트 · 채널톡</h5>' +
    // 알림톡을 보낸 흔적은 erp-alimtalk-trace.js 가 이 자리에 그린다. 자리가 좁아 짧은 모양을 쓰고, 누르는 이력 창은 없다.
    '<div class="erp-alimtalk-trace-slot" data-erp-alimtalk-trace="compact" ' +
    'data-erp-alimtalk-trace-order="' + escapeHtml(String((state && state.orderId) || "")) + '"></div>' +
    '<div class="foms-tmf__convo-actions">' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm" data-tmf-gen-text>' +
    '<i class="fas fa-wand-magic-sparkles" aria-hidden="true"></i><span>변환 텍스트 생성</span></button>' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm" data-tmf-copy-text>' +
    '<i class="fas fa-copy" aria-hidden="true"></i><span>복사</span></button>' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm" data-tmf-push-measurement>' +
    '<i class="fas fa-comment-dots" aria-hidden="true"></i><span>실측 PUSH (영발)</span></button>' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm" data-tmf-push-drawing>' +
    '<i class="fas fa-compass-drafting" aria-hidden="true"></i><span>도면 PUSH (발주)</span></button>' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm erp-alimtalk-send-btn" data-tmf-alimtalk-send>' +
    '<i class="fas fa-comment-dots" aria-hidden="true"></i><span>알림톡 발송</span></button>' +
    '<button type="button" class="foms-btn foms-btn--secondary foms-btn--sm erp-share-open-btn" data-tmf-share-open>' +
    '<i class="fas fa-link" aria-hidden="true"></i><span>고객 공유</span></button>' +
    "</div>" +
    '<textarea class="foms-tmf__textarea foms-tmf__convo-text" data-tmf-conversion rows="6" readonly ' +
    'placeholder="[변환 텍스트 생성]을 누르면 현재 원장 내용이 채널톡용 텍스트로 만들어집니다.">' +
    // 글은 [변환 텍스트 생성]을 눌러야만 만든다. 한 번 만든 글은 다른 탭에 다녀와도 그대로 남긴다.
    escapeHtml((state && state.convText) || "") +
    "</textarea>" +
    "</section>"
  );
}
