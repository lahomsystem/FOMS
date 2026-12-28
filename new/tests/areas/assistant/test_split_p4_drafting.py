"""답글 초안 한 바퀴를 옛 코드와 새 코드로 한 번씩 돌려 견준다 — 돌려준 수, 저장된 줄, 부른 차례(DB 문장 · 커밋 · 멈춤 확인 ·
시계 · 채널톡 읽기 · 두뇌 · 메모 · 기록 글)가 모두 같아야 한다. 두뇌 · 채널톡 · 메모는 가짜이고 글은 손으로 꾸민 합성 글이다."""

from __future__ import annotations

import dataclasses
import datetime
import importlib
import itertools
import logging
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Callable, Optional

import pytest
import requests
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError

from db import db_session, engine
from models import CsAgentTurn, SystemSetting
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches
from tests.support.cs_agent_fakes import api_message, at, derived, keys, weekdays_only  # noqa: F401 — keys 는 fixture

NOW = at(2, 9)  # 월요일 운영 시간
DRAFT = "안녕하세요 고객님, 합성 선반 깊이는 350mm 로 안내드립니다."
PRIVATE = {"options": ["MESSAGE_OPTION_PRIVATE"]}
FILES = {"files": [{"id": "f-1"}]}
KNOWLEDGE = {"schema_version": 1, "brand": "LAHOM", "items": [
    {"id": item_id, "kind": kind, "intents": [], "text": text, "status": "approved", "approved_by": "synthetic-owner",
     "approved_at": "2026-10-20", "checked_at": "2026-10-20", "source": None, "tags": []}
    for item_id, kind, text in (("shelf-depth", "fact", "합성 선반 깊이는 350mm 입니다"),
                                ("far-fee", "price_rule", "합성 지방 운임 4,321원(가짜 값) [사람]"))]}


def _side(package: str, names: dict[str, str]) -> SimpleNamespace:
    return SimpleNamespace(**{short: importlib.import_module(f"{package}.{name}") for short, name in names.items()})


OLD = _side("foms.services.cs_agent", {
    "run": "drafting", "answer": "drafting", "round": "drafting_pass", "loop": "loop", "spend": "brain_spend",
    "mask": "masking", "read": "channel_read", "turns": "turns", "prompt": "brain_prompt", "step": "quote_step",
    "ask": "quote_brain", "store": "state_store", "memo": "memo", "knowledge": "knowledge"})
NEW = _side("foms.areas.assistant.service", {
    "run": "drafting.run", "answer": "drafting.answer", "round": "drafting.round", "loop": "loop", "spend": "ai.spend",
    "mask": "masking.mask", "read": "channel_read", "turns": "turns", "prompt": "ai.prompt", "step": "quote.step",
    "ask": "quote.ai", "store": "state_store", "memo": "memo", "knowledge": "knowledge"})

#: 부른 차례를 적는 차례 도우미의 일
STEPS = ("claim_at", "switched_off", "photo_only_ok", "learn_only", "asks_human", "hand_to_human", "quote", "with_photos",
         "order_first", "with_onto", "with_schedule", "order_again", "photo_usage", "photo_note", "order_checks",
         "schedule_days", "quote_to_human", "hand_off", "skip", "fail", "release")
#: 부른 차례를 적는 모듈 함수(이름을 가진 모듈마다 바꿔 끼운다)
CALLS = ("claim_turn", "similar_cases", "conversation", "merge_usage", "record_brain_result", "count_doc_reads",
         "after_draft", "case_only_names", "check_draft", "place", "load_approved", "with_ontology",
         "with_general_rule", "held_out_percent", "is_send_failure", "allowed_from")


@dataclasses.dataclass
class Scene:
    """한 장면 — 고른 상담과 가짜들이 할 일. ``swap`` 은 이름 → ``(옛것이나 새것, 진짜 함수, 받은 값…)`` 을 받는 바꿔치기다."""

    mode: str = "store"
    now: datetime.datetime = NOW
    chats: tuple = (("uc-1", {}),)
    picks: Optional[tuple] = None  # None 이면 상태 표에서 고른다
    before: tuple = ()  # 미리 있던 차례 줄
    settings: Optional[dict] = None
    replies: tuple = ({},)  # 두뇌 답마다 바꿀 칸, 또는 (오류를 만드는 함수)
    ready: Optional[Callable[..., Any]] = None
    ticks: tuple = (0.0,)
    limit: Optional[int] = None
    budget: Optional[float] = None
    read: dict = dataclasses.field(default_factory=dict)  # 읽기 번호 → (오류를 만드는 함수)이나 글 목록
    stop_at: Optional[int] = None  # 이 번째 멈춤 확인에서 TERM
    off_at: Optional[int] = None  # 이 번째 스위치 확인에서 꺼짐
    swap: dict = dataclasses.field(default_factory=dict)
    sent: dict = dataclasses.field(default_factory=lambda: {"posted": True, "verified": True, "message_id": "memo-1"})
    no_keys: bool = False
    moving: bool = False  # 빠른 길처럼 선점할 때마다 지금 시각을 옮긴다


def plain(value: Any) -> Any:
    """옛 클래스와 새 클래스의 값을 견줄 수 있게 푼다."""
    if isinstance(value, CsAgentTurn):
        return "차례 줄"
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return type(value).__name__, {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, SimpleNamespace):
        return plain(vars(value))
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(map(repr, value))
    if value is None or isinstance(value, (str, int, float, bool, Decimal, datetime.date, datetime.timedelta)):
        return value
    return type(value).__name__


class _LogSink(logging.Handler):
    """기록 글을 부른 차례에 끼워 넣는다(로거 이름은 모듈 자리라 다르다)."""

    def __init__(self, seen: list) -> None:
        super().__init__(logging.INFO)
        self.seen = seen

    def emit(self, record: logging.LogRecord) -> None:
        self.seen.append(("기록", record.levelname, record.getMessage()))


class World:
    """한쪽(옛것이나 새것)으로 장면 하나를 돌리며 일어난 일을 차례로 적는다."""

    def __init__(self, side: SimpleNamespace, scene: Scene, patch: pytest.MonkeyPatch) -> None:
        self.side, self.scene, self.patch, self.seen = side, scene, patch, []
        self.reads = self.checks = self.offs = 0
        self.stopped = False
        self.replies, self.ticks = list(scene.replies), list(scene.ticks)

    # 멈춤 깃발
    def is_set(self) -> bool:
        return self.stopped

    def check(self) -> None:
        self.checks += 1
        self.seen.append(("멈춤 확인", self.checks))
        self.stopped = self.stopped or self.checks == self.scene.stop_at
        if self.stopped:
            raise self.side.loop.PassStopped()

    # 바깥 가짜
    def clock(self) -> float:
        self.seen.append(("시계",))
        return self.ticks.pop(0) if len(self.ticks) > 1 else self.ticks[0]

    def _get(self, brand: str, path: str, params: dict, bucket: str) -> dict:
        self.reads += 1
        self.seen.append(("읽기", brand, path, dict(params), bucket))
        planned = self.scene.read.get(self.reads)
        if callable(planned):
            raise planned(self.side)
        chat_id = path.split("/")[3]
        spec = dict(self.scene.chats)[chat_id]
        if not path.endswith("/messages"):
            return {"userChat": {"source": {"medium": {"mediumType": spec.get("medium", "native")}}}}
        rows = planned if planned is not None else messages(chat_id, spec)
        return {"messages": [api_message(i, w, p, t, **extra) for i, w, p, t, extra in reversed(rows)]}

    def brain(self, request: Any, *, session: Any, now: datetime.datetime) -> Any:
        self.seen.append(("두뇌", plain(request), now, session is db_session))
        session.commit()
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if callable(reply):
            raise reply(self.side)
        values = dict(intent="hours", draft=DRAFT, evidence_ids=("shelf-depth",), handoff=False, handoff_reason="none",
                      staff_note="합성 참고", model="synthetic", effort="high", input_tokens=900, output_tokens=200,
                      cache_read_tokens=0, cache_write_tokens=0, cost_usd=Decimal("0.01"), latency_ms=1200,
                      stop_reason="end_turn", refused=False, fallback_used=False, cache_marked=True)
        return self.side.prompt.DraftResult(**{**values, **reply})

    def poster(self, chat_id: str, text: str, *, brand: str, reader: Any, **extra: Any) -> Any:
        self.seen.append(("메모", chat_id, text, brand, reader is self, plain(extra)))
        return self.side.memo.MemoResult(**self.scene.sent)

    def ready(self, brand: str, knowledge: Any, *, session: Any, now: datetime.datetime) -> None:
        self.seen.append(("준비 확인", brand, plain(knowledge), now))
        if self.scene.ready:
            raise self.scene.ready(self.side)

    # 안쪽 함수의 부른 차례
    def _noted(self, name: str, real: Callable[..., Any], *, method: bool) -> Callable[..., Any]:
        swap = self.scene.swap.get(name)

        def call(*args: Any, **kwargs: Any) -> Any:
            shown = args[1:] if method else args
            self.seen.append(("부름", name, plain(shown), plain(kwargs)))
            if name == "switched_off":
                self.offs += 1
                if self.offs == self.scene.off_at:
                    return True
            found = swap(self.side, real, *args, **kwargs) if swap else real(*args, **kwargs)
            self.seen.append(("돌아옴", name, plain(found)))
            return found

        return call

    def pass_type(self) -> type:
        base = self.side.round.DraftPass
        steps = {name: self._noted(name, getattr(base, name), method=True) for name in STEPS}
        if self.scene.moving:
            hours = itertools.count(1)

            def claim_at(ctx: Any) -> datetime.datetime:
                ctx.now = NOW + datetime.timedelta(hours=next(hours))
                return ctx.now

            steps["claim_at"] = claim_at
        return type("NotedPass", (base,), steps)

    def patch_calls(self) -> None:
        self.patch.setattr(self.side.answer, "now_utc_naive", lambda: datetime.datetime(2026, 11, 2))  # 실제 시각 대신
        for name in CALLS:
            holders = [m for m in {id(m): m for m in (self.side.run, self.side.answer)}.values() if hasattr(m, name)]
            assert holders, name
            for module in holders:
                self.patch.setattr(module, name, self._noted(name, getattr(module, name), method=False))

    # 한 바퀴
    def play(self) -> dict[str, Any]:
        _reset_database_to_fresh()
        _reset_db_derived_process_caches()
        states = self._prepare()
        summary = self.side.run.DraftSummary()
        log, sink = logging.getLogger("foms"), _LogSink(self.seen)
        level = log.level
        listeners = [
            (engine, "before_cursor_execute", lambda c, cur, sql, params, ctx, many: self.seen.append(("DB", sql))),
            (engine, "commit", lambda c: self.seen.append(("DB 커밋",))),
            (engine, "rollback", lambda c: self.seen.append(("DB 되돌림",)))]
        for target, name, heard in listeners:
            event.listen(target, name, heard)
        log.addHandler(sink)
        log.setLevel(logging.INFO)
        try:
            answer = self._run(states, summary)
        finally:
            log.setLevel(level)
            log.removeHandler(sink)
            for target, name, heard in listeners:
                event.remove(target, name, heard)
        db_session.rollback()
        db_session.expire_all()
        skipped = ("claim_owner", "created_at")  # 무작위 이름 · 실제 시각
        rows = [{c.name: getattr(row, c.key) for c in CsAgentTurn.__table__.columns if c.name not in skipped}
                for row in db_session.scalars(select(CsAgentTurn).order_by(CsAgentTurn.id))]
        return {"답": answer, "수": summary.counts(), "줄": rows, "차례": self.seen}

    def _run(self, states: Any, summary: Any) -> Any:
        scene = self.scene
        extra = {} if scene.budget is None else {"budget_seconds": scene.budget}
        self.patch_calls()
        try:
            found = self.side.run.run_drafting(
                db_session, states=states, reader=self, now=scene.now, stop=self, mode=scene.mode,
                is_business_day=weekdays_only, brain=self.brain, poster=self.poster, limit=scene.limit,
                clock=self.clock, ready=self.ready, summary=summary, picks=scene.picks, pass_type=self.pass_type(),
                **extra)
        except Exception as exc:  # noqa: BLE001 — 두 쪽이 낸 오류까지 견준다
            return "오류", type(exc).__name__, str(exc)
        return "답", found is summary

    def _prepare(self) -> Any:
        turns, scene = self.side.turns, self.scene
        add = [SystemSetting(setting_key=self.side.knowledge.knowledge_key("LAHOM"), setting_value=KNOWLEDGE, version=1),
               SystemSetting(setting_key=turns.SWITCH_KEY, setting_value={"draft": scene.mode})]
        if scene.settings:
            key = importlib.import_module(f"{self.side.turns.__package__}.settings").SETTINGS_KEY
            add.append(SystemSetting(setting_key=key, setting_value=scene.settings))
        db_session.add_all(add)
        for values in scene.before:
            db_session.add(CsAgentTurn(**{"brand": "LAHOM", "chat_id": "uc-1", "last_user_message_id": "m-uc-1",
                                          "attempts": 1, "updated_at": datetime.datetime(2026, 11, 1), **values}))
        for chat_id, spec in scene.chats:
            self.side.store.store_messages(
                db_session, [derived(i, w, p, t, chat=chat_id, **extra) for i, w, p, t, extra in messages(chat_id, spec)],
                source="openapi")
        db_session.commit()
        return self.side.store.compute_open_states(db_session, now=NOW, brands=("LAHOM", "HAUD"),
                                                   is_business_day=weekdays_only)


def messages(chat_id: str, spec: dict) -> list[tuple]:
    first = (f"m-{chat_id}", spec.get("when", at(2, 8, 50)), "user", spec.get("text", "합성 선반 깊이 문의드려요"),
             spec.get("extra", {}))
    return [first, *spec.get("more", ())]


@pytest.fixture
def same(app, keys, monkeypatch):  # noqa: F811 — keys 는 위에서 가져온 fixture
    """장면을 옛것과 새것으로 돌려 모두 같은지 보고 새것의 결과를 돌려준다."""
    def outside(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("바깥으로 나가려 했다")

    monkeypatch.setattr(requests, "get", outside)
    monkeypatch.setattr(requests.Session, "request", outside)
    for name in ("FOMS_ENV", "RAILWAY_PROJECT_NAME", "RAILWAY_ENVIRONMENT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(OLD.memo.TEST_CHAT_IDS_ENV, "uc-1,uc-2")

    def play(scene: Scene) -> dict[str, Any]:
        found = []
        for side in (OLD, NEW):
            with monkeypatch.context() as patch:
                if scene.no_keys:
                    patch.delenv("CHANNEL_OPENAPI_KEY_LAHOM")
                found.append(World(side, scene, patch).play())
        old, new = found
        for part in ("답", "수", "줄"):
            assert new[part] == old[part], part
        for index, (was, now) in enumerate(itertools.zip_longest(old["차례"], new["차례"])):
            assert now == was, f"{index}번째로 한 일이 다르다"
        return new

    return play


def spend(name: str, code: str) -> Callable[[Any], Exception]:
    return lambda side: getattr(side.spend, name)(code)


def raising(make: Callable[[Any], Exception]) -> Callable[..., Any]:
    def swap(side: Any, real: Any, *args: Any, **kwargs: Any) -> Any:
        raise make(side)

    return swap


def quoted(human: Optional[str] = None) -> Callable[..., Any]:
    def swap(side: Any, real: Any, *args: Any, **kwargs: Any) -> Any:
        usage = side.ask.QuoteAsk(True, input_tokens=11, output_tokens=7, cache_read_tokens=5, cache_write_tokens=3,
                                  cost_usd=Decimal("0.002"), latency_ms=40)
        return side.step.QuoteStep("ok", lines=("합성 계산 777,000원",), allowed=("합성 계산 777,000원",),
                                   note="합성 계산 참고", human=human, usage=usage)

    return swap


def value(found: Any) -> Callable[..., Any]:
    return lambda side, real, *args, **kwargs: found


def broken(side: Any) -> Exception:
    return RuntimeError("합성 오류")


ERRORS = {
    "돈 상한": spend("SpendCapReached", "daily_cap_reached"), "준비 안 됨": spend("BrainNotReady", "no_key"),
    "못 쓸 답": spend("BrainUnavailable", "bad_response"), "두뇌 멈춤": spend("BrainUnavailable", "timeout"),
    "가림 샘": lambda side: side.mask.MaskLeak({"phone": 1}), "값 틀림": lambda side: ValueError("합성 값 오류"),
    "뜻밖": broken, "차례 바뀜": lambda side: side.turns.TurnStateError("합성 차례 오류"),
    "DB": lambda side: OperationalError("합성", {}, Exception("합성")),
}
TWO = (("uc-1", {}), ("uc-2", {}))
THREE = (*TWO, ("uc-3", {}))
PICK = (("uc-1", "m-uc-1"),)
RESEND = {"state": "failed", "error_code": "send_failed", "masked_draft": DRAFT}
LATE = [("m-uc-1", at(2, 8, 50), "user", "합성 선반 깊이 문의드려요", {}), ("m-late", at(2, 8, 58), "user", "하나 더요", {})]

SCENES = {
    # 바퀴를 시작하기 전에 끝나는 갈래
    "끔": (Scene(mode="off"), {}),
    "시간대 없음": (Scene(now=NOW.replace(tzinfo=None)), {}),
    "세계시": (Scene(now=NOW.astimezone(datetime.timezone.utc)), {"stored": 1}),
    "콘솔 상한": (Scene(before=({"chat_id": "uc-9", "state": "failed", "error_code": "api_spend_limit",
                               "updated_at": datetime.datetime(2026, 11, 1, 23)},)), {"halted": {"spend_cap": 1}}),
    "콘솔 상한 · 배우기": (Scene(mode="learn", before=(
        {"chat_id": "uc-9", "state": "failed", "error_code": "api_spend_limit",
         "updated_at": datetime.datetime(2026, 11, 1, 23)},)), {"skipped": {"learn_only": 1}}),
    "키 없음": (Scene(no_keys=True), {"halted": {"not_configured": 1}}),
    "준비 안 됨": (Scene(ready=ERRORS["준비 안 됨"]), {"halted": {"not_ready": 1}}),
    "준비 때 돈 상한": (Scene(ready=ERRORS["돈 상한"]), {"halted": {"spend_cap": 1}}),
    "준비 때 뜻밖": (Scene(ready=broken), {"claimed": 0}),
    "배우기는 준비를 안 봄": (Scene(mode="learn", ready=broken), {"skipped": {"learn_only": 1}}),
    # 고르기 · 선점
    "고른 것 없음": (Scene(chats=()), {"candidates": 0}),
    "너무 묵음": (Scene(chats=(("uc-1", {"when": at(2, 8, 50) - datetime.timedelta(days=12)}),)), {"too_old": 1}),
    "밤": (Scene(now=at(2, 21)), {"stored": 1}),
    "한도 0": (Scene(limit=0), {"halted": {"call_cap": 1}}),
    "한도 1": (Scene(chats=TWO, limit=1), {"halted": {"call_cap": 1}, "claimed": 1}),
    "설정 한도": (Scene(chats=THREE, settings={"max_brain_calls_per_pass": 1}), {"candidates": 3}),
    "시간 넘김": (Scene(chats=TWO, ticks=(0.0, 0.0, 10.0), budget=10), {"halted": {"time_budget": 1}, "claimed": 1}),
    "시간 바로 앞": (Scene(ticks=(0.0, 9.9), budget=10), {"stored": 1}),
    "기본 시간": (Scene(ticks=(0.0, 240.0)), {"halted": {"time_budget": 1}}),
    "선점 전 꺼짐": (Scene(chats=TWO, off_at=1), {"halted": {"switched_off": 1}, "claimed": 0}),
    "두뇌 전 꺼짐": (Scene(chats=TWO, off_at=2), {"halted": {"switched_off": 1}, "released": 1}),
    "이미 끝난 차례": (Scene(chats=TWO, before=({"state": "stored"},)), {"already": 1, "stored": 1}),
    "이미 끝남 · 한도 0": (Scene(limit=0, before=({"state": "stored"},)), {"already": 1, "halted": {}}),
    "실패한 차례 다시": (Scene(before=({"state": "failed", "error_code": "timeout"},)), {"claimed": 1, "stored": 1}),
    "시도 다 씀": (Scene(before=({"state": "failed", "error_code": "timeout", "attempts": 3},)), {"already": 1}),
    "아직 간격 전": (Scene(before=({"state": "failed", "error_code": "timeout",
                                "updated_at": datetime.datetime(2026, 11, 1, 23, 59, 50)},)), {"already": 1}),
    "간격은 바퀴 시각으로": (Scene(moving=True, picks=(("uc-2", "m-uc-2"), *PICK), chats=TWO, before=(
        {"state": "failed", "error_code": "timeout", "updated_at": datetime.datetime(2026, 11, 1, 23, 59, 50)},)),
        {"already": 1, "claimed": 1}),
    "시각이 옮겨 감": (Scene(moving=True, chats=TWO), {"stored": 2}),
    "죽은 선점 정리": (Scene(before=({"state": "claimed"},)), {"recovered": 1, "stored": 1}),
    "글 id 꼴 틀림": (Scene(picks=(("uc-1", "틀린 꼴"), ("uc-2", "m-uc-2")), chats=TWO), {"claimed": 1, "stored": 1}),
    "남이 먼저 잡음": (Scene(chats=TWO, swap={"claim_turn": value(None)}), {"already": 2, "claimed": 0}),
    # 읽기
    "이메일": (Scene(chats=(("uc-1", {"medium": "email"}),)), {"skipped": {"email": 1}}),
    "매체 읽기 한도": (Scene(chats=TWO, read={1: lambda side: side.read.ChannelRateLimited("LAHOM", 3.0)}),
                 {"halted": {"rate_limited": 1}}),
    "글 읽기 한도": (Scene(chats=TWO, read={2: lambda side: side.read.ChannelRateLimited("LAHOM", 3.0)}),
                {"halted": {"rate_limited": 1}}),
    "글 읽기 실패": (Scene(chats=TWO, read={2: lambda side: side.read.ChannelReadError("합성", status=500)}),
                {"halted": {"read_failed": 1}}),
    "직전 읽기 실패": (Scene(chats=TWO, read={3: lambda side: side.read.ChannelReadError("합성", status=500)}),
                 {"halted": {"read_failed": 1}}),
    "직전에 새 글": (Scene(read={3: LATE}), {"stored": 0}),
    "읽을 때 새 글": (Scene(read={2: LATE}), {"stored": 0, "brain_calls": 0}),
    "사진만 있고 선점한 글이 안 보임": (Scene(read={2: [("m-other", at(2, 8, 58), "user", "", FILES)]}),
                            {"failed": 1, "skipped": {}}),
    "빈 글": (Scene(chats=(("uc-1", {"text": " "}),), picks=PICK), {"brain_calls": 0}),
    "사진만": (Scene(chats=(("uc-1", {"text": "", "extra": FILES}),)), {"skipped": {"photo_only": 1}}),
    "사진만 · 읽음": (Scene(chats=(("uc-1", {"text": "", "extra": FILES}),), swap={"photo_only_ok": value(True)}),
                 {"brain_calls": 1}),
    "사진만 · 배우기": (Scene(mode="learn", chats=(("uc-1", {"text": "", "extra": FILES}),)), {"skipped": {"learn_only": 1}}),
    "사진만 · 다시 올리기": (Scene(chats=(("uc-1", {"text": "", "extra": FILES}),), before=(RESEND,)),
                      {"skipped": {"photo_only": 1}}),
    "배우기 · 사람 물음": (Scene(mode="learn", chats=(("uc-1", {"text": "혹시 AI세요?"}),)), {"skipped": {"learn_only": 1}}),
    "사람이냐 물음": (Scene(chats=(("uc-1", {"text": "혹시 AI세요?"}),)), {"asked_human": 1, "brain_calls": 0}),
    "사람이냐 물음 · 다시 올리기": (Scene(chats=(("uc-1", {"text": "혹시 AI세요?"}),), before=(RESEND,)),
                           {"asked_human": 1, "reposted": 0}),
    # 다시 올리기
    "다시 올리기": (Scene(mode="memo", before=(RESEND,)), {"reposted": 1, "brain_calls": 0, "posted": 1}),
    "다시 올리기 · 견적": (Scene(mode="memo", before=({**RESEND, "masked_draft": "합성 계산은 777,000원 입니다.", "quote_lines": {
        "status": "ok", "lines": ["합성 계산 777,000원"], "allowed": ["합성 계산 777,000원"]}},)), {"brain_calls": 0}),
    "보내기 실패 · 초안 없음": (Scene(before=({**RESEND, "masked_draft": None},)), {"reposted": 0, "brain_calls": 1}),
    "다른 실패 · 초안 있음": (Scene(before=({**RESEND, "error_code": "timeout"},)), {"reposted": 0, "brain_calls": 1}),
    "다시 올리기 · 새 글": (Scene(before=(RESEND,), read={2: LATE}), {"reposted": 0}),
    # 두뇌
    "꼴 틀린 요청": (Scene(chats=TWO, swap={"conversation": value([("모름", "글")])}), {"skipped": {"bad_request": 2}}),
    "거절": (Scene(replies=({"refused": True, "draft": "", "handoff": True, "handoff_reason": "refused"},)),
           {"skipped": {"refused": 1}}),
    "넘김": (Scene(chats=TWO, replies=({"draft": "", "handoff": True, "handoff_reason": "complaint"},)),
           {"skipped": {"handoff": 2}}),
    "검사 걸림": (Scene(replies=({"draft": "합성 가격은 987,654원 입니다."},)), {"skipped": {"check_failed": 1}}),
    "사람 몫 근거": (Scene(replies=({"evidence_ids": ("far-fee", "shelf-depth")},)), {"brain_calls": 1}),
    "캐시 먹음": (Scene(replies=({"cache_read_tokens": 700},)), {"cache_cold": 0}),
    "캐시 표시 없음": (Scene(replies=({"cache_marked": False},)), {"cache_cold": 0}),
    "캐시 두 번 안 먹음": (Scene(chats=TWO), {"cache_cold": 2, "stored": 2}),
    "캐시 안 먹고 멈춤": (Scene(chats=TWO, replies=({}, ERRORS["두뇌 멈춤"])), {"cache_cold": 1, "halted": {
        "brain_unavailable": 1}}),
    "못 쓸 답이면 다음으로": (Scene(chats=TWO, replies=(ERRORS["못 쓸 답"], {})), {"failed": 1, "stored": 1}),
    "차례 바뀌면 멈춤": (Scene(chats=TWO, swap={"record_brain_result": raising(ERRORS["차례 바뀜"])}),
                  {"halted": {"turn_conflict": 1}}),
    # 견적
    "견적 사람에게": (Scene(swap={"quote": quoted("no_product")}), {"skipped": {"no_product": 1}, "brain_calls": 0}),
    "견적 넣음": (Scene(mode="memo", swap={"quote": quoted()}, replies=({"draft": "합성 계산은 777,000원 입니다."},)),
              {"brain_calls": 1}),
    # 메모
    "메모": (Scene(mode="memo", chats=THREE), {"posted": 2, "not_allowed": 1}),
    "메모 실패": (Scene(mode="memo", chats=TWO, sent={"posted": False, "reason": "send_failed"}), {"posted": 0}),
    "지난 사례": (Scene(swap={"similar_cases": value((("합성 물음 주황벽", "합성 답 주황벽"),))}), {"brain_calls": 1}),
}


@pytest.mark.parametrize("name", SCENES)
def test_every_branch_does_the_same_things_in_the_same_order(same, name):
    scene, expected = SCENES[name]
    found = same(scene)
    assert {key: found["수"][key] for key in expected} == expected


@pytest.mark.parametrize("mode", ["store", "memo", "learn"])
@pytest.mark.parametrize("stop_at", range(1, 11))
def test_a_stop_at_any_check_leaves_the_same_rows(same, mode, stop_at):
    found = same(Scene(mode=mode, chats=TWO, stop_at=stop_at, before=({"chat_id": "uc-9", "state": "claimed"},)))
    if stop_at <= 5:
        assert found["답"][1] == "PassStopped"


@pytest.mark.parametrize("before", [(RESEND,), ()])
@pytest.mark.parametrize("stop_at", [2, 3, 4, 5])
def test_a_stop_with_a_quote_or_a_resend_leaves_the_same_rows(same, before, stop_at):
    same(Scene(mode="memo", stop_at=stop_at, before=before, swap={"quote": quoted("no_product")}))


@pytest.mark.parametrize("error", ERRORS)
@pytest.mark.parametrize("where", ["claim_turn", "similar_cases", "conversation", "quote", "with_photos", "order_first",
                                   "with_onto", "with_schedule", "order_again", "merge_usage", "photo_usage",
                                   "record_brain_result", "count_doc_reads", "after_draft", "case_only_names",
                                   "photo_note", "place", "asks_human", "photo_only_ok"])
def test_an_error_anywhere_is_caught_or_raised_the_same_way(same, where, error):
    chats = (("uc-1", {"text": "", "extra": FILES}), ("uc-2", {})) if where == "photo_only_ok" else TWO
    same(Scene(chats=chats, swap={where: raising(ERRORS[error])}))


@pytest.mark.parametrize("error", ERRORS)
def test_every_brain_error_is_recorded_the_same_way(same, error):
    found = same(Scene(chats=TWO, replies=(ERRORS[error],)))
    assert found["수"]["stored"] == 0


def test_the_default_pass_and_reader_order_is_the_same_without_helpers(same):
    found = same(Scene(mode="memo"))
    names = [seen[0] if seen[0] != "부름" else seen[1] for seen in found["차례"] if seen[0] not in ("돌아옴", "기록")]
    order = [name for name in names if name in (*STEPS, "읽기", "두뇌", "메모", "record_brain_result", "after_draft", "place")]
    assert order == ["switched_off", "claim_at", "읽기", "읽기", "asks_human", "switched_off", "quote", "with_photos",
                     "order_first", "with_onto", "with_schedule", "두뇌", "order_again", "photo_usage",
                     "record_brain_result", "after_draft", "photo_note", "order_checks", "schedule_days", "읽기", "place",
                     "메모"]
