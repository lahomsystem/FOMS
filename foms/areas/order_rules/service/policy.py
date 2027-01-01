"""누가 주문의 무엇을 바꿀 수 있는지 정한 표와 그 판정."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import Any, Optional

from foms.core.db import get_db
from foms.services.auth.partner_scope import PARTNER_ALLOWED_POLICIES, is_partner_user, partner_can_read_order

# --------------------------------------------------------------------------- #
# 팀/역할 상수
# --------------------------------------------------------------------------- #
#: 옛 팀 이름 ``MEASURE`` 는 영업팀(SALES)으로 본다. 권한 없는 팀으로 버려두지 않는다.
_TEAM_NORMALIZE = {"MEASURE": "SALES"}

#: 회계팀(``ACCOUNTING``)은 **CS 팀이 하는 일을 모두 할 수 있다**. 그렇다고 팀 값을 CS 로 바꾸지는 않는다
#: (:func:`normalize_team`). 정산 화면(:mod:`foms.services.settlement_channel_access`)은 회계팀만 봐야 해서
#: 팀 값이 ACCOUNTING 으로 남아 있어야 한다.
_TEAM_CAPABILITY_ALIASES: dict[str, tuple[str, ...]] = {"ACCOUNTING": ("CS",)}
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

#: 보기만 하는 계정(VIEWER)에게도 여는 주소 여섯. 자기 알림 · 알림 받기 · 긴급 호출에만 쓴다. 자기 것인지는
#: 주소 함수가 다시 본다.
ANCILLARY_ALLOWLIST = frozenset({
    "MARK_OWN_NOTIFICATION_READ",
    "ARCHIVE_OWN_NOTIFICATION",
    "ACK_OWN_NOTIFICATION",
    "CREATE_OWN_PUSH_SUBSCRIPTION",
    "DELETE_OWN_PUSH_SUBSCRIPTION",
    "SEND_URGENT_CALL",
})


# --------------------------------------------------------------------------- #
# 정책 데이터 모델
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Policy:
    """쓰기 묶음 하나의 권한 정책.

    Attributes:
        policy_id: 정책 이름. 주소 목록과 화면의 단추 감추기가 함께 쓴다.
        teams: 이 팀의 STAFF 면 된다. ``"*"`` 는 모든 팀이고, 빈 tuple 이면 **팀만으로는 안 된다**.
            견주기 전에 MEASURE 는 SALES 로 보고(:data:`_TEAM_NORMALIZE`), 회계팀에는 CS 권한을 더한다
            (:data:`_TEAM_CAPABILITY_ALIASES`).
        assignment: ``"DRAWING"|"CONSTRUCTION"|"SALES"`` 면 그 일의 담당자만 된다. 담당이 한 명도 정해지지
            않은 주문은 팀만 본다. 아직 담당을 채우지 못한 주문을 아무도 못 고치는 일을 막는다.
        viewer: True 면 VIEWER 도 된다. 기본은 안 된다.
        manager_ok: MANAGER 도 되는지. False 면 ADMIN 만 된다(계정 · 운영 관리).
        anonymous: True 면 로그인하지 않아도 된다(로그인 · 가입).
        gate: 위 값으로 나타낼 수 없는 판정을 맡는 함수 이름(``"module:function"``). 적어 두면 **VIEWER 를 막은
            바로 뒤** 그 함수 혼자 정한다. ADMIN · MANAGER 는 팀을 보기 전에 통과하므로, 매니저를 막아야 하는
            정산 화면 같은 곳이 쓴다. 이때 ``teams`` 와 ``manager_ok`` 는 읽는 사람을 위한 설명일 뿐이다.
        description: 이렇게 정한 까닭.
    """

    policy_id: str
    teams: Any = ()  # tuple[str, ...] | "*"
    assignment: Optional[str] = None
    viewer: bool = False
    manager_ok: bool = True
    anonymous: bool = False
    gate: Optional[str] = None
    description: str = ""


def _p(policy_id: str, **kw: Any) -> Policy:
    return Policy(policy_id=policy_id, **kw)


#: 정책 이름 → :class:`Policy`. 주소 목록이 이 이름을 적는다.
POLICY_REGISTRY: dict[str, Policy] = {
    # --- 계정 · 세션 · 관리 --------------------------------------
    "ACCOUNT_ANON": _p("ACCOUNT_ANON", anonymous=True, viewer=True, teams="*",
                       description="login/register — pre-auth anonymous account bootstrap."),
    "ACCOUNT_SELF": _p("ACCOUNT_SELF", viewer=True, teams="*",
                       description="logout/profile/switch-back — authenticated self."),
    "ACCOUNT_ADMIN": _p("ACCOUNT_ADMIN", teams=(), manager_ok=False,
                        description="ADMIN 사용자 CRUD/impersonation — ADMIN 전용."),
    "ADMIN_OPS": _p("ADMIN_OPS", teams=(), manager_ok=False,
                    description="ops approval review / admin menu — ADMIN 전용."),
    # 협력사 화면의 쓰기(주문 등록 · 파일). 협력사 계정은 evaluate_policy 가 PARTNER_ALLOWED_POLICIES 를 보고
    # 통과시킨다. 우리 직원은 ADMIN 만 여기를 지나지만, 주소 함수의 partner_required 가 협력사가 아니라고 막는다.
    "PARTNER_PORTAL": _p("PARTNER_PORTAL", teams=(), manager_ok=False,
                         description="외부 협력사 화면 쓰기 — 협력사 계정 전용(partner_required)."),

    # --- 금융 -----------------------------------------
    "FINANCE_MUTATION": _p("FINANCE_MUTATION", teams=("CS", "SALES", "ACCOUNTING"),
                           description="settlement/cash/payment-confirm — ADMIN/MANAGER 또는 STAFF+CS/SALES/ACCOUNTING. VIEWER deny(P0-3)."),
    # 보기만 하지만 회사 전체 매출 · 미수가 나오므로 **회계팀과 ADMIN** 만 본다. 주문 상세의 입금 확인 · 현금영수증
    # 같은 일상 금융 일(FINANCE_MUTATION)은 CS · 영업도 그대로 한다. MANAGER 는 팀을 보기 전에 통과하므로
    # gate 함수가 정한다.
    "SETTLEMENT_DASHBOARD_READ": _p("SETTLEMENT_DASHBOARD_READ", teams=("ACCOUNTING",),
                                    gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                    description="정산 대시보드 열람(read-only) — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES·VIEWER deny(2026-09-03)."),
    # 네이버 정산 탭도 같은 사람만 본다. settlement_channel_access 가 정하고, 주소 함수가 한 번 더 부른다.
    "SETTLEMENT_CHANNEL_READ": _p("SETTLEMENT_CHANNEL_READ", teams=("ACCOUNTING",),
                                  gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                  description="채널(네이버) 정산 탭·API 열람 — 정본 판정은 settlement_channel_access.can_view_channel_settlement (ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF)."),
    "SETTLEMENT_CHANNEL_SYNC": _p("SETTLEMENT_CHANNEL_SYNC", teams=("ACCOUNTING",),
                                  gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                  description="채널 정산 '지금 동기화' enqueue — READ 와 같은 판정, 핸들러가 게이트로 재검사."),
    # 프리랜서 영업 수수료 쓰기: 시공비 · 요율 저장 · 차감 취소 · 마감 · 지급 완료. 정산 화면을 보는 사람(회계팀 ·
    # ADMIN)만 된다. MANAGER 가 팀을 보기 전에 통과하므로 gate 함수가 정한다.
    "SALES_COMMISSION_WRITE": _p("SALES_COMMISSION_WRITE", teams=("ACCOUNTING",),
                                 gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                 description="영업 수수료 시공비 · 요율 지정 · 차감 취소 · 마감 — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES · 프리랜서 · VIEWER deny(FCOMM-01)."),

    # 설치 시공비 쓰기: 설정 저장 · 줄 입력 · 확인 끝 · 마감 · 돈 드림.
    # 탭을 보는 사람(회계팀 · ADMIN)만 된다. MANAGER 가 팀을 보기 전에 통과하므로 gate 함수가 정한다.
    # 마감 풀기 · 돈 드림 되돌리기는 관리자만 되고, 주소 함수가 한 번 더 본다.
    "INSTALLER_PAY_WRITE": _p("INSTALLER_PAY_WRITE", teams=("ACCOUNTING",),
                              gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                              description="설치 시공비 설정 · 줄 입력 · 확인 끝 · 마감 · 돈 드림 — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES · 시공팀 · 협력사 · VIEWER deny(설치 시공비 §5.3.3)."),

    # --- 주문서 · 견적 · 일반(CS · 영업팀 모두) -----------------------
    "ERP_EDIT": _p("ERP_EDIT", teams=("CS", "SALES"),
                   description="주문 form(구조화 폼·편집 폼·담당자·상태 — §2.1 '일반 structured form' 은 CS/SALES 만, 2026-10-20)·finance-외 CS·SALES command(call-log/cs-complete/confirm/AS/estimate/measurement/address/gateway). MEASURE→SALES, ACCOUNTING→CS capability(2026-09-03)."),

    # 주문 보류: 주문을 고치는 직원에 공장의 반장을 더한다. 라우트와 화면 단추도 같은 함수를 본다.
    "ORDER_HOLD": _p("ORDER_HOLD", teams=("CS", "SALES", "PRODUCTION"),
                     gate="foms.services.order_hold.access:can_change_hold",
                     description="주문 보류 · 더 기다리기 · 풀기 — ERP_EDIT 와 같은 사람, 또는 반장(생산팀). 반장이 아닌 생산팀 · 다른 팀 · VIEWER deny. 반장이 시공일을 바꾸는 것은 핸들러가 막는다."),

    # AI 상담 초안 [보내기] · [수정하기]: ADMIN, 또는 CS 권한이 있는 팀(회계팀 포함)의 STAFF · MANAGER. 다른 팀
    # MANAGER 가 먼저 통과하지 않게 gate 함수가 정하고, 주소 함수가 같은 함수로 한 번 더 본다.
    "CS_AGENT_SEND": _p("CS_AGENT_SEND", teams=("CS",),
                        gate="foms.services.cs_agent.send_auth:can_use_send_screen",
                        description="AI 상담 초안 보내기 · 버리기 · 고칠 말 · 결과 맞추기 — ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER. VIEWER · 다른 팀 deny."),

    # 네이버 "지금 수집": ADMIN, 또는 CS 팀 STAFF · MANAGER(회계팀은 안 된다). 지난 주문 수집 · 만료일 ·
    # 전체 다시 읽기는 ADMIN_OPS 그대로다. 주소 함수가 같은 함수로 한 번 더 본다.
    "NAVER_INGEST_RUN": _p("NAVER_INGEST_RUN", teams=("CS",),
                           gate="foms.services.integrations.naver_commerce.run_now_access:can_run_ingest_now",
                           description="네이버 '지금 수집' enqueue — ADMIN, 또는 team=CS 인 STAFF · MANAGER. 회계 · 영업 · VIEWER · 협력사 deny(2026-11-11)."),

    # 협력사 거래명세서 만들기 · 발행 · 수정본 · 취소: ADMIN, 또는 CS 권한이 있는 팀의 STAFF · MANAGER. 다른 팀
    # MANAGER 가 먼저 통과하지 않게 gate 함수가 정하고, 주소 함수가 같은 함수로 다시 본다.
    "PARTNER_STATEMENT": _p("PARTNER_STATEMENT", teams=("CS",),
                            gate="foms.services.partners.statements:can_manage_statements",
                            description="협력사 거래명세서 초안 · 발행 · 수정본 · 취소 — ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER. VIEWER · 다른 팀 · 협력사 deny."),

    # --- 일반 직원 업무(모든 팀이 보고 쓴다) ----------
    "STAFF_MUTATION": _p("STAFF_MUTATION", teams="*",
                         description="structured/field/status/regional/quest/task/draft/blueprint/attachment/queue 등 전 STAFF 팀 업무. VIEWER deny."),

    # --- 생산 -----------------------------------------
    # 생산 쓰기는 관리자와 생산팀만 한다(CS · 영업은 보기만). 다른 팀 MANAGER 가 먼저 통과하지 않게 gate 함수가
    # 정하고, 주소와 화면 단추도 같은 함수를 쓴다.
    "PRODUCTION_EDIT": _p("PRODUCTION_EDIT", teams=("PRODUCTION",),
                          gate="foms.services.production.write_access:can_write_production",
                          description="production start/complete/rework/cancel/uncomplete/steps/defect/hold — ADMIN, 또는 생산팀 STAFF · MANAGER(2026-11-21). CS/회계/영업 · 도면 · 시공 · 출고 · VIEWER · 협력사 deny. rework · uncomplete · start · cancel · hold 는 핸들러가 반장 · ADMIN 으로 더 좁힌다(2026-11-28 · 11-29 답 54, part_access.can_revert_completed), complete 는 + 검수 파트 계정(can_complete_order). 전이는 STATE-PROD-01. 변경 확인(ack)은 PRODUCTION_ACK."),
    # 생산 변경 [확인했어요]: 사람마다 남기는 확인 기록이라 생산 화면을 보는 사람은 모두 된다. 주문은 바꾸지 않는다.
    # 팀은 생산 화면을 보는 팀(home_access.PRODUCTION_HOME_TEAMS)과 같고, gate 함수가 정한다.
    "PRODUCTION_ACK": _p("PRODUCTION_ACK", teams=("CS", "SALES", "PRODUCTION", "DRAWING", "CONSTRUCTION", "SHIPMENT"),
                         gate="foms.services.production.write_access:can_ack_production_change",
                         description="production change-ack(개인 확인 기록, Order 불변) — ADMIN, 또는 생산 화면 보는 팀(CS · 회계 · 영업 · 생산 · 도면 · 시공 · 출고)의 STAFF · MANAGER(2026-11-21 결정 5). VIEWER · 팀 없음 · 협력사 deny."),
    # 생산 파트 표시(도면 카드 맡기 · 기본 · 완료 · 되돌리기 · 맡기 취소 · 담당 바꾸기):
    # 여기서는 생산팀(과 ADMIN · MANAGER)인지만 본다. 자기 파트인지, 모든 파트를 할 수 있는 관리자 · 반장인지는
    # 주소 함수가 foms.services.production.part_access 로 본다. 프리랜서가 할 수 있는 일에는 넣지 않는다.
    "PRODUCTION_PART_MARK": _p("PRODUCTION_PART_MARK", teams=("PRODUCTION",),
                               description="생산 파트 표시 한 장(맡기 · 기본 · 완료 · 되돌리기 · 맡기 취소 · 담당 바꾸기) · 재단 일괄 기본 — 파트 계정(생산팀 + 계정 파트 1 ~ 4개)은 자기 파트들만, ADMIN · 반장(관리자가 체크한 생산팀 STAFF/MANAGER — 대신, 2026-11-23 §4-12 · 승인 때 고친 것 5)은 아무 파트나 · 남의 장 대신 처리(D55). 첫 카드는 제작 시작을 같이 한다. CS/SALES · 다른 팀 MANAGER · VIEWER · 협력사 · 프리랜서 deny."),

    # --- 시공 -----------------------------------------------
    "CONSTRUCTION_EDIT": _p("CONSTRUCTION_EDIT", teams=("CS", "SALES", "CONSTRUCTION"),
                            description="AS register 등 시공 team-wide(assignment 미요구)."),
    "CONSTRUCTION_ASSIGNED": _p("CONSTRUCTION_ASSIGNED", teams=("CS", "SALES", "CONSTRUCTION"),
                                assignment="CONSTRUCTION",
                                description="construction start/evidence/complete/fail — 배정된 CONSTRUCTION user ID(§2.1 line 168). backfill 전이면 team 폴백."),
    # 잘못 찍은 제품 '시공 끝' 되돌리기: 관리자 · 매니저 · CS(회계팀 포함)만. 사유가 있는지, 생산이나 시공 단계인지는
    # 주소 함수가 주문을 잠근 뒤에 본다.
    "ITEM_CONSTRUCTION_DONE_UNDO": _p("ITEM_CONSTRUCTION_DONE_UNDO", teams=("CS",),
                                      description="제품 '시공 끝' 되돌리기(items/<uid>/construction-done/undo) — ADMIN/MANAGER 또는 STAFF+CS(ACCOUNTING→CS). 영업 · 시공 · VIEWER deny."),
    # 출고 패킹 체크: ADMIN · 시공팀 STAFF · MANAGER · 생산팀 파트 계정 · 반장만 쓴다(자기 공장 줄만). "생산팀 가운데
    # 일부"는 팀만으로 나타낼 수 없어 gate 함수가 정하고, 패킹 화면과 읽기 주소도 같은 모듈(packing_access)을 쓴다.
    "PACKING_WRITE": _p("PACKING_WRITE", teams=("CONSTRUCTION", "PRODUCTION"),
                        gate="foms.services.shipment.packing_access:can_write_packing",
                        description="packing write(줄 체크 · 누락 신고 · 줄 더하기 · 상차 완료 · 출발 보고) — ADMIN, CONSTRUCTION STAFF · MANAGER, 생산팀 파트 계정 · 반장(STAFF · MANAGER 같음, 자기 공장 줄만 — 줄 공장 판정은 핸들러). 출고 · CS · 영업(프리랜서 포함) · 다른 팀 MANAGER · 파트도 반장도 아닌 생산팀(MANAGER 포함) · VIEWER · 협력사 deny(2026-11-25)."),

    # --- 도면 -------------------------------------------
    "DRAWING_ASSIGNED": _p("DRAWING_ASSIGNED", teams=("DRAWING",), assignment="DRAWING",
                           description="drawing wizard/transfer/revision/ack — DRAWING + explicit assignee ID(§2.1). backfill 전이면 team 폴백."),
    "DRAWING_TEAM": _p("DRAWING_TEAM", teams=("DRAWING",),
                       description="drawing preset(global) — DRAWING team + Admin(WIZ-PRESET-01)."),
    # 확정 뒤 제품 취소: 생산 단계에서 고객 변경을 받은 도면팀이 제품 하나와 그 도면을 바로 뺄 수 있게 CS · 영업에
    # 도면팀을 더한다(담당이 아니어도 된다).
    "ITEM_CANCEL": _p("ITEM_CANCEL", teams=("CS", "SALES", "DRAWING"),
                      description="확정 뒤 제품 취소(items/<uid>/cancel) — CS/SALES/DRAWING team-wide(2026-11-11)."),
    # 컨펌 전 도면 한 장 빼기: 도면팀 · 영업 · 관리자(ADMIN · MANAGER).
    "DRAWING_REMOVE_ONE": _p("DRAWING_REMOVE_ONE", teams=("DRAWING", "SALES"),
                             description="컨펌 전 도면 한 장 빼기(drawing/files/remove) — DRAWING/SALES team-wide + ADMIN/MANAGER(2026-12-08)."),
    # 지금 도면이 어느 제품 것인지 고르기: 도면팀 · 영업 · CS · 관리자. CS 는 주문의 시공일을 나누며 함께 고른다.
    "DRAWING_ITEM_PICK": _p("DRAWING_ITEM_PICK", teams=("CS", "DRAWING", "SALES"),
                            description="지금 도면의 제품 고르기(drawing/files/item · split/drawings) — CS/DRAWING/SALES team-wide + ADMIN/MANAGER. 프리랜서 영업은 핸들러가 막는다."),
    # 고객컨펌 완료: 도면팀은 담당이 아니어도 모든 주문에서 할 수 있다. 나머지는 주소 함수가 본다.
    "DRAWING_RECEIPT": _p("DRAWING_RECEIPT", teams=("CS", "SALES", "DRAWING"),
                          description="고객컨펌 완료(confirm-drawing-receipt) — CS/SALES/DRAWING team-wide + ADMIN/MANAGER(2026-12-21)."),

    # --- 출고 · 물류 --------------------------
    "SHIPMENT_EDIT": _p("SHIPMENT_EDIT", teams=("CS", "SALES", "SHIPMENT"),
                        description="shipment per-order update/AS-recommendation — CS/SALES/SHIPMENT team-wide."),
    # 출고 배정 저장 · AS 추천 4종: 관리자 · CS · 출고팀 STAFF · MANAGER, 영업팀은 보기만.
    "SHIPMENT_ASSIGN": _p("SHIPMENT_ASSIGN", teams=("CS", "SHIPMENT"),
                          gate="foms.services.erp_permissions:can_edit_shipment",
                          description="출고 배정 저장(shipment/update) · AS 추천/prewarm/apply/cancel — ADMIN · CS 또는 SHIPMENT 팀 STAFF · MANAGER. SALES(MEASURE) · CONSTRUCTION · VIEWER · 협력사 deny(D31)."),
    # 시공일 · 시공시간 쓰기: ERP 편집 팀 + 출고팀 STAFF · MANAGER.
    "CONSTRUCTION_SCHEDULE_EDIT": _p("CONSTRUCTION_SCHEDULE_EDIT", teams=("CS", "SALES", "SHIPMENT"),
                                     gate="foms.services.erp_permissions:can_edit_construction_schedule",
                                     description="시공일 · 시공시간 쓰기(출고 화면 협력사 희망 판 · 주문 화면 시공일 칸) — ADMIN · CS · SALES, 또는 SHIPMENT 팀 STAFF · MANAGER. VIEWER · 다른 팀 · 협력사 deny."),
    "SHIPMENT_REFERENCE": _p("SHIPMENT_REFERENCE", teams=("SHIPMENT",),
                             description="shipment reference lists 설정(UPDATE_SHIPMENT_REFERENCE_LISTS) — STAFF+SHIPMENT 또는 ADMIN/MANAGER(SHIPMENT-REFERENCE-01). CS/SALES·VIEWER deny."),

    # --- 관리(MANAGER 이상 · ADMIN) -----------------------------------------------
    "MANAGER_MUTATION": _p("MANAGER_MUTATION", teams=(),
                           description="bulk delete/restore — ADMIN/MANAGER."),
    "ADMIN_MUTATION": _p("ADMIN_MUTATION", teams=(), manager_ok=False,
                         description="permanent delete — ADMIN 전용."),
    "ORDER_SOFT_DELETE": _p("ORDER_SOFT_DELETE", teams=("CS", "SALES"),
                            description="모바일 단건 soft delete(휴지통)·5초 되돌리기 — ADMIN/MANAGER 또는 STAFF+CS/SALES(MEASURE→SALES). VIEWER deny. PC bulk/trash 는 MANAGER_MUTATION 그대로."),

    # --- WDC ------------------------------------------------
    "WDC_CALCULATE": _p("WDC_CALCULATE", teams="*", viewer=True,
                        description="WDC calculate — 로그인 사용자 pure calc, DB 무변경. VIEWER 허용."),

    # --- 회사 지식 물어보기 -------------
    "BRAIN_ASK": _p("BRAIN_ASK", teams="*", viewer=True,
                    description="회사 지식 물어보기 질문 · 내 질문 피드백 — 로그인 내부 직원(VIEWER 포함). 여는 단계(admin → "
                                "leads → all) · 스위치는 라우트가 다시 보고 단계 밖은 404. 지식 정본은 쓰지 않는다."),
    "WDC_ESTIMATE": _p("WDC_ESTIMATE", teams=("CS", "SALES"),
                       description="WDC estimate save/match/unmatch — ADMIN/MANAGER 또는 STAFF+CS/SALES."),

    # --- 자기 알림을 받았는지 적기(VIEWER 도 되고, 업무 자료는 바꾸지 않는다) ---
    "OWN_PUSH_SELF": _p("OWN_PUSH_SELF", teams="*", viewer=True,
                        description="자기 push test/event 기록 — self telemetry(§2.1 '자기 subscription/notification' 취지). Order business 아님."),

    # --- 화면 오류 알리기(VIEWER 도 되고, 업무 자료는 바꾸지 않는다) ---
    "REPORT_SCREEN_ERROR": _p("REPORT_SCREEN_ERROR", teams="*", viewer=True,
                              description="새 코드의 화면 스크립트가 낸 오류 알리기 — 로그인 사용자 모두(VIEWER · 협력사 포함). 파일 이름과 오류 종류만 받고 업무 자료는 바꾸지 않는다."),

    # --- VIEWER 에게도 여는 여섯(자기 것인지는 주소 함수가 다시 본다) ---
    "MARK_OWN_NOTIFICATION_READ": _p("MARK_OWN_NOTIFICATION_READ", teams="*", viewer=True,
                                     description="자기 notification read — ancillary."),
    "ARCHIVE_OWN_NOTIFICATION": _p("ARCHIVE_OWN_NOTIFICATION", teams="*", viewer=True,
                                   description="자기 notification archive/delete — ancillary."),
    "ACK_OWN_NOTIFICATION": _p("ACK_OWN_NOTIFICATION", teams="*", viewer=True,
                              description="자기 notification ack — ancillary."),
    "CREATE_OWN_PUSH_SUBSCRIPTION": _p("CREATE_OWN_PUSH_SUBSCRIPTION", teams="*", viewer=True,
                                       description="자기 push subscription create/delete — ancillary."),
    "DELETE_OWN_PUSH_SUBSCRIPTION": _p("DELETE_OWN_PUSH_SUBSCRIPTION", teams="*", viewer=True,
                                       description="자기 push subscription delete — ancillary(subscribe endpoint 공유)."),
    "SEND_URGENT_CALL": _p("SEND_URGENT_CALL", teams="*", viewer=True,
                           description="read-scope Order urgent call — ancillary(participant/target/rate 재검사는 route)."),
}


# --------------------------------------------------------------------------- #
# 평가 결과
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Decision:
    """정책 평가 결과."""

    allowed: bool
    status: int = 200
    code: str = "OK"
    reason: str = ""


_ALLOW = Decision(allowed=True)


def normalize_team(team: Optional[str]) -> str:
    """team 문자열을 정규화(trim·upper·MEASURE→SALES)."""
    t = (team or "").strip().upper()
    return _TEAM_NORMALIZE.get(t, t)


def team_capabilities(team: Optional[str]) -> tuple[str, ...]:
    """그 팀이 가진 권한을 팀 이름 목록으로 돌려준다(자기 팀 먼저).

    회계팀(``ACCOUNTING``)은 CS 권한도 갖는다(:data:`_TEAM_CAPABILITY_ALIASES`). 팀 값은 바꾸지 않으므로
    "회계팀만" 봐야 하는 정산 화면은 여전히 회계팀을 알아본다.

    Args:
        team: 사용자의 팀 값(``None`` 도 된다).

    Returns:
        맞춘 팀 이름으로 시작하는 tuple.
    """
    t = normalize_team(team)
    return (t,) + _TEAM_CAPABILITY_ALIASES.get(t, ())


def team_has_capability(team: Optional[str], allowed: Any) -> bool:
    """그 팀이 ``allowed`` 가운데 하나의 권한을 갖는지 본다.

    팀을 보는 권한 검사는 **모두 이 함수**를 거친다. 따로 ``team in ("CS", ...)`` 라고 쓰면 CS 권한을 함께 가진
    회계팀이 그 화면에서만 403 을 받는다.

    Args:
        team: 사용자의 팀 값.
        allowed: 허용할 팀 이름들. ``"*"`` 면 팀을 보지 않는다.

    Returns:
        권한이 있으면 True.
    """
    if allowed == "*":
        return True
    if not allowed:
        return False
    allowed_set = {str(x).strip().upper() for x in allowed}
    return any(cap in allowed_set for cap in team_capabilities(team))


def _resolve_gate(spec: str) -> Any:
    """``"module:function"`` 글을 함수로 바꾼다. 부를 때 불러오고, 한 번 찾은 것은 기억한다.

    gate 모듈이 :func:`normalize_team` 을 쓰므로, 파일 맨 위에서 불러오면 서로 물고 물린다.

    Args:
        spec: ``"패키지.모듈:함수"`` 꼴의 글.

    Returns:
        판정 함수(``callable(user) -> bool``).
    """
    module_name, _, attr = spec.partition(":")
    return getattr(import_module(module_name), attr)


#: 프리랜서인지 보는 함수. 그 모듈이 여기의 :func:`normalize_team` 을 쓰므로 gate 처럼 글로 적고 부를 때 불러온다.
_FREELANCER_CHECK = "foms.services.sales_commission.settings:is_freelancer"

#: 프리랜서가 볼 수 있는 주문인지 보는 함수(연결된 주문 · 내가 만든 초안). 같은 까닭으로 글로 적는다.
_FREELANCER_ORDER_CHECK = "foms.services.auth.freelancer_orders:freelancer_can_read_order"


def _is_active_freelancer(user: Any, role: str) -> bool:
    """켜진 프리랜서인지. 프리랜서는 영업팀의 STAFF · MANAGER 계정만 될 수 있어 그 밖은 찾아보지 않는다."""
    if role not in ("STAFF", "MANAGER") or normalize_team(getattr(user, "team", None)) != "SALES":
        return False

    return bool(_resolve_gate(_FREELANCER_CHECK)(get_db(), user))


def evaluate_policy(
    policy: Policy,
    user: Any,
    *,
    active_assignee_ids: Optional[list[int]] = None,
) -> Decision:
    """사용자가 이 정책을 통과하는지 정해진 차례로 본다. 주문이 지금 그 일을 할 상태인지는 보지 않는다.

    Args:
        policy: 볼 :class:`Policy`.
        user: 지금 사용자. ``None`` 이거나 ``is_active=False`` 면 로그인하지 않은 것으로 본다.
        active_assignee_ids: 정책이 보는 일의 지금 담당자 번호들. ``None`` 은 찾아보지 않았다는 뜻이고,
            빈 목록은 찾아봤지만 담당이 없다는 뜻이다. 담당이 없으면 팀만 본다.

    Returns:
        :class:`Decision`. 막으면 401(AUTH_REQUIRED) 또는 403(FORBIDDEN).
    """
    # 비활성(퇴사 처리) 계정은 미인증과 같다. 엔진을 직접 부르는 경로도 같은 답을 받는다.
    if user is None or getattr(user, "is_active", None) is False:
        return _ALLOW if policy.anonymous else Decision(False, 401, "AUTH_REQUIRED", "로그인이 필요합니다.")

    # 협력사 계정은 뒤의 VIEWER · 미인증 허용 분기를 타지 않게 여기서 끊는다.
    if is_partner_user(user):
        if policy.policy_id in PARTNER_ALLOWED_POLICIES:
            return _ALLOW
        return _forbid("협력사 계정으로는 이 작업을 할 수 없습니다.")

    # 프리랜서는 자기 주문에서 회사 영업 직원과 같다. 남의 주문은 주문 단위 판정(user_can_read_order)이 막는다.
    # VIEWER 막기를 gate 보다 먼저 본다 — 팀만 보는 gate 가 CS · 영업 VIEWER 를 통과시키지 않게 한다.
    role = (getattr(user, "role", None) or "").strip().upper()
    if role == "VIEWER" and not policy.viewer:
        return _forbid("조회 전용 계정은 이 작업을 할 수 없습니다.")

    # gate 를 적은 정책은 그 함수가 혼자 판정한다(VIEWER 허용 정책이면 VIEWER 도).
    if policy.gate is not None:
        return _ALLOW if _resolve_gate(policy.gate)(user) else _forbid("이 화면/작업 권한이 없습니다.")

    # 미인증도 되는 정책은 로그인한 사람도 통과한다(로그인 화면 다시 열기 등).
    if role in ("VIEWER", "ADMIN") or policy.anonymous:
        return _ALLOW
    if role == "MANAGER":
        return _ALLOW if policy.manager_ok else _forbid("관리자 전용 작업입니다.")
    if role != "STAFF":
        return _forbid("권한이 없습니다.")
    return _staff_decision(policy, user, active_assignee_ids)


def _forbid(reason: str) -> Decision:
    """권한이 없다는 답."""
    return Decision(False, 403, "FORBIDDEN", reason)


def _staff_decision(policy: Policy, user: Any, active_assignee_ids: Optional[list[int]]) -> Decision:
    """직원 등급은 팀을 보고, 담당을 따지는 정책이면 배정된 사람인지도 본다."""
    if not team_has_capability(normalize_team(getattr(user, "team", None)), policy.teams):
        return _forbid("이 작업 권한이 없는 팀입니다.")

    # 배정된 사람이 하나도 없으면 팀만 보고 통과한다. 이름으로는 견주지 않는다.
    if policy.assignment and active_assignee_ids:
        uid = int_or_none(getattr(user, "id", None))
        if uid is None or uid not in active_assignee_ids:
            return _forbid("이 주문에 배정된 담당자만 가능합니다.")
    return _ALLOW


def int_or_none(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def user_can_read_order(user: Any, order: Any = None) -> bool:
    """이 사용자가 이 주문을 읽어도 되는지. 주문 상세 화면과 같은 기준이다.

    로그인한 활성 직원은 팀이나 담당과 상관없이 모든 주문을 읽는다(VIEWER 도). 예외는 둘이다. 협력사 계정은
    ``order.partner_org_id`` 가 자기 협력사일 때만, 켜진 프리랜서 영업 계정은 자기와 연결된 주문이나 자기가 만든
    초안만 읽는다(:mod:`foms.services.auth.freelancer_orders`). 읽어도 되는지는 모두 여기서 정한다. 로그인 쿠키가
    없는 채널톡 쪽도 손님 정보를 읽기 **전에** 이 함수를 부른다.

    Args:
        user: 읽으려는 사용자. ``None`` 이거나 활성이 아니면 안 된다.
        order: 읽을 주문. 우리 직원이면 보지 않고, 협력사 · 프리랜서인데 ``None`` 이면 안 된다.

    Returns:
        읽어도 되면 True.
    """
    if user is None:
        return False
    if getattr(user, "is_active", None) is False:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    # 협력사 계정은 자기 협력사 주문만 읽는다.
    if is_partner_user(user):
        return partner_can_read_order(user, order)
    # 켜진 프리랜서는 자기 주문만 읽는다. 직원 · 영업팀이 아니면 설정을 읽지 않는다.
    if _is_active_freelancer(user, role):
        return bool(_resolve_gate(_FREELANCER_ORDER_CHECK)(user, order))
    return bool(role)
