"""태블릿 가로 시공 탭 첫 화면 읽기 모델 — 날짜 버튼 수 · 고른 날 + 미리 볼 날의 시공자 묶음.

설계서 ``docs/specs/2026-11-09-tablet-production-ui_SPEC.md`` §13.4 (D41 · D42). 읽기만 한다(쓰기 없음).

쿼리는 둘뿐이다.

* **A — 날짜별 집 수**: ``order_schedule_dates``(kind='construction' · 'as_visit', 재시공 스위치가 켜지면 'remake_visit' 도) 의 (주문, 날짜) 묶음을 주문과 이어
  날짜마다 ``COUNT(DISTINCT order_id)``. 줄(JSONB)을 싣지 않고 색인 ``(kind, date, order_id)`` 로 센다.
  모아 세기라 캡이 없다 — 지금 시공 목록의 "최신 접수 50건" 안에서만 고르던 결함 꼴이 없다.
* **B — 고른 날 + 미리 볼 날의 줄**: 같은 조건으로 주문 전부(구조 자료 포함)를 날짜 · 번호 순으로,
  합쳐 ``DAY_ROWS_CAP`` 까지. 숨은 수는 A 의 수에서 뺀 값이라 조용히 잘리지 않는다.

희망일 갈래: 우리 시공일 줄이 없는 협력사 주문은 ``partner_intake.requested_construction.date`` 날에 같이 든다(출고 탭과
같은 ``partner_request_on`` — 시공일이 생기면 시공일이 이긴다). 줄에 ``is_wish`` 가 붙고 시간은 협력사 희망 시간이다.

범위(두 쿼리 공통): 지움 · 초안 뺌, ERP 주문, 협력사 칸, 단계는 거르지 않는다(시공일이 잡혔으면 접수 · 실측 · 도면 · 고객컨펌 ·
생산 · 시공 · 완료 모두 든다 — 생산 전 집은 줄에 ``도면 대기``, 생산 집은 ``생산중``), AS 상태 집은 줄 종류 짝(``schedule_row_kind``)으로만 든다, mine 이면 ``build_mine_sql_filter``(시공팀 · 켜진
프리랜서 — 지금 시공 목록과 같은 SQL), 시공자를 고르면 ``shipment.construction_workers`` 이름 조건.
60일 창(``dashboard_active_filter``)은 쓰지 않는다(앞날 집이 창 밖으로 밀리지 않게).

묶음 · 색은 출고 탭과 같은 ``build_tablet_day_sheet`` 를 날마다 따로 부른다. 줄 객체는 ORM 주문을
감싼 ``_DayRow`` 라 그날 품목(``shipment_visible_items``)을 ORM 객체에 붙이지 않는다.
"""
from __future__ import annotations

import datetime
import re
from typing import Any, Iterable

from sqlalchemy import case, distinct, exists, func, literal, literal_column, or_, select, union_all
from sqlalchemy.orm import aliased

from foms.services.common.business_calendar import get_holidays_kr
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.construction.day_absent import drop_absent_days
from foms.services.construction_read_model import CONSTRUCTION_ACTIVE_STAGE_CODES
from foms.services.construction.split_lists import attach_first_split
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_permissions import (
    _current_dialect_name,
    _json_string_token_condition,
    build_mine_sql_filter,
    mine_membership_clause,
)
from foms.services.erp_shipment_settings import load_erp_shipment_settings, normalize_erp_shipment_workers
from foms.services.erp_template_filters import strip_product_w_filter
from foms.services.construction_dashboard_display import MEASURE_WAIT_LABEL, WAIT_LABELS  # noqa: F401
from foms.services.construction.tablet_first_cells import (  # noqa: F401 — 옛 이름 그대로 다시 내보낸다(밖에서 import · patch)
    CONFIRM_STAGE_CODES,
    DRAWING_WAIT_LABEL,
    PRODUCTION_STAGE_CODES,
    _district_split,
    _drawing_fields,
    _packing_fields,
    _ship_cell,
    _stage_label,
    _time_fields,
    production_note,
    production_progress,
)
from foms.services.order_hold.work import work_hold
from foms.services.partners.schedule_request import REQUEST_DATE_EXPR, partner_request_on
from foms.services.orders.as_late_day import split_late_as_days
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.orders.item_construction_view import done_item_uids
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.orders.schedule_row_kind import kind_pair_case, row_as_visit_too
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment.load_line import load_split_by_item
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from foms.services.shipment_dashboard_helpers import (
    _normalize_worker_name,
    visible_items_for_dates,
    visible_spec_units,
)
from models import Order, OrderScheduleDate

STRIP_DAYS = 14
DAY_ROWS_CAP = 200
_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: 쿼리 A 와 한 문장(UNION ALL)으로 센 날짜 미정 집 수의 열쇠(날짜 자리에 들어가는 표식 — 날짜가 아니다, D43 a51).
UNDATED_KEY = "undated"
#: 첫 화면에 드는 일정 종류(D43 a52): 시공일(construction) + AS 방문일(as_visit).
_KINDS = ("construction", "as_visit")
#: 재시공 스위치가 켜졌을 때만 더하는 재방문 일정 종류 — 그날 시공 줄로 든다(설계서 2026-12-16-remake-one-item §5).
REMAKE_KIND = "remake_visit"


def schedule_kinds() -> tuple[str, ...]:
    """지금 읽을 일정 종류 — 스위치가 꺼지면 ``_KINDS`` 그대로(쿼리 모양이 예전과 같다)."""
    return _KINDS + (REMAKE_KIND,) if remake_enabled() else _KINDS


#: (주문, 날짜) 묶음 안에서 상태만 보는 주문 별칭 · 짝 조건 — 한 번만 만든다. 요청마다 ``aliased(Order)`` 를 새로 만들면
#: 별칭 열 적응(``corresponding_column``)을 매번 다시 해 식 만들기만 쿼리당 약 1ms 였다(로컬 실측).
#: 종류 짝 = AS 방문일은 AS 상태만, 시공일은 AS 아님 또는 본 흐름 열림(CASE 한 식 — 정본 ``schedule_row_kind``).
_PAIR_ORDER = aliased(Order)
_PAIR_JOIN = _PAIR_ORDER.id == OrderScheduleDate.order_id
_PAIR_KIND = kind_pair_case(OrderScheduleDate.kind, _PAIR_ORDER)
_PAIR_KIND_REMAKE = kind_pair_case(OrderScheduleDate.kind, _PAIR_ORDER, remake=True)  # 스위치 켜짐 — 재방문 갈래 하나 더
_ONE, _ZERO = literal_column("1"), literal_column("0")


def _day_pairs(days: list[str], *, with_kinds: bool = False) -> Any:
    """그 날들의 (주문, 날짜) 묶음 — 일정 줄을 주문 번호로만 이어 종류 짝을 보고 겹침을 없앤다(주문 조건은 바깥에서).

    쿼리 A · B 가 같은 꼴을 쓴다: 작은 묶음(색인 ``(kind, date, order_id)`` + 주문 번호 색인)을 먼저 만들고 바깥에서
    주문 조건(``scope_conditions``)을 건다 — 계획기가 주문 표 전체 훑기를 고르지 않는다.
    ``with_kinds``(쿼리 B)면 그 (주문, 날짜)에 짝이 맞은 시공 줄 · AS 방문 줄이 있는지도 싣는다(줄 종류의 근거).
    """
    remake = remake_enabled()
    cols = [OrderScheduleDate.order_id.label("oid"), OrderScheduleDate.date.label("day")]
    if with_kinds:
        # 1 · 0 은 글자 그대로 싣는다(바인딩 값으로 두면 CASE 두 갈래가 모두 매개변수라 PG 가 형을 못 정할 수 있다).
        # 재방문 줄(스위치 켜짐)은 그날 시공 줄로 센다 — 처음 시공일과 다른 재방문 날에도 시공 줄로 뜬다.
        cons_kind = OrderScheduleDate.kind.in_(("construction", REMAKE_KIND)) if remake else OrderScheduleDate.kind == "construction"
        cols += [func.max(case((cond, _ONE), else_=_ZERO)).label(label)
                 for cond, label in ((cons_kind, "has_cons"), (OrderScheduleDate.kind == "as_visit", "has_as"))]
        cols.append(_ZERO.label("is_wish"))
    stmt = select(*cols).join(_PAIR_ORDER, _PAIR_JOIN).where(
        OrderScheduleDate.kind.in_(schedule_kinds()), OrderScheduleDate.date.in_(days),
        _PAIR_KIND_REMAKE if remake else _PAIR_KIND)
    stmt = stmt.group_by(OrderScheduleDate.order_id, OrderScheduleDate.date) if with_kinds else stmt.distinct()
    # 협력사 희망일 갈래(출고 탭과 같은 판정 ``partner_request_on``): 우리 시공일 줄이 없는 협력사 주문을 희망일 그 날에 넣는다.
    # 시공 줄이 하나라도 생기면 이 갈래에서 빠지므로 두 갈래가 겹치지 않는다(시공일이 이긴다). 줄 종류는 시공 줄 · 희망 표식 1.
    wish_cols = [Order.id.label("oid"), REQUEST_DATE_EXPR.label("day")]
    if with_kinds:
        wish_cols += [_ONE.label("has_cons"), _ZERO.label("has_as"), _ONE.label("is_wish")]
    wish = select(*wish_cols).where(partner_request_on(days))
    return union_all(stmt, wish).subquery()


class _DayRow:
    """그날 하나의 줄 — ORM 주문을 감싸 그날 품목 · 줄 종류를 따로 든다(ORM 객체에 속성을 붙이지 않는다)."""

    __slots__ = ("order", "day", "shipment_visible_items", "schedule_row_is_as", "schedule_as_visit_too", "schedule_row_day",
                 "is_wish", "has_cons")

    def __init__(self, order: Any, day: str, *, has_cons: bool = True, has_as: bool = False, is_wish: bool = False) -> None:
        self.order = order
        self.is_wish = bool(is_wish)  # 협력사 희망일로 든 줄(우리 시공일 아직 없음) — 시간 글 · '희망' 배지가 다르다
        self.day = self.schedule_row_day = day  # 본 시공자 이름도 그날로 고른다(schedule_row_kind.ROW_DAY_ATTR)
        self.shipment_visible_items = visible_items_for_dates(order, target_date=day)
        # 짝이 맞은 시공 줄이 있으면 시공 줄(같은 날 AS 방문 줄도 있으면 "AS 방문도"), AS 방문 줄만이면 AS 줄.
        # 시공을 마친 뒤 AS 로 다시 가는 날(접수보다 뒤인 시공일)은 폰 시공 탭처럼 AS 줄이다(사장님 2026-12-23).
        self.has_cons = bool(has_cons)
        as_again = has_cons and not is_wish and not split_late_as_days(order, {day}, ())[0]
        self.schedule_row_is_as = bool(as_again or not has_cons)
        self.schedule_as_visit_too = bool(has_cons and has_as and not as_again)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.order, name)


def parse_day(value: Any) -> str | None:
    """``YYYY-MM-DD`` 이고 실제 날짜면 그대로, 아니면 None."""
    text = str(value or "").strip()
    if not _DATE_RE.match(text):
        return None
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return None
    return text


def strip_dates(today: datetime.date) -> list[str]:
    """오늘부터 ``STRIP_DAYS`` 일."""
    return [(today + datetime.timedelta(days=i)).isoformat() for i in range(STRIP_DAYS)]


def scope_conditions(*, user: Any, mine_only: bool, partner_org: str, worker: str) -> list[Any]:
    """쿼리 A · B 가 함께 쓰는 주문 조건 목록(전부 AND).

    단계는 거르지 않는다 — 출고팀이 시공일을 잡았으면(일정 줄 또는 협력사 희망일) 접수 · 실측 · 도면 · 고객컨펌 ·
    생산 · 시공 · 완료 어느 단계든 그 날에 든다(사장님 2026-12-17). 생산에 아직 안 넘어간 집은 줄에 "도면 대기"로 보인다.
    어느 날 무슨 줄로 드는지는 일정 줄 종류 짝(AS 방문일은 늘, 시공일은 본 흐름이 열렸을 때만)이 정한다.

    Args:
        user: 로그인 사용자(mine 판정용 — 이 함수 안에서만 속성을 읽는다).
        mine_only: 시공팀 · 켜진 프리랜서 · ``?mine=1`` 이면 True(라우트가 정한다).
        partner_org: ``partner_filter_value`` 결과('' = 전부).
        worker: 고른 시공자 이름('' = 전체).
    """
    conds: list[Any] = [
        Order.active_filter(),
        Order.is_erp_order.is_(True),
        partner_order_clause(partner_org),
    ]
    if mine_only:
        mine = build_mine_sql_filter(user) if user is not None else []
        clause = mine_membership_clause(mine, scope_conds=list(conds)) if mine else None
        conds.append(clause if clause is not None else Order.id == -1)
    name = str(worker or "").strip()
    if name:
        dialect = _current_dialect_name()
        # 지금 시공자 칸 또는 본 시공자 칸(AS 접수가 앞 칸을 비워도 본 시공 기사로 고른다 — 설계서 2026-12-15 §2.2).
        conds.append(or_(
            _json_string_token_condition(Order.structured_data["shipment"]["construction_workers"], name, dialect_name=dialect),
            _json_string_token_condition(Order.structured_data["shipment"][MAIN_INSTALLERS_KEY], name, dialect_name=dialect),
        ))
    return conds


def undated_conditions(conds: list[Any]) -> list[Any]:
    """날짜 미정 집(D43 a51) = 첫 화면 조건 + 시공대기 · 시공중 단계 + 시공 일정 줄 없음.

    생산 단계 · 완료 단계 집은 들지 않는다. AS 상태여도 시공 단계면 든다(본 흐름이 열려 있다).
    mine · 협력사 · 사람 칸은 ``conds`` 그대로.
    """
    no_date = ~exists().where(OrderScheduleDate.order_id == Order.id, OrderScheduleDate.kind == "construction")
    return list(conds) + [Order.erp_stage_code.in_(CONSTRUCTION_ACTIVE_STAGE_CODES), no_date]


def count_houses_by_date(db: Any, conds: list[Any], dates: Iterable[str], *, with_undated: bool = False) -> dict[str, int]:
    """쿼리 A — 날짜마다 집 수(주문 단위 — 같은 날 일정 줄이 여럿이거나 시공 · AS 방문 둘 다여도 1).

    ``with_undated`` 면 날짜 미정 집 수를 같은 문장에 UNION ALL 로 붙여 ``UNDATED_KEY`` 열쇠로 돌려준다(쿼리 수 그대로).
    """
    days = sorted(set(dates))
    if not days:
        return {}
    pairs = _day_pairs(days)
    stmt = (
        select(pairs.c.day.label("d"), func.count(distinct(Order.id)).label("n"))
        .select_from(pairs)
        .join(Order, Order.id == pairs.c.oid)
        .where(*conds)
        .group_by(pairs.c.day)
    )
    if with_undated:
        undated = select(literal(UNDATED_KEY).label("d"), func.count(Order.id).label("n")).where(*undated_conditions(conds))
        stmt = union_all(stmt, undated)
    return {str(d): int(n) for d, n in db.execute(stmt).all()}


def fetch_undated_orders(db: Any, conds: list[Any], cap: int | None = None) -> list[Any]:
    """날짜 미정 집 줄(주문 번호 순) — ``cap`` + 1 개까지 받아 넘침을 안다(남은 수는 세지 않는다)."""
    cap = DAY_ROWS_CAP if cap is None else cap
    return db.query(Order).filter(*undated_conditions(conds)).order_by(Order.id.asc()).limit(cap + 1).all()


def fetch_day_orders(db: Any, conds: list[Any], dates: Iterable[str], cap: int | None = None) -> list[_DayRow]:
    """쿼리 B — 날짜들의 그날 줄(주문 · 날짜 · 줄 종류), 날짜 · 주문 번호 순으로 합쳐 ``cap``(기본 ``DAY_ROWS_CAP``) 까지."""
    cap = DAY_ROWS_CAP if cap is None else cap
    days = sorted(set(dates))
    if not days:
        return []
    pairs = _day_pairs(days, with_kinds=True)
    rows = (
        db.query(Order, pairs.c.day, pairs.c.has_cons, pairs.c.has_as, pairs.c.is_wish)
        .join(pairs, pairs.c.oid == Order.id)
        .filter(*conds)
        .order_by(pairs.c.day.asc(), Order.id.asc())
        .limit(cap)
        .all()
    )
    return [_DayRow(order, str(day), has_cons=bool(cons), has_as=bool(as_), is_wish=bool(wish))
            for order, day, cons, as_, wish in rows]


def _sd(order: Any) -> dict:
    sd = getattr(order, "structured_data", None)
    return sd if isinstance(sd, dict) else {}


def _product_text(row: _DayRow) -> str:
    items = [it for it in (row.shipment_visible_items or []) if isinstance(it, dict)]
    done = done_item_uids(_sd(row)) if items else set()
    if done and any(item_uid_of(it) in done for it in items):
        # 나눠 시공(2단계): 그날 제품을 다 적고 이미 끝난 제품엔 " · 끝"(설계서 6절 첫 화면 줄).
        names = [strip_product_w_filter(it.get("product_name") or "") or "제품" for it in items]
        return ", ".join(n + (" · 끝" if item_uid_of(it) in done else "") for n, it in zip(names, items))
    first = strip_product_w_filter((items[0].get("product_name") or "")) if items else ""
    if first:
        return first + (f" 외 {len(items) - 1}" if len(items) > 1 else "")
    return strip_product_w_filter(getattr(row, "product", None) or "") or "-"


def build_row_view(row: _DayRow) -> dict:
    """줄 칸 값(설계서 §13.3 줄 칸 표). 그날 품목 · 자수는 ``row.day`` 기준."""
    sd = _sd(row)
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    address = str(site.get("address_full") or site.get("address_main") or getattr(row, "address", "") or "")
    wish = row_is_wish(row)
    time_text, time_plan, _ = _time_fields(sd, wish)
    district, address_rest = _district_split(address)
    drawing_text, drawing_missing, drawing_changed = _drawing_fields(sd)
    stage = _stage_label(row, sd)
    packing_text, packing_state = _ship_cell(stage, sd)
    return {
        "id": row.id,
        "day": row.day,
        "time_text": time_text,
        "time_plan": time_plan,
        "is_wish": wish,  # 협력사 희망일로 든 줄(우리 시공일 아직 없음) — 시간 글 옆 '희망' 배지
        "stage": stage,
        "in_production": stage == "생산중",
        "now_working": stage == "시공중",
        "done": stage == "시공완료",
        "as_visit": stage == "AS 방문",
        "as_visit_too": row_as_visit_too(row),
        "customer": str(((parties.get("customer") or {}).get("name")) or getattr(row, "customer_name", "") or "-"),
        "agency": str(((parties.get("orderer") or {}).get("name")) or "").strip(),
        "product": _product_text(row),
        "hold": work_hold(sd, getattr(row, "status", None)),  # 막지 않고 알려만 주는 보류
        "units": 0.0 if stage == "AS 방문" else round(float(visible_spec_units(row) or 0.0), 1),
        "district": district,
        "address_rest": address_rest,
        "address": address,
        "packing_text": packing_text,
        "packing_state": packing_state,
        "drawing_text": drawing_text,
        "drawing_missing": drawing_missing,
        "drawing_changed": drawing_changed,
        # 고객컨펌에 머문 집(시공일 오늘 ~ 모레) — 도면이 아직 확정 전이라 시공을 시작하지 않는다.
        "drawing_wait": stage in WAIT_LABELS,
        # 상차 줄(설계서 2026-11-23 §4-15) — 2공장 장이 섞인 주문만 '출고' 칸 아래 작은 글, 그 밖 None. 쿼리 0.
        "load_text": (load_split_by_item(row, sd) or {}).get("text"),
    }


def row_is_wish(row: Any) -> bool:
    """그날 줄이 협력사 희망일로 든 줄인가(``_DayRow.is_wish``). 다른 객체(주문 · 시험용 줄)는 False."""
    return getattr(row, "is_wish", False) is True


def time_sort_key(order: Any, wish: bool = False) -> tuple[int, int]:
    """시간 순 정렬 열쇠(시각 글 → 오전 → 오후 → 종일 → 미정) — 첫 화면 묶음 · 상세 왼쪽 목록 공용.

    ``wish`` 줄은 협력사 희망 시간으로 정렬한다."""
    return _time_fields(_sd(order), wish)[2]


def build_day_section(day: str, day_rows: list[_DayRow], worker_settings: list, *, count: int, preview: bool) -> dict:
    """하루 묶음 — 시간 순으로 줄 세운 뒤 출고와 같은 ``build_tablet_day_sheet`` 로 묶고 색을 매긴다."""
    rows = sorted(day_rows, key=lambda r: (_time_fields(_sd(r), row_is_wish(r))[2], r.id))
    sheet = build_tablet_day_sheet(rows, worker_settings, day)
    groups = []
    for g in sheet["groups"]:
        names: list[str] = []
        for r in g["rows"]:
            for w in r["workers"]:
                if w["name"] not in names:
                    names.append(w["name"])
        groups.append({
            "key": g["key"], "unassigned": g["unassigned"], "color_index": g["color_index"],
            "names": names,
            "rows": [{**build_row_view(r["order"]), "workers": r["workers"]} for r in g["rows"]],
        })
    shown = sum(len(g["rows"]) for g in groups)
    return {"date": day, "count": count, "preview": preview, "groups": groups,
            "hidden": max(0, count - shown), "people": sheet["people"]}


def _day_meta(day: str, *, today: str, selected: str, holidays: set[str], count: int | None) -> dict:
    d = datetime.date.fromisoformat(day)
    return {"date": day, "count": count, "weekday": d.weekday(), "weekday_label": _WEEKDAYS[d.weekday()],
            "is_weekend": d.weekday() >= 5, "is_holiday": day in holidays,
            "is_today": day == today, "is_selected": day == selected}


def resolve_default_worker(worker: str | None, *, login_names: Iterable[str], option_names: Iterable[str]) -> str:
    """``worker`` 키가 없을 때(None) 로그인 이름이 칸 목록에 있으면 그 이름(D40), 있으면(빈 값 포함) 그대로."""
    if worker is not None:
        return str(worker).strip()
    options = {_normalize_worker_name(n): str(n).strip() for n in option_names if _normalize_worker_name(n)}
    for name in login_names:
        hit = options.get(_normalize_worker_name(name))
        if hit:
            return hit
    return ""


def _worker_options(worker_settings: list, sections: list[dict], *, include_settings: bool) -> list[str]:
    """칸 이름 목록 = 설정 시공자(설정 순) + 그날 · 미리 보기 줄에만 있는 이름. 프리랜서는 설정을 빼고 줄 이름만."""
    out: list[str] = []
    seen: set[str] = set()
    pool = [w.get("name") for w in (worker_settings or [])] if include_settings else []
    for sec in sections:
        pool += [w["name"] for g in sec["groups"] for r in g["rows"] for w in r["workers"]]
    for name in pool:
        norm = _normalize_worker_name(name)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(str(name).strip())
    return out


def build_tablet_first(db: Any, *, user: Any, mine_only: bool, partner_org: str = "",
                       selected: str | None = None, worker: str | None = None,
                       worker_settings: list | None = None, is_freelancer: bool = False,
                       today: datetime.date | None = None) -> dict:
    """첫 화면 자료 한 묶음(쿼리 A 1번 + 필요할 때 B 1번).

    Args:
        db: 세션. user: 로그인 사용자(이름은 여기서 한 번만 읽는다). mine_only: 라우트 판정.
        partner_org: 협력사 칸. selected: ``?date=``(틀리면 오늘). worker: ``?worker=``(None = 키 없음).
        worker_settings: 출고 설정 시공자(``normalize_erp_shipment_workers`` 결과). None 이면 읽는다(요청당 캐시).
        is_freelancer: 켜진 프리랜서면 회사 시공자 명단을 칸 목록 · 처음 칸에 쓰지 않는다.
        today: 시험용(기본 ``get_today_kst()``).
    """
    if worker_settings is None:
        worker_settings = normalize_erp_shipment_workers(load_erp_shipment_settings().get("construction_workers", []))
    login_names = [str(getattr(user, a, "") or "") for a in ("name", "username")] if user is not None else []
    base = today or get_today_kst()
    today_iso = base.isoformat()
    days = strip_dates(base)
    sel = parse_day(selected) or today_iso
    settings_names = [] if is_freelancer else [w.get("name") for w in worker_settings]
    chosen = resolve_default_worker(worker, login_names=login_names, option_names=settings_names)

    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=chosen)
    counts = count_houses_by_date(db, conds, days + [sel], with_undated=True)
    drop = drop_absent_days(lambda d: fetch_day_orders(db, conds, d, cap=DAY_ROWS_CAP), DAY_ROWS_CAP, days + [sel], counts,
                            user=user, mine_only=mine_only, worker=chosen)  # 그날 안 가는 집(이틀 시공)
    preview = next((d for d in days if d > sel and counts.get(d, 0) > 0), None)
    want = [d for d in (sel, preview) if d and counts.get(d, 0) > 0]
    by_day: dict[str, list[_DayRow]] = {d: [] for d in want}
    for row in fetch_day_orders(db, conds, want):
        if (row.order.id, row.day) not in drop:  # 그날 안 가는 집(이틀 시공)
            by_day.setdefault(row.day, []).append(row)
    sections = [build_day_section(d, by_day.get(d, []), worker_settings, count=counts.get(d, 0),
                                  preview=(d != sel)) for d in want]
    has_split = attach_first_split(sections, {row.order.id: row.order for day_rows in by_day.values() for row in day_rows})

    holidays: set[str] = set()
    for year in {base.year, (base + datetime.timedelta(days=STRIP_DAYS)).year, int(sel[:4])}:
        holidays |= get_holidays_kr(year)
    strip = [_day_meta(d, today=today_iso, selected=sel, holidays=holidays, count=counts.get(d, 0)) for d in days]
    return {
        "today": today_iso, "selected": sel, "selected_in_strip": sel in days,
        "selected_meta": _day_meta(sel, today=today_iso, selected=sel, holidays=holidays, count=counts.get(sel, 0)),
        "days": strip, "selected_count": counts.get(sel, 0),
        "next_date": preview, "next_count": counts.get(preview, 0) if preview else 0,
        "worker": chosen,
        # 공장 둘로 나뉜 포장 글이 있으면 그 모양 파일을 싣는다(없으면 응답 바이트 그대로).
        "has_packing_split": any(r["packing_state"] == "split" for sec in sections for g in sec["groups"] for r in g["rows"]),
        "worker_options": _worker_options(worker_settings, sections, include_settings=not is_freelancer),
        "worker_colors": {p["name"]: p["color_index"] for sec in reversed(sections) for p in sec["people"]},  # 고른 날 색 우선
        "sections": sections, "cap": DAY_ROWS_CAP, "undated_count": counts.get(UNDATED_KEY, 0), "has_split": has_split,
        # 상차 줄 모양(css)을 실을지 — 그날 · 미리 볼 날 줄에 상차 줄이 하나라도 있을 때만(없으면 응답 바이트 그대로).
        "has_load_split": any(r["load_text"] for sec in sections for g in sec["groups"] for r in g["rows"]),
    }
