"""'불량' 탭 목록과 오늘 알린 수, 영업 폰 주문 목록의 '불량' 표를 읽는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import and_, func, or_

from foms.areas.production_base.queries.defect_board_read import (
    _scoped_query,
    kst_day_start_utc,
    window_start_utc,
)
from foms.areas.production_base.schemas.defect_board import WINDOW_DAYS
from foms.areas.production_base.service.defect_board import (
    DEFECTS_TAB,
    LIST_CAP,
    REASON_KEYS,
    board_on,
    can_resolve,
    tag_on,
)
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    factory_label,
)
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.lang import EN, KO, t
from foms.areas.production_base.service.lang_tabs import localize_tab_row
from foms.areas.production_base.service.part_access import user_factory
from foms.areas.production_base.service.production_change_alerts import PROD_STAGES
from foms.areas.production_base.service.production_home_changes import ack_when_label
from foms.services.files.list_thumb import list_thumb_url
from models import Order, OrderAttachment, ProductionDefect

_KST = datetime.timedelta(hours=9)
_WEEKDAYS = "월화수목금토일"
_NTH = {2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열"}

#: 원본 보기 · 받기 주소의 앞부분. 서비스는 주소 쪽 코드를 부르지 않으므로 글자로 둔다.
_VIEW_PREFIX = "/api/files/view/"
_DOWNLOAD_PREFIX = "/api/files/download/"


def visible_orders() -> Any:
    """목록에 보이는 주문 조건 — 살아 있거나, 생산 단계에서 지운 주문('취소'). 목록 · 오늘 수 · 처리가 같은 조건을 쓴다."""
    return or_(Order.not_deleted_filter(), Order.erp_stage_code.in_(sorted(PROD_STAGES)))


def today_count(db: Any, today: datetime.date, *, viewer: Any, mine_only: bool, partner_org: str) -> int:
    """오늘(한국 시각 0시부터) 알린 불량 수. 처리한 것도 세고, 범위는 '불량' 탭 목록과 같다."""
    query = (db.query(func.count(ProductionDefect.id)).join(Order, Order.id == ProductionDefect.order_id)
             .filter(ProductionDefect.reported_at >= kst_day_start_utc(today), visible_orders()))
    return int(_scoped_query(query, viewer, mine_only, partner_org).scalar() or 0)


def _day_label(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """날짜 묶음 머리 — '오늘 12월 1일 (화)' · '어제 11월 30일 (월)' · '11월 27일 (금)'. 영어는 'Today 12/1 (Tue)'."""
    if lang == EN:
        base = f"{day.month}/{day.day} ({t(_WEEKDAYS[day.weekday()], EN)})"
        word = '오늘' if day == today else ('어제' if day == today - datetime.timedelta(days=1) else '')
        return f"{t(word, EN)} {base}" if word else base
    base = f"{day.month}월 {day.day}일 ({_WEEKDAYS[day.weekday()]})"
    if day == today:
        return f"오늘 {base}"
    return f"어제 {base}" if day == today - datetime.timedelta(days=1) else base


def _nth_label(n: int, lang: str = KO) -> str:
    """같은 주문의 몇 번째 불량인지 — 둘째부터 '이 주문 두 번째'(열이 넘으면 숫자). 영어는 '2nd for this order'."""
    if n < 2:
        return ""
    if lang == EN:
        tail = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return t("이 주문 {n}번째", EN, n=f"{n}{tail}")
    word = _NTH.get(n)
    return f"이 주문 {word} 번째" if word else f"이 주문 {n}번째"


def resolved_view(defect: ProductionDefect) -> Optional[dict[str, Any]]:
    """처리한 사람과 때 ``{by, at_label}``("김철수" · "12/1 16:20", 한국 시각). 처리 전이면 None."""
    if defect.resolved_at is None:
        return None
    return {"by": defect.resolved_by_name or "", "at_label": ack_when_label(defect.resolved_at)}


def photo_view(key: Optional[str]) -> Optional[dict[str, str]]:
    """불량 사진의 ``{thumb_url, view_url, download_url}``(없으면 None). 작은 그림이 없으면 원본을 대신 쓴다."""
    if not key:
        return None
    view = _VIEW_PREFIX + key
    return {"thumb_url": list_thumb_url(key) or view, "view_url": view, "download_url": _DOWNLOAD_PREFIX + key}


def _line(defect: ProductionDefect, deleted: bool, row: Optional[dict[str, Any]], viewer: int, scene: bool,
          photo_key: Optional[str]) -> dict[str, Any]:
    """목록 한 줄의 값(메모 · 사진 포함)."""
    at = defect.reported_at + _KST
    chip = factory_label(defect.factory) if scene and defect.factory and defect.factory != viewer else None
    return {"id": defect.id, "order_id": defect.order_id, "reason": defect.reason, "rk": REASON_KEYS.get(defect.reason, "etc"),
            "row": None if deleted else row, "cancelled": deleted,
            "customer_name": defect.customer_name or "-", "product_label": defect.product_label or "",
            "by_label": defect.reported_by_label or "", "by_name": defect.reported_by_name or "",
            "time": f"{at:%H:%M}", "day": at.date(), "factory_chip": chip, "nth_label": "", "resolved": resolved_view(defect),
            "memo": defect.memo or None, "photo": photo_view(photo_key)}


def board(db: Any, rows: list[dict[str, Any]], today: datetime.date, *, viewer: Any, scene: bool, mine_only: bool,
          partner_org: str, lang: str = KO) -> dict[str, Any]:
    """'불량' 탭의 최근 14일 목록을 날짜로 묶는다. 새 날과 새 줄이 위로 온다.

    첫 화면 행(``rows``)에 있는 주문은 지금 값으로, 없는 주문은 알릴 때 적어 둔 값으로 그린다.
    공장 표는 두 공장을 함께 보는 화면(``scene``)에서 보는 사람과 다른 공장 줄에만 붙인다.

    Returns:
        ``{groups: [{label, is_today, lines}], total, today, days, capped, has_photo}``.
    """
    since = window_start_utc(today)
    # 지운 첨부는 사진이 없는 것으로 본다
    photo = and_(OrderAttachment.id == ProductionDefect.attachment_id, OrderAttachment.deleted_at.is_(None))
    query = (db.query(ProductionDefect, Order.status, Order.deleted_at, OrderAttachment.storage_key)
             .join(Order, Order.id == ProductionDefect.order_id).outerjoin(OrderAttachment, photo)
             .filter(ProductionDefect.reported_at >= since, visible_orders()))
    query = _scoped_query(query, viewer, mine_only, partner_org)  # 한도를 걸기 전에 거른다. 뒤에 거르면 내 줄이 남의 줄에 밀려 빠진다
    found = query.order_by(ProductionDefect.reported_at.desc(), ProductionDefect.id.desc()).limit(LIST_CAP + 1).all()
    capped = len(found) > LIST_CAP
    by_id = {int(r["id"]): r for r in rows}
    mine = user_factory(viewer) or DEFAULT_FACTORY
    lines = [_line(d, status == "DELETED" or deleted_at is not None, by_id.get(int(d.order_id)), mine, scene, key)
             for d, status, deleted_at, key in found[:LIST_CAP]]
    seen: dict[int, int] = {}
    for line in reversed(lines):  # 같은 주문의 몇 번째인지는 오래된 것부터 센다
        seen[line["order_id"]] = seen.get(line["order_id"], 0) + 1
        line["nth_label"] = _nth_label(seen[line["order_id"]], lang)
    groups: list[dict[str, Any]] = []
    for line in lines:
        if not groups or groups[-1]["day"] != line["day"]:
            groups.append({"day": line["day"], "label": _day_label(line["day"], today, lang), "is_today": line["day"] == today,
                           "lines": []})
        groups[-1]["lines"].append(line)
    if lang == EN:  # 우리가 정한 글만 영어로 바꾸고 사유 · 이름 · 메모는 그대로 둔다
        _localize_lines(lines, today)
    today_n = sum(len(g["lines"]) for g in groups if g["is_today"])
    return {"groups": groups, "total": len(lines), "today": today_n, "days": WINDOW_DAYS, "capped": capped,
            "has_photo": any(line["photo"] for line in lines)}


def _localize_lines(lines: list[dict[str, Any]], today: datetime.date) -> None:
    """줄의 첫 화면 행과 역할 글을 영어로 바꾼다. 같은 주문은 사본 하나를 함께 쓴다."""
    copies: dict[int, dict[str, Any]] = {}
    for line in lines:
        if line["row"] is not None:
            oid = int(line["order_id"])
            line["row"] = copies.get(oid) or copies.setdefault(oid, localize_tab_row(line["row"], today))
        line["by_label"] = " · ".join(t(part, EN) for part in line["by_label"].split(" · ")) if line["by_label"] else ""


def mark_open_defects(db: Any, rows: list[dict[str, Any]], today: datetime.date) -> None:
    """영업 폰 주문 목록에서 처리 전 불량이 있는 줄에 ``has_open_defect = True`` 를 단다.

    '불량' 탭 기간(:func:`window_start_utc`) 안에 알린 불량만 본다. 줄 수와 상관없이 쿼리는 한 번이다.
    기능이 꺼졌거나 줄이 없으면 묻지 않는다.
    """
    if not rows or not tag_on():
        return
    ids = sorted({int(r["id"]) for r in rows if r.get("id")})
    if not ids:
        return
    query = db.query(ProductionDefect.order_id).filter(
        ProductionDefect.order_id.in_(ids),  # perf-ok: 그린 주문 번호 IN(큐 최대 51 · 그날 현장 최대 100) · ix_production_defects_order_id
        ProductionDefect.resolved_at.is_(None),
        ProductionDefect.reported_at >= window_start_utc(today),
    )
    found = {int(oid) for (oid,) in query.distinct().all()}
    for row in rows:
        if row.get("id") and int(row["id"]) in found:
            row["has_open_defect"] = True


def defect_screen(db: Any, user: Any, tab: str, rows: list[dict[str, Any]], today: datetime.date, *, scene: bool,
                  partner_org: str, can_act: bool = False, lang: str = KO,
                  focus_order: int | None = None) -> dict[str, Any]:
    """첫 화면 템플릿에 넘길 '불량' 값. 스위치가 꺼지면 ``defect_tab`` 이 None, 다른 탭이면 그 안의 ``view`` 가 None 이다.

    ``can_resolve_defects`` 는 '불량' 탭에서 처리 단추를 그릴지다. 반장 · 관리자이고 쓰기 단추를 그리는 기기(``can_act``)일 때만 참이다.
    ``focus_order`` 는 불량 알림이 짚은 주문으로, 그 주문의 줄에 ``is-focus`` 를 단다.

    Returns:
        ``{'defect_tab': None | {'today': int, 'view': dict | None}, 'can_resolve_defects': bool}``.
    """
    if not board_on():
        return {"defect_tab": None, "can_resolve_defects": False}
    mine_only = production_home_mine_only(user)
    if tab == DEFECTS_TAB:
        view = board(db, rows, today, viewer=user, scene=scene, mine_only=mine_only, partner_org=partner_org, lang=lang)
        resolve = bool(can_act and can_resolve(user))
        view["me"] = (getattr(user, "name", None) or "") if resolve else ""
        view["focus_order"] = int(focus_order) if focus_order else None
        return {"defect_tab": {"today": view["today"], "view": view}, "can_resolve_defects": resolve}
    return {"defect_tab": {"today": today_count(db, today, viewer=user, mine_only=mine_only, partner_org=partner_org),
                           "view": None},
            "can_resolve_defects": False}
