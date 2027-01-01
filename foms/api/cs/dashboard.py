"""
시공 완료 대시보드용 API.
계획서: docs/plans/2026-03-02-construction-completion-dashboard-plan.md
- GET /api/orders/completion: 완료·AS 건 목록 + 시공·AS 사진 + 기사님 메모(시공 기록 completion_note).
  보는 사람별 화면 갈래 · 최근 30일 · 이번 주 집계는 ``foms.services.cs.completion_feed``.
- POST /api/orders/<id>/settlement/issue · .../deductions/<id>/void: 같은 블루프린트, 라우트는
  `foms/api/cs/settlement_deductions.py`(쓰기 본체 `foms/services/settlement_deduction_service.py`).
"""
import copy
from foms.services.error_logging import log_handled_exception
import datetime

from flask import Blueprint, jsonify, request, session
from sqlalchemy import and_, or_
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, login_required
from db import get_db
from foms.api.files import build_file_download_url, build_file_view_url
from foms.services.as_content_safety import combined_as_content_text
from foms.services.erp_dashboard_search import (
    erp_order_dashboard_search_predicate,
    search_query_tokens,
)
from foms.services.erp_order_deeplink import load_focus_order_only
from foms.services.erp_display import _ensure_dict
from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.cs import completion_as_visits as as_visits_svc
from foms.services.cs import completion_work_days as work_days_svc
from foms.services.cs import completion_feed as feed
from foms.services.cs.completion_photo_groups import load_uploaders
from foms.services.cs.completion_chosung_scan import (  # noqa: F401 — 재내보내기
    COMPLETION_CHOSUNG_SCAN_LIMIT as _COMPLETION_CHOSUNG_SCAN_LIMIT,
    COMPLETION_SEARCH_LIMIT as _COMPLETION_SEARCH_LIMIT,
    completion_order_matches_query as _completion_order_matches_query,
    load_chosung_matches as _load_chosung_matches,
)
from foms.services.datetime_kst import get_today_kst
from foms.services.construction.photo_products import group_photos, in_group_order
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    is_order_related_to_user,
    mine_membership_clause,
)
from foms.services.erp_policy import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
from foms.services.foms_unified_search import is_chosung_query
from foms.services.request_utils import get_search_query_arg
from foms.services.datetime_kst import format_datetime_kst
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.settlement_deduction_service import SETTLEMENT_DEPARTMENTS  # noqa: F401 — 재내보내기
from models import Order, OrderAttachment, OrderEvent, SecurityLog, User

# 완료 대시보드 대상: 시공 완료·AS 접수 등 (정책 상수는 `foms.services.erp_policy` SSOT)
TARGET_STATUSES = ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
# 목록에는 기사님이 완료를 눌러 CS팀이 확인하는 집('CS')도 보인다 — 빼면 막 끝낸 집 사진이
# 어디에도 안 보였다(2026-12-14). 정산 · 현금영수증 판정은 TARGET_STATUSES 그대로 둔다.
COMPLETION_LIST_STATUSES = ("CS",) + tuple(TARGET_STATUSES)
CONSTRUCTION_CATEGORY = "construction"
AS_CATEGORY = "as"
# 카드 사진 = 시공 사진 먼저, 그다음 AS 사진(AS 카드가 늘 "사진 없음"으로 보이던 문제).
COMPLETION_PHOTO_CATEGORIES = (CONSTRUCTION_CATEGORY, AS_CATEGORY)
# 무검색 브라우즈: 최근 N건만 (성능·리뷰 큐 UX)
_COMPLETION_BROWSE_LIMIT = 200
# 완료 탭 최근 30일(period=recent): 기간이 이미 범위를 묶으니 200건 캡을 쓰지 않는다. 운영 12-21 실측 343건 —
# 200건 캡 + 주문 번호순이라 번호가 앞선 12-18 · 12-19 완료 집(6086 · 6130 · 6143)이 목록에서 통째로 빠졌다.
_COMPLETION_RECENT_LIMIT = 1000
# 검색(q) 결과 상한 — SQL 필터 후 cap (창 밖 누락 없음, 동명 다수만 제한)
# 초성 검색의 훑기 상한과 맞춤 규칙은 `foms/services/cs/completion_chosung_scan.py`.


def _apply_mine_filter(query, user, *, mine_only: bool):
    """전역 mine 또는 시공팀 강제 mine을 로그인 사용자의 역할 관계로 제한."""
    if not mine_only or not user:
        return query
    mine_conds = build_mine_sql_filter(user)
    if not mine_conds:
        return query.filter(Order.id == -1)
    # 범위(완료 큐 바깥 조건)를 넣은 UNION + 무거운 갈래만 OR (HYBRID)
    return query.filter(mine_membership_clause(mine_conds, scope_conds=[query.whereclause]))

erp_orders_completion_bp = Blueprint(
    "erp_orders_completion",
    __name__,
    url_prefix="/api/orders",
)


#: 완료 준비 창 서명 저장 파일 이름 앞부분(static/js/construction/foms-complete-gate.js saveSignature).
SIGNATURE_FILENAME_PREFIX = "signature_"


def _att_view_url(storage_key):
    if not storage_key:
        return ""
    return build_file_view_url(storage_key)


def _is_signature_file(attachment) -> bool:
    """완료 준비 창이 올린 고객 사인 그림(``signature_<주문>_<시각>.png``, foms-complete-gate.js)."""
    return (attachment.filename or "").startswith(SIGNATURE_FILENAME_PREFIX)


def _att_download_url(storage_key):
    if not storage_key:
        return ""
    return build_file_download_url(storage_key)


def _completion_base_query(db):
    """Active ERP completion-queue orders (CS / COMPLETED / AS_*) + 재시공이 열린 주문(단계와 상관없이)."""
    return (
        db.query(Order)
        .filter(
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            or_(Order.status.in_(COMPLETION_LIST_STATUSES), feed.remake_open_clause()),
        )
    )


def _load_completion_orders(
    db,
    *,
    search_q: str = "",
    focus_order_id: int | None = None,
    current_user=None,
    mine_only: bool = False,
    partner_org: str = '',
    period: str = "",
    today=None,
) -> list[Order]:
    """
    Load completion dashboard rows.

    Browse (no ``q``): latest ``_COMPLETION_BROWSE_LIMIT`` — 성능·리뷰 큐용.
    Search (``q``): SQL/Python 필터로 **전체 completion 풀**에서 매칭 (최신 N 창 아님).
    ``focus_order``: 검색 카드 클릭 — PK 단건만 반환 (``q``는 검색창 표시용, 목록 확장 금지).
    ``period``: 찾기가 없을 때만 — ``"recent"`` 최근 30일(시공일 기준, 가야 할 AS 는 늘),
    ``"older"`` 그보다 지난 것(완료 탭 '더 지난 것 보기'), 빈 값은 기간 없이(옛 동작).
    """
    base = _completion_base_query(db)
    if partner_org:
        base = base.filter(partner_order_clause(partner_org))
    base = _apply_mine_filter(base, current_user, mine_only=mine_only)
    if focus_order_id:
        orders = load_focus_order_only(base, focus_order_id)
        return [
            order for order in orders
            if not mine_only or is_order_related_to_user(order, current_user)
        ]

    trimmed_q = (search_q or "").strip()
    orders: list[Order]

    if trimmed_q:
        if is_chosung_query(trimmed_q):
            orders = _load_chosung_matches(base, trimmed_q)
        else:
            # 낱말마다 AND(어순 무관) — 공백만 지운 한 덩어리는 "용인시 수지구" 를 늘 0건으로
            # 만들었다(2026-09-29). 낱말 규칙은 통합 검색과 같다(search_query_tokens).
            tokens = search_query_tokens(trimmed_q)
            if tokens:
                orders = (
                    base.filter(and_(*[
                        erp_order_dashboard_search_predicate(f"%{tok}%", raw_query=tok)
                        for tok in tokens
                    ]))
                    .order_by(Order.id.desc())
                    .limit(_COMPLETION_SEARCH_LIMIT)
                    .all()
                )
            else:
                orders = []
    else:
        if period in ("recent", "older"):
            base = feed.apply_period(base, older=period == "older", today=today or get_today_kst())
            # 기간 목록은 시공일 최근순으로 자른다 — 주문 번호순이면 늦게 시공한 옛 번호 주문이 캡 밖으로 밀린다.
            orders = (
                base.order_by(Order.erp_construction_date.desc().nullslast(), Order.id.desc())
                .limit(_COMPLETION_RECENT_LIMIT if period == "recent" else _COMPLETION_BROWSE_LIMIT)
                .all()
            )
        else:
            orders = (
                base.order_by(Order.id.desc())
                .limit(_COMPLETION_BROWSE_LIMIT)
                .all()
            )

    if mine_only:
        orders = [
            order for order in orders
            if is_order_related_to_user(order, current_user)
        ]
    return orders


def _as_uploader_sides(db, orders: list[Order], atts_by_order: dict[int, list]) -> dict[int, str]:
    """AS 첨부(category='as') id → 'installer'(시공팀이 올림) | 'as_staff'(그 밖 · 모르면 AS 담당).

    올린 사람은 첨부의 user_id 를 먼저 보고, 비어 있으면 묶인 AS 기록 줄(as_log_id)의 쓴 사람(by_id)을 본다.
    사용자 팀은 주문마다가 아니라 한 번에 모아 읽는다(N+1 금지).
    """
    picked: list[tuple[int, int | None]] = []
    for order in orders:
        as_atts = [a for a in atts_by_order.get(order.id, []) if a.category == AS_CATEGORY]
        if not as_atts:
            continue
        entries = (_ensure_dict(order.structured_data).get("shipment") or {}).get("as_log")
        by_log = {
            str(e.get("id") or ""): e.get("by_id")
            for e in (entries if isinstance(entries, list) else []) if isinstance(e, dict)
        }
        for att in as_atts:
            uid = att.user_id if att.user_id else by_log.get(str(att.as_log_id or ""))
            try:
                uid = int(uid) if uid else None
            except (TypeError, ValueError):
                uid = None
            picked.append((att.id, uid))
    if not picked:
        return {}
    user_ids = {uid for _, uid in picked if uid}
    construction_ids: set[int] = set()
    if user_ids:
        construction_ids = {
            row[0] for row in db.query(User.id).filter(User.id.in_(user_ids), User.team == "CONSTRUCTION").all()
        }
    return {att_id: ("installer" if uid in construction_ids else "as_staff") for att_id, uid in picked}


def _completion_photo_row(attachment, uploader_side) -> dict:
    """완료 카드 사진 한 장의 JSON 행. uploader_side 는 AS 첨부만('installer' | 'as_staff'), 시공 사진은 None."""
    return {
        "id": attachment.id,
        "filename": attachment.filename,
        "file_type": attachment.file_type or "image",
        "category": attachment.category,
        "uploader_side": uploader_side,
        "storage_key": attachment.storage_key,
        "view_url": _att_view_url(attachment.storage_key),
        # 목록 칸(PC 72px · 폰 88px) <img src> 전용 320px 작은 그림(SPEC 2026-11-19) — 그림 아니면 None.
        # 눌러 크게 보기는 view_url(원본) 그대로.
        "small_url": list_thumb_url(attachment.storage_key),
        "download_url": _att_download_url(attachment.storage_key),
        "created_at": format_datetime_kst(attachment.created_at, "%Y-%m-%d %H:%M") if attachment.created_at else None,
    }


def _serialize_completion_orders(db, orders: list[Order], today=None) -> list[dict]:
    """Build JSON payload rows for completion dashboard cards."""
    order_ids = [o.id for o in orders]
    if not order_ids:
        return []
    today = today or get_today_kst()
    # 기사님 메모 · 완료 시각 = 시공 기록(OrderConstructionAttempt) — 완료 API 가 거기에 쓴다.
    attempts = feed.latest_attempts(db, order_ids)

    atts = (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id.in_(order_ids),
            OrderAttachment.category.in_(COMPLETION_PHOTO_CATEGORIES),
        )
        .order_by(OrderAttachment.order_id, OrderAttachment.created_at.asc())
        .all()
    )
    atts_by_order: dict[int, list] = {}
    for attachment in atts:
        atts_by_order.setdefault(attachment.order_id, []).append(attachment)
    for order_atts in atts_by_order.values():
        order_atts.sort(key=lambda a: 0 if a.category == CONSTRUCTION_CATEGORY else 1)  # 안정 정렬 — 올린 순서 유지

    as_sides = _as_uploader_sides(db, orders, atts_by_order)
    uploaders = load_uploaders(db, orders, atts_by_order)

    result = []
    for order in orders:
        sd = _ensure_dict(order.structured_data)
        schedule = sd.get("schedule") or {}
        construction_date = (schedule.get("construction") or {}).get("date")
        parties = sd.get("parties") or {}
        customer_name = (parties.get("customer") or {}).get("name") or getattr(order, "customer_name", None) or "-"
        manager_name = manager_label_from_parties(parties) or getattr(order, "manager_name", None) or "-"
        items = active_items(sd)  # 취소 품목은 요약에서 뺀다
        product_summary = ", ".join(
            str((item.get("product_name") or "").strip() or "")
            for item in items if isinstance(item, dict) and (item.get("product_name") or "").strip()
        ) or "-"
        # 시안 ①~⑤ 품목 줄은 가운데 점으로 잇는다("붙박이장 · 화장대")
        items_label = " · ".join(
            str(item.get("product_name") or "").strip()
            for item in items if isinstance(item, dict) and str(item.get("product_name") or "").strip()
        ) or "-"

        shipment = sd.get("shipment") or {}
        as_content_raw = shipment.get("as_content") or ""
        as_content_text = combined_as_content_text(
            sd,
            notes_fallback=getattr(order, "notes", None) or "",
        )
        fail_history = sd.get("construction_fail_history") or []

        construction_photos = []
        signature = None
        evidence = (sd.get("construction") or {}).get("evidence") or {}
        for attachment in atts_by_order.get(order.id, []):
            if _is_signature_file(attachment):
                # 고객 사인은 사진 칸 · 사진 수에서 뺀다. 다시 서명해 옛 파일이 남아 있으면 주문에 걸린 것만 보인다.
                if attachment.id == evidence.get("signature_att_id"):
                    signature = {
                        "id": attachment.id,
                        "view_url": _att_view_url(attachment.storage_key),
                        "small_url": list_thumb_url(attachment.storage_key),
                        "signed_by_name": evidence.get("signed_by_name") or "",
                    }
                continue
            construction_photos.append(_completion_photo_row(attachment, as_sides.get(attachment.id)))
        uploader_ids = {att.id: att.user_id for att in atts_by_order.get(order.id, [])}
        photo_groups = group_photos(sd, [(p["id"], uploader_ids[p["id"]]) for p in construction_photos
                                         if p["category"] == CONSTRUCTION_CATEGORY], uploaders)
        construction_photos = in_group_order(construction_photos, photo_groups)

        row = {
            "id": order.id,
            "status": order.status,
            "is_self_measurement": getattr(order, "is_self_measurement", False),
            "construction_date": construction_date,
            "customer_name": customer_name,
            "manager_name": manager_name,
            "product_summary": product_summary,
            "items_label": items_label,
            "as_content": as_content_raw,
            "as_content_text": as_content_text,
            "construction_fail_history": fail_history,
            "construction_photos": construction_photos,
            "photo_groups": photo_groups,
            "signature": signature,
            "photo_count": sum(1 for p in construction_photos if p["category"] == CONSTRUCTION_CATEGORY),
            "as_photo_count": sum(1 for p in construction_photos if p["category"] == AS_CATEGORY),
        }
        row.update(feed.row_extras(order, sd, attempts.get(order.id), today))
        result.append(row)
    return result


def _week_scope_query(db, user, *, mine_only: bool, partner_org: str):
    """이번 주 집계용 — 단계 제한 없이 사람 범위만 건 ERP 주문 조회."""
    query = db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True))
    if partner_org:
        query = query.filter(partner_order_clause(partner_org))
    return _apply_mine_filter(query, user, mine_only=mine_only)


@erp_orders_completion_bp.route("/completion", methods=["GET"])
@login_required
def api_orders_completion():
    """완료·AS 건 목록 + 시공 사진 썸네일·URL + 기사님 메모 + 보는 사람별 화면 갈래 · 이번 주 집계.

    시공팀 · 영업은 늘 자기 것만(요청 값으로 못 푼다). ``period=recent``(완료 탭 기본, 최근 30일) ·
    ``period=older``(더 지난 것). 관리자 화면은 ``worker`` · ``manager`` 로 사람을 고른다.
    """
    try:
        db = get_db()
        user = get_user_by_id(session.get("user_id"))
        today = get_today_kst()
        view = feed.completion_view_for(user)
        search_q = get_search_query_arg("q", "search")
        focus_order_id = request.args.get("focus_order", type=int)
        mine_only = feed.view_forces_mine(view) or erp_mine_only_for_construction(request, user)
        partner_org = partner_filter_value(request)
        orders = _load_completion_orders(
            db,
            search_q=search_q,
            focus_order_id=focus_order_id,
            current_user=user,
            mine_only=mine_only,
            partner_org=partner_org,
            period=(request.args.get("period") or "").strip().lower(),
            today=today,
        )
        result = _serialize_completion_orders(db, orders, today)
        worker = (request.args.get("worker") or "").strip() if view == feed.VIEW_BOSS else ""
        manager = (request.args.get("manager") or "").strip() if view == feed.VIEW_BOSS else ""
        options = feed.people_options(result) if view == feed.VIEW_BOSS else {"workers": [], "managers": []}
        result = feed.filter_by_people(result, worker=worker, manager=manager)
        week = feed.week_summary(
            _week_scope_query(db, user, mine_only=mine_only, partner_org=partner_org),
            today, worker=worker, manager=manager,
        )
        as_visits = as_visits_svc.load_as_visits(
            db, user, today=today, period=(request.args.get("period") or "").strip().lower(),
            scope_filter=(lambda q: q.filter(partner_order_clause(partner_org))) if partner_org else None,
            focus_order_id=focus_order_id, query_text=search_q, view_url=_att_view_url,
        )
        # 일부만 끝낸 날 · 못 한 날(사장님 12-22 "완료/ 미완료 내역은 ... 완료탭 당일에 다 보여 줘야 돼")
        work_days = work_days_svc.load_work_days(
            db, _week_scope_query(db, user, mine_only=mine_only, partner_org=partner_org), today=today,
            period=(request.args.get("period") or "").strip().lower(), focus_order_id=focus_order_id, query_text=search_q,
            view_url=_att_view_url, keep=(lambda o: is_order_related_to_user(o, user)) if mine_only else None,
            wide_query=_week_scope_query(db, user, mine_only=False, partner_org=partner_org),
            own_names=(user.name or "", user.username or "") if mine_only and view == feed.VIEW_FIELD else (),
        )
        if worker:
            as_visits = [v for v in as_visits if worker in v["installer"].split(as_visits_svc.NAME_JOIN)]
            work_days = [v for v in work_days if worker in v["installer"].split(as_visits_svc.NAME_JOIN)]
        if manager:
            as_visits = [v for v in as_visits if v["manager_name"] == manager]
            work_days = [v for v in work_days if v["manager_name"] == manager]
        return jsonify({
            "success": True,
            "orders": result,
            "as_visits": as_visits,
            "work_days": work_days,
            "data": {"view": view, "today": today.isoformat(), "week": week, "options": options},
        })
    except Exception:
        log_handled_exception()
        return jsonify({"success": False, "message": "완료 목록을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


@erp_orders_completion_bp.route("/<int:order_id>/cash-receipt/issue", methods=["POST"])
@login_required
def api_cash_receipt_issue(order_id):
    """현금영수증 발행 기록. body {note(str, optional)}.

    ``structured_data.settlement.cash_receipt = {issued: True, at, by, note}`` 를 기록한다.
    발행은 terminal(재발행 없음) — 이미 발행된 건은 409 로 거절한다. 정산 발행과 동일하게
    시공팀(CONSTRUCTION)은 차단한다. JSONB 는 copy.deepcopy+flag_modified 규약을 따른다.

    Args:
        order_id: 대상 주문 id.

    Returns:
        ``{success, data:{cash_receipt}}`` 또는 오류 JSON(400/403/404/409/500).
    """
    db = None
    try:
        user = get_user_by_id(session.get("user_id"))
        if user and getattr(user, "team", None) == "CONSTRUCTION":
            return jsonify({"success": False, "error": "시공팀은 현금영수증을 발행할 수 없습니다."}), 403

        db = get_db()
        # 다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 돈과 입금 확인을 옛 값으로 덮어쓴다.
        order = (db.query(Order).filter(Order.id == order_id, Order.active_filter())
                 .populate_existing().with_for_update().first())
        if not order:
            return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
        if order.status not in TARGET_STATUSES:
            return jsonify({"success": False, "error": "완료·AS 건에만 현금영수증을 발행할 수 있습니다."}), 400

        data = request.get_json(silent=True) or {}
        note_raw = data.get("note")
        note = note_raw.strip() if isinstance(note_raw, str) else ""

        sd = _ensure_dict(order.structured_data)
        settlement = sd.get("settlement")
        if not isinstance(settlement, dict):
            settlement = {"status": "PENDING", "base_cost": None, "deductions": [], "final_cost": None}
        existing = settlement.get("cash_receipt")
        if isinstance(existing, dict) and existing.get("issued"):
            return jsonify({"success": False, "error": "이미 현금영수증이 발행된 건입니다."}), 409

        user_id = session.get("user_id")
        issued_by = user.name if user else "Unknown"
        now_iso = datetime.datetime.now().isoformat()
        cash_receipt = {"issued": True, "at": now_iso, "by": issued_by, "note": note}
        settlement["cash_receipt"] = cash_receipt
        sd["settlement"] = settlement
        order.structured_data = copy.deepcopy(sd)  # type: ignore[assignment]
        flag_modified(order, "structured_data")

        db.add(OrderEvent(
            order_id=order_id,
            event_type="CASH_RECEIPT_ISSUED",
            payload={"issued_by": issued_by, "note": note},
            created_by_user_id=user_id,
        ))
        db.add(SecurityLog(user_id=user_id, message=f"주문 #{order_id} 현금영수증 발행"))
        db.commit()
        return jsonify({"success": True, "data": {"cash_receipt": cash_receipt}})
    except Exception:
        if db is not None:
            db.rollback()
        log_handled_exception()
        return jsonify({"success": False, "error": "현금영수증 발행 기록을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


__all__ = [
    "erp_orders_completion_bp",
    "api_orders_completion",
    "api_cash_receipt_issue",
]
