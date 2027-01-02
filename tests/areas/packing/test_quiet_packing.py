"""패킹 단추와 공장마다 나눈 패킹 쓰기의 드문 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g

from foms.areas.packing.service import packing_entry as new_entry
from foms.areas.packing.service import packing_factory as new_factory
from foms.areas.packing.service.packing_request import PackingRequest
from foms.services.shipment import packing_entry as old_entry
from foms.services.shipment import packing_factory as old_factory

NOW = "2027-01-02T00:00:00+00:00"


@pytest.mark.parametrize("groups", [
    [],
    [{"factory": 2, "label": "2공장", "checked": 1, "total": 3}],
])
def test_split_order_without_own_factory_shows_no_button(groups: list, app, monkeypatch) -> None:
    user = SimpleNamespace(id=1, name="김철수")
    fake_db = SimpleNamespace(identity_map=SimpleNamespace(get=lambda key: SimpleNamespace(structured_data={})))
    replies = []
    for module in (old_entry, new_entry):
        monkeypatch.setattr(module, "packing_factories", lambda u: (1,))
        monkeypatch.setattr(module, "get_db", lambda: fake_db)
        monkeypatch.setattr(module, "packing_glance", lambda sd: {"present": True})
        monkeypatch.setattr(module, "factory_groups", lambda sd: groups)
    with app.test_request_context("/"):
        g.current_user = user
        replies.append(old_entry.packing_prod_entry(7))
        replies.append(new_entry.packing_prod_entry(7, user))
    assert replies == [None, None]


def _old_write(sd: dict[str, Any], updates: Any, add: Any, loaded: Any) -> tuple[Any, ...]:
    try:
        result = old_factory.apply_factory_write(
            sd, updates=updates, add=add, loaded=loaded, departed=False, mine=(1, 2), by_name="김철수",
            user_id=1, now_iso=NOW, new_key="custom_new")
    except old_factory.PackingRefusal as no:
        return ("refused", no.status, no.code, no.message, no.extra)
    return ("wrote", result, sd)


def _new_write(sd: dict[str, Any], updates: Any, add: Any, loaded: Any) -> tuple[Any, ...]:
    wanted = PackingRequest(updates=updates, add=add, departed=False, loaded=loaded,
                            label=(add or {}).get("label", ""), qty=(add or {}).get("qty", 1))
    writer = new_factory.Writer("김철수", 1, NOW, (1, 2))
    try:
        result = new_factory.apply_factory_write(sd, wanted, writer, new_key="custom_new")
    except new_factory.PackingRefusal as no:
        return ("refused", no.status, no.code, no.message, no.extra)
    return ("wrote", result, sd)


@pytest.mark.parametrize("updates, add, loaded", [
    (["이상한 값", None, 3], None, None),
    (["이상한 값"], {"label": "상판 유리", "qty": 2}, None),
    (None, None, 1),
    (None, None, 2),
    ([], {"label": "경첩", "qty": 1}, 2),
])
def test_odd_writes_match_old_code(updates: Any, add: Any, loaded: Any) -> None:
    doc: dict[str, Any] = {"shipment": {"packing": {"items": ["깨진 줄"], "updated_at": None}}}
    old = _old_write(copy.deepcopy(doc), updates, add, loaded)
    new = _new_write(copy.deepcopy(doc), updates, add, loaded)
    assert new == old
