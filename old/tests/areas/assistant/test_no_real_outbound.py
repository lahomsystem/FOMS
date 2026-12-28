"""상담 바퀴 셋을 돌려도 진짜 바깥으로는 하나도 나가지 않는지 본다.

진짜 접속은 ``tests/conftest.py`` 의 바깥 막이가 붙잡아 실패로 만든다(코드가 오류를 삼켜도)."""

from __future__ import annotations

import httpx
import pytest
import requests

from tests.areas.assistant.support.outbound import DOORS, Doors
from tests.areas.assistant.support.scenes import ENV, SCENES, SIDES, run

#: 바퀴 → (장면, 지나가야 할 문)
WHEELS = {
    **dict.fromkeys(("pass", "tick"), ("새 질문에 초안과 메모", {"requests", "ai", "queue", "push"})),
    "preread": ("사진 있는 상담", {"requests", "ai"}),
}


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("wheel", WHEELS)
def test_everything_goes_through_the_fake_doors(app, monkeypatch, wheel, side):
    name, doors = WHEELS[wheel]
    done = run(monkeypatch, SCENES[name], wheel, side)
    assert {kind for kind in ("requests", "ai", "queue", "push") if done.doors.count(kind)} == doors


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("wheel", WHEELS)
def test_without_keys_nothing_is_asked(app, monkeypatch, wheel, side):
    for name in [name for name in ENV if "KEY" in name or "SECRET" in name]:
        monkeypatch.setitem(ENV, name, "")
    done = run(monkeypatch, SCENES[WHEELS[wheel][0]], wheel, side)
    stopped = {"read": 0, "failed": 1} if wheel == "preread" else {"halted": {"not_configured": 1}}
    [(kind, answer)] = done.returned
    told = answer if wheel == "preread" else answer["drafting"]
    assert kind == "답" and {name: told[name] for name in stopped} == stopped
    assert (done.sent, done.left) == ([], [])


def test_unknown_address_fails_on_the_spot(monkeypatch):
    doors = Doors().install(monkeypatch)
    with pytest.raises(pytest.fail.Exception, match="정해 둔 답이 없는"):
        requests.get("https://unknown.example/x", timeout=1)
    assert doors.unknown == ["GET unknown.example/x"] and set(DOORS) >= {"requests", "ai", "push"}


def test_alimtalk_road_is_closed(monkeypatch):
    doors = Doors().install(monkeypatch)
    with pytest.raises(pytest.fail.Exception, match="정해 둔 답이 없는"), httpx.Client() as client:
        client.post("https://alimtalk.example/send")
    assert doors.unknown == ["POST alimtalk.example/send"]
