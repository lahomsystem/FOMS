"""전달 취소 가드 시험 — 빼기 뒤 전달을 취소하면 도면 0장인 TRANSFERRED 가 남는 길을 막는다.

1차 전달 [A] → 2차 전달 [A, B](previous=[A]) → A 빼기 → 현재 [B] → 전달 취소 = 남는 도면이 없어 409.
"""
from __future__ import annotations

import copy

from db import db_session
from models import Order
from tests.domains.test_drawing_remove_one_before_confirm import _login, _order, _remove, _sd, _user, sent  # noqa: F401


def _two_transfers(client):
    _login(client, _user("ADMIN", "ADMIN"))
    oid, (ka, kb) = _order()
    o = db_session.get(Order, oid)
    sd = copy.deepcopy(o.structured_data)
    sd["drawing_transfer_history"] = [
        {"action": "TRANSFER", "mode": "APPEND", "files": [{"key": ka}], "previous_current_files": []},
        {"action": "TRANSFER", "mode": "APPEND", "files": [{"key": kb}],
         "previous_current_files": [{"key": ka, "filename": "1.png"}]},
    ]
    o.structured_data = sd
    db_session.commit()
    return oid, ka, kb


def test_빼고_나면_남는_도면이_없는_전달_취소는_409고_아무것도_안_바뀐다(client, sent):
    oid, ka, kb = _two_transfers(client)
    assert _remove(client, oid, ka).status_code == 200
    before = copy.deepcopy(_sd(oid))
    res = client.post(f"/api/orders/{oid}/cancel-transfer", json={})
    assert res.status_code == 409, res.get_json()
    body = res.get_json()
    assert body["success"] is False
    assert body["message"] == "전달을 취소하면 남는 도면이 없어요. 전달 취소 대신 고친 도면을 다시 보내 주세요."
    assert _sd(oid) == before


def test_빼고도_남는_도면이_있으면_전달_취소는_그대로_된다(client, sent):
    oid, ka, kb = _two_transfers(client)
    o = db_session.get(Order, oid)
    sd = copy.deepcopy(o.structured_data)
    kc = f"orders/{oid}/drawing_wizard/exports/3.png"
    sd["drawing_transfer_history"][1]["previous_current_files"].append({"key": kc, "filename": "3.png"})
    o.structured_data = sd
    db_session.commit()
    assert _remove(client, oid, ka).status_code == 200
    res = client.post(f"/api/orders/{oid}/cancel-transfer", json={})
    assert res.status_code == 200, res.get_json()
    assert [f["key"] for f in _sd(oid)["drawing_current_files"]] == [kc]
