"""AS 끝내기 · 완료 글 고치기 · 완료 취소를 옛 코드와 새 코드에 똑같이 보내면 답 · 저장 · 바깥 부름이 같다."""
from __future__ import annotations

from typing import Any

import pytest

from tests.areas._as_installer_support import (
    CANCEL,
    DONE,
    NEW_DONE,
    OLD_DONE,
    Scene,
    actions,
    break_save,
    codes,
    day,
    errors,
    twice,
)

NOTE = "경첩을 갈아 끼움"
#: 일 이름 → (메서드, 주소, 본문, 감사 기록 이름)
WORK = {
    "끝내기": ("POST", DONE, {"note": NOTE}, "AS_INSTALLER_DONE"),
    "고치기": ("PATCH", DONE, {"note": "손잡이도 갈아 끼움"}, "AS_INSTALLER_DONE_EDITED"),
    "취소": ("POST", CANCEL, {}, "AS_INSTALLER_DONE_CANCELED"),
}


def _do(scene: Scene, work: str, oid: int, **body: Any) -> int:
    method, url, usual, _action = WORK[work]
    return scene.ask(method, url.format(oid), json={**usual, **body})


def _finished(scene: Scene, *, by: str = "홍길동", worker: str = "홍길동") -> int:
    """그 사람이 방금 끝낸 AS."""
    oid = scene.open_as(worker=worker)
    scene.login(by)
    assert _do(scene, "끝내기", oid) == 200
    return oid


def test_finish_fix_and_cancel(client, monkeypatch) -> None:
    """끝내고, 고치고, 취소하고, 다시 끝낸다."""
    def story(scene: Scene) -> None:
        oid = _finished(scene)
        for work in ("고치기", "취소", "고치기", "취소", "끝내기", "끝내기"):
            _do(scene, work, oid)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 200, 200, 403, 403, 200, 409]
    assert [name for name in actions(result) if name.startswith("AS_INSTALLER")] == [
        "AS_INSTALLER_DONE", "AS_INSTALLER_DONE_EDITED", "AS_INSTALLER_DONE_CANCELED", "AS_INSTALLER_DONE"]
    assert [call[0] for call in result["바깥"]].count("캐시 비우기") == 4


@pytest.mark.parametrize("name, worker, visit, code", [
    ("홍길동", "홍길동", day(2), 200),  # 방문 날은 따지지 않는다
    ("김철수", "김철수", day(), 200),
    ("이영희", "홍길동", day(), 200),  # 사무실
    ("김철수", "홍길동", day(), 403),  # 남의 일정
    ("홍길동", None, day(), 403),  # 기사를 아직 안 정함
])
def test_who_may_finish(client, monkeypatch, name: str, worker: str | None, visit: str, code: int) -> None:
    def story(scene: Scene) -> None:
        oid = scene.open_as(worker=worker, visit=visit)
        scene.login(name)
        _do(scene, "끝내기", oid)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [code]
    assert ("AS_INSTALLER_DONE" in actions(result)) is (code == 200)


@pytest.mark.parametrize("work", ["고치기", "취소"])
@pytest.mark.parametrize("name, code", [("홍길동", 200), ("이영희", 200), ("김철수", 403)])
def test_who_may_change(client, monkeypatch, work: str, name: str, code: int) -> None:
    """쓴 사람과 사무실만 고치거나 취소한다."""
    def story(scene: Scene) -> None:
        oid = _finished(scene)
        scene.login(name)
        _do(scene, work, oid)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, code]
    if code == 403:
        assert errors(result) == ["다른 분이 쓴 완료 글은 고칠 수 없습니다."]


@pytest.mark.parametrize("work", ["고치기", "취소"])
def test_day_passed(client, monkeypatch, work: str) -> None:
    """끝낸 날이 지나면 쓴 사람은 못 고친다."""
    def story(scene: Scene) -> None:
        oid = _finished(scene)
        scene.change(oid, lambda sd: sd["as_lifecycle"]["cycles"][-1].update(completed_date=day(-1)))
        for name in ("홍길동", "이영희"):
            scene.login(name)
            _do(scene, work, oid)

    result = twice(client, monkeypatch, story)
    assert codes(result)[:2] == [200, 403]
    assert errors(result)[0] == "완료한 날이 지나 고칠 수 없습니다. 사무실에 알려 주세요."


@pytest.mark.parametrize("work", ["고치기", "취소"])
def test_finished_by_the_office_page(client, monkeypatch, work: str) -> None:
    """기사가 직접 끝낸 표시가 없으면 고치거나 취소하지 못한다."""
    def story(scene: Scene) -> None:
        oid = _finished(scene)
        scene.change(oid, lambda sd: sd["as_lifecycle"]["cycles"][-1].pop("installer_done_log_id"))
        _do(scene, work, oid)
        fresh = scene.open_as()
        scene.login("홍길동")
        _do(scene, work, fresh)

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 403, 403]


@pytest.mark.parametrize("work", list(WORK))
def test_missing_order_and_not_logged_in(client, monkeypatch, work: str) -> None:
    def story(scene: Scene) -> None:
        _do(scene, work, 1)
        scene.login("홍길동")
        _do(scene, work, 9999)

    result = twice(client, monkeypatch, story)
    assert codes(result)[0] in (302, 401) and codes(result)[1] == 404


@pytest.mark.parametrize("work", ["끝내기", "고치기"])
@pytest.mark.parametrize("note, code", [
    ("", 400), ("  \n ", 400), (None, 400), ("가" * 501, 400), ("<script>x</script>", 200), ("&" * 500, 200),
    ("가" * 500, 200), ("<b>굵게</b><img src=x onerror=y>", 200), (12, 200)])
def test_words(client, monkeypatch, work: str, note: Any, code: int) -> None:
    """빈 글 · 너무 긴 글은 거절하고, 받은 글은 똑같이 정리해 남긴다."""
    def story(scene: Scene) -> None:
        if work == "고치기":
            oid = _finished(scene)
        else:
            oid = scene.open_as()
            scene.login("홍길동")
        _do(scene, work, oid, note=note)

    assert codes(twice(client, monkeypatch, story))[-1] == code


@pytest.mark.parametrize("work", list(WORK))
def test_same_key_twice(client, monkeypatch, work: str) -> None:
    """같은 번호로 다시 오거나 같은 번호에 다른 내용이 와도 옛 코드와 똑같이 답하고 남긴다."""
    def story(scene: Scene) -> None:
        if work == "끝내기":
            oid = scene.open_as()
            scene.login("홍길동")
        else:
            oid = _finished(scene)
        for extra in ({}, {}, {"note": "다른 글", "why": "다른 내용"}):
            _do(scene, work, oid, idempotency_key="done-1", **extra)
        method, url, usual, _action = WORK[work]
        scene.ask(method, url.format(oid), json=usual, headers={"Idempotency-Key": "done-1"})

    result = twice(client, monkeypatch, story)
    assert codes(result)[-4] == 200
    if work == "끝내기":
        assert codes(result)[1] == 200 and codes(result)[2] == 409
        assert actions(result).count("AS_INSTALLER_DONE") == 1


@pytest.mark.parametrize("work", ["고치기", "취소"])
def test_second_look_after_the_lock(client, monkeypatch, work: str) -> None:
    """먼저 볼 때는 되었어도 잠근 뒤 다시 보아 안 되면 아무것도 남기지 않는다."""
    def only_first_time() -> Any:
        looks: list[int] = []

        def deny(*_args: Any) -> str:
            looks.append(1)
            return "" if len(looks) == 1 else "그사이 날이 지났습니다."
        return deny

    monkeypatch.setattr(f"{OLD_DONE}._deny_message", only_first_time())
    monkeypatch.setattr(f"{NEW_DONE}.deny_message", only_first_time())

    def story(scene: Scene) -> None:
        _do(scene, work, _finished(scene))

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 403] and errors(result) == ["그사이 날이 지났습니다."]
    assert WORK[work][3] not in actions(result)


@pytest.mark.parametrize("work, command", [
    ("끝내기", "complete_as_cycle"), ("고치기", "_run_sd_mutation"), ("취소", "reopen_as_cycle")])
def test_save_that_breaks(client, monkeypatch, work: str, command: str) -> None:
    def story(scene: Scene) -> None:
        if work == "끝내기":
            oid = scene.open_as()
            scene.login("홍길동")
        else:
            oid = _finished(scene)
        with monkeypatch.context() as patch:
            break_save(patch, OLD_DONE, NEW_DONE, command)
            _do(scene, work, oid)

    result = twice(client, monkeypatch, story)
    assert codes(result)[-1] == 500 and WORK[work][3] not in actions(result)


def test_order_without_as(client, monkeypatch) -> None:
    """AS 를 접수하지 않은 주문은 세 일 모두 거절한다."""
    def story(scene: Scene) -> None:
        oid = scene.order()
        for name in ("홍길동", "이영희"):
            scene.login(name)
            for work in WORK:
                _do(scene, work, oid)

    result = twice(client, monkeypatch, story)
    assert set(codes(result)) <= {403, 409}
