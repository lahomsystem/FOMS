"""주문 mutation 권한 정책 SSOT + 공용 route 가드 (AUTH-01, §2.1 역할·팀 권한 정본).

§2.1 authorization 정본을 **모든 cookie-auth state-changing route 에 실제 enforce** 한다.
이 모듈은 두 부분으로 구성된다.

1. **정책 SSOT**(:data:`POLICY_REGISTRY`): 각 ``policy_id`` 의 허용 role/team,
   order assignment 요구, VIEWER deny/ancillary 여부를 **데이터로** 선언한다. 평가 순서
   (§2.1)는 :func:`evaluate_policy` 한 곳에 고정한다::

       authentication
         → role hard deny (VIEWER)
         → domain/team capability
         → order assignment/participation
         → command-specific state predicate   (← business state 는 STATE packet 몫;
                                                   AUTH-01 은 권한 게이트만)
         → ADMIN/MANAGER emergency override

2. **route 가드**(:func:`enforce_order_mutation_policy`): before_request 훅으로 요청
   endpoint 를 ``docs/harness/foms_order_mutation_policy_manifest.json`` (URL-map
   inventory)에서 policy_id 로 조회해 :func:`evaluate_policy` 를 적용한다. ``/api``·
   ``/erp/api`` 권한 실패는 **403 JSON**(redirect 0 — P1-13/P1-18), HTML page 실패는
   redirect 를 허용한다. manifest 미등재 endpoint 는 static gate 가 red 로 잡는다
   (:mod:`tests.domains.test_auth_enforcement`).

가드는 :func:`_policy_active` (config ``AUTH_POLICY_ENABLED``, 미지정 시 ``not TESTING``)
로 켜진다. WRITE-GUARD-01 과 같은 관례라 기존 테스트(``TESTING=True``)는 무회귀로 통과하고
enforcement 전용 테스트만 명시로 활성화한다.

**경계(AUTH-01)**: business state 전이 로직을 바꾸지 않는다. JSONB 이름 배열이 아니라
ASSIGNMENT-00 ``order_assignments`` user-ID row(:func:`active_assignee_ids`)만 assignment
판정에 쓴다. UI 은닉은 같은 policy_id 로 하되 backend 권한을 대체하지 않는다.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Optional

from flask import Flask, g, jsonify, redirect, request, session

from foms.core.area import uses_new
from foms.services.auth.partner_scope import (
    PARTNER_ALLOWED_POLICIES,
    is_partner_user,
    partner_can_read_order,
)

# --------------------------------------------------------------------------- #
# 팀/역할 상수
# --------------------------------------------------------------------------- #
#: MEASURE→SALES 정규화 (§2.1 line 148 (a)/(b)): legacy pseudo-team ``MEASURE`` 는
#: capability 판정에서 SALES 로 정규화한다. team=MEASURE 를 무권한으로 방치하지 않는다.
_TEAM_NORMALIZE = {"MEASURE": "SALES"}

#: 회계팀(``ACCOUNTING``) capability 확장 (사용자 결정 2026-09-03): 회계팀은 **CS 팀과
#: 같은 업무 권한**을 갖는다(주문 수정·생산/시공/출고 등 CS 가 하는 일 전부). 정규화
#: (:func:`normalize_team`)로 CS 로 바꾸지 **않는** 이유는, team 값 자체가 ACCOUNTING 으로
#: 남아야 정산 화면 게이트(:mod:`foms.services.settlement_channel_access`)가 회계팀을
#: 구분할 수 있기 때문이다. 그래서 "값 치환"이 아니라 "capability 추가"로 표현한다.
_TEAM_CAPABILITY_ALIASES: dict[str, tuple[str, ...]] = {"ACCOUNTING": ("CS",)}

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

#: §2.1 line 155: role hard deny 의 exact ancillary 예외 6종(채팅 3종은 CHAT-DEL-01 로 지움). VIEWER 도 자기
#: notification/subscription/urgent-call 에만 이 allowlist 를 쓸 수 있고, 각 route 가
#: owner/membership/order scope 를 재검사한다(AUTH-01 은 게이트만; owner 재검사는 route).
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
    """한 command-group 의 권한 정책(§2.1 데이터).

    Attributes:
        policy_id: 정책 식별자(route manifest·UI 은닉이 공유).
        teams: STAFF 가 team capability 로 통과하는 팀 tuple. ``"*"`` 면 모든 STAFF 팀,
            빈 tuple 이면 **team 만으로는 STAFF 통과 불가**(master 등 role-only 정책).
            비교 전 :data:`_TEAM_NORMALIZE` 로 MEASURE→SALES 정규화하고,
            :data:`_TEAM_CAPABILITY_ALIASES` 로 회계팀→CS capability 를 더한다.
        assignment: ``"DRAWING"|"CONSTRUCTION"|"SALES"`` 면 해당 domain 의 active
            assignment 를 요구한다(조건부: active row 가 있으면 assignee 만, 없으면
            team capability 로 폴백 — §2.1 line 249 backfill 미완 시 lock-out 방지).
        viewer: True 면 VIEWER 허용(ancillary/pure-calc/self). 기본 False = VIEWER hard deny.
        manager_ok: MANAGER 통과 여부. False 면 ADMIN 전용(account/ops 관리).
        anonymous: True 면 미인증도 통과(login/register — pre-auth).
        gate: 엔진 순서로 표현할 수 없는 판정을 대신하는 함수 이름
            (``"module:function"``). 지정하면 **VIEWER 막기 직후** 그 함수 하나가 허용 여부를
            정한다(``viewer=False`` 정책의 VIEWER 는 함수를 부르기 전에 거절 — F-01).
            role override(ADMIN/MANAGER 가 team 검사보다 먼저 통과)를 우회해야
            하는 정산 화면류가 이 경로를 쓴다. 지정 시 ``teams``/``manager_ok`` 는
            manifest·문서용 기술로만 남는다.
        description: 근거 메모.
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


#: §2.1 정책 SSOT. policy_id → :class:`Policy`. route manifest 가 이 키를 참조한다.
POLICY_REGISTRY: dict[str, Policy] = {
    # --- 계정/세션/관리 (§2.1 account) --------------------------------------
    "ACCOUNT_ANON": _p("ACCOUNT_ANON", anonymous=True, viewer=True, teams="*",
                       description="login/register — pre-auth anonymous account bootstrap."),
    "ACCOUNT_SELF": _p("ACCOUNT_SELF", viewer=True, teams="*",
                       description="logout/profile/switch-back — authenticated self."),
    "ACCOUNT_ADMIN": _p("ACCOUNT_ADMIN", teams=(), manager_ok=False,
                        description="ADMIN 사용자 CRUD/impersonation — ADMIN 전용."),
    "ADMIN_OPS": _p("ADMIN_OPS", teams=(), manager_ok=False,
                    description="ops approval review / admin menu — ADMIN 전용."),
    # PARTNER-02: 협력사 화면 쓰기(주문 등록·파일). 협력사 계정은 evaluate_policy 1-a 에서
    # PARTNER_ALLOWED_POLICIES 로 통과하고, 라우트의 partner_required 가 협력사만 남긴다.
    # 우리 직원은 ADMIN 만 엔진을 지나지만 라우트에서 403(협력사 전용)이다.
    "PARTNER_PORTAL": _p("PARTNER_PORTAL", teams=(), manager_ok=False,
                         description="외부 협력사 화면 쓰기 — 협력사 계정 전용(partner_required)."),

    # --- 금융 (§2.1 line 153, P0-3) -----------------------------------------
    "FINANCE_MUTATION": _p("FINANCE_MUTATION", teams=("CS", "SALES", "ACCOUNTING"),
                           description="settlement/cash/payment-confirm — ADMIN/MANAGER 또는 STAFF+CS/SALES/ACCOUNTING. VIEWER deny(P0-3)."),
    # read-only 지만 전사 매출·미수 총액을 노출한다. 2026-09-03 사용자 결정으로 열람
    # 집합이 **회계팀 + ADMIN** 으로 좁혀졌다(FINANCE_MUTATION 과 더는 같은 집합이 아니다
    # — 주문 상세의 입금확인·현금영수증 같은 일상 금융 command 는 CS/SALES 가 그대로 쓴다).
    # MANAGER 는 엔진에서 team 검사보다 먼저 통과하므로 이 판정은 gate 함수가 한다.
    "SETTLEMENT_DASHBOARD_READ": _p("SETTLEMENT_DASHBOARD_READ", teams=("ACCOUNTING",),
                                    gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                    description="정산 대시보드 열람(read-only) — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES·VIEWER deny(2026-09-03)."),
    # 채널(네이버) 정산 탭도 같은 집합이다. 정본 판정 함수는 settlement_channel_access 이고
    # 핸들러가 한 번 더 부른다(엔진 등재는 manifest·가드 pre-filter 겸용).
    "SETTLEMENT_CHANNEL_READ": _p("SETTLEMENT_CHANNEL_READ", teams=("ACCOUNTING",),
                                  gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                  description="채널(네이버) 정산 탭·API 열람 — 정본 판정은 settlement_channel_access.can_view_channel_settlement (ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF)."),
    "SETTLEMENT_CHANNEL_SYNC": _p("SETTLEMENT_CHANNEL_SYNC", teams=("ACCOUNTING",),
                                  gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                  description="채널 정산 '지금 동기화' enqueue — READ 와 같은 판정, 핸들러가 게이트로 재검사."),
    # 프리랜서 영업 수수료 쓰기(설계서 FCOMM-01 §9): 시공비 · 요율 지정 칸 저장 · 차감 취소 · (2단계) 마감 · 지급 완료.
    # 정산 화면과 같은 집합(회계팀 + ADMIN). MANAGER 가 팀 검사보다 먼저 통과하므로 게이트 함수가 판정한다.
    "SALES_COMMISSION_WRITE": _p("SALES_COMMISSION_WRITE", teams=("ACCOUNTING",),
                                 gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                                 description="영업 수수료 시공비 · 요율 지정 · 차감 취소 · 마감 — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES · 프리랜서 · VIEWER deny(FCOMM-01)."),

    # 설치 시공비 쓰기(설계서 2026-12-09-installer-pay §5.3.3): 설정 저장 · 줄 입력 · 확인 끝 · 마감 · 돈 드림.
    # 탭을 보는 사람과 같은 집합(회계팀 + ADMIN). MANAGER 가 팀 검사보다 먼저 통과하므로 게이트 함수가 판정한다.
    # 마감 풀기 · 돈 드림 되돌리기는 관리자만 — 핸들러가 한 번 더 본다.
    "INSTALLER_PAY_WRITE": _p("INSTALLER_PAY_WRITE", teams=("ACCOUNTING",),
                              gate="foms.services.settlement_channel_access:is_accounting_or_admin",
                              description="설치 시공비 설정 · 줄 입력 · 확인 끝 · 마감 · 돈 드림 — ADMIN, 또는 team=ACCOUNTING 인 MANAGER/STAFF. CS/SALES · 시공팀 · 협력사 · VIEWER deny(설치 시공비 §5.3.3)."),

    # --- 주문 form/estimate/일반 (CS/SALES team-wide) -----------------------
    "ERP_EDIT": _p("ERP_EDIT", teams=("CS", "SALES"),
                   description="주문 form(구조화 폼·편집 폼·담당자·상태 — §2.1 '일반 structured form' 은 CS/SALES 만, 2026-10-20)·finance-외 CS·SALES command(call-log/cs-complete/confirm/AS/estimate/measurement/address/gateway). MEASURE→SALES, ACCOUNTING→CS capability(2026-09-03)."),

    # 주문 보류(설계서 2026-12-29-order-hold): 주문을 고치는 직원에 공장의 반장을 더한다. 라우트와 화면 단추도 같은 함수를 본다.
    "ORDER_HOLD": _p("ORDER_HOLD", teams=("CS", "SALES", "PRODUCTION"),
                     gate="foms.services.order_hold.access:can_change_hold",
                     description="주문 보류 · 더 기다리기 · 풀기 — ERP_EDIT 와 같은 사람, 또는 반장(생산팀). 반장이 아닌 생산팀 · 다른 팀 · VIEWER deny. 반장이 시공일을 바꾸는 것은 핸들러가 막는다."),

    # AI 상담 초안 [보내기] · [수정하기](플랜 C10-3): ADMIN, 또는 CS 권한 팀(회계팀 alias 포함)의 STAFF · MANAGER. MANAGER 가
    # 팀 검사보다 먼저 통과하는 엔진 순서를 피해 게이트 함수 하나가 판정한다(핸들러가 같은 함수로 한 번 더 본다).
    "CS_AGENT_SEND": _p("CS_AGENT_SEND", teams=("CS",),
                        gate="foms.services.cs_agent.send_auth:can_use_send_screen",
                        description="AI 상담 초안 보내기 · 버리기 · 고칠 말 · 결과 맞추기 — ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER. VIEWER · 다른 팀 deny."),

    # 네이버 "지금 수집"(2026-11-11 사용자 결정): ADMIN, 또는 CS 팀 STAFF · MANAGER(회계팀 별칭 없음 — 정확히 CS).
    # 소급 수집 · 만료일 · 전체 다시 읽기는 ADMIN_OPS 그대로. 핸들러가 같은 함수로 한 번 더 본다.
    "NAVER_INGEST_RUN": _p("NAVER_INGEST_RUN", teams=("CS",),
                           gate="foms.services.integrations.naver_commerce.run_now_access:can_run_ingest_now",
                           description="네이버 '지금 수집' enqueue — ADMIN, 또는 team=CS 인 STAFF · MANAGER. 회계 · 영업 · VIEWER · 협력사 deny(2026-11-11)."),

    # 협력사 거래명세서 만들기 · 발행 · 수정본 · 취소(설계서 2026-11-03-partner-statement §6): ADMIN, 또는 CS 권한 팀의 STAFF ·
    # MANAGER. MANAGER 가 팀 검사보다 먼저 통과하는 엔진 순서를 피해 게이트 함수 하나가 판정한다(라우트가 같은 함수로 다시 본다).
    "PARTNER_STATEMENT": _p("PARTNER_STATEMENT", teams=("CS",),
                            gate="foms.services.partners.statements:can_manage_statements",
                            description="협력사 거래명세서 초안 · 발행 · 수정본 · 취소 — ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER. VIEWER · 다른 팀 · 협력사 deny."),

    # --- 일반 STAFF 업무(전 팀 열람+쓰기, 현행 role_required STAFF) ----------
    "STAFF_MUTATION": _p("STAFF_MUTATION", teams="*",
                         description="structured/field/status/regional/quest/task/draft/blueprint/attachment/queue 등 전 STAFF 팀 업무. VIEWER deny."),

    # --- 생산 (§2.1 line 164, P0-9) -----------------------------------------
    # 생산 쓰기 = 관리자 + 생산팀(설계서 2026-11-21-production-pc-viewer §13 결정 2 — CS · 영업은 기기 무관 보기만). MANAGER 가
    # 팀 검사보다 먼저 통과하는 엔진 순서를 피해 게이트 함수 하나가 판정한다 — 라우트 데코레이터 · 화면 단추도 같은 함수다.
    "PRODUCTION_EDIT": _p("PRODUCTION_EDIT", teams=("PRODUCTION",),
                          gate="foms.services.production.write_access:can_write_production",
                          description="production start/complete/rework/cancel/uncomplete/steps/defect/hold — ADMIN, 또는 생산팀 STAFF · MANAGER(2026-11-21). CS/회계/영업 · 도면 · 시공 · 출고 · VIEWER · 협력사 deny. rework · uncomplete · start · cancel · hold 는 핸들러가 반장 · ADMIN 으로 더 좁힌다(2026-11-28 · 11-29 답 54, part_access.can_revert_completed), complete 는 + 검수 파트 계정(can_complete_order). 전이는 STATE-PROD-01. 변경 확인(ack)은 PRODUCTION_ACK."),
    # 생산 변경 확인 [확인했어요](change-ack) — 사람마다 남기는 확인 기록이라 생산 화면을 보는 사람 모두(설계서
    # 2026-11-21-production-pc-viewer §13 결정 5 — PC 보기 전용에서도 허용). 주문은 바꾸지 않는다(OrderEvent · receipt 만).
    # 팀 목록은 보기 팀(home_access.PRODUCTION_HOME_TEAMS)과 같은 뜻이고, 판정은 게이트 함수 하나다(라우트 · 화면 단추도 같은 함수).
    "PRODUCTION_ACK": _p("PRODUCTION_ACK", teams=("CS", "SALES", "PRODUCTION", "DRAWING", "CONSTRUCTION", "SHIPMENT"),
                         gate="foms.services.production.write_access:can_ack_production_change",
                         description="production change-ack(개인 확인 기록, Order 불변) — ADMIN, 또는 생산 화면 보는 팀(CS · 회계 · 영업 · 생산 · 도면 · 시공 · 출고)의 STAFF · MANAGER(2026-11-21 결정 5). VIEWER · 팀 없음 · 협력사 deny."),
    # 생산 파트 표시(도면 카드 맡기 · 기본 · 완료 · 되돌리기 — 설계서 2026-11-09-tablet-production-ui §15.4 · D53 · D55,
    # 맡기 취소 · 담당 바꾸기 — 2026-11-23-production-self-claim-and-factory2 §4-5):
    # 가드는 팀 PRODUCTION(+ ADMIN/MANAGER override)까지만 거르고, 파트 판정(자기 파트들만 · 관리자 · 반장(대신, 2026-11-23 §4-12 ·
    # '승인 때 고친 것' 5 — 관리자가 체크한 생산팀 계정) 아무 파트)은 핸들러가 foms.services.production.part_access 로 한다. 켜진 프리랜서 허용 목록에는 넣지 않는다.
    "PRODUCTION_PART_MARK": _p("PRODUCTION_PART_MARK", teams=("PRODUCTION",),
                               description="생산 파트 표시 한 장(맡기 · 기본 · 완료 · 되돌리기 · 맡기 취소 · 담당 바꾸기) · 재단 일괄 기본 — 파트 계정(생산팀 + 계정 파트 1 ~ 4개)은 자기 파트들만, ADMIN · 반장(관리자가 체크한 생산팀 STAFF/MANAGER — 대신, 2026-11-23 §4-12 · 승인 때 고친 것 5)은 아무 파트나 · 남의 장 대신 처리(D55). 첫 카드는 제작 시작을 같이 한다. CS/SALES · 다른 팀 MANAGER · VIEWER · 협력사 · 프리랜서 deny."),

    # --- 시공 (§2.1 line 165) -----------------------------------------------
    "CONSTRUCTION_EDIT": _p("CONSTRUCTION_EDIT", teams=("CS", "SALES", "CONSTRUCTION"),
                            description="AS register 등 시공 team-wide(assignment 미요구)."),
    "CONSTRUCTION_ASSIGNED": _p("CONSTRUCTION_ASSIGNED", teams=("CS", "SALES", "CONSTRUCTION"),
                                assignment="CONSTRUCTION",
                                description="construction start/evidence/complete/fail — 배정된 CONSTRUCTION user ID(§2.1 line 168). backfill 전이면 team 폴백."),
    # 잘못 찍은 제품 '시공 끝' 되돌리기(설계서 2026-11-21-item-construction-done N9): 관리자 · 매니저 · CS 만
    # (회계팀은 CS capability 별칭으로 함께). 사유 필수 · 생산 · 시공 단계 판정은 핸들러가 잠금 아래에서 한다.
    "ITEM_CONSTRUCTION_DONE_UNDO": _p("ITEM_CONSTRUCTION_DONE_UNDO", teams=("CS",),
                                      description="제품 '시공 끝' 되돌리기(items/<uid>/construction-done/undo) — ADMIN/MANAGER 또는 STAFF+CS(ACCOUNTING→CS). 영업 · 시공 · VIEWER deny."),
    # 출고 패킹 체크(사장님 2026-11-25 "패킹 체크는 생산 · 시공 · 관리자만" — 2026-11-24 판의 출고 · CS · 영업 · 매니저 쓰기를 닫음):
    # ADMIN · 시공팀 STAFF · MANAGER · 생산팀 파트 계정 · 반장(직원 · 매니저 같음, 자기 공장 줄만). 팀만 보는 엔진 순서로는 "생산팀 중 일부"를
    # 못 그려 게이트 함수 하나가 판정한다 — 패킹 API 읽기 문(GET) · 줄마다 공장 문 · 화면도 같은 모듈(packing_access)이다.
    "PACKING_WRITE": _p("PACKING_WRITE", teams=("CONSTRUCTION", "PRODUCTION"),
                        gate="foms.services.shipment.packing_access:can_write_packing",
                        description="packing write(줄 체크 · 누락 신고 · 줄 더하기 · 상차 완료 · 출발 보고) — ADMIN, CONSTRUCTION STAFF · MANAGER, 생산팀 파트 계정 · 반장(STAFF · MANAGER 같음, 자기 공장 줄만 — 줄 공장 판정은 핸들러). 출고 · CS · 영업(프리랜서 포함) · 다른 팀 MANAGER · 파트도 반장도 아닌 생산팀(MANAGER 포함) · VIEWER · 협력사 deny(2026-11-25)."),

    # --- 도면 (§2.1 line 166-168) -------------------------------------------
    "DRAWING_ASSIGNED": _p("DRAWING_ASSIGNED", teams=("DRAWING",), assignment="DRAWING",
                           description="drawing wizard/transfer/revision/ack — DRAWING + explicit assignee ID(§2.1). backfill 전이면 team 폴백."),
    "DRAWING_TEAM": _p("DRAWING_TEAM", teams=("DRAWING",),
                       description="drawing preset(global) — DRAWING team + Admin(WIZ-PRESET-01)."),
    # 확정 뒤 제품 취소(설계서 2026-11-11-item-cancel-drawing-team): 생산 단계에서 도면팀이 고객 변경을 받아
    # 제품 하나와 그 도면을 바로 뺄 수 있게 CS·SALES 에 DRAWING 을 더한다(팀 전체, 배정 확인 없음).
    "ITEM_CANCEL": _p("ITEM_CANCEL", teams=("CS", "SALES", "DRAWING"),
                      description="확정 뒤 제품 취소(items/<uid>/cancel) — CS/SALES/DRAWING team-wide(2026-11-11)."),
    # 컨펌 전 도면 한 장 빼기(설계서 2026-12-08-drawing-remove-one-before-confirm, 사장님 승인): 도면팀 · 영업 · 관리자(ADMIN · MANAGER).
    "DRAWING_REMOVE_ONE": _p("DRAWING_REMOVE_ONE", teams=("DRAWING", "SALES"),
                             description="컨펌 전 도면 한 장 빼기(drawing/files/remove) — DRAWING/SALES team-wide + ADMIN/MANAGER(2026-12-08)."),
    # 도면 카드의 '제품 미정'에서 제품 고르기(설계서 2026-12-30-drawing-item-link-keep §3-3).
    "DRAWING_ITEM_PICK": _p("DRAWING_ITEM_PICK", teams=("CS", "DRAWING", "SALES"),
                            description="지금 도면의 제품 고르기(drawing/files/item · split/drawings) — CS/DRAWING/SALES team-wide + ADMIN/MANAGER. 프리랜서 영업은 핸들러가 막는다."),
    # 고객컨펌 완료(사장님 지시 2026-12-21): 도면팀은 담당이 아니어도 모든 주문에서 할 수 있다. 세부 판정은 핸들러.
    "DRAWING_RECEIPT": _p("DRAWING_RECEIPT", teams=("CS", "SALES", "DRAWING"),
                          description="고객컨펌 완료(confirm-drawing-receipt) — CS/SALES/DRAWING team-wide + ADMIN/MANAGER(2026-12-21)."),

    # --- 출고/물류 (§2.1 line 165, STAFF/SHIPMENT) --------------------------
    "SHIPMENT_EDIT": _p("SHIPMENT_EDIT", teams=("CS", "SALES", "SHIPMENT"),
                        description="shipment per-order update/AS-recommendation — CS/SALES/SHIPMENT team-wide."),
    # 출고 배정 저장 · AS 추천 4종(설계서 2026-11-09-tablet-production-ui §14.4 D31): 관리자 · CS · 출고팀 STAFF · MANAGER, 영업팀은 보기만.
    "SHIPMENT_ASSIGN": _p("SHIPMENT_ASSIGN", teams=("CS", "SHIPMENT"),
                          gate="foms.services.erp_permissions:can_edit_shipment",
                          description="출고 배정 저장(shipment/update) · AS 추천/prewarm/apply/cancel — ADMIN · CS 또는 SHIPMENT 팀 STAFF · MANAGER. SALES(MEASURE) · CONSTRUCTION · VIEWER · 협력사 deny(D31)."),
    # 시공일 · 시공시간 쓰기(설계서 2026-11-04-shipment-partner-request-board 결정 2): ERP 편집 팀 + 출고팀 STAFF · MANAGER.
    "CONSTRUCTION_SCHEDULE_EDIT": _p("CONSTRUCTION_SCHEDULE_EDIT", teams=("CS", "SALES", "SHIPMENT"),
                                     gate="foms.services.erp_permissions:can_edit_construction_schedule",
                                     description="시공일 · 시공시간 쓰기(출고 화면 협력사 희망 판 · 주문 화면 시공일 칸) — ADMIN · CS · SALES, 또는 SHIPMENT 팀 STAFF · MANAGER. VIEWER · 다른 팀 · 협력사 deny."),
    "SHIPMENT_REFERENCE": _p("SHIPMENT_REFERENCE", teams=("SHIPMENT",),
                             description="shipment reference lists 설정(UPDATE_SHIPMENT_REFERENCE_LISTS) — STAFF+SHIPMENT 또는 ADMIN/MANAGER(SHIPMENT-REFERENCE-01). CS/SALES·VIEWER deny."),

    # --- 관리(MANAGER+/ADMIN) -----------------------------------------------
    "MANAGER_MUTATION": _p("MANAGER_MUTATION", teams=(),
                           description="bulk delete/restore — ADMIN/MANAGER."),
    "ADMIN_MUTATION": _p("ADMIN_MUTATION", teams=(), manager_ok=False,
                         description="permanent delete — ADMIN 전용."),
    "ORDER_SOFT_DELETE": _p("ORDER_SOFT_DELETE", teams=("CS", "SALES"),
                            description="모바일 단건 soft delete(휴지통)·5초 되돌리기 — ADMIN/MANAGER 또는 STAFF+CS/SALES(MEASURE→SALES). VIEWER deny. PC bulk/trash 는 MANAGER_MUTATION 그대로."),

    # --- WDC (§2.1 line 154) ------------------------------------------------
    "WDC_CALCULATE": _p("WDC_CALCULATE", teams="*", viewer=True,
                        description="WDC calculate — 로그인 사용자 pure calc, DB 무변경. VIEWER 허용."),

    # --- 회사 지식 물어보기(HAUD master brain 설계서 10절 · D88 · D99) -------------
    "BRAIN_ASK": _p("BRAIN_ASK", teams="*", viewer=True,
                    description="회사 지식 물어보기 질문 · 내 질문 피드백 — 로그인 내부 직원(VIEWER 포함). 여는 단계(admin → "
                                "leads → all) · 스위치는 라우트가 다시 보고 단계 밖은 404. 지식 정본은 쓰지 않는다."),
    "WDC_ESTIMATE": _p("WDC_ESTIMATE", teams=("CS", "SALES"),
                       description="WDC estimate save/match/unmatch — ADMIN/MANAGER 또는 STAFF+CS/SALES."),

    # --- 자기-scope 푸시 telemetry (self, VIEWER 허용, 업무 mutation 아님) ---
    "OWN_PUSH_SELF": _p("OWN_PUSH_SELF", teams="*", viewer=True,
                        description="자기 push test/event 기록 — self telemetry(§2.1 '자기 subscription/notification' 취지). Order business 아님."),

    # --- 화면 오류 알리기(VIEWER 허용, 업무 mutation 아님) ---
    "REPORT_SCREEN_ERROR": _p("REPORT_SCREEN_ERROR", teams="*", viewer=True,
                              description="새 코드의 화면 스크립트가 낸 오류 알리기 — 로그인 사용자 모두(VIEWER · 협력사 포함). 파일 이름과 오류 종류만 받고 업무 자료는 바꾸지 않는다."),

    # --- ancillary allowlist 6종 (§2.1 line 155, VIEWER 허용, owner 재검사는 route) ---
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
    """team 이 갖는 capability 팀 코드 전부(자기 자신 + alias).

    회계팀(``ACCOUNTING``)은 CS 업무 권한을 함께 갖는다 —
    :data:`_TEAM_CAPABILITY_ALIASES` 참고. 팀 값 자체는 바뀌지 않으므로 정산 화면처럼
    "회계팀만" 이어야 하는 게이트는 여전히 ACCOUNTING 을 구분할 수 있다.

    Args:
        team: 원본 team 문자열(``None`` 허용).

    Returns:
        정규화된 team 코드로 시작하는 capability tuple.
    """
    t = normalize_team(team)
    return (t,) + _TEAM_CAPABILITY_ALIASES.get(t, ())


def team_has_capability(team: Optional[str], allowed: Any) -> bool:
    """team 이 ``allowed`` 팀 집합 중 하나의 권한을 갖는지(alias 포함) 판정한다.

    팀 기반 권한 검사는 **전부 이 함수 하나**를 거쳐야 한다. 각 모듈이
    ``team in ("CS", ...)`` 를 직접 쓰면 회계팀 같은 alias 팀이 그 표면에서만 조용히
    403 을 맞는다(2026-09-03 회계팀 신설 때 실제로 ERP 수정이 그렇게 막혔다).

    Args:
        team: 사용자 team 문자열.
        allowed: 허용 팀 코드 collection. ``"*"`` 면 팀 무관 통과.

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
    """``"module:function"`` gate 명세를 함수로 해석한다(지연 import, 캐시).

    정책 SSOT 가 게이트 모듈을 최상단에서 import 하면 순환이 된다
    (게이트 모듈이 :func:`normalize_team` 을 쓴다) — 그래서 문자열로 선언하고 첫 호출에
    해석한다.

    Args:
        spec: ``"패키지.모듈:함수"`` 형식 문자열.

    Returns:
        판정 함수(``callable(user) -> bool``).
    """
    fn = _GATE_CACHE.get(spec)
    if fn is None:
        from importlib import import_module

        module_name, _, attr = spec.partition(":")
        fn = getattr(import_module(module_name), attr)
        _GATE_CACHE[spec] = fn
    return fn


_GATE_CACHE: dict[str, Any] = {}

#: 프리랜서 판정 함수. 설정 모듈이 이 모듈의 :func:`normalize_team` 을 가져가므로 게이트와 같은 문자열
#: 경로로 첫 호출에 해석한다(최상단 import 는 순환이 된다).
_FREELANCER_CHECK = "foms.services.sales_commission.settings:is_freelancer"
#: 프리랜서 주문 단위 판정(FCOMM-01 겹 2 — 연결 표 · 내가 만든 초안). 같은 까닭으로 문자열 경로로 해석한다.
_FREELANCER_ORDER_CHECK = "foms.services.auth.freelancer_orders:freelancer_can_read_order"


def _is_active_freelancer(user: Any, role: str) -> bool:
    """켜진 프리랜서인지 — 프리랜서는 직원 · 매니저 등급 영업팀 계정만 될 수 있어(설정 저장이 강제, D27) 그 밖은 조회하지 않는다."""
    if role not in ("STAFF", "MANAGER") or normalize_team(getattr(user, "team", None)) != "SALES":
        return False
    from db import db_session

    return bool(_resolve_gate(_FREELANCER_CHECK)(db_session, user))


def evaluate_policy(
    policy: Policy,
    user: Any,
    *,
    active_assignee_ids: Optional[list[int]] = None,
) -> Decision:
    """§2.1 평가 순서로 정책을 판정한다(business state predicate 제외).

    Args:
        policy: 대상 :class:`Policy`.
        user: 현재 사용자(``None``·``is_active=False`` 면 미인증). ``role``/``team``/``id`` 를 읽는다.
        active_assignee_ids: policy.assignment domain 의 현재 active 배정 user_id.
            ``None`` 이면 assignment 미조회(caller 가 order 없음/불필요로 판단). 빈 list 는
            "조회했으나 배정 0" — team capability 로 폴백한다(backfill 미완 lock-out 방지).

    Returns:
        :class:`Decision`. 거부는 401(AUTH_REQUIRED)/403(FORBIDDEN).
    """
    # 1. authentication — 비활성(퇴사 처리) 계정은 미인증과 같다(INACTIVE-SESSION-01,
    # ``_set_current_user`` 와 같은 규칙). 엔진을 직접 부르는 경로도 같은 답을 받는다.
    if user is None or getattr(user, "is_active", None) is False:
        if policy.anonymous:
            return _ALLOW
        return Decision(False, 401, "AUTH_REQUIRED", "로그인이 필요합니다.")

    role = (getattr(user, "role", None) or "").strip().upper()

    # 1-a. 외부 협력사(PARTNER-01) — 협력사 몫 정책(로그아웃 등)만 허용하고 나머지는 거부한다.
    # 모르는 role 은 4단계에서도 거부되지만, 그 앞의 viewer/anonymous 분기를 타지 않게 여기서 끊는다.
    if is_partner_user(user):
        if policy.policy_id in PARTNER_ALLOWED_POLICIES:
            return _ALLOW
        return Decision(False, 403, "FORBIDDEN", "협력사 계정으로는 이 작업을 할 수 없습니다.")

    # (FCOMM-01 D27, 11-07) 프리랜서는 자기 주문에서 회사 영업 직원과 같다 — 금융 쓰기도 막지 않는다. 남의 주문은
    # 문지기 · 주문 단위 판정(user_can_read_order)이 막는다.

    # 2. role hard deny (VIEWER) — gate 함수보다 **먼저** 본다(F-01, 2026-11-14). gate 는 ADMIN/MANAGER override 를
    # 우회하려고 있는 것이지 VIEWER 막기를 우회하라고 있는 게 아니다. 예전엔 gate 가 먼저 돌아, 팀만 보는 gate
    # (CONSTRUCTION_SCHEDULE_EDIT 의 can_edit_construction_schedule → can_edit_erp)가 CS · 영업 VIEWER 를 통과시켰다.
    if role == "VIEWER" and not policy.viewer:
        return Decision(False, 403, "FORBIDDEN", "조회 전용 계정은 이 작업을 할 수 없습니다.")

    # 2-a. gate 함수(엔진 순서로 표현 불가한 판정) — 지정 정책은 이 함수가 단독 판정한다(VIEWER 허용 정책이면 VIEWER 도).
    if policy.gate is not None:
        if _resolve_gate(policy.gate)(user):
            return _ALLOW
        return Decision(False, 403, "FORBIDDEN", "이 화면/작업 권한이 없습니다.")

    # 2-b. VIEWER 허용 정책(ancillary · pure calc · self) — 위에서 비허용은 이미 거절했다.
    if role == "VIEWER":
        return _ALLOW

    # anonymous 정책은 인증 사용자도 통과(login 페이지 재방문 등)
    if policy.anonymous:
        return _ALLOW

    # 3. ADMIN/MANAGER override (정상 command 는 reason 불요; bypass reason 은 STATE 몫)
    if role == "ADMIN":
        return _ALLOW
    if role == "MANAGER":
        if policy.manager_ok:
            return _ALLOW
        return Decision(False, 403, "FORBIDDEN", "관리자 전용 작업입니다.")

    # 4. STAFF domain/team capability
    if role != "STAFF":
        return Decision(False, 403, "FORBIDDEN", "권한이 없습니다.")
    team = normalize_team(getattr(user, "team", None))
    if not team_has_capability(team, policy.teams):
        return Decision(False, 403, "FORBIDDEN", "이 작업 권한이 없는 팀입니다.")

    # 5. order assignment/participation (ID-row 기반, JSONB 이름 미사용)
    if policy.assignment and active_assignee_ids is not None:
        if active_assignee_ids:  # 배정 존재 → assignee 만(§2.1 line 167 '이름 비교 금지')
            uid = _int_or_none(getattr(user, "id", None))
            if uid is None or uid not in active_assignee_ids:
                return Decision(False, 403, "FORBIDDEN", "이 주문에 배정된 담당자만 가능합니다.")
        # 배정 0(backfill 미완) → team capability 로 이미 통과(폴백)

    return _ALLOW


def _int_or_none(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def user_can_read_order(user: Any, order: Any = None) -> bool:
    """일반 Order detail(``@login_required``)과 동일한 canonical read scope.

    §2.1 line 144: 인증된 active FOMS 사용자는 team·assignment 와 무관하게 모든 Order 를
    조회할 수 있다(VIEWER 포함, GET/HEAD 조회 허용). 예외 둘: 외부 협력사 계정(role PARTNER)은
    ``order.partner_org_id`` 가 자기 협력사와 같을 때만 읽는다(PARTNER-01). 켜진 프리랜서 영업 계정은
    ``order_freelancer_links`` 에 (주문, 나) 줄이 있거나 내가 만든 아직 초안인 주문만 읽는다(FCOMM-01 §6.1 ·
    :mod:`foms.services.auth.freelancer_orders`). 이 함수는 그 read 판정의 단일
    chokepoint 이며, manager-mapped Channel quick action 등 cookie-auth 밖 surface 도
    PII 조회 **전에** 재사용한다(CHANNEL-AUTH-01).

    Args:
        user: 조회 주체. ``None``(미인증) 또는 비활성 계정은 거부한다.
        order: 대상 Order. 우리 직원은 order-무관 전역 read 라 보지 않는다. 협력사 계정은
            이 주문의 ``partner_org_id`` 로, 켜진 프리랜서는 이 주문의 id 로 판정한다(``None`` 이면 거부).

    Returns:
        조회 허용이면 True. 미인증/비활성/role 부재는 False.
    """
    if user is None:
        return False
    if getattr(user, "is_active", None) is False:
        return False
    role = (getattr(user, "role", None) or "").strip().upper()
    # PARTNER-01: 외부 협력사 계정은 자기 협력사 주문만 읽는다(우리 직원은 전역 read 그대로).
    if is_partner_user(user):
        return partner_can_read_order(user, order)
    # FCOMM-01 겹 2: 켜진 프리랜서는 자기 주문만(연결 표 하나). 직원 · 영업팀이 아니면 설정을 읽지 않는다.
    if _is_active_freelancer(user, role):
        return bool(_resolve_gate(_FREELANCER_ORDER_CHECK)(user, order))
    return bool(role)


# --------------------------------------------------------------------------- #
# route → policy_id manifest (URL-map inventory)
# --------------------------------------------------------------------------- #
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_MANIFEST_PATH = os.path.join(
    _REPO_ROOT, "docs", "harness", "foms_order_mutation_policy_manifest.json"
)

#: register 시 채워지는 endpoint → policy_id (``"__EXEMPT__"`` 포함).
_ROUTE_POLICY: dict[str, str] = {}

#: manifest 미등재 endpoint 의 런타임 fail-safe 정책(static gate 가 미등재를 red 로 잡으므로
#: 정상 배포에선 도달하지 않지만, 도달 시 VIEWER deny + STAFF 허용으로 보수적 처리).
_FALLBACK_POLICY = POLICY_REGISTRY["STAFF_MUTATION"]

_EXEMPT = "__EXEMPT__"


def load_policy_manifest() -> dict[str, Any]:
    """route→policy_id manifest(JSON)를 로드.

    Returns:
        manifest dict(``routes`` 등).

    Raises:
        OSError: 파일 부재.
        ValueError: JSON 파싱 실패.
    """
    with open(_MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def policy_id_for_endpoint(endpoint: Optional[str]) -> Optional[str]:
    """endpoint 의 policy_id 를 반환(exempt 는 ``"__EXEMPT__"``, 미등재는 ``None``)."""
    if not endpoint:
        return None
    return _ROUTE_POLICY.get(endpoint)


# --------------------------------------------------------------------------- #
# UI policy context (같은 policy_id 로 control 숨김; backend 대체 아님)
# --------------------------------------------------------------------------- #
def user_can(policy_id: str, user: Any, *, active_assignee_ids: Optional[list[int]] = None) -> bool:
    """UI 은닉용: 사용자가 policy_id command 를 (assignment 무관) 수행 가능한지.

    같은 policy_id 로 backend guard 와 UI 를 일치시킨다(§2.1 line 150). assignment 는
    order 별이라 기본 미조회(control 노출 판정용); 실제 enforcement 는 backend 가 한다.

    Args:
        policy_id: :data:`POLICY_REGISTRY` 키.
        user: 현재 사용자.
        active_assignee_ids: 넘기면 assignment 까지 반영.

    Returns:
        허용 예상이면 True. 미등록 policy_id 는 False(fail-safe).
    """
    policy = POLICY_REGISTRY.get(policy_id)
    if policy is None:
        return False
    return evaluate_policy(policy, user, active_assignee_ids=active_assignee_ids).allowed


# --------------------------------------------------------------------------- #
# before_request 가드
# --------------------------------------------------------------------------- #
def _policy_active() -> bool:
    """이 요청에서 정책 가드를 적용할지(config ``AUTH_POLICY_ENABLED``, 미지정=``not TESTING``)."""
    from flask import current_app

    cfg = current_app.config
    if "AUTH_POLICY_ENABLED" in cfg:
        return bool(cfg["AUTH_POLICY_ENABLED"])
    return not cfg.get("TESTING", False)


def _is_json_namespace(path: str) -> bool:
    """``/api``·``/erp/api`` namespace 여부(권한 실패 시 403 JSON, redirect 0 — P1-13/18)."""
    return path.startswith("/api/") or path.startswith("/erp/api/") or path == "/api"


def _current_user() -> Any:
    """현재 요청의 사용자. ``g.current_user`` 가 있으면 그걸 쓰고, 없을 때만 조회한다.

    ``_set_current_user`` before_request(``foms/platform/http.py``)가 요청마다 이미
    같은 행을 읽어 ``g.current_user`` 에 넣는다. 여기서 다시 조회하면 **같은 요청 안에서
    users 를 두 번 읽는다** — ``policy_can`` 이 공용 서브내비에 실리면서 그 중복이
    ERP 페이지 전 표면의 렌더 비용이 됐다.

    Returns:
        User 또는 None(미인증·세션 없음).
    """
    from foms.web.auth import get_user_by_id

    user = getattr(g, "current_user", None)
    if user is not None:
        return user
    return get_user_by_id(session.get("user_id"))


def _order_id_from_request() -> Optional[int]:
    """route view_args 에서 order_id 추출(assignment 조회용)."""
    args = request.view_args or {}
    return _int_or_none(args.get("order_id"))


def _active_ids_for(policy: Policy) -> Optional[list[int]]:
    """policy.assignment domain 의 active 배정 ID(없으면 ``None``)."""
    if not policy.assignment:
        return None
    order_id = _order_id_from_request()
    if order_id is None:
        return None
    from db import db_session
    from foms.services.orders.assignment import active_assignee_ids

    # 배정 조회 실패는 삼키지 않는다(auth 경로 fail-open 금지 — §4). 존재하지 않는 order 는
    # active_assignee_ids 가 예외 없이 [] 를 반환하므로 team capability 폴백이 자연히 적용된다.
    return active_assignee_ids(db_session, order_id, policy.assignment)


def _deny_response(decision: Decision) -> Any:
    """거부 응답: JSON namespace 는 JSON, HTML 은 redirect(§2.1 line 149)."""
    _audit(decision)
    if _is_json_namespace(request.path):
        resp = jsonify({
            "success": False,
            "data": None,
            # 이관 호환: error(문자열)+message 동시 제공(readApiError 대비).
            "error": decision.reason,
            "message": decision.reason,
            "code": decision.code,
        })
        resp.status_code = decision.status
        resp.headers["X-Auth-Policy"] = "denied"
        return resp
    # HTML page: redirect 허용
    if decision.status == 401:
        return redirect("/login")
    return redirect("/")


def _audit(decision: Decision) -> None:
    """거부 사유를 앱 로거 + ``security_logs`` 에 기록(request context 내 호출).

    로거는 기존대로 유지하고, DB 감사는 **독립 커밋 헬퍼**를 쓴다 — 이 경로는 handler
    실행 전 403 이라 본 트랜잭션 commit 이 없어(스펙 §3-3) 동승 insert 는 소실된다.
    dedupe 는 헬퍼가 (user or IP, endpoint, action) 60초 창으로 처리한다.
    """
    from flask import current_app

    from foms.services.audit_writer import record_access_denied

    user_id = _int_or_none(session.get("user_id"))
    current_app.logger.warning(
        "auth-policy blocked: endpoint=%s code=%s path=%s user=%s",
        request.endpoint, decision.code, request.path, user_id,
    )
    record_access_denied(
        f"권한 거부(주문 정책): {request.method} {request.path} "
        f"endpoint={request.endpoint} code={decision.code}",
        user_id=user_id,
        ip=request.remote_addr,
        endpoint=request.endpoint,
        action=f"policy:{decision.code}",
        # T8 구조화: 자유 텍스트 파싱 없이 "어느 endpoint 가 왜 막았나"를 SQL 로 묻는다.
        structured_action="ACCESS_DENIED",
        detail={"endpoint": request.endpoint, "reason": decision.code},
    )


def enforce_order_mutation_policy() -> Any:
    """공용 before_request 가드: state-changing route 의 §2.1 정책 enforce.

    non-mutating method, 가드 비활성(테스트), 미라우팅(``endpoint is None``), exempt
    endpoint 는 통과시킨다. 그 외는 manifest 의 policy_id(미등재는 fail-safe fallback)로
    :func:`evaluate_policy` 를 적용하고, 거부 시 handler 실행 전에 403(JSON)/redirect(HTML)
    을 반환한다(DB/상태 변화 0).

    Returns:
        차단 시 응답, 통과 시 ``None``.
    """
    if request.method not in _WRITE_METHODS:  # 읽기만 하는 요청은 스위치도 묻지 않는다. `/healthz` 는 DB 가 멈춰도 답해야 한다
        return None
    if uses_new("order_save"):
        # 새 문지기가 이 모듈을 쓰는 코드를 불러오므로 맨 위에서 부르면 서로 물린다.
        from foms.areas.order_save.routes import policy_guard
        return policy_guard.enforce_order_mutation_policy()
    if not _policy_active():
        return None
    endpoint = request.endpoint
    if endpoint is None:  # 404/미라우팅
        return None
    policy_id = _ROUTE_POLICY.get(endpoint)
    if policy_id == _EXEMPT:
        return None
    policy = POLICY_REGISTRY.get(policy_id, _FALLBACK_POLICY) if policy_id else _FALLBACK_POLICY

    user = _current_user()
    decision = evaluate_policy(policy, user, active_assignee_ids=_active_ids_for(policy))
    if not decision.allowed:
        return _deny_response(decision)
    return None


def register_order_mutation_policy(app: Flask) -> None:
    """앱에 정책 가드를 배선한다(app_factory 에서 1회 호출).

    startup 에 manifest 를 로드해 endpoint→policy_id 를 확정하고 before_request 가드와
    ``policy_can`` template helper 를 등록한다. manifest 부재/파손은 여기서 예외를 일으켜
    앱 부팅을 막는다(per-request 로 조용히 degrade 하지 않음).

    Args:
        app: 대상 Flask 앱.
    """
    global _ROUTE_POLICY
    manifest = load_policy_manifest()
    mapping: dict[str, str] = {}
    for ep, meta in manifest.get("routes", {}).items():
        if not isinstance(meta, dict):
            continue
        if meta.get("mode") == "exempt":
            mapping[ep] = _EXEMPT
        else:
            mapping[ep] = meta["policy_id"]
    _ROUTE_POLICY = mapping
    app.before_request(enforce_order_mutation_policy)
    app.context_processor(lambda: {"policy_can": _template_policy_can})


def _template_policy_can(policy_id: str) -> bool:
    """template context: 현재 세션 사용자가 policy_id command 를 할 수 있는지(UI 은닉)."""
    if uses_new("order_save"):
        # 새 문지기가 이 모듈을 쓰는 코드를 불러오므로 맨 위에서 부르면 서로 물린다.
        from foms.areas.order_save.routes import policy_guard
        return policy_guard._template_policy_can(policy_id)
    return user_can(policy_id, _current_user())


__all__ = [
    "Policy", "Decision", "POLICY_REGISTRY", "ANCILLARY_ALLOWLIST",
    "evaluate_policy", "normalize_team", "team_capabilities", "team_has_capability",
    "user_can", "user_can_read_order",
    "load_policy_manifest", "policy_id_for_endpoint",
    "enforce_order_mutation_policy", "register_order_mutation_policy",
]
