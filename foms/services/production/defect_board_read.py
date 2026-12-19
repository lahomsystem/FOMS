"""생산 '불량' 탭 읽기 — 최근 14일 목록 · 오늘 알린 수 · 보는 범위(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-1 · §4-4 · §4-5, 사장님 답 130 · 134 · 138).

첫 화면 라우트(``foms/web/production/home.py``)는 :func:`defect_screen` 한 줄만 부른다(파일 500줄 래칫).

* 스위치 꺼짐 = ``{'defect_tab': None}`` · 쿼리 0 · 새 마크업 0.
* '불량' 탭 = 목록 한 번(새 표 + 주문 상태 칸 조인, ``reported_at`` 색인 범위 · 최대 300 + 1줄) — 오늘 수는 읽은 줄에서 센다(+0).
* 다른 탭 = 오늘 수 세기 한 번(+1).
* 주문 큰 JSON(``structured_data``)은 읽지 않는다 — 첫 화면 행에 있는 주문은 그 행 값으로, 없는 주문은 줄에 적어 둔 그때 값으로 그린다.
* 지운 주문: 생산 단계(컨펌 · 생산 · 시공)에서 지운 주문은 '취소' 표를 달고 남기고, 그 밖은 뺀다 — '바뀐 것' 탭이 "취소된 주문"으로
  보이는 기준(``production_change_alerts.PROD_STAGES``)과 같다(설계서 §9-2 물음 3).
* 범위: 켜진 프리랜서는 내 주문의 줄 모두 — 생산 첫 화면에 있든 없든(사장님 답 179 "탭을 넓히기"). "내 주문"은 영업 폰 목록과
  같은 연결 표 조건(:func:`~foms.services.auth.freelancer_lists.freelancer_mine_sql_filter`)을 같은 쿼리에 건다(하위 질의 — 연결 표를
  따로 읽지 않는다. 첫 화면 행이 없어도 묻는다 — 떠난 내 주문 줄이 있을 수 있어서).
  협력사 거르기(머리 메뉴)는 첫 화면 행과 같은 조건(``partner_order_clause``)을 쿼리에 건다.
* ②단계 처리 표시(§2-1-5 · §2-1-6): 줄 값에 ``resolved`` = ``{by, at_label}``(처리 전 None — 같은 쿼리의 칸, +0). [처리했어요] ·
  [처리 취소]를 그릴지는 ``can_resolve_defects`` 한 값(반장 · 관리자 + 쓰기 단추 기기 — 스위치 꺼짐이면 False). 처리 API 도 보이는 줄
  판정(:func:`visible_orders`)을 같이 쓴다 — 탭에 안 보이는 휴지통 주문 줄은 처리되지 않는다.
* ③단계 메모 · 사진(§2-1-3 · §3-5, 사장님 답 132 · 144): 줄 값에 ``memo``(글 또는 None) · ``photo`` = ``{thumb_url, view_url, download_url}``
  (없거나 첨부를 지웠으면 None). 첨부 key 는 목록 쿼리에 붙여(바깥 조인 — 사진 없는 줄도 그대로) 같은 한 번에 읽는다(+0). 작은 그림은
  목록 작은 그림 길(``/api/files/thumb/<key>``, 320px)을 48px 로, 크게 보기는 원본(``/api/files/view/<key>``) — 두 길 모두 주문 읽기 범위를 본다.
  스위치(알리기 창)와 상관없이 그린다 — 줄에 메모 · 사진이 있을 때만 생기는 마크업이라 없으면 ②와 바이트 그대로.
* ⑤단계 영업 폰 주문 목록 '불량' 표(설계서 §13, 답 175 ~ 178): 대시보드 라우트(``foms/web/orders/dashboard.py``)의 큐 · 더 보기 ·
  그날 현장이 :func:`mark_open_defects` 한 줄만 부른다. 기간은 탭과 같은 :func:`window_start_utc` 하나.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import and_, func, or_

from models import Order, OrderAttachment, ProductionDefect
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import to_utc_naive
from foms.services.files.list_thumb import list_thumb_url
from foms.services.production.defect_board import DEFECTS_TAB, LIST_CAP, REASON_KEYS, WINDOW_DAYS, board_on, can_resolve, tag_on
from foms.services.production.factory_constants import DEFAULT_FACTORY, factory_label
from foms.services.production.lang import EN, KO, t
from foms.services.production.lang_tabs import localize_tab_row
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.part_access import user_factory
from foms.services.production_change_alerts import PROD_STAGES
from foms.services.production_home_changes import ack_when_label

_KST = datetime.timedelta(hours=9)
_WEEKDAYS = "월화수목금토일"
_NTH = {2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉", 10: "열"}
#: 원본 보기 · 받기 길(``foms.api.files.routes`` 의 ``/api/files/view`` · ``/download`` — 서비스 층은 api 를 부르지 않아 모양만 둔다).
_VIEW_PREFIX = "/api/files/view/"
_DOWNLOAD_PREFIX = "/api/files/download/"


def kst_day_start_utc(day: datetime.date) -> datetime.datetime:
    """한국 시각 그날 0시 → UTC naive(새 표 ``reported_at`` 과 견줄 값)."""
    return to_utc_naive(datetime.datetime.combine(day, datetime.time(0, 0)), assume_utc_if_naive=False)


def window_start_utc(today: datetime.date) -> datetime.datetime:
    """'불량' 탭이 보이는 기간(답 138 "14일")의 첫 시각 — 한국 시각 오늘 0시에서 13일 전 0시, UTC naive.

    탭 목록(:func:`board`)과 영업 폰 목록 '불량' 표(:func:`mark_open_defects`, 답 176)가 이 하나를 같이 쓴다 — 표를 보고 탭에 가면
    늘 그 줄이 있게.
    """
    return kst_day_start_utc(today - datetime.timedelta(days=WINDOW_DAYS - 1))


def visible_orders() -> Any:
    """보이는 주문 — 살아 있거나, 생산 단계에서 지운 주문('취소'). 목록 · 오늘 수 · 처리 API(②)가 같은 조건을 쓴다."""
    return or_(Order.not_deleted_filter(), Order.erp_stage_code.in_(sorted(PROD_STAGES)))


def _scoped_query(query: Any, viewer: Any, mine_only: bool, partner_org: str) -> Any:
    """범위를 건 쿼리(목록 · 오늘 수가 같이 쓴다) — 켜진 프리랜서는 연결 표의 내 주문만(첫 화면 행에 있든 없든, 답 179),
    협력사 거르기는 첫 화면 행과 같은 조건. 쿼리에 붙는 조건일 뿐 따로 읽지 않는다."""
    if mine_only:
        query = query.filter(*freelancer_mine_sql_filter(viewer))  # 영업 폰 목록 · 생산 첫 화면 행과 같은 '내 주문' 조건
    return query.filter(partner_order_clause(partner_org)) if partner_org else query


def today_count(db: Any, today: datetime.date, *, viewer: Any, mine_only: bool, partner_org: str) -> int:
    """오늘(한국 시각 0시부터) 알린 수 — 처리한 것도 센다(답 134 "오늘 알린 수"). 쿼리 1.

    Args:
        db: DB 세션.
        today: 한국 시각 오늘.
        viewer: 보는 사람(켜진 프리랜서면 이 사람의 연결 표로 거른다).
        mine_only: 켜진 프리랜서인지.
        partner_org: 협력사 거르기 값('' = 모두).

    Returns:
        보이는 줄 가운데 오늘 알린 수('불량' 탭 목록과 같은 범위).
    """
    query = (db.query(func.count(ProductionDefect.id)).join(Order, Order.id == ProductionDefect.order_id)
             .filter(ProductionDefect.reported_at >= kst_day_start_utc(today), visible_orders()))
    return int(_scoped_query(query, viewer, mine_only, partner_org).scalar() or 0)


def _day_label(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """날짜 묶음 머리 — '오늘 12월 1일 (화)' · '어제 11월 30일 (월)' · '11월 27일 (금)'(날짜 탭 장 머리와 같은 꼴). 영어는 숫자 꼴을
    날짜 화면과 같은 'Today 12/1 (Tue)'로(사장님 답 256 — 요일 · 날 말만 영어)."""
    if lang == EN:
        base = f"{day.month}/{day.day} ({t(_WEEKDAYS[day.weekday()], EN)})"
        word = '오늘' if day == today else ('어제' if day == today - datetime.timedelta(days=1) else '')
        return f"{t(word, EN)} {base}" if word else base
    base = f"{day.month}월 {day.day}일 ({_WEEKDAYS[day.weekday()]})"
    if day == today:
        return f"오늘 {base}"
    return f"어제 {base}" if day == today - datetime.timedelta(days=1) else base


def _nth_label(n: int, lang: str = KO) -> str:
    """같은 주문 몇 번째 — 둘째부터 '이 주문 두 번째'(열 넘으면 숫자). 영어는 '2nd for this order'."""
    if n < 2:
        return ""
    if lang == EN:
        tail = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return t("이 주문 {n}번째", EN, n=f"{n}{tail}")
    word = _NTH.get(n)
    return f"이 주문 {word} 번째" if word else f"이 주문 {n}번째"


def resolved_view(defect: ProductionDefect) -> Optional[dict[str, Any]]:
    """처리 표시 → ``{by, at_label}``(처리 전 None) — 줄 · 처리 API 응답이 같은 글을 쓴다("박반장" · "12/1 16:20", 한국 시각)."""
    if defect.resolved_at is None:
        return None
    return {"by": defect.resolved_by_name or "", "at_label": ack_when_label(defect.resolved_at)}


def photo_view(key: Optional[str]) -> Optional[dict[str, str]]:
    """불량 사진 첨부 key → ``{thumb_url, view_url, download_url}``(없으면 None). 작은 그림을 못 만드는 key 면 원본을 작은 그림 자리에."""
    if not key:
        return None
    view = _VIEW_PREFIX + key
    return {"thumb_url": list_thumb_url(key) or view, "view_url": view, "download_url": _DOWNLOAD_PREFIX + key}


def _line(defect: ProductionDefect, deleted: bool, row: Optional[dict[str, Any]], viewer: int, scene: bool,
          photo_key: Optional[str]) -> dict[str, Any]:
    """한 줄 값(설계서 §11 약속 4 — ③ 메모 · 사진 포함)."""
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
    """'불량' 탭 — 최근 14일 줄을 날짜 묶음(새 날 위 · 묶음 안도 새것 위)으로. 쿼리 1.

    Args:
        db: DB 세션.
        rows: 첫 화면 행(이 주문들은 행의 지금 값으로, 없는 주문은 줄에 적어 둔 그때 값으로 그린다).
        today: 한국 시각 오늘.
        viewer: 보는 사람(공장 표 — 2공장 그림이 켜진 화면에서 내 공장과 다른 줄에만 · 켜진 프리랜서면 연결 표 범위).
        scene: 2공장 그림이 켜졌는지.
        mine_only: 켜진 프리랜서인지.
        partner_org: 협력사 거르기 값.

    Returns:
        ``{groups: [{label, is_today, lines}], total, today, days, capped, has_photo}``.
    """
    since = window_start_utc(today)
    photo = and_(OrderAttachment.id == ProductionDefect.attachment_id, OrderAttachment.deleted_at.is_(None))  # 지운 첨부 = 사진 없음
    query = (db.query(ProductionDefect, Order.status, Order.deleted_at, OrderAttachment.storage_key)
             .join(Order, Order.id == ProductionDefect.order_id).outerjoin(OrderAttachment, photo)
             .filter(ProductionDefect.reported_at >= since, visible_orders()))
    query = _scoped_query(query, viewer, mine_only, partner_org)  # 범위는 상한 전에(상한 뒤 거르면 내 줄이 남의 줄에 밀린다)
    found = query.order_by(ProductionDefect.reported_at.desc(), ProductionDefect.id.desc()).limit(LIST_CAP + 1).all()
    capped = len(found) > LIST_CAP
    by_id = {int(r["id"]): r for r in rows}
    mine = user_factory(viewer) or DEFAULT_FACTORY
    lines = [_line(d, status == "DELETED" or deleted_at is not None, by_id.get(int(d.order_id)), mine, scene, key)
             for d, status, deleted_at, key in found[:LIST_CAP]]
    seen: dict[int, int] = {}
    for line in reversed(lines):  # 같은 주문 몇 번째 — 오래된 것부터 센다(목록 기간 안)
        seen[line["order_id"]] = seen.get(line["order_id"], 0) + 1
        line["nth_label"] = _nth_label(seen[line["order_id"]], lang)
    groups: list[dict[str, Any]] = []
    for line in lines:
        if not groups or groups[-1]["day"] != line["day"]:
            groups.append({"day": line["day"], "label": _day_label(line["day"], today, lang), "is_today": line["day"] == today,
                           "lines": []})
        groups[-1]["lines"].append(line)
    if lang == EN:  # 영어 계정 — 줄의 첫 화면 행은 영어 사본 · 알린 사람 역할 글만 영어(사유 · 이름 · 메모 그대로, 설계서 2026-12-03 §2-2)
        _localize_lines(lines, today)
    today_n = sum(len(g["lines"]) for g in groups if g["is_today"])
    return {"groups": groups, "total": len(lines), "today": today_n, "days": WINDOW_DAYS, "capped": capped,
            "has_photo": any(line["photo"] for line in lines)}


def _localize_lines(lines: list[dict[str, Any]], today: datetime.date) -> None:
    """영어 줄 — 첫 화면 행(시공일 표 · 품목 없음)은 영어 사본(같은 주문은 한 사본), 역할 글('반장' · '재단 · 엣지' · '생산팀')은 낱말마다 영어."""
    copies: dict[int, dict[str, Any]] = {}
    for line in lines:
        if line["row"] is not None:
            oid = int(line["order_id"])
            line["row"] = copies.get(oid) or copies.setdefault(oid, localize_tab_row(line["row"], today))
        line["by_label"] = " · ".join(t(part, EN) for part in line["by_label"].split(" · ")) if line["by_label"] else ""


def mark_open_defects(db: Any, rows: list[dict[str, Any]], today: datetime.date) -> None:
    """영업 폰 주문 목록 '불량' 표(설계서 §13-3-2 · §13-3-3, 답 175 ~ 178) — 처리 전 불량이 있는 줄에 ``has_open_defect = True``.

    처리 전(``resolved_at`` 없음)이고 '불량' 탭 기간 안(:func:`window_start_utc`, 답 176 "최근 14일 안 · 처리 전만")에 알린 불량이
    하나라도 있는 주문의 줄에만 키를 넣는다. 그린 주문 번호로 새 표를 한 번 묻는다(줄 수와 상관없이 쿼리 1 — 주문 표 · 큰 JSON 은
    안 읽는다). 스위치(:func:`~foms.services.production.defect_board.tag_on`)가 꺼졌거나 번호가 비면 쿼리 0 · 줄을 건드리지 않는다
    (키가 없으니 마크업 0 — 화면 바이트 그대로).

    Args:
        db: DB 세션.
        rows: 화면에 그릴 줄 dict 목록(``id`` = 주문 번호). 그 자리에서 고친다.
        today: 한국 시각 오늘(``get_today_kst``).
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
    """첫 화면 템플릿 값 ``defect_tab`` — 스위치 꺼짐 None(쿼리 0), '불량' 탭이면 ``{today, view}``, 다른 탭이면 ``{today, view: None}``.

    ``can_resolve_defects``(②) = '불량' 탭 + 반장 · 관리자(:func:`~foms.services.production.defect_board.can_resolve`) + 쓰기 단추를 그리는
    기기(``can_act`` — 태블릿 · 폰, PC 는 [고치기] 켬). 참이면 목록 값 ``view.me``(누른 사람 이름 — 화면이 다시 읽지 않고 바로 그린다).

    Args:
        db: DB 세션.
        user: 보는 사람.
        tab: 그릴 탭(``resolve_home_tab`` 뒤 — 스위치가 꺼져 있으면 '불량' 탭은 이미 날짜로 돌아왔다).
        rows: 첫 화면 행.
        today: 한국 시각 오늘.
        scene: 2공장 그림이 켜졌는지.
        partner_org: 협력사 거르기 값.
        can_act: 쓰기 단추를 그리는 화면인지(``production_screen_flags`` 의 ``can_act``).
        lang: 화면 언어(영어면 날 묶음 머리 · 몇 번째 · 역할 글 · 첫 화면 행 글이 영어, 설계서 2026-12-03).
        focus_order: 주소 ``order=`` — 불량 알림이 짚은 주문. 그 주문의 줄 모두에 ``is-focus`` 를 달아 준다(``view['focus_order']``).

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


__all__ = ["board", "defect_screen", "kst_day_start_utc", "mark_open_defects", "photo_view", "resolved_view", "today_count",
           "visible_orders", "window_start_utc"]
