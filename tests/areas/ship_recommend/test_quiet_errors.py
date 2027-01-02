"""AS 일정 추천의 드문 길에서도 옛 코드와 새 코드가 같은 답을 주고 같은 것을 남기는지 본다."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine

from db import db_session
from foms.api.shipment import recommendations as old_code
from foms.areas.ship_recommend.routes import recommend as new_routes
from foms.areas.ship_recommend.service import as_link_sync as new_sync
from foms.areas.ship_recommend.service import nearby_items as new_items
from foms.areas.ship_recommend.service import nearby_targets as new_targets
from foms.services import schedule_recommendations as old
from foms.services.shipment import as_recommendation_sync as old_sync
from models import Order
from tests.areas.ship_recommend.compare import NOW, TODAY, one_worker
from tests.areas.ship_recommend.test_link_changes import SYNC, Case, _post
from tests.areas.ship_recommend.test_nearby import MANY, Map, _candidate, _json_path, _target  # noqa: F401


@pytest.mark.parametrize("name", ["apply", "cancel"])
def test_denied_inside_the_view(bench, client, monkeypatch, name: str) -> None:
    """주소의 권한 꾸밈을 지나도 안쪽에서 다시 막으면 둘 다 같은 답으로 거절하고 아무것도 안 바꾼다."""
    decision = SimpleNamespace(allowed=False, reason="가짜 까닭", code="FAKE_CODE", status=403)
    for module in (old_code, new_routes):
        monkeypatch.setattr(module, "evaluate_policy", lambda *_args: decision)
    result = bench.both(lambda: Case(client), _post(name))
    assert result["answer"][0] == 403


LOCKS = {"old": (old_sync, "_lock_pair"), "new": (new_sync, "lock_pair")}


def test_record_gone_after_lock(bench, client, monkeypatch) -> None:
    """잠그고 다시 읽었더니 붙인 기록이 없으면 둘 다 그 AS 는 건드리지 않는다."""

    def act(case: Case, mode: str) -> tuple:
        module, name = LOCKS[mode]
        lock = getattr(module, name)

        def emptied(*args: Any) -> tuple:
            ship, as_order = lock(*args)
            ship.structured_data["shipment"]["recommendations"].clear()
            return ship, as_order

        with monkeypatch.context() as patch:
            patch.setattr(module, name, emptied)
            return SYNC[mode].sync_linked_as_workers(
                db_session, ship_order=db_session.get(Order, case.ship), actor_user_id=case.actor,
            )

    def prepare() -> Case:
        case = Case(client, applied=True)
        case.set_ship_names(["사아"])
        return case

    result = bench.both(prepare, act)
    assert result["answer"] == ([], None)


@pytest.mark.usefixtures("_json_path")
def test_blank_schedule_date_is_skipped(client) -> None:
    """날짜 칸에 빈칸 글자만 든 주문은 둘 다 후보에서 뺀다."""
    for date in ("\u00a0", "2031-03-10"):
        db_session.add(Order(
            received_date=TODAY, customer_name="홍길동", phone="010-0000-0000", address="서울 큰길 1",
            product="장", status="IN_CONSTRUCTION", scheduled_date=date,
        ))
    db_session.commit()
    with time_machine.travel(NOW, tick=False):
        before = old.load_construction_nearby_valid_items(db_session, TODAY, None)
        after = new_items.load_construction_nearby_valid_items(db_session, TODAY, None)
    assert after == before
    assert [item["date"] for item in after] == ["2031-03-10"]


def _failing_once(first: str, said: list[str]):
    """``first`` 로 시작하는 말을 남기려 하면 한 번 터지는 경고 함수."""

    def warn(text: str, *args: Any) -> None:
        line = text % args
        broke = line.startswith(first) and not any(old_line.startswith(first) for old_line in said)
        said.append(line)
        if broke:
            raise RuntimeError("기록 실패")

    return warn


BROKEN_WARNINGS = {
    "좌표": ("[AS-REC] geocode 실패", "[AS-REC] geocode 작업 오류: 기록 실패",
           [_candidate(1, cached_lat=None), _candidate(2)], {}, {"서울 샛길 1": RuntimeError("고장")}),
    "길": ("[AS-REC] 경로 계산 예외", "[AS-REC] 경로 워커 실패: 기록 실패",
          MANY[-3:], {37.52: RuntimeError("길 고장")}, {}),
}


@pytest.mark.parametrize("name", BROKEN_WARNINGS)
def test_broken_warning_keeps_going(monkeypatch, name: str) -> None:
    """일감 안에서 경고를 남기다 터져도 둘 다 한 번 더 알리고 추천을 이어 간다."""
    first, expected, candidates, routes, places = BROKEN_WARNINGS[name]
    seen = []
    for module in (old, new_targets):
        monkeypatch.setattr(module, "ThreadPoolExecutor", one_worker)
        said: list[str] = []
        with time_machine.travel(NOW, tick=False):
            answer = module.recommend_nearby_schedules_for_targets(
                converter=Map(places, routes), targets=[_target(1)], candidates=copy.deepcopy(candidates),
                log_warning=_failing_once(first, said),
            )
        seen.append((answer, said))
    assert seen[1] == seen[0]
    assert expected in seen[1][1]
