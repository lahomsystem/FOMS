"""상담 AI Opus · Sonnet 자동 최신화(설계서 2026-12-22-brain-auto-latest-model) — 고르기 · 시험 · 바꾸기 · 되돌리기 · 돈 · 화면.

가짜 클라이언트로만 본다(네트워크 · 키 없음). 손님 글은 없다.
"""

from __future__ import annotations

import ast
import datetime
import pathlib
from decimal import Decimal
from types import SimpleNamespace

import anthropic
import pytest

from db import db_session
from foms.services.cs_agent import brain, latest_model_check, latest_models, panel
from foms.services.cs_agent import brain_price as price
from foms.services.cs_agent import settings as st
from foms.services.cs_agent import turns
from foms.services.cs_agent.brain_models import MODEL, MODEL_HAIKU, MODEL_SONNET, model_name, parse_model
from foms.services.cs_agent.brain_spend import LEARNING_SPEND_KEY, SPEND_KEY, BrainUnavailable
from foms.services.cs_agent.latest_model_settings import AUTO_FIELD
from foms.services.cs_agent.learning_brain import call_learning
from foms.services.cs_agent.settings import read_settings
from models import Notification, SecurityLog, SystemSetting
from tests.domains.test_cs_brain import NOW, FakeClient, answer, api_error, message, request, usage

OPUS, SONNET = "claude-opus-5-6", "claude-sonnet-5-6"
NEXT_DAY = NOW + datetime.timedelta(days=1)
GOOD = answer(intent="other", evidence_ids=["trial-hours"], draft="합성 답 — 오후 6시까지입니다")


def info(model_id, *, lifecycle="active", missing=None):
    """모델 목록 한 줄(SDK ``ModelInfo`` 의 읽는 칸만)."""
    yes = SimpleNamespace(supported=True)
    caps = SimpleNamespace(effort=SimpleNamespace(low=yes, medium=yes, high=yes, max=yes), image_input=yes,
                           structured_outputs=yes, thinking=SimpleNamespace(types=SimpleNamespace(adaptive=yes)))
    if missing:
        setattr(caps, missing, SimpleNamespace(supported=False))
    return SimpleNamespace(id=model_id, lifecycle=lifecycle, capabilities=caps, line=None)


class Client(FakeClient):
    """모델마다 답을 정하는 가짜 클라이언트. ``by_model`` 에 없는 모델은 정상 답."""

    def __init__(self, models=(), **by_model):
        super().__init__()
        self.listed = 0
        self.by_model = {key.replace("_", "-"): value for key, value in by_model.items()}
        self.models = SimpleNamespace(list=self._list)
        self.beta.messages.create = self._create
        self._models = models

    def _list(self):
        self.listed += 1
        return iter(self._models)

    def _create(self, **params):
        self.beta.messages.calls.append(params)
        outcome = self.by_model.get(params["model"], GOOD)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome if not isinstance(outcome, str) else message(outcome, model=params["model"])

    @property
    def sent(self):
        return [call["model"] for call in self.calls]


def bad_request():
    return api_error(anthropic.BadRequestError, 400, "invalid_request_error", "합성 거절")


def schema_failed(model=OPUS):
    broken = message("{", model=model)
    broken.stop_reason = "schema_enforcement_failed"
    return broken


def put(value):
    db_session.merge(SystemSetting(setting_key=latest_models.LATEST_KEY, setting_value=value))
    db_session.commit()


def using(model=OPUS, previous=MODEL, strikes=0):
    put({"opus": {"model": model, "previous": previous, "strikes": strikes}})


def stored():
    return db_session.get(SystemSetting, latest_models.LATEST_KEY, populate_existing=True).setting_value


def usd(key):
    row = db_session.get(SystemSetting, key, populate_existing=True)
    return Decimal(0) if row is None else Decimal(row.setting_value["usd"])


def notes():
    return db_session.query(Notification).filter_by(notification_type=latest_models.NOTIFY_MODEL_CHANGED).all()


def panel_on(**extra):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={
        **st.DEFAULTS, "learning_cap_usd_panel": "5.00", **extra}))
    db_session.merge(SystemSetting(setting_key=turns.SWITCH_KEY, setting_value={"loop": "on", "draft": "memo"}))
    db_session.commit()


def draft(client):
    return brain.draft_reply(request(knowledge=latest_model_check._KNOWLEDGE), client=client, session=db_session, now=NOW)  # noqa: SLF001


def check(client, now=NOW):
    return latest_model_check.run_latest_models(db_session, now=now, client=client)


@pytest.fixture(autouse=True)
def _env(app, monkeypatch):
    monkeypatch.setenv(brain.DAILY_CAP_ENV, "5")
    monkeypatch.setattr(brain, "_sleep", lambda _seconds: None)


# ── 이름 · 고르기 ────────────────────────────────────────────────────────
@pytest.mark.parametrize("name,parsed", [
    (OPUS, ("opus", (5, 6))), ("claude-opus-6", ("opus", (6, 0))), ("claude-sonnet-5-10", ("sonnet", (5, 10))),
    ("claude-opus-5-6-20261201", None), ("claude-opus-6-preview", None), ("claude-fable-5-2", None), (None, None)])
def test_only_plain_numbered_names_are_read(name, parsed):
    assert parse_model(name) == parsed


def test_only_higher_active_models_that_take_our_request_shape_are_candidates():
    listed = [info("claude-opus-5-5"), info("claude-opus-5"), info("claude-opus-5-9"), info("claude-opus-5-10"),
              info("claude-opus-6"), info("claude-opus-6-1", lifecycle="deprecated"),
              info("claude-opus-6-2", missing="structured_outputs"), info("claude-opus-6-3", missing="image_input"),
              info("claude-opus-6-4-20270101"), info("claude-opus-7-preview"), info(SONNET),
              SimpleNamespace(id="claude-opus-8", lifecycle="active", capabilities=None, line=None)]
    assert latest_model_check.candidates(listed, "opus", MODEL, frozenset()) == [
        "claude-opus-6", "claude-opus-5-10", "claude-opus-5-9"]
    assert latest_model_check.candidates(listed, "opus", MODEL, frozenset({"claude-opus-6"}))[0] == "claude-opus-5-10"


# ── 찾기 · 시험 · 바꾸기 ─────────────────────────────────────────────────
def test_both_families_move_to_the_new_model_after_one_trial_each_and_the_owner_is_told():
    panel_on()
    client = Client([info(OPUS), info(SONNET), info("claude-haiku-6")])
    assert check(client) == {"opus": OPUS, "sonnet": SONNET}
    assert client.sent == [OPUS, SONNET]
    resolved = [latest_models.resolve(db_session, model).model for model in (MODEL, MODEL_SONNET, MODEL_HAIKU)]
    assert resolved == [OPUS, SONNET, MODEL_HAIKU]  # Haiku 는 그대로
    assert usd(LEARNING_SPEND_KEY) == usd(SPEND_KEY) > 0  # 시험 돈은 두 줄 모두에 센다
    assert [note.title for note in notes()] == ["상담 AI 모델이 바뀌었습니다: Opus 5.5 → Opus 5.6",
                                                "상담 AI 모델이 바뀌었습니다: Sonnet 5.5 → Sonnet 5.6"]
    assert db_session.query(SecurityLog).filter_by(action=latest_models.NOTIFY_MODEL_CHANGED).count() == 2
    result = draft(client)
    assert client.sent[-1] == OPUS and result.model == OPUS and result.draft


def test_it_looks_once_a_day_and_says_nothing_when_there_is_nothing_new():
    panel_on()
    client = Client([info(MODEL), info(MODEL_SONNET)])
    assert check(client) == {"off": "no_new_model"} and check(client) == {"off": "checked_today"}
    assert client.listed == 1 and client.sent == [] and notes() == []
    assert check(client, NEXT_DAY) == {"off": "no_new_model"} and client.listed == 2


def test_switched_off_means_no_look_and_the_first_models():
    panel_on(**{AUTO_FIELD: False})
    using()
    client = Client([info("claude-opus-6")])
    assert check(client) == {"off": "switch_off"} and client.listed == 0
    assert draft(client).model == MODEL and client.sent == [MODEL]


def test_a_rejected_trial_keeps_the_current_model_and_is_tried_again_tomorrow():
    panel_on()
    client = Client([info(OPUS)], claude_opus_5_6=bad_request())
    for day in range(4):
        assert check(client, NOW + datetime.timedelta(days=day)) == {"opus": "trial_failed", "sonnet": "no_new_model"}
    assert client.sent == [OPUS] * 4 and latest_models.resolve(db_session, MODEL).model == MODEL
    assert usd(SPEND_KEY) == 0 and notes() == []


def test_a_model_whose_trial_answer_is_wrong_three_times_is_not_tried_again():
    panel_on()
    client = Client([info(OPUS)], claude_opus_5_6="{}")
    codes = [check(client, NOW + datetime.timedelta(days=day)) for day in range(4)]
    assert [code.get("opus") for code in codes] == ["trial_failed"] * 3 + [None]
    assert client.sent == [OPUS] * 3 and latest_models.blocked(db_session, "opus") == {OPUS}


def test_when_the_highest_fails_the_next_one_is_tried():
    panel_on()
    client = Client([info(OPUS), info("claude-opus-6")], claude_opus_6=bad_request())
    assert check(client)["opus"] == OPUS and client.sent == ["claude-opus-6", OPUS]


# ── 문제가 나면 앞 모델로 ────────────────────────────────────────────────
@pytest.mark.parametrize("failure", [bad_request, schema_failed], ids=["400", "schema"])
def test_the_same_request_is_answered_by_the_previous_model_and_three_in_a_row_goes_back(failure):
    using()
    client = Client([info(OPUS)], claude_opus_5_6=failure())
    for strikes in (1, 2):
        assert draft(client).model == MODEL  # 이번 손님 답은 그대로 나온다
        assert stored()["opus"]["strikes"] == strikes
    assert notes() == []
    assert draft(client).model == MODEL and client.sent == [OPUS, MODEL] * 3
    assert latest_models.resolve(db_session, MODEL) == latest_models.Pick(MODEL)
    assert latest_models.blocked(db_session, "opus") == {OPUS}
    assert [note.title for note in notes()] == ["상담 AI 모델을 되돌렸습니다: Opus 5.6 → Opus 5.5"]
    draft(client)
    assert client.sent[-1] == MODEL
    panel_on()
    assert check(client) == {"off": "no_new_model"}  # 막은 모델은 다시 고르지 않는다


def test_one_good_answer_clears_the_count():
    using(strikes=2)
    assert draft(Client()).model == OPUS and stored()["opus"]["strikes"] == 0


def test_when_the_previous_model_fails_too_it_is_not_the_new_models_fault():
    using()
    client = Client(claude_opus_5_6=bad_request(), claude_opus_5_5=bad_request())
    with pytest.raises(BrainUnavailable):
        draft(client)
    assert client.sent == [OPUS, MODEL] and stored()["opus"]["strikes"] == 0 and usd(SPEND_KEY) == 0


def test_other_errors_are_not_resent_and_not_counted():
    using()
    client = Client(claude_opus_5_6=api_error(anthropic.InternalServerError, 500, "api_error", "합성 오류"))
    with pytest.raises(BrainUnavailable):
        draft(client)
    assert set(client.sent) == {OPUS} and stored()["opus"]["strikes"] == 0


def test_with_no_time_left_the_first_error_stands(monkeypatch):
    using()
    clock = iter([0.0, 1000.0, 1000.0, 1000.0, 1000.0])
    monkeypatch.setattr(brain, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    client = Client(claude_opus_5_6=bad_request())
    with pytest.raises(BrainUnavailable):
        draft(client)
    assert client.sent == [OPUS] and stored()["opus"]["strikes"] == 0


def test_a_thrown_away_answer_is_paid_for_in_both_ledgers():
    panel_on()
    using()
    params = {"model": MODEL, "max_tokens": 1000, "messages": [{"role": "user", "content": "합성"}]}
    called = call_learning(db_session, params, cfg=read_settings(db_session), now=NOW, timeout_s=60,
                           client=Client(claude_opus_5_6=schema_failed()))
    one = price.Tokens(input=1000, output=500).cost(OPUS)
    assert usage() == usage(1000, 500) and price.PRICES[OPUS] == price.PRICES[MODEL]
    assert usd(SPEND_KEY) == usd(LEARNING_SPEND_KEY) == called.cost == one * 2


# ── 돈 ───────────────────────────────────────────────────────────────────
def test_a_model_without_a_checked_price_is_counted_double():
    for new, known in (("claude-opus-6", OPUS), ("claude-sonnet-6-1", SONNET), ("claude-opus-6-20270101", OPUS)):
        assert price.Tokens(1000, 1000).cost(new) == price.Tokens(1000, 1000).cost(known) * 2
    params = {"max_tokens": 1000, "messages": [{"role": "user", "content": "합성"}]}
    assert price.worst_case_cost({**params, "model": "claude-opus-6-1"}) == 2 * price.worst_case_cost({**params, "model": OPUS})


# ── 화면 ─────────────────────────────────────────────────────────────────
def test_the_panel_shows_the_model_in_use_and_the_automatic_change():
    panel_on()
    assert latest_models.adopt(db_session, "opus", OPUS) and not latest_models.adopt(db_session, "opus", OPUS)
    assert latest_models.adopt(db_session, "sonnet", "claude-sonnet-6")
    state = panel.panel_state(db_session, now=NOW)
    fields = {field["name"]: field for field in state["settings"]["fields"]}
    labels = [choice["label"] for choice in fields["draft_model"]["choices"]]
    assert labels == ["Opus (지금 5.6)", "Sonnet (지금 6 · 요금 확인 전)", "Haiku 5.5"]
    assert [choice["value"] for choice in fields["draft_model"]["choices"]] == [MODEL, MODEL_SONNET, MODEL_HAIKU]
    assert fields[AUTO_FIELD]["value"] is True
    assert [(row["who"], row["version"], row["detail"]) for row in state["changes"]] == [
        ("자동", "-", "Sonnet 5.5 → Sonnet 6"), ("자동", "-", "Opus 5.5 → Opus 5.6")]
    assert model_name("claude-opus-6") == "Opus 6"


@pytest.mark.parametrize("value", [None, [], {"opus": "x"}, {"opus": {"model": 5}}, {"opus": {"model": "claude-opus-5"}},
                                   {"opus": {"model": SONNET}}, {"history": "x"}])
def test_a_broken_row_falls_back_to_the_first_model(value):
    put(value if value is not None else {})
    assert latest_models.resolve(db_session, MODEL) == latest_models.Pick(MODEL) and latest_models.history(db_session) == []


# ── 부르는 길은 하나 ─────────────────────────────────────────────────────
def test_every_claude_call_goes_through_the_one_place_that_swaps_the_model():
    """``messages.create`` 를 직접 부르는 파일 — 두뇌 한 곳과 Haiku 만 쓰는 턴 끝 판정뿐이다."""
    found = set()
    for path in pathlib.Path("foms").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "messages" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in ("create", "stream", "parse", "batches") \
                    and (getattr(node.func.value, "attr", None) or getattr(node.func.value, "id", None)) == "messages":
                found.add(path.as_posix())
    assert found == {"foms/services/cs_agent/brain.py", "foms/services/cs_agent/turn_end.py"}
