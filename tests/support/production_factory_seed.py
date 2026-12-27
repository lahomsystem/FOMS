"""2공장 생산 쪽 시험 준비물(설계서 2026-11-23 §4-13 · §4-14, 3단계 ⑤ ⑥) — 공장 계정 · 섞인 주문 · 공장 완료 표지.

이름은 모두 지어낸 값이다. 주문은 :func:`tests.support.production_part_claim_seed.make_order` 그대로(시트 신원 있음)에 장의 공장
``drawing_factory.sheets`` 를 더한다(공장 지정 API 가 쓰는 꼴과 같다). 시공일은 비어 있어 첫 화면 '시공일 없음' 장(``day=none``)에 선다.
"""
from __future__ import annotations

import copy
from typing import Any, Iterable, Optional

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.production_base.service import part_board_ctx as new_ctx, production_home_read_model as new_home
from foms.areas.production_floor.service import crew_board as new_crew, my_steps as new_steps
from foms.core.area import one_job
from foms.services import production_home_read_model as old_home
from foms.services.datetime_kst import get_today_kst
from foms.services.production import crew_board as old_crew, my_steps as old_steps, part_board_ctx as old_ctx
from foms.services.production_home_days import production_home_days
from models import Order, ProductionPartMark, User
from tests.support.asset_urls import hashed_asset_ref
from tests.support.packing_paths import PATHS as PACKING
from tests.support.production_part_claim_seed import HOME, Person, Seed, make_order, make_user

TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
HOME_NONE = f"{HOME}?day=none"
#: 파트 계정 태블릿의 그 날 도면 카드 판(2026-11-29 — 날짜 탭은 반장과 같은 줄 목록, 판은 [도면으로 보기] = ?tab=parts).
PART_NONE = f"{HOME}?tab=parts&day=none"

#: 포장 묶음은 칩 CSS 와 포장 스타일(옛 코드 · 새 코드에서 주소가 다르다)을 한 벌로 부른다.
_CHIP_CSS = "css/components/foms-factory-chip.css"


def own_chip_css(html: str) -> int:
    """작업 시트가 스스로 부른 공장 칩 CSS 수 — 포장 묶음이 함께 부르는 몫은 뺀다."""
    return html.count(hashed_asset_ref(_CHIP_CSS)) - html.count(hashed_asset_ref(PACKING.get("factory_style")))


def chip_traces(html: str) -> int:
    """화면에 ``foms-fac`` 이라는 글자가 몇 번 나오나 — 포장 묶음이 부르는 칩 CSS 주소는 뺀다. 0 이면 칩이 없다."""
    return html.count("foms-fac") - html.count(hashed_asset_ref(PACKING.get("factory_style")))


def factory_user(name: str, *, factory: int = 1, part: Optional[str] = None, lead: Optional[bool] = None,
                 role: str = "STAFF", team: Optional[str] = "PRODUCTION") -> Person:
    """공장 계정 하나 — 2공장이면 ``users.production_factory = 2``(1공장은 비움 = 지금과 같다)."""
    person = make_user(name, team=team, role=role, part=part, lead=lead)
    if factory == 2:
        user = db_session.get(User, person.id)
        user.production_factory = 2
        db_session.commit()
    return person


def mixed_order(n: int = 5, *, f2: Iterable[int] = (3, 4), steps_done: tuple[str, ...] = (), run: bool = True,
                extra: Optional[dict[str, Any]] = None) -> Seed:
    """섞인 주문 — 장 ``f2`` 번째(0부터)가 2공장, 나머지 1공장. ``f2`` 가 비면 한 공장 주문."""
    seed = make_order(n, steps_done=steps_done, run=run, extra=extra)
    f2 = tuple(f2)
    if f2:
        order = db_session.get(Order, seed.id)
        sd = copy.deepcopy(order.structured_data)
        sd["drawing_factory"] = {"sheets": {sd["drawing_current_files"][j]["sheet_id"]: 2 for j in f2}, "files": {},
                                 "at": "2026-11-24T00:00:00+00:00", "by_name": "오가람"}
        order.structured_data = sd
        flag_modified(order, "structured_data")
        db_session.commit()
    return seed


def set_factory_done(oid: int, factory: int, keys: Iterable[str], by_name: str = "강검수") -> None:
    """공장 완료 표지를 직접 심는다(``production.factory_done`` — 공장 완료 API 가 쓰는 꼴)."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    done = dict((sd.get("production") or {}).get("factory_done") or {})
    done[str(factory)] = {"keys": list(keys), "at": "2026-11-24T07:10:00+00:00", "by_name": by_name, "by_user_id": None}
    sd.setdefault("production", {})["factory_done"] = done
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def put_mark(seed: Seed, j: int, part: str, state: str, who: Person) -> None:
    """표시 줄 하나를 직접 심는다(맡음 · 완료 · 기본)."""
    finished = state in ("DONE", "BASIC")
    db_session.add(ProductionPartMark(
        order_id=seed.id, drawing_key=seed.keys[j], part=part, state=state,
        picked_by_user_id=None if state == "BASIC" else who.id, picked_by_name=None if state == "BASIC" else who.name,
        done_by_user_id=who.id if finished else None, done_by_name=who.name if finished else None,
        updated_by_user_id=who.id))
    db_session.commit()


def set_cookies(client, cookies: dict[str, str]) -> None:
    for key in ("foms_ptr", "foms_vw", "foms_scr"):
        client.delete_cookie(key, domain="localhost")
    for key, value in cookies.items():
        client.set_cookie(key, value, domain="localhost")


#: '내 공정' · '작업 중' 재료를 만드는 옛 코드 한 벌과 새 구역 코드 한 벌.
FLOW_OLD, FLOW_NEW = (old_home, old_ctx, old_steps, old_crew), (new_home, new_ctx, new_steps, new_crew)


def flow_material(code: tuple, who: Person) -> dict[str, dict]:
    """한 벌의 코드로 만든 두 탭 재료. '내 공정'은 카드 상한마다, '작업 중'은 (상한, 고른 파트)마다 하나씩."""
    home, board, steps, crew = code
    user, today, caps = db_session.get(User, who.id), get_today_kst(), (None, 0, 1, 2)
    with one_job():
        rows, _ = home.build_production_home(db_session, user)
        cards, finished = board.card_rows(rows), steps.finished_rows(rows)
        strip = production_home_days(rows, today)["strip"]
        marks = board.fetch_part_marks(db_session, [int(row["id"]) for row in rows])  # 화면처럼 먼저 읽어 넘긴다
        ctx = board.board_ctx(db_session, user, [*cards, *finished], mode="part", part="cut", marks=marks, today=today, scene_rows=rows)
        return {"mine": {cap: steps.build_my_steps(user, cards, ctx, strip, today=today, cap=cap, finished=finished) for cap in caps},
                "crew": {(cap, part): crew.build_crew(user, cards, ctx, part=part, today=today, href="?part={}".format, cap=cap)
                         for cap in caps for part in (None, "all", "cut", "assemble", "inspect", "edge", "x")}}
