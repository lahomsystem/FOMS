"""드물게 지나가는 자리를 옛 쪽과 새 쪽에 똑같이 시켜 견준다. 도면 빼기의 규칙과, 저장하는 사이 바뀐 주문이 여기 있다."""

from __future__ import annotations

import inspect
import itertools
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.orm import Session

import foms.api.drawing.erp_orders_revision as old_revision
import foms.areas.drawing_confirm.routes.revision as new_revision
import foms.areas.drawing_confirm.service.handover_view as new_handover
import foms.areas.drawing_confirm.service.remove_one as new
import foms.services.orders.drawing_handover_view as old_handover
import foms.services.orders.drawing_remove_one as old
from models import Order
from tests.areas.drawing_as.rule_sides import both as same
from tests.areas.drawing_confirm.customer_send_sides import TODAY
from tests.areas.drawing_confirm.order_write_sides import SECOND, WriteSides, confirmed_order, status
from tests.areas.drawing_confirm.revision_sides import VIEWS, order_with, steps
from tests.support.drawing_fix_transfer_seed import key, make_user

PEOPLE = {"없음": None, "관리자": ("ADMIN", None), "도면": ("STAFF", "DRAWING"), "생산": ("STAFF", "PRODUCTION"),
          "영업": ("STAFF", "SALES"), "씨에스": ("STAFF", "CS"), "보기만": ("VIEWER", "SALES"), "협력사": ("PARTNER", None)}


@pytest.fixture
def writes(app: Any, monkeypatch: Any) -> WriteSides:
    """제품 취소와 도면 빼기의 옛 쪽과 새 쪽을 견주는 도구."""
    return WriteSides(app, monkeypatch)


@pytest.mark.parametrize("person", PEOPLE.values(), ids=PEOPLE)
@pytest.mark.parametrize("drawing", ["TRANSFERRED", "RETURNED", "CONFIRMED", "WAITING", None])
def test_remove_button(app: Any, person: Any, drawing: Any) -> None:
    """[빼기] 단추가 보이는 사람 · 상태 · 장 수가 같다."""
    user = person and SimpleNamespace(id=7, role=person[0], team=person[1], is_active=True, partner_org_id=None)
    rules = (old.can_remove_drawing_before_confirm, new.can_remove_drawing_before_confirm)
    seen = []
    for files in (None, [], [{"key": "a"}, {"key": " "}, "글"], [{"key": "a"}, {"key": "b"}]):
        sd = {"drawing_status": drawing, "drawing_current_files": files}
        seen.append(same(*rules, user, SimpleNamespace(id=1, structured_data=sd, partner_org_id=None)))
    may = bool(person) and person[1] in ("DRAWING", "SALES", None) and person[0] in ("STAFF", "ADMIN")
    assert seen == [False, False, False, may and drawing in ("TRANSFERRED", "RETURNED")]
    assert same(*rules, user, None) is False
    assert same(*rules, user, SimpleNamespace(id=1, structured_data=None, partner_org_id=None)) is False


def test_removed_since_last_transfer() -> None:
    """마지막 전달 뒤에 뺀 도면만 거른다. 이력이 어떤 차례로 쌓여도 같다."""
    lines: list[Any] = [{"action": "TRANSFER", "key": "t"}, {"action": "REMOVE", "key": " a "}, {"type": "REMOVE", "key": "b"},
                        {"action": "REMOVE"}, "글"]
    rules = (old.removed_keys_since_latest_transfer, new.removed_keys_since_latest_transfer)
    for history in itertools.chain.from_iterable(itertools.product(lines, repeat=n) for n in range(5)):
        assert sorted(old.removed_keys_since_latest_transfer(history)) == sorted(new.removed_keys_since_latest_transfer(history))
    assert same(*rules, [lines[1], lines[0], lines[2], "글"]) == {"b"}
    for strange in (None, "글", {}, 3):
        assert same(*rules, strange) == set()


@pytest.mark.parametrize("removed", [set(), {"a"}, {"a", "b"}, {""}])
def test_drop_removed(removed: set[str]) -> None:
    """뺀 도면만 빼고 차례를 지킨다."""
    files = [{"key": "b"}, {"key": " a "}, "글", {"name": "자리 없음"}, {"key": "c"}]
    same(old.drop_removed, new.drop_removed, files, removed)
    if removed == {"a"}:
        assert new.drop_removed(files, removed) == [files[0], *files[2:]]


@pytest.mark.parametrize("way", ["cancel", "remove"])
def test_order_gone_after_save(writes: WriteSides, staff: Any, monkeypatch: Any, way: str) -> None:
    """저장한 바로 뒤에 주문이 사라졌으면 화면 비우기와 도면방 글만 빠지고 답은 그대로다."""
    real = Session.get

    def get(session: Session, entity: Any, *args: Any, **named: Any) -> Any:
        """저장한 뒤로는 주문을 찾지 못한다."""
        return None if entity is Order and "commit" in writes.trace else real(session, entity, *args, **named)

    monkeypatch.setattr(Session, "get", get)
    if way == "cancel":
        seen = writes.cancel(staff.sales.id, confirmed_order(), SECOND, {"reason": "customer_change"})
    else:
        oid = order_with("TRANSFERRED", sheets=3, stage="DRAWING")
        seen = writes.remove(staff.drawer.id, oid, {"key": key(oid, "s1"), "reason": "서랍장을 빼기로 함"})
    assert status(seen) == 200 and "commit" in seen["trace"]
    assert not steps(seen, "invalidate_order_dashboard_families", "send_drawing_room_message", "emit_production_drawing_changed")


@pytest.mark.parametrize(("role", "team"), [("MANAGER", "PRODUCTION"), ("STAFF", "PRODUCTION"), ("MANAGER", "DRAWING")])
def test_manager_is_told_how_to_ask(both: Any, role: str, team: str) -> None:
    """담당이 아닌 관리 책임자에게만 긴급 권한을 알려 준다. 문 앞의 검사를 벗긴 view 로 안쪽 규칙까지 본다."""
    who = make_user("김철수", team=team, role=role).id
    oid = order_with("CONFIRMED")
    views = (inspect.unwrap(getattr(routes, VIEWS["request"])) for routes in (old_revision, new_revision))
    seen = both.views(*views, who, [{"json": {"note": "줄여 주세요", "target_drawing_keys": [key(oid, "s1")]}}], oid)
    assert seen["answer"][0][0] == 403 and ("긴급" in str(seen["answer"][0][1])) is (role == "MANAGER")
    assert "commit" not in seen["trace"]


def _handover(day: Any) -> dict[str, Any]:
    """시공일이 ``day`` 인 고객컨펌 단계 주문의 넘겨주기 칸."""
    sd = {"schedule": {"construction": {"date": day}}, "drawing_status": "CONFIRMED", "drawing_current_files": [{"key": "a"}]}
    order = SimpleNamespace(id=1, structured_data=sd, erp_stage_code="CONFIRM", status="CONFIRM", partner_org_id=None)
    return same(old_handover.build_handover_view, new_handover.build_handover_view, order, sd, drawing_status="CONFIRMED")


@pytest.mark.parametrize("day", ["2026-12-20", "2026-13-45", "글", None, 3])
def test_handover_deadline(app: Any, monkeypatch: Any, day: Any) -> None:
    """시공일이 없거나 달력에 없는 날이면 마감 칸을 비운다."""
    for module in (old_handover, new_handover):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
    seen = _handover(day)
    assert seen["show"] and bool(seen["deadline_md"]) is (day == "2026-12-20")


def test_handover_without_a_deadline(app: Any, monkeypatch: Any) -> None:
    """마감 날을 셈하지 못하면 그 칸만 비우고 나머지는 그대로 보여 준다."""
    def fail(_day: Any) -> None:
        """셈하지 못한다."""
        raise ValueError("셈할 수 없음")

    for module in (old_handover, new_handover):
        monkeypatch.setattr(module, "drawing_deadline", fail)
    assert _handover("2026-12-20")["deadline_md"] == ""
