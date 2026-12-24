"""일정 줄 종류 판정 — AS 상태 주문의 그날 줄이 시공 줄인지 AS 방문 줄인지 한 곳에서 정한다.

설계서 ``docs/specs/2026-11-20-multi-item-split-schedule_SPEC.md`` §4.1 (결정 M1 · M2 · M3).

* 본 흐름 열림 = ``erp_stage_code`` 가 생산 · 시공 진행 코드(CS · 완료는 닫힘).
* 시공 줄 = 일정 줄 ``kind='construction'`` 이고 (AS 상태가 아님 또는 본 흐름 열림).
* AS 방문 줄 = 일정 줄 ``kind='as_visit'`` 이고 AS 상태.
* 같은 주문 · 같은 날 둘 다면 시공 줄 하나 + "AS 방문도".

본 흐름이 닫힌 AS 주문은 날짜와 무관하게 AS 줄이다 — 옛 흐름은 AS 방문일을 시공일 칸에 적기도 해서,
AS 상태의 시공 줄을 통째로 풀면 지난 AS 가 시공 줄로 되살아난다. 단 본 시공자 칸(``shipment.main_installers``)이 적힌
주문은 AS 접수가 칸을 비울 때 처음 시공일이 남은 주문이라 열린 주문처럼 날짜로 가른다 — 시공일은 끝난 시공 줄,
AS 방문일만 AS 줄(설계서 ``docs/specs/2026-12-15-as-main-installer-and-as-pay_SPEC.md`` §2.3, 사장님 "출고 화면엔 안 띄움").
칸이 없는 옛 주문은 그대로 닫힘 = AS 줄이다. 그 시공일이 AS 접수보다 뒤면(설치를 못 하고 AS 로 다시 나가는 날) 부르는 쪽이
``as_late_day.split_late_as_days`` 로 AS 방문일로 옮긴 뒤 이 판정을 부른다(사장님 2026-12-23 "AS로 세고 자수는 빼기").

출고 화면만 "열림"을 도면 · 컨펌 단계까지 넓혀 본다(:data:`SHIPMENT_OPEN_STAGE_CODES`, 사장님 2026-12-01 "출고도 세기"):
아직 만들기 전 주문이라 생산 첫 화면이 그 날에 세므로 출고 날짜 단추 · 출고 줄도 시공으로 센다. 완료된 주문의 AS 도면은
단계를 옮기지 않으므로(CS · 완료 그대로) 이 넓힘에 들지 않는다. 시공 · AS 화면은 :data:`MAIN_FLOW_OPEN_STAGE_CODES` 그대로다.

재시공 재방문 줄(``remake_visit``)은 스위치가 켜졌을 때 부르는 쪽이 ``kind_pair_case(remake=True)`` 로 고르며, 열린 재시공 건이
있는 시공 단계 주문이면 시공 줄로 든다(:func:`remake_visit_line_clause`).

잎 모듈이다(``sqlalchemy`` 와 가벼운 잎 ``remake_state`` 만 가져온다). 출고 · 시공 읽기 모델이 모두 여기서 가져오므로 다른 읽기 모델을
가져오면 순환한다 — 단계 코드 묶음도 그래서 여기 다시 적는다(같은 값인지는 시험이 견준다).
"""
from __future__ import annotations

from typing import Any, Iterable, NamedTuple

from sqlalchemy import and_, case, func, or_

from foms.services.orders.remake_state import OPEN_STATUSES as REMAKE_OPEN_STATUSES

#: 시공 단계 코드(재시공 재방문 줄이 드는 단계) — 영어 코드와 한글 이름.
CONSTRUCTION_STAGE_CODES: tuple[str, ...] = ("CONSTRUCTION", "시공", "CONSTRUCTING")
#: 본 흐름이 열려 있는 단계 코드(생산 + 시공 진행).
MAIN_FLOW_OPEN_STAGE_CODES: tuple[str, ...] = ("PRODUCTION", "생산", "CONSTRUCTION", "시공", "CONSTRUCTING")
#: 아직 만들기 전 단계(도면 · 고객컨펌) — 영어 코드와 한글 이름 둘 다. 생산 첫 화면이 세는 도면 · 컨펌 묶음과 같은 값이다.
BEFORE_PRODUCTION_STAGE_CODES: tuple[str, ...] = ("DRAWING", "도면", "CONFIRM", "고객컨펌")
#: 출고 화면에서 AS 상태 주문의 시공일을 시공으로 세는 단계 = 본 흐름 열림 + 아직 만들기 전.
SHIPMENT_OPEN_STAGE_CODES: tuple[str, ...] = MAIN_FLOW_OPEN_STAGE_CODES + BEFORE_PRODUCTION_STAGE_CODES
#: AS 상태 글. AS 를 끝내도 현재 건 표시가 남아 상태가 계속 ``AS_COMPLETED`` 라 세 값 모두 다룬다.
AS_ORDER_STATUSES: tuple[str, ...] = ("AS", "AS_RECEIVED", "AS_COMPLETED")
#: 본 시공자 칸 이름(``foms.services.shipment.main_installers.MAIN_INSTALLERS_KEY`` 와 같은 값 — 시험이 견준다).
MAIN_INSTALLERS_KEY = "main_installers"
#: 시공 줄에 붙이는 작은 글(같은 날 AS 방문도 있을 때).
AS_VISIT_TOO_TEXT = "AS 방문도"
#: 읽기 모델이 줄 객체에 붙이는 칸 이름 — 그날 일정으로 정한 줄 종류.
ROW_IS_AS_ATTR = "schedule_row_is_as"
ROW_AS_VISIT_TOO_ATTR = "schedule_as_visit_too"
#: 시공 줄에 붙이는 AS 방문 글 — 같은 날이면 "AS 방문도", 기간 보기에서 다른 날이면 "AS 방문 12/14"(사장님 12-15 "날짜 붙여 보이기").
ROW_AS_VISIT_TEXT_ATTR = "schedule_as_visit_text"
#: 줄 종류를 정한 날(하루 보기의 그날 · 기간 보기의 시작일, 모르면 None) — 본 시공자 이름을 그날 기준으로 고를 때 읽는다.
ROW_DAY_ATTR = "schedule_row_day"
#: 출고 AS 줄인데 자수는 남기는 줄 — 시공을 못 마치고 AS 로 다시 나가는 날(날짜 단추의 남은 자수와 사람별 자수가 맞게).
ROW_AS_KEEPS_UNITS_ATTR = "schedule_as_keeps_units"


class RowKind(NamedTuple):
    """한 주문 · 한 날짜 줄의 종류."""

    is_as: bool          # True = AS 방문 줄, False = 시공 줄
    as_visit_too: bool   # 시공 줄인데 같은 날 AS 방문도 있다


def is_as_status(order: Any) -> bool:
    """주문 상태 글이 AS 계열인가."""
    return getattr(order, "status", None) in AS_ORDER_STATUSES


def is_main_flow_open(order: Any, stages: tuple[str, ...] = MAIN_FLOW_OPEN_STAGE_CODES) -> bool:
    """본 흐름이 열려 있는가(단계가 생산 또는 시공 진행). 출고 화면은 ``stages=SHIPMENT_OPEN_STAGE_CODES``."""
    return str(getattr(order, "erp_stage_code", None) or "").strip().upper() in stages


def has_main_installers(order: Any) -> bool:
    """본 시공자 칸이 적힌 주문인가 — ``main_installers.has_main`` 과 같은 판정(시험이 견준다).

    그 모듈은 무거운 묶음을 끌어오므로 이 잎 모듈은 같은 규칙(이름 하나라도 공백 아닌 글)을 직접 본다.
    """
    sd = getattr(order, "structured_data", None)
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    raw = shipment.get(MAIN_INSTALLERS_KEY) if isinstance(shipment, dict) else None
    return isinstance(raw, list) and any(
        str((n.get("name") if isinstance(n, dict) else n) or "").strip() for n in raw)


def as_hides_main_flow(order: Any, stages: tuple[str, ...] = MAIN_FLOW_OPEN_STAGE_CODES) -> bool:
    """AS 상태이고 본 흐름이 닫힌 옛 주문인가 — 그 주문의 줄 · 카드는 날짜와 무관하게 AS 로 그린다.

    본 시공자 칸이 적힌 주문은 날짜로 가르므로(시공일 = 시공 줄, AS 방문일 = AS 줄) 여기에 들지 않는다.
    """
    return is_as_status(order) and not is_main_flow_open(order, stages) and not has_main_installers(order)


def row_kind(order: Any, *, on_construction_date: bool, on_as_visit_date: bool,
             stages: tuple[str, ...] = MAIN_FLOW_OPEN_STAGE_CODES) -> RowKind:
    """그날 줄의 종류.

    Args:
        order: ``status`` · ``erp_stage_code`` 를 가진 주문.
        on_construction_date: 그 날짜(또는 기간)에 시공 일정 줄이 있는가.
        on_as_visit_date: 그 날짜(또는 기간)에 AS 방문 일정 줄이 있는가.
        stages: "본 흐름 열림"으로 볼 단계. 출고 화면은 :data:`SHIPMENT_OPEN_STAGE_CODES`.

    Returns:
        AS 상태가 아니면 시공 줄. 본 흐름이 닫힌 옛 AS 주문(본 시공자 칸 없음)이면 AS 줄. 본 흐름이 열렸거나
        본 시공자 칸이 적힌 AS 주문은 AS 방문일에만 걸린 날이면 AS 줄, 그 밖은 시공 줄(같은 날 AS 방문도 있으면
        ``as_visit_too``).
    """
    if not is_as_status(order):
        return RowKind(False, False)
    if not is_main_flow_open(order, stages) and not has_main_installers(order):
        return RowKind(True, False)
    if on_as_visit_date and not on_construction_date:
        return RowKind(True, False)
    return RowKind(False, bool(on_as_visit_date))


def row_is_as(row: Any) -> bool:
    """줄에 붙은 종류를 읽는다. 안 붙었으면 날짜를 모르므로 주문만 보고 정한다."""
    flag = getattr(row, ROW_IS_AS_ATTR, None)
    return bool(flag) if isinstance(flag, bool) else as_hides_main_flow(row)


def row_as_visit_too(row: Any) -> bool:
    """시공 줄에 "AS 방문도"를 붙일지(읽기 모델이 붙인 값, 없으면 False)."""
    return getattr(row, ROW_AS_VISIT_TOO_ATTR, None) is True


def row_as_keeps_units(row: Any) -> bool:
    """AS 줄이어도 자수를 세는 줄인가(출고 읽기 모델이 붙인 값, 없으면 False)."""
    return getattr(row, ROW_AS_KEEPS_UNITS_ATTR, None) is True


def as_visit_text(*, same_day: bool, other_days: Iterable[str] = ()) -> str:
    """시공 줄에 붙일 AS 방문 글. 같은 날이면 "AS 방문도", 아니면 다른 날 방문을 "AS 방문 12/14 · 12/16"으로.

    Args:
        same_day: 시공과 AS 방문이 같은 날인가(하루 보기 · 기간 안 같은 날).
        other_days: 기간 보기에서 시공일과 다른 AS 방문일(``YYYY-MM-DD``).
    """
    if same_day:
        return AS_VISIT_TOO_TEXT
    marks = []
    for day in sorted({str(d) for d in other_days}):
        try:
            marks.append(f"{int(day[5:7])}/{int(day[8:10])}")
        except ValueError:
            continue
    return "AS 방문 " + " · ".join(marks) if marks else ""


def row_as_visit_text(row: Any) -> str:
    """시공 줄에 붙일 AS 방문 글(읽기 모델이 붙인 값). 안 붙었으면 "AS 방문도" 여부로만 정한다."""
    text = getattr(row, ROW_AS_VISIT_TEXT_ATTR, None)
    if isinstance(text, str):
        return text
    return AS_VISIT_TOO_TEXT if row_as_visit_too(row) else ""


def as_status_clause(entity: Any) -> Any:
    """SQL — AS 상태 주문."""
    return entity.status.in_(AS_ORDER_STATUSES)


def not_as_status_clause(entity: Any) -> Any:
    """SQL — AS 상태가 아닌 주문(상태 NULL 포함)."""
    return or_(entity.status.is_(None), ~entity.status.in_(AS_ORDER_STATUSES))


def main_installers_clause(entity: Any) -> Any:
    """SQL — 본 시공자 칸이 비지 않은 배열인 주문(파이썬 :func:`has_main_installers` 와 같은 판정).

    첫 칸 글자를 꺼내 앞뒤 공백을 뺀 값이 빈 글이 아니면 적힌 것으로 본다. JSON 경로 꺼내기라 PostgreSQL(``#>>``) ·
    SQLite(``JSON_EXTRACT``) 둘 다 같은 식이고, 칸이 없거나 배열이 아니면 NULL → 빈 글로 바꿔 거짓이 된다(NULL 이 안 남는다).
    """
    first = entity.structured_data[("shipment", MAIN_INSTALLERS_KEY, 0)].as_string()
    return func.coalesce(func.trim(first), "") != ""


def construction_line_clause(entity: Any) -> Any:
    """SQL — 시공 일정 줄을 시공 줄로 그리는 주문: AS 아님 또는 본 흐름 열림 또는 본 시공자 칸이 적힘.

    OR 은 주문 표 한 곳 안에만 둔다(두 표에 걸치면 PostgreSQL 계획 세우기가 느려진다 — :func:`kind_pair_case`).
    본 시공자 칸 조건은 맨 뒤에 둔다 — 앞 조건이 거짓인 줄(본 흐름이 닫힌 AS 주문)에서만 JSONB 를 연다.
    """
    return or_(
        entity.status.is_(None),
        ~entity.status.in_(AS_ORDER_STATUSES),
        entity.erp_stage_code.in_(MAIN_FLOW_OPEN_STAGE_CODES),
        main_installers_clause(entity),
    )


def remake_visit_line_clause(entity: Any) -> Any:
    """SQL — 재시공 재방문 일정 줄을 시공 줄로 그리는 주문: 열린 재시공 건이 있고 시공 단계(설계서 2026-12-16-remake-one-item §5).

    평면 칸(``remake_status``)이 열린 값이면 열린 건이다 — 구조 자료를 열지 않는다. 주문 표 한 곳 안의 조건이라 CASE 한 갈래로 든다.
    """
    return and_(entity.remake_status.in_(REMAKE_OPEN_STATUSES), entity.erp_stage_code.in_(CONSTRUCTION_STAGE_CODES))


def kind_pair_case(kind_column: Any, entity: Any, *, remake: bool = False) -> Any:
    """SQL — 일정 줄 종류 ↔ 주문 짝을 CASE 한 식으로(그 밖 종류는 NULL = 빠짐).

    ``(종류 = AS 방문 AND AS 상태) OR (종류 = 시공 AND 시공 줄 조건)`` 과 뜻이 같다. 두 표에 걸친 OR 은
    PostgreSQL 계획기가 표마다 OR 조건을 뽑아 색인 묶음(BitmapOr)을 두루 맞춰 보느라 계획 세우기가 실행보다
    3배 넘게 걸렸다(로컬 PG 17 · 운영 규모 가짜 자료: 날짜별 집 수 2.2ms → 0.55ms, 그날 줄 1.8 → 0.65ms).

    ``remake`` 가 참이면(재시공 스위치가 켜졌을 때 부르는 쪽이 정한다) 재방문 줄(``remake_visit``) 갈래가 하나 더 붙는다.
    거짓이면 식이 예전과 글자 그대로 같다.
    """
    branches = [
        (kind_column == "as_visit", as_status_clause(entity)),
        (kind_column == "construction", construction_line_clause(entity)),
    ]
    if remake:
        branches.append((kind_column == "remake_visit", remake_visit_line_clause(entity)))
    return case(*branches)
