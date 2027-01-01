"""마지막 날 [제작 완료]를 같은 멱등 열쇠로 다시 보내면 409 가 났다(Opus 검토 빈틈 6).

첫 요청이 주문을 시공 대기로 옮긴 뒤 같은 열쇠로 다시 오면(망이 끊겨 화면이 다시 보냄) 날짜 완료 게이트가 단계 검사에서
409 ``INVALID_STAGE`` 를 냈다. [제작 완료](``complete_production``)는 영수증이 있으면 게이트를 건너뛰고 엔진 replay 로 같은 답을
주는데(사장님 2026-11-29 답 78), 날짜 완료 API 에는 그 처리가 빠져 있었다.

되돌리면 실패: 같은 열쇠 두 번째가 409. 음성 대조군 — 다른 열쇠로 다시 보내면 지금처럼 409 ``INVALID_STAGE``(새 요청은 게이트를
그대로 탄다) · 이벤트 · 단계 이력은 한 번만.
"""
from __future__ import annotations

import pytest

from tests.domains.test_production_date_done_api import D16, D17, _done, _events, people, split_order  # noqa: F401 - 픽스처
from tests.support.production_part_claim_seed import fresh, login

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


def _send(client, oid: int, day: str, key: str):
    return client.post(f"/api/orders/{oid}/production/date-done", json={"date": day, "done": True, "idempotency_key": key})


def _finish_first_day(client, seed, people) -> None:
    _done(seed, range(4), people["insp"])
    login(client, people["insp"])
    assert _send(client, seed.id, D16, "first").status_code == 200


def test_last_day_same_key_replays_200(client, people):
    seed = split_order()
    _finish_first_day(client, seed, people)
    first = _send(client, seed.id, D17, "last")
    assert first.status_code == 200 and first.get_json()["data"]["final"] is True
    version = int(fresh(seed.id).mutation_version or 0)
    again = _send(client, seed.id, D17, "last")
    body = again.get_json()
    assert again.status_code == 200, body
    assert body["success"] is True and body["data"]["final"] is True and body["data"]["changed"] is False
    assert body["data"]["stage"] == "CONSTRUCTION"
    assert int(fresh(seed.id).mutation_version or 0) == version          # 다시 쓰지 않는다
    assert len(_events(seed.id, "PRODUCTION_COMPLETED")) == 1


def test_control_new_key_after_last_day_is_still_invalid_stage(client, people):
    seed = split_order()
    _finish_first_day(client, seed, people)
    assert _send(client, seed.id, D17, "last").status_code == 200
    other = _send(client, seed.id, D17, "other")
    assert other.status_code == 409 and other.get_json()["data"]["code"] == "INVALID_STAGE"
    assert len(_events(seed.id, "PRODUCTION_COMPLETED")) == 1


def test_key_in_header_replays_200(client, people):
    """화면은 열쇠를 머리글로 보낸다 — 몸에 적은 열쇠와 같은 처리."""
    seed = split_order()
    _finish_first_day(client, seed, people)
    url, body = f"/api/orders/{seed.id}/production/date-done", {"date": D17, "done": True}
    answers = [client.post(url, json=body, headers={"Idempotency-Key": "last"}) for _ in range(2)]
    assert [a.status_code for a in answers] == [200, 200], answers[1].get_json()
    assert [a.get_json()["data"]["changed"] for a in answers] == [True, False]
    assert len(_events(seed.id, "PRODUCTION_COMPLETED")) == 1
