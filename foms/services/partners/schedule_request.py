"""PARTNER-FOMS 18-1: 협력사 실측 시간 · 희망 시공일 칸 정리와 출고팀 알림(등록 · 고치기가 같이 쓴다).

스펙 docs/specs/2026-10-19-partner-foms-mode_SPEC.md §18. 희망 시공일은 ``partner_intake.requested_construction``
에만 두고 우리 ``schedule.construction``(확정 시공일)은 건드리지 않는다.

협력사는 주문 · 실측까지만 하고 도면 · 제작 · 시공 · AS 는 우리가 한다 — 확정 전 희망 시공일도 그날 우리 시공
건수에 넣는다(사용자 결정 2026-10-28, :func:`partner_request_on` · :func:`pending_request_counts`). 출고가도 그날
금액에 싣는다(2026-10-29, :func:`pending_request_rows`).

두 규칙을 가른다(사장님 2026-11-29 답 62): **닫힘**(:func:`request_open` · :func:`pending_request` — 협력사 고치기 · 출고 판
[확정] · 협력사 목록 글, 시공 단계부터 닫힘)과 **날로 세기**(:func:`wish_day_request` · :func:`partner_request_on` — 출고 화면 ·
생산 날짜 · 대시보드 · 달력, 시공 단계까지 센다).
"""
from __future__ import annotations

import datetime
import re
from typing import Any

from sqlalchemy import and_, or_

from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.construction_dates import all_construction_dates
from models import Notification, Order, OrderFieldChange, OrderScheduleDate, PartnerOrg, User

TIME_LIMIT = 20
# 출고 화면 확정 대기 칸이 훑는 협력사 주문 수(최근 순) — 시공일 없는 시공 전 주문만이라 몇 건이다.
_SHIPMENT_SCAN_LIMIT = 200
_REQUEST_DATE_EXPR = Order.structured_data["partner_intake"]["requested_construction"]["date"].as_string()
_REQUEST_DATE = _REQUEST_DATE_EXPR.label("date")
_REQUEST_TIME = Order.structured_data["partner_intake"]["requested_construction"]["time"].as_string().label("time")
# 시공이 시작됐거나 끝난 단계 — 희망 시공일을 더 받지 않는다(협력사 고치기 · 출고 판 [확정] 닫힘).
REQUEST_CLOSED_STAGES = frozenset({"CONSTRUCTION", "CS", "COMPLETED", "AS", "AS_RECEIVED", "AS_COMPLETED"})
# 시공을 마친 뒤 단계 — 희망일을 그 날 시공 · 출고로 더 세지 않는다. 시공 단계(= 제작 완료, 아직 안 나감)는 고치기는
# 닫혀도 그 날에 센다(사장님 2026-11-29 답 62 "협력사 주문 사라짐" — 출고 날에 [제작 완료]를 누르면 그 날에서 빠졌다).
WISH_DAY_DROPPED_STAGES = REQUEST_CLOSED_STAGES - {"CONSTRUCTION"}
#: 시공을 마칠 때 희망일로 채운 시공일이라는 표시(``schedule.construction`` 안, 값은 채운 날). 완료를 취소해 비울 때 알림을 가리는 데 쓴다.
FROM_WISH_KEY = "from_wish"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def clean_date(value: Any) -> str:
    """'YYYY-MM-DD' 이고 실제 날짜일 때만 그 값, 아니면 빈 문자열."""
    text = str(value if value is not None else "").strip()[:10]
    if not _DATE_RE.match(text):
        return ""
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return ""
    return text


def clean_time(value: Any) -> str:
    """시간 칸 — 우리 화면처럼 오전 · 오후 · 종일 또는 직접 입력(예: 10:30). 길이만 자른다."""
    return str(value if value is not None else "").strip()[:TIME_LIMIT]


def clean_request(data: dict[str, Any]) -> dict[str, str] | None:
    """희망 시공일 묶음. 날짜 · 시간이 모두 비면 None."""
    date = clean_date(data.get("requested_construction_date"))
    time = clean_time(data.get("requested_construction_time"))
    return {"date": date, "time": time} if (date or time) else None


def request_text(request: dict[str, Any] | None) -> str:
    """'2026-10-30 오후' 처럼 한 줄(없으면 빈 문자열)."""
    if not isinstance(request, dict):
        return ""
    return " ".join(v for v in (str(request.get("date") or ""), str(request.get("time") or "")) if v)


def construction_confirmed(sd: dict[str, Any]) -> bool:
    """우리 시공일이 정해졌는가(정해지면 희망 시공일을 더 고치지 않는다)."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    return bool(str(construction.get("date") or "").strip())


def request_open(sd: dict[str, Any], stage: str) -> bool:
    """희망 시공일을 넣거나 고칠 수 있는가 — 우리 시공일이 아직 없고 시공 전 단계."""
    return not construction_confirmed(sd) and (stage or "").upper() not in REQUEST_CLOSED_STAGES


def notify_shipment_request(db, user: Any, order_id: int, customer: str, request: dict[str, Any]) -> None:
    """희망 시공일을 넣거나 바꿨을 때 출고팀 알림 1건(협의 후 시공일을 정하라는 안내). 호출자가 commit."""
    notification = Notification(
        order_id=order_id,
        notification_type="PARTNER_CONSTRUCTION_REQUESTED",
        target_team="SHIPMENT",
        title="협력사 희망 시공일",
        message=f"[협력사] 주문 #{order_id}" + (f" ({customer})" if customer else "")
        + f" 희망 시공일 {request_text(request)}. 협력사와 이야기한 뒤 시공일을 정해 주세요.",
        created_by_user_id=user.id,
        created_by_name=f"{user.name} (협력사)",
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=user.id)


def _sent_request(sd: dict[str, Any]) -> dict[str, Any] | None:
    """협력사가 보낸 희망 시공일 묶음(날짜 · 시간이 모두 비면 None)."""
    intake = sd.get("partner_intake") if isinstance(sd.get("partner_intake"), dict) else {}
    request = intake.get("requested_construction")
    return request if request_text(request) else None


def set_construction_from_wish(sd: dict[str, Any]) -> str:
    """시공을 마칠 때 우리 시공일이 비어 있으면 협력사 희망일을 시공일로 적는다(이미 복사한 ``sd`` 를 고친다).

    희망일은 시공을 마치면 그 날로 세지 않으므로(:data:`WISH_DAY_DROPPED_STAGES`), 적지 않으면 끝난 주문이 시공 목록 ·
    완료 탭 · 시공비 정산에서 빠진다. 주문 칸이나 제품 칸에 시공일이 하나라도 있으면 그대로 둔다.

    Returns:
        적은 날(``YYYY-MM-DD``). 적지 않았으면 빈 글.
    """
    request = _sent_request(sd) or {}
    day = clean_date(request.get("date"))
    if not day or all_construction_dates(sd):
        return ""
    if not isinstance(sd.get("schedule"), dict):
        sd["schedule"] = {}
    if not isinstance(sd["schedule"].get("construction"), dict):
        sd["schedule"]["construction"] = {}
    construction = sd["schedule"]["construction"]
    construction["date"] = day
    construction[FROM_WISH_KEY] = day
    if not str(construction.get("time") or "").strip():
        construction["time"] = clean_time(request.get("time"))
    return day


def wish_kept_after_finish(order: Any, change: dict[str, str]) -> bool:
    """시공을 마칠 때 희망일로 채운 시공일이 들어가거나 빠지기만 한 변경인가. 일정이 바뀐 것이 아니라 알리지 않는다.

    들어감은 끝난 주문의 빈 시공일에 희망일을 적은 것이고, 빠짐은 [시공 완료 취소]로 그 날이 다시 빈 것이다.
    직원이 정한 시공일을 지운 것은 표시(:data:`FROM_WISH_KEY`)가 없어 전처럼 알린다.

    Args:
        order: 시공일이 바뀐 주문.
        change: ``{"from", "to"}`` 시공일 글.
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if change["from"] and not change["to"]:
        schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
        construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
        return construction.get(FROM_WISH_KEY) == change["from"]
    if change["from"] or not change["to"] or str(order.erp_stage_code or "").upper() != "COMPLETED":
        return False
    return change["to"] == clean_date((_sent_request(sd) or {}).get("date"))


def pending_request(sd: Any, stage: str) -> dict[str, Any] | None:
    """우리가 아직 확정하지 않은 희망 시공일 묶음(없으면 None) — 목록 · 대시보드 · 출고 화면 표시용."""
    if not isinstance(sd, dict) or not request_open(sd, stage):
        return None
    return _sent_request(sd)


def wish_day_request(sd: Any, stage: str) -> dict[str, Any] | None:
    """그 날 시공 · 출고로 셀 희망 시공일 묶음(없으면 None) — 출고 화면 · 생산 날짜 · 대시보드 · 달력이 같은 날로 놓는다.

    :func:`pending_request` 와 달리 시공 단계(제작 완료 뒤 시공 전)도 센다(:data:`WISH_DAY_DROPPED_STAGES`, 답 62). 우리
    시공일이 잡히면 시공일이 이긴다(None).
    """
    if not isinstance(sd, dict) or construction_confirmed(sd) or (stage or "").upper() in WISH_DAY_DROPPED_STAGES:
        return None
    return _sent_request(sd)


def _no_build_conds() -> tuple:
    """협력사 주문 중 우리 시공일(평면 칸)이 없는 것 — 평면 칸으로 먼저 줄인다(JSONB 는 남은 건만 읽는다)."""
    return (
        Order.partner_org_id.isnot(None),
        or_(Order.erp_construction_date.is_(None), Order.erp_construction_date == ""),
    )


def _unconfirmed_conds() -> tuple:
    """확정 대기 — 우리 시공일이 없고 시공 전 단계(희망일을 고칠 수 있는 주문, 판 · 협력사 목록 글)."""
    return (
        *_no_build_conds(),
        or_(Order.erp_stage_code.is_(None), Order.erp_stage_code.notin_(REQUEST_CLOSED_STAGES)),
    )


def _wish_day_conds() -> tuple:
    """희망일로 날에 세는 주문 — 우리 시공일이 없고 시공을 마치기 전(시공 단계 포함, :func:`wish_day_request` 의 SQL)."""
    return (
        *_no_build_conds(),
        or_(Order.erp_stage_code.is_(None), Order.erp_stage_code.notin_(WISH_DAY_DROPPED_STAGES)),
    )


def _unconfirmed_partner_orders(query):
    """확정 대기 협력사 주문(삭제 · 보관 제외)."""
    return query.filter(Order.active_filter(), *_unconfirmed_conds())


def partner_request_on(dates: list[str]):
    """희망 시공일이 dates 중 하나인 시공일 없는 협력사 주문 술어 — 날짜별 시공 술어에 OR 로 붙인다.

    우리 시공 일정 행이 하나라도 있으면(품목별 시공일만 있는 경우 포함) 그 행으로 세므로 여기서 뺀다(두 번 세지 않게).
    시공 단계(제작 완료 뒤)도 센다 — 희망일 고치기는 닫혀도 그 날 나가는 주문이다(:func:`wish_day_request`, 답 62).
    """
    return and_(
        *_wish_day_conds(),
        ~Order.schedule_dates.any(OrderScheduleDate.kind == "construction"),
        _REQUEST_DATE_EXPR.in_(list(dates)),
    )


#: 희망일 칸의 SQL 식(날짜 글) — 시공 탭이 (주문, 날) 묶음에 희망일 갈래를 UNION 할 때 쓴다.
REQUEST_DATE_EXPR = _REQUEST_DATE_EXPR


def partner_request_after(after: str):
    """희망 시공일이 ``after`` 보다 뒤인 시공일 없는 협력사 주문 술어 — 시공 탭 '다음 일정' 찾기용.

    :func:`partner_request_on` 과 같은 주문 범위다. 날짜 꼴이 아닌 글이 '뒤'로 잡히지 않게 꼴을 먼저 본다.
    """
    return and_(
        *_wish_day_conds(),
        ~Order.schedule_dates.any(OrderScheduleDate.kind == "construction"),
        _REQUEST_DATE_EXPR.like("____-__-__"),
        _REQUEST_DATE_EXPR > after,
    )


def pending_request_ids_by_date(query, dates: list[str]) -> dict[int, str]:
    """희망일로 날에 세는 주문 번호 → 희망일(query 범위 안, :func:`partner_request_on`). 화면이 담당 거르기를 따로 할 때 쓴다."""
    if not dates:
        return {}
    rows = query.filter(partner_request_on(dates)).with_entities(Order.id, _REQUEST_DATE_EXPR).all()
    return {int(order_id): str(day) for order_id, day in rows if day}


def pending_request_counts(query, dates: list[str]) -> dict[str, int]:
    """날짜별 확정 대기 희망 시공 주문 수(query 가 정한 범위 안). 우리 시공 건수에 더한다.

    시공일 없는 협력사 주문이라 몇 건뿐이다 — 번호 · 날짜를 받아 여기서 센다(담당 거르기 경로와 같은 행).
    """
    counts: dict[str, int] = {}
    for day in pending_request_ids_by_date(query, dates).values():
        counts[day] = counts.get(day, 0) + 1
    return counts


def pending_request_rows(query, dates: list[str]) -> list[tuple[int, str, Any]]:
    """확정 대기 희망 시공 (주문 번호, 희망일, structured_data) — 그날 출고가를 더할 때 쓴다(사용자 결정 2026-10-29)."""
    if not dates:
        return []
    rows = (query.filter(partner_request_on(dates))
            .with_entities(Order.id, _REQUEST_DATE_EXPR, Order.structured_data).all())
    return [(int(order_id), str(day), sd) for order_id, day, sd in rows if day]


def pending_request_orders(query, dates: list[str]) -> list[tuple[Any, str]]:
    """확정 대기 희망 시공 (주문, 희망일) — 출고 화면이 그날 목록 · 자수에 넣을 때 쓴다(사용자 결정 2026-10-29).

    시공일 없는 협력사 주문이라 몇 건뿐이다 — 담당 거르기 · 품목 자수에 structured_data 가 필요해 주문째 읽는다.
    """
    if not dates:
        return []
    rows = query.filter(partner_request_on(dates)).add_columns(_REQUEST_DATE_EXPR).all()
    return [(order, str(day)) for order, day in rows if day]


def pending_request_texts(db, order_ids: set[int]) -> dict[int, str]:
    """주문 번호별 확정 대기 희망 시공일 한 줄('2026-10-30 오후'). 대상이 아니면 빠진다."""
    if not order_ids:
        return {}
    rows = _unconfirmed_partner_orders(
        db.query(Order.id, _REQUEST_DATE, _REQUEST_TIME).filter(Order.id.in_(order_ids))
    ).all()
    texts = {r.id: request_text({"date": clean_date(r.date), "time": clean_time(r.time)}) for r in rows}
    return {order_id: text for order_id, text in texts.items() if text}


def shipment_pending_requests(db, limit: int = _SHIPMENT_SCAN_LIMIT) -> list[dict[str, Any]]:
    """출고 화면 '협력사 희망 시공일 · 확정 대기' 판 — 희망일이 이른 순(날짜 없는 건 뒤).

    판(설계서 2026-11-04-shipment-partner-request-board §2.5)이 쓰는 제품 이름 · 현장 주소 · 협력사 시간 글도
    싣는다. 자수는 라우트가 붙인다(판 안 건은 이미 읽은 주문, 나머지만 따로 — :func:`pending_units`).
    """
    rows = _unconfirmed_partner_orders(
        db.query(Order.id, Order.customer_name, Order.product, Order.address,
                 PartnerOrg.name.label("partner_name"), _REQUEST_DATE, _REQUEST_TIME)
        .join(PartnerOrg, PartnerOrg.id == Order.partner_org_id)
    ).order_by(Order.id.desc()).limit(_SHIPMENT_SCAN_LIMIT).all()
    items = []
    for r in rows:
        request = {"date": clean_date(r.date), "time": clean_time(r.time)}
        text = request_text(request)
        if text:
            items.append({"id": r.id, "customer_name": r.customer_name or "", "partner_name": r.partner_name or "",
                          "date": request["date"], "time": request["time"], "text": text,
                          "product": (r.product or "").split(",")[0].strip(), "address": (r.address or "").strip()})
    items.sort(key=lambda item: (item["date"] == "", item["date"], item["id"]))
    return items[:limit]


#: 판 아래 '최근 정한 기록'이 보는 기간 · 줄 수(설계서 §2.1).
HISTORY_DAYS = 7
HISTORY_LIMIT = 50


def recent_partner_schedule_changes(db, *, days: int = HISTORY_DAYS, limit: int = HISTORY_LIMIT) -> list[dict[str, Any]]:
    """협력사 주문의 시공일이 정해지거나 바뀐 기록 — 변경 원장(``order_field_changes``) 최근 days 일, 새것 먼저.

    판에서 정한 것 · 주문 화면에서 정한 것이 같은 원장에 남는다. 시공일을 지운 줄(판 [되돌리기])은 ``after`` 가 빈
    문자열인 "되돌림" 줄로 남긴다.
    """
    since = now_utc_naive() - datetime.timedelta(days=days)
    rows = (
        db.query(OrderFieldChange.order_id, OrderFieldChange.before_value, OrderFieldChange.after_value,
                 OrderFieldChange.created_at, Order.customer_name, Order.structured_data["schedule"]["construction"]["time"].as_string().label("time"),
                 _REQUEST_DATE, User.name.label("actor_name"), User.team.label("actor_team"))
        .join(Order, Order.id == OrderFieldChange.order_id)
        .outerjoin(User, User.id == OrderFieldChange.actor_user_id)
        .filter(OrderFieldChange.path_template == "schedule.construction.date",
                OrderFieldChange.created_at >= since,
                Order.partner_org_id.isnot(None), Order.active_filter())
        .order_by(OrderFieldChange.created_at.desc(), OrderFieldChange.id.desc())
        .limit(limit).all()
    )
    out = []
    for r in rows:
        after, before = clean_date(r.after_value), clean_date(r.before_value)
        if not (after or before):
            continue
        out.append({"order_id": int(r.order_id), "customer_name": r.customer_name or "",
                    "before": before, "after": after, "hope": clean_date(r.date),
                    "time": clean_time(r.time), "at": r.created_at,
                    "actor_name": r.actor_name or "", "actor_team": r.actor_team or ""})
    return out
