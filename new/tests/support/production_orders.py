"""생산 화면 시험의 주문 · 사람 · 표시 준비물. 이름은 모두 지어낸 값이다.

``plain_order`` 는 특별 규칙(보류 · 취소 · 공장 지정 · 자재 메모 · 도면 바뀜)에 걸리지 않는 가장 단순한 주문이다.
특별한 상태가 필요한 시험은 이 주문에서 시작해 그 상태 하나만 더 얹는다. 다른 단계 · 시공일 없음 · 취소는 인자로 고른다.

    plain_order(stage="DRAWING")        # 도면이 아직인 주문
    plain_order(day="none")             # 시공일이 없는 주문
    plain_order(cancelled=True)         # 지금 막 취소한 주문
"""
from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import count
from typing import Any

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.steps import PRODUCTION_STEP_DEFS
from foms.services.production_home_days import production_home_days
from models import Order, ProductionPartMark, ProductionRun, User
from tests.support.production_part_claim_seed import Person, Seed, make_user
from tests.support.production_roles import ANY_WORK

_order_seq = count(1)
_person_seq = count(1)

#: ``plain_order`` 가 만들 수 있는 주문 단계. AS 접수 주문은 ``"AS_RECEIVED"`` 다.
STAGES = ("DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "AS_RECEIVED")


@dataclass(frozen=True)
class PlainOrder(Seed):
    """만든 주문 — ``id`` · ``keys``(도면 장 열쇠) · ``name``(고객 이름)."""

    name: str


def first_open_day() -> datetime.date:
    """생산 첫 화면이 날짜를 안 고르고 열 때 처음 펴는 날. 앱의 날짜 판 셈에 빈 주문 목록을 넣어 물어본다."""
    return datetime.date.fromisoformat(production_home_days([], get_today_kst())["selected"])


def _order_date(day: int | str | None) -> str | None:
    """``plain_order`` 의 ``day`` 를 날짜 글자로 바꾼다. ``"none"`` 이면 날짜가 없다."""
    if day == "none":
        return None
    chosen = first_open_day() if day is None else get_today_kst() + datetime.timedelta(days=day)
    return chosen.isoformat()


def _add_run(order_id: int, stage: str) -> None:
    """제작을 시작한 주문의 회차를 심는다. 생산 단계는 하는 중, 시공 단계는 끝난 회차고, 다른 단계는 회차가 없다."""
    if stage not in ("PRODUCTION", "CONSTRUCTION"):
        return
    working = stage == "PRODUCTION"
    db_session.add(ProductionRun(order_id=order_id, status="IN_PROGRESS" if working else "COMPLETED", steps=[],
                                 defects=[], is_current=working))
    db_session.commit()


def plain_order(sheets: int = 1, *, day: int | str | None = None, started: bool = True, name: str | None = None,
                done: Sequence[str] = (), extra: dict[str, Any] | None = None, stage: str = "PRODUCTION",
                cancelled: bool = False) -> PlainOrder:
    """가장 단순한 생산 주문 하나(도면 ``sheets`` 장).

    Args:
        sheets: 확정 도면 장수.
        day: 시공일이 오늘부터 며칠 뒤인지. 안 주면 첫 화면이 처음 펴는 날. ``"none"`` 이면 시공일이 없다.
        started: True 면 제작 중, False 면 제작 대기(실제 대기 주문처럼 제작 기록이 아예 없다). ``CONSTRUCTION`` 에서 True 면 제작을 끝낸 회차가 남고, 제작할 수
            없는 단계(도면 · 컨펌 · AS)에서는 보지 않는다.
        name: 고객 이름(안 주면 겹치지 않게 짓는다).
        done: 완료로 켜 둘 공정 열쇠들(공정 칸만 켠다. 표시 줄은 :func:`put_mark`). 주면 대기 주문에도 제작 기록이 생긴다.
        extra: ``structured_data`` 맨 위 칸에 덧붙일 값.
        stage: 주문 단계(:data:`STAGES`). ``"AS_RECEIVED"`` 는 AS 접수 주문이라 ``day`` 가 AS 방문일이 된다.
        cancelled: True 면 그 단계에서 방금 취소(휴지통)한 주문.

    Returns:
        ``id`` · ``keys`` · ``name`` 을 가진 값.
    """
    assert stage in STAGES, f"만들 수 없는 단계입니다: {stage}. 고를 수 있는 단계: {', '.join(STAGES)}"
    assert not isinstance(day, str) or day == "none", f'day 에 넣을 수 있는 글은 "none" 뿐입니다: {day!r}'
    number = next(_order_seq)
    name = name or f"가짜손님{number}"
    today = get_today_kst()
    date = _order_date(day)
    as_order = stage == "AS_RECEIVED"  # AS 접수 주문은 작업 단계가 비고, 시공일 대신 방문일을 잡는다.
    workflow = "" if as_order else stage
    schedule = {"as_visit" if as_order else "construction": {"date": date}} if date else {}
    prefix = f"po{number}"
    files = [{"key": f"{prefix}/d{j}.png", "filename": f"d{j}.png", "sheet_id": f"{prefix}-s{j}"} for j in range(sheets)]
    steps = [{"key": key, "label": text, "done": key in done, "at": None, "by_name": "박반장" if key in done else None}
             for key, text in PRODUCTION_STEP_DEFS]
    sd = {"workflow": {"stage": workflow},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "orderer": {"name": "가짜 인테리어"}},
          "site": {"address_full": "가짜시"}, "schedule": schedule,
          "items": [{"product_name": "붙박이장", "spec_width": "2400", "spec_depth": "600", "spec_height": "2300",
                     "color": "화이트"}],
          "drawing_current_files": files, **({"production": {"steps": steps}} if started or done else {}), **(extra or {})}
    order = Order(received_date=today.isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="가짜장", manager_name="가짜담당", status=stage, is_erp_order=True,
                  erp_stage_code=workflow, erp_construction_date=None if as_order else date, structured_data=sd)
    if cancelled:
        order.original_status, order.status = stage, "DELETED"
        order.deleted_at = now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")
    db_session.add(order)
    db_session.commit()
    if started:
        _add_run(order.id, stage)
    return PlainOrder(order.id, tuple(f["key"] for f in files), name)


def user_of(person: Person) -> User:
    """이 사람의 계정 줄 — 계정 칸을 직접 읽거나 바꿔야 하는 시험에 쓴다."""
    return db_session.get(User, person.id)


def _person(name: str, *, part: str | None, parts: Sequence[str] | None, team: str, role: str,
            is_lead: bool | None) -> Person:
    """계정 하나를 만든다. ``parts`` 를 주면 그 공정들을 모두 맡긴다."""
    person = make_user(name, team=team, role=role, part=parts[0] if parts else part, lead=is_lead)
    if parts:
        user_of(person).production_parts = list(parts)
        db_session.commit()
    return person


def worker(part: str | None = ANY_WORK, *, name: str | None = None, parts: Sequence[str] | None = None,
           team: str = "PRODUCTION", role: str = "STAFF") -> Person:
    """생산팀 작업자 한 사람. ``parts`` 를 주면 공정 여러 개를 맡은 사람이 된다(이때 ``part`` 는 보지 않는다).

    ``part=None`` 이면 맡은 공정도 반장 지정도 없는 보기만 계정이다.
    """
    name = name or f"가짜작업자{next(_person_seq)}"
    return _person(name, part=part, parts=parts, team=team, role=role, is_lead=None)


def lead(*, name: str | None = None, part: str | None = None, parts: Sequence[str] | None = None,
         role: str = "STAFF") -> Person:
    """반장 한 사람(``part`` · ``parts`` 를 주면 공정도 맡은 반장. 뜻은 :func:`worker` 와 같다)."""
    name = name or f"가짜반장{next(_person_seq)}"
    return _person(name, part=part, parts=parts, team="PRODUCTION", role=role, is_lead=True)


def put_mark(order: Seed, sheet: int | str, part: str, state: str, who: Person | None = None, *,
             picked_at: datetime.datetime | None = None, done_at: datetime.datetime | None = None,
             handed: str | None = None, sheet_id: str | None = None) -> None:
    """누르지 않고 표시 줄 하나를 직접 심는다.

    Args:
        order: ``plain_order`` 같은 ``id`` · ``keys`` 를 가진 값.
        sheet: 도면 장 순번(0부터) 또는 장 열쇠.
        part: 공정 열쇠.
        state: ``NEED`` · ``BASIC`` · ``DONE`` · ``NONE``.
        who: 그 표시의 사람. ``BASIC`` 은 맡은 사람 칸을 비우고 끝낸 사람으로만 적는다.
        picked_at: 맡은 때.
        done_at: 끝낸 때(``DONE`` · ``BASIC`` 일 때만 적는다).
        handed: 일을 넘겨준 사람 이름(주면 넘겨받은 때도 함께 적는다).
        sheet_id: 도면 장 신원.
    """
    picker = None if state == "BASIC" else who
    finisher = who if state in ("DONE", "BASIC") else None
    when = picked_at or done_at or datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    db_session.add(ProductionPartMark(
        order_id=order.id, drawing_key=order.keys[sheet] if isinstance(sheet, int) else sheet, sheet_id=sheet_id,
        part=part, state=state,
        picked_by_user_id=picker.id if picker else None, picked_by_name=picker.name if picker else None,
        picked_at=picked_at, done_by_user_id=finisher.id if finisher else None,
        done_by_name=finisher.name if finisher else None,
        done_at=done_at if state in ("DONE", "BASIC") else None,
        updated_by_user_id=who.id if who else None, handed_from_name=handed, handed_at=when if handed else None))
    db_session.commit()
