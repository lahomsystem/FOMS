"""AS 방문 결과(완결 · 미결)를 옛 코드와 새 코드에 똑같이 보내면 답 · 저장 · 바깥 부름이 같다."""
from __future__ import annotations

import importlib
from typing import Any

import pytest

from tests.areas._as_installer_support import (
    CANCEL,
    DONE,
    NEW_VERDICT,
    OLD_VERDICT,
    VERDICT,
    Scene,
    actions,
    break_save,
    codes,
    day,
    errors,
    twice,
)


def _send(scene: Scene, oid: int, verdict: Any, **body: Any) -> int:
    return scene.ask("POST", VERDICT.format(oid), json={"verdict": verdict, **body})


@pytest.mark.parametrize("name", ["홍길동", "이영희", "김철수"])
@pytest.mark.parametrize("verdict", ["resolved", "unresolved"])
def test_assigned_installer_and_office_decide(client, monkeypatch, verdict: str, name: str) -> None:
    """맡은 기사(AS 담당이든 아니든)와 사무실은 정할 수 있다."""
    def story(scene: Scene) -> None:
        oid = scene.open_as(worker="김철수" if name == "김철수" else "홍길동")
        scene.login(name)
        _send(scene, oid, verdict, text="경첩을 <b>갈았음</b><script>x</script>", round=1)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200]
    assert result["답"][0][3]["data"]["completed"] is (verdict == "resolved")
    assert actions(result)[-1] == "AS_ROUND_VERDICT"
    assert [call[0] for call in result["바깥"]][-2:] == ["확정", "캐시 비우기"]


def test_words_may_be_left_out(client, monkeypatch) -> None:
    def story(scene: Scene) -> None:
        for verdict in ("resolved", "UNRESOLVED "):
            oid = scene.open_as()
            scene.login("홍길동")
            _send(scene, oid, verdict)

    assert codes(twice(client, monkeypatch, story)) == [200, 200]


@pytest.mark.parametrize("name, worker, visit, code", [
    ("김철수", "홍길동", None, 403),  # 맡은 AS 가 없는 시공 기사
    ("홍길동", "김철수", None, 403),  # 남의 일정
    ("홍길동", None, None, 403),  # 기사를 아직 안 정함
    ("홍길동", "홍길동", day(1), 403),  # 방문 전
    ("홍길동", "홍길동", "", 403),  # 방문일을 안 정함
    ("홍길동", "홍길동", day(-3), 200),  # 방문일이 지남
])
def test_who_and_when(client, monkeypatch, name: str, worker: str | None, visit: str | None, code: int) -> None:
    def story(scene: Scene) -> None:
        oid = scene.open_as(worker=worker, visit=visit)
        scene.login(name)
        _send(scene, oid, "resolved", text="고침")
        _send(scene, oid, "unresolved", text="못 고침", round=7)

    result = twice(client, monkeypatch, story)
    assert codes(result)[0] == code
    assert ("AS_ROUND_VERDICT" in actions(result)) is (code == 200)


def test_not_logged_in_and_missing_order(client, monkeypatch) -> None:
    def story(scene: Scene) -> None:
        _send(scene, 1, "resolved")
        scene.login("홍길동")
        _send(scene, 9999, "틀린 값")

    result = twice(client, monkeypatch, story)
    assert codes(result)[0] in (302, 401) and codes(result)[1] == 404


@pytest.mark.parametrize("body", [
    {}, {"verdict": "maybe"}, {"verdict": None}, {"verdict": "resolved", "round": "둘"},
    {"verdict": "resolved", "round": [1]}, {"verdict": "resolved", "text": "가" * 10_001},
    {"verdict": "unresolved", "text": "가" * 100_001},
])
def test_wrong_words_are_refused(client, monkeypatch, body: dict) -> None:
    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        scene.ask("POST", VERDICT.format(oid), json=body)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [400]
    assert "AS_ROUND_VERDICT" not in actions(result)


def test_body_that_is_not_json(client, monkeypatch) -> None:
    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        scene.ask("POST", VERDICT.format(oid), data="그냥 글")

    assert codes(twice(client, monkeypatch, story)) == [400]


@pytest.mark.parametrize("verdict", ["resolved", "unresolved"])
@pytest.mark.parametrize("in_header", [True, False])
def test_same_key_twice(client, monkeypatch, verdict: str, in_header: bool) -> None:
    """같은 번호로 다시 오면 처음 답을 주고, 내용이 다르면 거절한다."""
    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        extra = {"headers": {"Idempotency-Key": "visit-1"}} if in_header else {}
        for text in ("고침", "고침", "다른 글"):
            body = {"verdict": verdict, "text": text}
            if not in_header:
                body["idempotency_key"] = "visit-1"
            scene.ask("POST", VERDICT.format(oid), json=body, **extra)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 200, 409]
    first, again = (answer[3]["data"] for answer in result["답"][:2])
    assert again == {**first, "replayed": True}
    assert actions(result).count("AS_ROUND_VERDICT") == 1
    assert [call[0] for call in result["바깥"]].count("캐시 비우기") == 1


@pytest.mark.parametrize("verdict", ["resolved", "unresolved"])
def test_same_key_found_only_after_the_lock(client, monkeypatch, verdict: str) -> None:
    """둘이 거의 동시에 와서 잠근 뒤에야 찾은 같은 요청도 처음 답을 준다."""
    route = "foms.areas.as_installer.routes.verdict"

    def send_as_if_nothing_was_saved_yet(scene: Scene, oid: int) -> None:
        looks: list[str] = []
        real_check = importlib.import_module(OLD_VERDICT)._check

        def old_check(*args: Any) -> None:
            looks.append("확인")
            if looks.count("확인") > 1:
                real_check(*args)

        with monkeypatch.context() as patch:
            for name in (f"{OLD_VERDICT}._replay_if_seen", f"{route}.seen_answer"):
                patch.setattr(name, lambda *_a: looks.append("영수증"))
            patch.setattr(f"{OLD_VERDICT}._check", old_check)
            patch.setattr(f"{route}.check_verdict", lambda *_a: looks.append("확인"))
            patch.setattr(f"{OLD_VERDICT}.current_cycle", lambda _sd: None)  # 아직 안 끝난 건으로 본다
            patch.setattr(f"{route}.closes_case", lambda _sd, wanted: wanted == "resolved")
            _send(scene, oid, verdict, text="고침", idempotency_key="visit-2")
        assert looks == ["영수증", "확인"]

    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        _send(scene, oid, verdict, text="고침", idempotency_key="visit-2")
        send_as_if_nothing_was_saved_yet(scene, oid)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 200]
    assert result["답"][1][3]["data"] == {**result["답"][0][3]["data"], "replayed": True}
    assert actions(result).count("AS_ROUND_VERDICT") == 1


def test_already_decided_and_round_moved(client, monkeypatch) -> None:
    """누가 먼저 정했는지에 따라 글이 다르고, 보던 회차가 바뀌었으면 거절한다."""
    def story(scene: Scene) -> None:
        for first, second in (("홍길동", "홍길동"), ("홍길동", "이영희"), ("이영희", "홍길동")):
            oid = scene.open_as()
            scene.login(first)
            _send(scene, oid, "resolved", text="고침")
            scene.login(second)
            _send(scene, oid, "unresolved")
        oid = scene.open_as()
        scene.login("홍길동")
        _send(scene, oid, "unresolved", round=3)
        _send(scene, oid, "unresolved", round=1)
        _send(scene, oid, "resolved", round=1)
        _send(scene, oid, "resolved", round="2")

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 409, 200, 409, 200, 409, 409, 200, 409, 403]
    assert errors(result)[:3] == ["이미 완결로 정했습니다.", "홍길동 기사님이 이미 정했습니다.", "사무실에서 이미 정했습니다."]


@pytest.mark.parametrize("verdict", ["resolved", "unresolved"])
def test_deciding_a_finished_case_only_adds_a_line(client, monkeypatch, verdict: str) -> None:
    """먼저 끝낸 AS 에 결과를 정하면 기록만 덧붙는다."""
    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        scene.ask("POST", DONE.format(oid), json={"note": "경첩을 갈았음"})
        _send(scene, oid, verdict, text="확인함")
        scene.ask("POST", CANCEL.format(oid), json={})

    result = twice(client, monkeypatch, story)
    assert codes(result)[:2] == [200, 200]
    assert result["답"][1][3]["data"]["completed"] is False


@pytest.mark.parametrize("verdict", ["resolved", "unresolved"])
def test_second_look_after_the_lock(client, monkeypatch, verdict: str) -> None:
    """먼저 볼 때는 되었어도 잠근 뒤 다시 보아 안 되면 아무것도 남기지 않는다."""
    monkeypatch.setattr(f"{OLD_VERDICT}.installer_verdict_denial", _second_time_only())
    monkeypatch.setattr(f"{NEW_VERDICT}.installer_verdict_denial", _second_time_only())

    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        _send(scene, oid, verdict, text="고침")

    result = twice(client, monkeypatch, story)
    assert codes(result) == [403] and errors(result) == ["그사이 기사가 바뀌었습니다."]
    assert "AS_ROUND_VERDICT" not in actions(result)


def _second_time_only() -> Any:
    """처음에는 된다고 하고 두 번째부터 안 된다고 하는 가짜 판정."""
    looks: list[int] = []

    def denial(*_args: Any) -> str:
        looks.append(1)
        return "" if len(looks) == 1 else "그사이 기사가 바뀌었습니다."
    return denial


@pytest.mark.parametrize("verdict, command", [("resolved", "complete_as_cycle"), ("unresolved", "_run_sd_mutation")])
def test_save_that_breaks(client, monkeypatch, verdict: str, command: str) -> None:
    break_save(monkeypatch, OLD_VERDICT, NEW_VERDICT, command)

    def story(scene: Scene) -> None:
        oid = scene.open_as()
        scene.login("홍길동")
        _send(scene, oid, verdict, text="고침")

    result = twice(client, monkeypatch, story)
    assert codes(result) == [500] and "AS_ROUND_VERDICT" not in actions(result)
