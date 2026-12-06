"""기록 전용 outbox effect 계약 (SIDEFX-RECORDONLY-01).

운영 실측(2026-09-02): `CHANNEL_PUSH_RECORDED` 행이 **1,188행 DEAD**로 쌓여 있었다.
같은 기간 `CHANNELTALK_PUSH` OrderEvent 는 1,190건 — 즉 **모든 푸시 행이 죽었다**.

기능 손실은 없다(전송은 이 행이 만들어지기 전에 끝나고, 이력·이벤트는 같은 tx 에 쓰인다).
문제는 그 1,188행이 worker 로그와 DEAD 목록을 채워 **진짜 배달 실패를 덮는다**는 것이다.

이 스위트는 두 가지를 잠근다.

1. 러너가 `CHANNEL_PUSH_RECORDED` 를 등록한다(빠지면 다시 NoHandler → DEAD).
2. handler 는 **아무것도 하지 않는다** — 부수효과가 생기면 "기록 전용"이라는 규정이 깨진다.

음성 대조군: 등록되지 않은 effect_type 은 종전대로 :class:`NoHandlerError` 로 남아야 한다
(모든 미등록 타입을 조용히 통과시키는 구현으로 퇴화하면 배포 누락이 안 보인다).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from foms.services.orders.order_transition_service import COMMAND_REGISTRY
from foms.services.record_only_effects import (
    CHANNEL_PUSH_RECORDED_EFFECT_TYPE,
    HOLD_NOTIFICATION_EFFECT_TYPE,
    LOGISTICS_NOTIFICATION_EFFECT_TYPE,
    STAGE_NOTIFICATION_EFFECT_TYPE,
    handle_record_only,
)
from foms.services.record_only_effects import handle_unimplemented_consumer
from foms.services.sidefx_worker import NoHandlerError, dispatch, register_handler

_RUNNER_PATH = (
    Path(__file__).resolve().parents[2] / "tools" / "ops" / "run_domain_side_effect_outbox.py"
)


def _row(effect_type: str) -> Any:
    """claim 된 outbox 행 스텁(핸들러가 읽는 필드만)."""
    return SimpleNamespace(
        id=1, effect_type=effect_type, source_domain="ORDER_EVENT",
        payload={"order_id": 7, "push_kind": "measurement", "message_id": "m-1"},
    )


def test_record_only_handler_does_nothing_and_returns() -> None:
    """정상 반환 = worker 가 DONE 으로 끝낸다. 예외도, 부수효과도 없다."""
    row = _row(CHANNEL_PUSH_RECORDED_EFFECT_TYPE)
    before = dict(row.__dict__)

    assert handle_record_only(row) is None
    assert row.__dict__ == before, "기록 전용 handler 가 행을 건드렸다"


def _registered_effect_types() -> dict:
    """러너 main() 이 실제로 등록하는 effect_type→handler 를 뽑는다.

    소스에 문자열이 있는지가 아니라 **등록 결과**를 본다 — 주석만 남기고 호출을 지우는
    회귀를 잡기 위해서다. 엔진 생성 직전에 멈추므로 DB 는 건드리지 않는다.
    """
    spec = importlib.util.spec_from_file_location("sidefx_runner_ut", _RUNNER_PATH)
    assert spec and spec.loader
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)

    registered: dict[str, Any] = {}

    def _fake_register(effect_type: str, fn: Any, replace: bool = False) -> None:
        registered[effect_type] = fn

    original_register = runner.register_handler
    original_engine = runner.make_engine_from_env
    runner.register_handler = _fake_register
    runner.make_engine_from_env = lambda: (_ for _ in ()).throw(RuntimeError("stop here"))
    try:
        runner.main(["--once"])  # engine 생성에서 멈춘다 — 등록은 그 앞에서 끝난다
    finally:
        runner.register_handler = original_register
        runner.make_engine_from_env = original_engine
    return registered


def test_runner_registers_channel_push_recorded() -> None:
    """러너 main() 이 이 effect_type 을 등록한다(배선이 빠지면 red).

    소스에 문자열이 있는지가 아니라 **등록 결과**를 본다 — 주석만 남기고 호출을 지우는
    회귀를 잡기 위해서다.
    """
    spec = importlib.util.spec_from_file_location("sidefx_runner_ut", _RUNNER_PATH)
    assert spec and spec.loader
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)

    registered: dict[str, Any] = {}

    def _fake_register(effect_type: str, fn: Any, replace: bool = False) -> None:
        registered[effect_type] = fn

    original_register = runner.register_handler
    original_engine = runner.make_engine_from_env
    runner.register_handler = _fake_register
    runner.make_engine_from_env = lambda: (_ for _ in ()).throw(RuntimeError("stop here"))
    try:
        runner.main(["--once"])  # engine 생성에서 멈춘다 — 등록은 그 앞에서 끝난다
    finally:
        runner.register_handler = original_register
        runner.make_engine_from_env = original_engine

    assert CHANNEL_PUSH_RECORDED_EFFECT_TYPE in registered
    assert registered[CHANNEL_PUSH_RECORDED_EFFECT_TYPE] is runner.handle_record_only
    # 기존 배선도 함께 살아 있어야 한다(등록부를 갈아엎는 회귀 방지).
    for effect_type in ("STORAGE_DELETE", "GEOCODE", "ALIMTALK_SEND"):
        assert effect_type in registered


def test_unimplemented_consumer_handler_completes_without_delivering() -> None:
    """소비자 미구현 행도 DEAD 로 안 쌓인다 — 정상 반환이라 worker 가 DONE 으로 전이한다."""
    row = _row(STAGE_NOTIFICATION_EFFECT_TYPE)
    assert handle_unimplemented_consumer(row) is None


def test_record_only_and_unimplemented_are_not_the_same_handler() -> None:
    """두 상태를 한 함수로 뭉치면 소비자를 구현할 사람이 차이를 못 본다.

    "배달할 것이 원래 없다"(기록 전용)와 "받는 쪽을 아직 안 만들었다"(미구현)는 다르다.
    """
    assert handle_record_only is not handle_unimplemented_consumer


def test_registered_handler_set_is_closed(monkeypatch) -> None:
    """등록 목록 닫힌집합 — 진짜 소비자를 붙이면 여기서 빨개진다.

    그때 `handle_unimplemented_consumer` 등록을 걷어내라는 신호다. 안 걷으면 진짜 배달이
    그 자리에서 조용히 끝난다.
    """
    registered = _registered_effect_types()
    assert set(registered) == {
        "STORAGE_DELETE", "GEOCODE", "ALIMTALK_SEND",
        "MEAS_SAME_DAY_ALERT", "NOTIFICATION", "REGIONAL_AUTO_SHARE",
        CHANNEL_PUSH_RECORDED_EFFECT_TYPE, STAGE_NOTIFICATION_EFFECT_TYPE,
        LOGISTICS_NOTIFICATION_EFFECT_TYPE, HOLD_NOTIFICATION_EFFECT_TYPE,
    }
    for effect_type in (STAGE_NOTIFICATION_EFFECT_TYPE, LOGISTICS_NOTIFICATION_EFFECT_TYPE,
                        HOLD_NOTIFICATION_EFFECT_TYPE):
        assert registered[effect_type].__name__ == "handle_unimplemented_consumer"


def test_every_transition_effect_type_has_a_handler() -> None:
    """단계 전이 등록표가 남기는 effect_type 은 전부 러너에 handler 가 있다.

    2026-10-16: SET_LOGISTICS_STATUS 가 실제로 쓰이기 시작하자 LOGISTICS_NOTIFICATION 행이
    handler 없이 DEAD 로 쌓여 운영 `worker-heartbeat-daily` 가 10일 연속 빨갰다. 만드는 쪽
    (COMMAND_REGISTRY)과 받는 쪽(러너 등록)을 대조하는 계약이 없어서 못 잡았다.
    """
    registered = _registered_effect_types()
    produced = {cmd.effect_type for cmd in COMMAND_REGISTRY.values() if cmd.effect_type}
    assert produced, "COMMAND_REGISTRY 에서 effect_type 을 하나도 못 읽었다"
    missing = sorted(produced - set(registered))
    assert missing == [], f"handler 없이 DEAD 로 쌓일 effect_type: {missing}"


def test_unregistered_effect_type_still_fails_closed() -> None:
    """음성 대조군: 등록 안 된 타입은 종전대로 NoHandlerError.

    "모르는 타입은 그냥 통과"로 퇴화하면 배포 누락(handler 미등록)이 조용해진다.
    """
    register_handler(CHANNEL_PUSH_RECORDED_EFFECT_TYPE, handle_record_only, replace=True)
    with pytest.raises(NoHandlerError):
        dispatch(_row("EFFECT_THAT_NOBODY_REGISTERED"))
