"""환경값을 읽는 작은 함수와 잠금 · 캐시 이름이 옛 코드와 새 코드에서 같은지 본다.

이름이 다르면 옛 코드와 새 코드가 함께 도는 동안 같은 일을 두 번 하고, 환경값을 다르게 읽으면 막아야 할 때 못 막는다.
"""
from __future__ import annotations

from types import ModuleType

import pytest

import foms.areas.ai_staff.service.evals.resume as new_resume
import foms.areas.assistant.service.ai.call as new_call
import foms.areas.assistant.service.ai.spend as new_spend
import foms.areas.assistant.service.handoff_learning.photos as new_learning_photos
import foms.areas.assistant.service.image.preread as new_preread
import foms.areas.assistant.service.loop as new_loop
import foms.areas.assistant.service.memo as new_memo
import foms.areas.assistant.service.read_budget as new_budget
import foms.areas.assistant.service.realtime as new_realtime
import foms.areas.assistant.service.send.reply as new_send
import foms.areas.assistant.service.send.view as new_view
import foms.services.ai_staff.evals_resume as old_resume
import foms.services.cs_agent.brain as old_call
import foms.services.cs_agent.brain_spend as old_spend
import foms.services.cs_agent.handoff_learning_photos as old_learning_photos
import foms.services.cs_agent.image_preread as old_preread
import foms.services.cs_agent.loop as old_loop
import foms.services.cs_agent.memo as old_memo
import foms.services.cs_agent.read_budget as old_budget
import foms.services.cs_agent.realtime as old_realtime
import foms.services.cs_agent.send as old_send
import foms.services.cs_agent.send_view as old_view
from foms.services.cs_agent.image_settings import MODE_FIELD

#: 비었거나, 빈칸이 섞였거나, 꼴이 틀린 값까지.
VALUES = [None, "", "  ", "0", " 0 ", "1", "25", " 25.5 ", "-3", "NaN", "Infinity", "abc", "a, b ,,c", " , ", "https://foms.example/", " https://foms.example// ",
          "http://foms.example", "production", " production ", "PRODUCTION", "staging", "foms-production", "FOMS-STAGING", "app_1234567890abcdef", " 0123456789abcdef01234567 "]


def _said(work) -> tuple[str, str]:
    """답이나 오류를 견줄 수 있는 꼴로."""
    try:
        return "답", repr(work())
    except Exception as err:
        return type(err).__name__, str(err)


def _same_for_every_value(monkeypatch: pytest.MonkeyPatch, name: str, old, new) -> set[str]:
    said = set()
    for value in VALUES:
        monkeypatch.delenv(name, raising=False)
        if value is not None:
            monkeypatch.setenv(name, value)
        before = _said(old)
        assert _said(new) == before, (name, value)
        said.add(repr(before))
    return said


@pytest.mark.parametrize(("old", "new", "name"), [
    (old_preread, new_preread, "PREREAD_LOCK_KEY"),
    (old_loop, new_loop, "LEADER_LOCK_KEY"),
    (old_realtime, new_realtime, "REALTIME_LOCK_KEY"),
    (old_budget, new_budget, "_BUDGET_KEY_PREFIX"),
])
def test_locks_and_cache_names_are_the_same(old: ModuleType, new: ModuleType, name: str) -> None:
    assert getattr(new, name) == getattr(old, name)


def test_the_daily_cap_is_read_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(_same_for_every_value(monkeypatch, old_spend.DAILY_CAP_ENV, old_spend.daily_cap_usd, new_spend.daily_cap_usd)) > 3
    for value in VALUES:
        given = {} if value is None else {old_spend.DAILY_CAP_ENV: value}
        assert _said(lambda given=given: new_spend.daily_cap_usd(given)) == _said(lambda given=given: old_spend.daily_cap_usd(given))


def test_the_key_check_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    for need in (True, False):
        said = _same_for_every_value(monkeypatch, old_call.KEY_ENV, lambda need=need: old_call._check_environment(need_key=need),
                                     lambda need=need: new_call._check_environment(need_key=need))
        assert len(said) == (2 if need else 1)


def test_test_chats_are_read_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    def ids(module):
        return lambda: sorted(module.env_test_chat_ids())
    assert len(_same_for_every_value(monkeypatch, old_memo.TEST_CHAT_IDS_ENV, ids(old_memo), ids(new_memo))) > 3


def test_production_is_told_apart_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """환경 이름과 프로젝트 이름의 모든 짝. 틀리면 스테이징이 진짜 손님 상담에 글을 쓴다."""
    seen = set()
    projects = [None, "", "foms-production", " foms-production ", "FOMS-STAGING", "FOMS-PRODUCTION", "production", old_memo.PRODUCTION_PROJECT_SUFFIX,
                "x" + old_memo.PRODUCTION_PROJECT_SUFFIX, " x" + old_memo.PRODUCTION_PROJECT_SUFFIX + " "]
    for project in projects:
        for env in (None, "production", " production ", "staging", ""):
            for name, value in (("RAILWAY_PROJECT_NAME", project), ("RAILWAY_ENVIRONMENT_NAME", env), ("FOMS_ENV", env)):
                monkeypatch.delenv(name, raising=False)
                if value is not None:
                    monkeypatch.setenv(name, value)
            for given in (None, "production", "staging"):
                before = _said(lambda given=given: old_memo.is_production(given))
                assert _said(lambda given=given: new_memo.is_production(given)) == before, (project, env, given)
                seen.add(before)
    assert seen == {("답", "True"), ("답", "False")}


def test_photos_are_sent_along_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    for mode in ("off", "note", "draft", None):
        cfg = {MODE_FIELD: mode}
        _same_for_every_value(monkeypatch, old_learning_photos.ENV, lambda cfg=cfg: old_learning_photos.photos_on(cfg),
                              lambda cfg=cfg: new_learning_photos.photos_on(cfg))


def test_the_foms_address_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    said = _same_for_every_value(monkeypatch, old_view.BASE_URL_ENV, lambda: old_view._foms_url("/a"), lambda: new_view._foms_url("/a"))
    assert len(said) == 2


def test_buttons_are_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """작은 창 단추와, 앱 번호가 없을 때 대신 다는 링크 단추."""
    assert len(_same_for_every_value(monkeypatch, old_send.WAM_APP_ENV, lambda: old_send._wam_buttons(7), lambda: new_send._wam_buttons(7))) > 1
    for app in ("", "0123456789abcdef01234567"):
        monkeypatch.setenv(old_send.WAM_APP_ENV, app)
        for given in ({}, {"path": old_send.PATH_WAM}):
            said = _same_for_every_value(monkeypatch, old_send.BASE_URL_ENV, lambda given=given: old_send.memo_buttons(7, "uc-7", **given),
                                         lambda given=given: new_send.memo_buttons(7, "uc-7", **given))
            assert len(said) == (1 if app and given else 2)


def test_the_folder_counted_for_saved_scores_is_the_same() -> None:
    assert new_resume._SERVICES == old_resume._SERVICES
