"""PARTNER-01: 외부 협력사 계정의 접근 범위(문지기 허용 목록 · 판정 함수).

협력사 계정(``users.role == 'PARTNER'``)은 **허용 목록에 있는 endpoint 만** 쓸 수 있다.
나머지는 문지기(:func:`partner_gate`, :func:`foms.platform.http.register_http_bootstrap` 가 등록)가
막는다 — 기존 라우트 수백 개는 ``@login_required`` 만 보고 모든 주문을 열어 주기 때문에,
라우트를 하나씩 고치는 대신 기본 거부로 간다. 새 라우트가 생겨도 저절로 막힌다.

허용 목록은 URL 접두어가 아니라 **endpoint 이름**이다. 접두어는 새 라우트가 우연히 같은
접두어로 생길 때 뚫린다. 허용한 endpoint 는 안에서 주문 단위 판정(``user_can_read_order``)을
다시 해야 한다 — ``tests/security/test_partner_gate.py`` 가 둘 다 강제한다.

스펙: docs/specs/2026-10-08-partner-portal_SPEC.md §4
"""
from __future__ import annotations

from typing import Any

from models import PARTNER_ROLE

# 협력사 세션이 쓸 수 있는 endpoint.
# * 파일 관문 4종(작은 그림 ``files.thumb`` 포함)은 안에서 ``_deny_file_access`` → ``user_can_read_order`` 로 주문 단위 판정을 한다.
# * 협력사 화면·API(``partner_portal.*``·``partner_api.*``)는 ``partner_required`` + 주문마다
#   ``partner_can_read_order`` 로 다시 판정한다.
# 로그인 화면은 넣지 않는다 — 공용 레이아웃이 내부 메뉴·단계 배지 수를 그린다. 로그인된 협력사가
# 다른 화면을 열면 협력사 첫 화면으로 보낸다.
PARTNER_ALLOWED_ENDPOINTS: frozenset[str] = frozenset({
    "static",
    "auth.logout",
    # 관리자가 협력사 계정으로 들어가 본 뒤 자기 계정으로 돌아오는 길(라우트가 직접 판정).
    "auth.switch_back",
    "files.view",
    "files.thumb",
    "files.download",
    "partner_portal.home",
    # 알림 여는 길(2026-12-17) — 내 알림만 열고, 넘길 곳은 협력사 화면뿐이다(link_target).
    "notification_open.open_notification",
    "partner_portal.new_order",
    "partner_portal.order_detail",
    "partner_api.create_order",
    "partner_api.upload_file",
    "partner_api.approve_drawing",
    # 보낸 도면 확인(받음) — FOMS 영업 "도면 고객컨펌 완료"와 같은 한 경로(2026-10-28, 자기 회사 주문만).
    "partner_api.confirm_drawing_receipt",
    "partner_api.request_revision",
    # AS 접수 · 수정 · 파일 · AS방 PUSH(2026-11-13): 자기 회사 주문만 — 접수 · 수정은 본사 접수 정본 그대로, 조건은 서버가 본다.
    "partner_as.as_form",
    "partner_as.register_as",
    "partner_as.edit_as",
    "partner_as.upload_as_file",
    "partner_as.push_as",
    "partner_api.change_manager",
    "partner_api.update_items",
    "partner_api.update_info",
    # 주문 지우기(2026-11-04): 자기 회사 주문만 · "이대로 만들어 주세요" 전까지 · 이유 필수 — 조건은 서버가 본다.
    "partner_order_delete.delete_order",
    # 주문 보류: 자기 회사 주문만 · 풀기와 더 기다리기는 확인 담당이 자기 회사인 보류만 · 직원 메모는 싣지 않는다.
    "order_hold.partner_show",
    "order_hold.partner_hold",
    "order_hold.partner_change",
    "order_hold.partner_release",
    # 5-3 보낸 실측 사진 제품 연결 · 해제(접수 확인 중 · 자기 회사 · 협력사가 보낸 실측 사진만).
    "partner_api.link_attachment",
    # 18-2 시공 달력 숫자(읽기만): 전체 시공 건수 · 자기 회사 출고가만.
    "partner_api.construction_calendar",
    "partner_api.update_my_phone",
    # 영발 · 발주 PUSH(2026-10-29): 변환(읽기) · 보내기 — 자기 회사 주문만, 글은 서버가 만든다.
    "partner_channel_push.preview_channel_push",
    "partner_channel_push.send_channel_push",
    # 실측 끝 · 도면 요청(2026-11-01): 실측 예정 → 도면 단계 + 영발 한 번 — 자기 회사 주문만, 조건은 서버가 본다.
    "partner_channel_push.request_drawing",
    # 협력사 공지 확인(2026-11-02): 자기 공지만 — "확인"을 눌러야 창이 닫힌다.
    "partner_notice.ack_notice",
    # FOMS 공지사항(2026-11-02 설계서 2026-11-02-foms-notices §4): 본사 · 협력사 공용 — 내 공지 목록 · 확인 · 읽음.
    # 셋 다 안에서 받는 사람 판정(user_matches — 자기 회사 · 협력사 대상 공지만)을 다시 하고, 아니면 404 다.
    "notices_api.list_notices",
    "notices_api.ack_notice",
    "notices_api.read_notice",
    # 공지 사진(설계서 §8): 안에서 같은 받는 사람 판정(viewable_notice) — 자기 회사가 받는 게시 중 공지의 사진만, 아니면 404.
    "notices_api.notice_image",
    # 협력사 공지사항 목록 화면(/partner/notices — partner_required).
    "partner_portal.notices",
    # 출고 탭(/partner/shipments, 2026-11-12): 읽기만 — 회사는 로그인 계정의 회사로만 정하고 그 회사 주문만 싣는다.
    "partner_portal.shipments",
    # PARTNER-FOMS 5-1: 새 주문 "주소 찾기" — 우리 서버의 카카오 주소 검색(읽기만, 주문 데이터 없음).
    "address.search",
    # PARTNER-FOMS 6: 협력사 직원 웹 푸시 "알림 받기". 넷 다 자기 것만 다룬다 — 공개 키(읽기),
    # 자기 기기 구독 등록 · 해제(남의 기기 403), 자기에게 시험 알림(비관리자는 남 지정 403),
    # 자기 알림 열람 기록(자기 state 없으면 404). tests/security/test_partner_push.py 가 고정한다.
    "notifications_push.vapid_public_key",
    "notifications_push.subscribe",
    "notifications_push.push_test",
    "notifications_push.push_event",
    # 협력사 거래명세서(설계서 2026-11-03-partner-statement §5.6): 월 장부 · 받기 · 보기 · 인쇄 · 확인했어요 · 금액 문의.
    # 여섯 다 안에서 자기 회사 발행 · 취소 명세서만 고른다(초안 · 남의 것은 404 — tests/security/test_partner_statement_portal.py).
    "partner_statements_portal.ledger",
    "partner_statements_portal.export",
    "partner_statements_portal.view",
    "partner_statements_portal.print_form",
    "partner_statements_api.ack",
    "partner_statements_api.ask",
    # 화면 오류 알리기: 모든 화면이 보낸다. 파일 이름과 오류 종류만 받고, 돌려주는 자료는 없다.
    "screen_errors.report",
})

# 쓰기 정책 엔진(``evaluate_policy``)이 협력사 계정에 허용하는 policy_id. 문지기를 지난 쓰기 요청도
# 이 엔진을 한 번 더 지난다(운영에서만 켜짐 — ``AUTH_POLICY_ENABLED``). 로그아웃·관리자
# 복귀(ACCOUNT_SELF), 로그인 전 단계(ACCOUNT_ANON), 협력사 화면 쓰기(PARTNER_PORTAL),
# 웹 푸시 자기 것(CREATE_OWN_PUSH_SUBSCRIPTION · OWN_PUSH_SELF), 화면 오류 알리기(REPORT_SCREEN_ERROR).
PARTNER_ALLOWED_POLICIES: frozenset[str] = frozenset({
    "ACCOUNT_SELF", "ACCOUNT_ANON", "PARTNER_PORTAL",
    # 웹 푸시 자기 구독 · 자기 시험 알림 · 자기 알림 열람 기록(위 허용 endpoint 4개).
    "CREATE_OWN_PUSH_SUBSCRIPTION", "OWN_PUSH_SELF",
    "REPORT_SCREEN_ERROR",
})


# 협력사 주문의 ``structured_data['source']`` 값(네이버의 ``NAVER_SMARTSTORE`` 와 같은 자리).
# 판정의 정본은 ``orders.partner_org_id`` 다 — sd 값은 주문 행이 아직 없는 경로(초안 발송)와
# 화면 표시용이다.
PARTNER_SOURCE_MARKER = "PARTNER"


def is_partner_sd(sd: Any) -> bool:
    """structured_data 가 협력사 주문의 것인가."""
    return isinstance(sd, dict) and sd.get("source") == PARTNER_SOURCE_MARKER


def is_partner_order(order: Any) -> bool:
    """협력사 주문인가 — ``partner_org_id`` 칸이 정본, sd 표식은 보조."""
    if order is None:
        return False
    if getattr(order, "partner_org_id", None) is not None:
        return True
    return is_partner_sd(getattr(order, "structured_data", None))


def partner_drawing_manager_name(sd: Any) -> str | None:
    """협력사 주문이면 도면 "담당" 칸에 찍을 꼬리 없는 이름(``partner_user_name``), 아니면 ``None``.

    협력사 주문의 ``parties.manager.name`` 은 ``이름 (회사명)`` 이다(``foms/services/partners/manager.py``).
    도면에는 협력사 로고가 이미 있어 회사명 꼬리를 뗀다.
    """
    manager = ((sd.get("parties") or {}).get("manager")) if isinstance(sd, dict) else None
    if not isinstance(manager, dict) or not manager.get("partner_user_id"):
        return None
    return str(manager.get("partner_user_name") or "").strip() or None


def partner_mark_name(order: Any, sd: Any = None) -> str | None:
    """직원 화면 "협력사" 표식에 쓸 이름 — 협력사 주문이 아니면 ``None``(추가 쿼리 없음).

    등록 때 발주사 칸에 협력사 이름을 넣으므로 그 값을 읽는다(판정은 ``partner_org_id``).
    """
    sd = sd if isinstance(sd, dict) else (getattr(order, "structured_data", None) or {})
    if getattr(order, "partner_org_id", None) is None and not is_partner_sd(sd):
        return None
    orderer = ((sd.get("parties") or {}).get("orderer") or {}) if isinstance(sd, dict) else {}
    return (orderer.get("name") or "").strip() or "협력사"


def is_partner_user(user: Any) -> bool:
    """협력사 계정인가. role 대소문자는 가리지 않는다(다른 판정과 같은 정규화)."""
    if user is None:
        return False
    return (getattr(user, "role", None) or "").strip().upper() == PARTNER_ROLE


def partner_can_read_order(user: Any, order: Any) -> bool:
    """협력사 계정이 이 주문을 읽을 수 있나 — 같은 협력사 주문일 때만.

    소속 협력사가 없는 협력사 계정(DB 제약상 생길 수 없지만)과 주문 없음은 거부한다.
    """
    org_id = getattr(user, "partner_org_id", None)
    if org_id is None or order is None:
        return False
    return getattr(order, "partner_org_id", None) == org_id


def is_partner_endpoint_allowed(endpoint: str | None) -> bool:
    """문지기 허용 목록 판정. endpoint 가 없으면(404 등) 거부한다."""
    return bool(endpoint) and endpoint in PARTNER_ALLOWED_ENDPOINTS


_DENIED_MSG = "협력사 계정으로는 이 화면을 쓸 수 없습니다."


def _wants_json(path: str) -> bool:
    """API 네임스페이스(``/api/``·``/erp/api/`` 등)는 302 가 아니라 JSON 이어야 한다(기존 불변식 P1-13/P1-18)."""
    return "/api/" in path


def partner_gate() -> Any | None:
    """``before_request`` 문지기 — 협력사 세션이면 허용 목록 밖을 막는다.

    ``_set_current_user`` 뒤에 등록돼야 한다(``g.current_user`` 를 읽는다).

    Returns:
        막을 때 응답, 통과면 ``None``.
    """
    from flask import g, jsonify, redirect, request, session, url_for

    user = getattr(g, "current_user", None)
    if not is_partner_user(user):
        return None

    from db import get_db
    from models import PartnerOrg

    org_id = getattr(user, "partner_org_id", None)
    org = get_db().query(PartnerOrg).filter(PartnerOrg.id == org_id).first() if org_id else None
    if org is None or not org.is_active:
        # 꺼진 협력사(또는 소속 없음) — 세션을 끊는다. 로그인 화면 자체는 열어 둔다.
        session.clear()
        g.current_user = None
        if request.endpoint in ("static", "auth.login"):
            return None
        if _wants_json(request.path or ""):
            return jsonify({"success": False, "data": None, "error": "로그인이 필요합니다."}), 401
        return redirect(url_for("auth.login"))

    if is_partner_endpoint_allowed(request.endpoint):
        return None

    path = request.path or ""
    if _wants_json(path) or request.method not in ("GET", "HEAD"):
        return jsonify({"success": False, "data": None, "error": _DENIED_MSG}), 403
    return redirect(url_for("partner_portal.home"))


def partner_required(view):
    """협력사 화면 · API 전용 데코레이터 — 활성 협력사 계정만 통과한다(우리 직원도 거부).

    로그인 안 됨: 화면은 로그인으로, API 는 401. 협력사가 아님: 403(우리 직원이 협력사 화면을
    열 일은 없다 — 관리자는 ``/switch-user`` 로 협력사 계정이 되어 본다).
    """
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        from flask import g, jsonify, redirect, request, url_for

        user = getattr(g, "current_user", None)
        wants_json = _wants_json(request.path or "")
        if user is None or getattr(user, "is_active", None) is False:
            if wants_json:
                return jsonify({"success": False, "data": None, "error": "로그인이 필요합니다."}), 401
            return redirect(url_for("auth.login"))
        if not is_partner_user(user) or getattr(user, "partner_org_id", None) is None:
            if wants_json:
                return jsonify({"success": False, "data": None, "error": "협력사 계정 전용입니다."}), 403
            return "협력사 계정 전용 화면입니다.", 403
        return view(*args, **kwargs)

    return wrapper


def partner_approved(sd: Any) -> bool:
    """협력사가 "이대로 만들어 주세요"를 눌렀는가. 그 뒤 수정 요청이 오면 표시가 풀려 다시 눌러야 한다."""
    blueprint = sd.get("blueprint") if isinstance(sd, dict) else None
    return isinstance(blueprint, dict) and blueprint.get("customer_confirmed") is True


def partner_drawing_status(sd: Any) -> str:
    """협력사 화면이 보는 도면 상태. 협력사가 제작을 요청한 뒤 최종 도면을 기다리는 동안은 ``APPROVED`` 다."""
    status = str(sd.get("drawing_status") or "") if isinstance(sd, dict) else ""
    return "APPROVED" if status == "CONFIRMED" and partner_approved(sd) else status


def clear_partner_approval(sd: dict[str, Any], stage: Any) -> None:
    """협력사가 새로 보낸 도면을 받으면 전에 한 제작 요청을 지운다. 새 도면을 보고 다시 눌러야 한다."""
    if str(stage or "").upper() == "CONFIRM" and is_partner_sd(sd) and partner_approved(sd):
        sd["blueprint"] = {**sd["blueprint"], "customer_confirmed": False}


def awaiting_partner_approval(order: Any, sd: Any) -> bool:
    """협력사 주문인데 협력사가 아직 "이대로 만들어 주세요"를 누르지 않았는가.

    누르기 전에는 최종 도면을 올리거나 생산으로 넘기지 않는다. 누른 뒤에는 우리 영업 주문과 똑같이 다룬다.
    """
    return (is_partner_order(order) or is_partner_sd(sd)) and not partner_approved(sd)
