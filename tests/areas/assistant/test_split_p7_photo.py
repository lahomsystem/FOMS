"""사진 배우기 · 두뇌 요청 인자 · 그림 미리 읽기를 나눈 뒤에도 옛것과 같은지 견준다 — 돌려준 값, 저장된 줄, 부른 차례,
두뇌에 보내는 인자가 글자까지 같아야 한다. 두뇌와 채널톡은 가짜이고 글은 손으로 꾸민 합성 글이다."""

from __future__ import annotations

import contextlib
import datetime
import importlib
import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest
import requests
from sqlalchemy import event

from db import db_session, engine
from foms.services.brain.errors import BrainError as StoreError
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture(승인 지식 · 두뇌 env · 진짜 SDK 막기)
from tests.domains.test_cs_photo_learning import NOW, SITUATION_TEXT, ask, done_turn, on
from tests.domains.test_cs_photo_read import PHONE
from tests.support.brain_support import agent_judge, create
from tests.support.cs_agent_fakes import FakeAnthropic, keys  # noqa: F401 — keys 는 fixture

NAMES = {
    "settings": ("settings", "settings"), "mask": ("masking", "masking.mask"), "learn": ("photo_learning", "photo.learning"),
    "learn_ask": ("photo_learning_prompt", "photo.learning_prompt"), "desc": ("photo_desc", "photo.desc"),
    "image": ("image_brain", "image.ai"), "prep": ("image_prep", "image.prep"),
    "preread": ("image_preread", "image.preread"), "weekly": ("weekly_fix", "weekly_fix.run"),
    "gates": ("weekly_fix_gates", "weekly_fix.gates"), "night": ("handoff_learning_prompt", "handoff_learning.prompt"),
    "link": ("handoff_learning_link_prompt", "handoff_learning.link_prompt"), "loop": ("loop", "loop"),
    "read": ("channel_read", "channel_read"),
}
OLD, NEW = (SimpleNamespace(**{short: importlib.import_module(f"{package}.{pair[column]}")
                               for short, pair in NAMES.items()})
            for column, package in enumerate(("foms.services.cs_agent", "foms.areas.assistant.service")))
SONNET, HAIKU = "claude-sonnet-5-5", "claude-haiku-5-5"


@pytest.fixture(autouse=True)
def _nothing_leaves(monkeypatch):
    """바깥으로 나가는 요청은 모두 실패로 본다."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("바깥으로 나가면 안 된다")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


# ── 두뇌에 보내는 인자 ───────────────────────────────────────────────────
CASE = {"turn_id": 7, "question": "합성 문이 처졌어요\n둘째 줄", "sent": "합성 경첩 조정 안내", "photos": ["현장 사진: 합성 문"],
        "talk": None, "detail": "합성 이유", "context": "합성 앞 대화", "customer_photos": ["현장 사진: 합성 벽"]}
FROZEN = SimpleNamespace(knowledge=("[k/1] 합성 하나",), ontology=("[o/1] 합성 상황",))
PICTURE = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AA=="}}


def _photo_group(side: Any, **case: Any) -> Any:
    return side.learn.PhotoGroup("site_photo", "defect", ({**CASE, **case},))


def _prepared(side: Any) -> list[Any]:
    return [side.prep.Prepared(ref=None, kind=kind, media_type=media, data=data)
            for kind, media, data in (("image", "image/jpeg", b"one"), ("document", "application/pdf", b"two"))]


ASKS = {
    "사진 배우기": lambda s, m, c: s.learn_ask.build_params([_photo_group(s), _photo_group(s, talk="합성 대화")], ["[k/1] 합성"],
                                                       model=m, cfg=c),
    "사진 배우기 · 지식 없음": lambda s, m, c: s.learn_ask.build_params([_photo_group(s)], [], model=m, cfg=c),
    "사진 배우기 · 안 가린 글": lambda s, m, c: s.learn_ask.build_params([_photo_group(s, sent=f"전화 {PHONE}")], [], model=m, cfg=c),
    "사진 설명": lambda s, m, c: s.desc.build_params(b"jpeg", reason="missing", detail=" 합성 이유 ", cfg=c),
    "사진 설명 · 빈 이유": lambda s, m, c: s.desc.build_params(b"jpeg", reason=None, detail="  ", cfg=c),
    "사진 설명 · 안 가린 이유": lambda s, m, c: s.desc.build_params(b"jpeg", reason=None, detail=f"전화 {PHONE}", cfg=c),
    "그림 읽기": lambda s, m, c: s.image.build_params(_prepared(s), conversation="합성 상담 글", chat_id="uc-1", now=NOW, cfg=c),
    "그림 읽기 · 전체 대화": lambda s, m, c: s.image.build_params(_prepared(s)[:1], conversation="합성 전체", chat_id="uc-1", now=NOW,
                                                          cfg=c, question="합성 질문", full=True),
    "주간 고침": lambda s, m, c: s.weekly.build_params(
        [s.gates.Group("hours", "missing", (CASE, {**CASE, "talk": "합성 대화"}))],
        SimpleNamespace(items=[SimpleNamespace(item_id="i-1", kind="fact", intents=["hours"], text="합성 지식")]), cfg=c),
    "밤 배우기": lambda s, m, c: s.night.build_params([["사례 1", "| 합성"]], ["[k/1] 합성 하나"], ["합성 제안"], model=m, cfg=c,
                                                 effort="high", images=[PICTURE], differs=["합성 다른 말"]),
    "밤 배우기 · 빈 목록": lambda s, m, c: s.night.build_params([], [], [], model=m, cfg=c),
    "밤 배우기 · 굳힌 목록": lambda s, m, c: s.night.build_params([["사례 1"]], ["[k/1] 합성 하나", "[k/2] 합성 둘"], [], model=m, cfg=c,
                                                         ontology=["[o/2] 새 상황"], frozen=FROZEN),
    "이어 붙이기": lambda s, m, c: s.link.build_params(["[s/1] 합성"], ["[t/1] 합성"], model=m, effort="high", cfg=c,
                                                  refused=["합성 거절"]),
    "이어 붙이기 · 굳힌 목록": lambda s, m, c: s.link.build_params([], [], model=m, effort="low", cfg=c, frozen=FROZEN,
                                                          knowledge=["[k/2] 합성 둘"], ontology=["[o/1] 합성 상황"]),
}


@pytest.mark.parametrize("fallback", [True, False])
@pytest.mark.parametrize("model", [SONNET, HAIKU])
@pytest.mark.parametrize("name", ASKS)
def test_what_the_model_gets_is_the_same_to_the_letter(name, model, fallback):
    def built(side: Any) -> Any:
        settings = {**side.settings.DEFAULTS, "fallback_enabled": fallback, "image_model": model, "image_effort": "high",
                    "image_max_tokens": 4321, side.desc.PHOTO_DESC_MODEL_FIELD: model, side.weekly.WEEKLY_MODEL_FIELD: model}
        got = outcome(lambda: json.dumps(ASKS[name](side, model, side.settings.PanelSettings(settings)), ensure_ascii=False))
        return got
    old, new = built(OLD), built(NEW)
    assert old == new
    assert old[0] == ("오류" if "안 가린" in name else "답")
    if old[0] == "답":  # 두 갈래(대체를 보냄 · 안 보냄)를 모두 지난다
        assert ("fallbacks" in json.loads(old[1])) is (fallback and model == SONNET)


# ── 안 하나를 넣는 길 ────────────────────────────────────────────────────
def _item(key: str, item_type: str, payload: Any = None) -> SimpleNamespace:
    return SimpleNamespace(item_key=key, item_type=item_type, payload=payload, version=3)


ITEMS = {"door": ("product_line", {"aliases": ["문짝"], "color": "합성"}), "bare": ("product_line", None),
         "option": ("option", {}), "full": ("option", {"aliases": [f"말{n}" for n in range(20)]}),
         "bundle": ("option", {"group": True}), "sit": ("situation", None), "rule": ("build_rule", None),
         "fact": ("fact", None)}
NEW_ITEM = {"name": " 합성 이름 ", "text": " 합성 글 "}
IDEAS = [
    *({**NEW_ITEM, "kind": kind, "target_key": target} for kind in ("new_situation", "new_build_rule")
      for target in ("", "none", "door", "option", "bundle", "fact")),
    *({**NEW_ITEM, "kind": "new_situation", **bad} for bad in (
        {"name": ""}, {"name": "가" * 60}, {"name": "가" * 61}, {"name": "두\n줄"}, {"name": 3}, {"text": " "}, {"text": None},
        {"text": "가" * 2000}, {"text": "가" * 2001})),
    *({"kind": "update", "key": key, **words} for key in ("sit", "rule", "door", "none", "")
      for words in (NEW_ITEM, {"name": "합성"}, {"text": "합성"}, {})),
    *({"kind": "alias", "key": key, "aliases": words} for key in ("door", "bare", "option", "full", "bundle", "sit", "none", "")
      for words in (["새 말", " 새 말 ", "문짝"], ["문짝"], [], None, [3, "", "가" * 61], ["가" * 60])),
    *({"kind": "link", "key": key, "target_key": target} for key in ("sit", "rule", "none", "")
      for target in ("door", "option", "bundle", "fact", "none", "")),
    *({"kind": kind, "key": "sit"} for kind in (None, "", "delete", ["update"])),
]


@pytest.mark.parametrize("is_open", [False, True])
@pytest.mark.parametrize("agent", [{}, {"agent_name": "cs_handoff"}])
@pytest.mark.parametrize("raw", IDEAS, ids=lambda raw: "-".join(str(v)[:12] for v in raw.values()))
def test_one_idea_is_filed_the_same(monkeypatch, raw, agent, is_open):
    def run(learn: Any) -> Any:
        log: list[Any] = []
        items = {key: _item(key, *found) for key, found in ITEMS.items()}
        with monkeypatch.context() as patch:
            patch.setattr(learn, "is_group_option", lambda _type, key, _payload: key == "bundle")
            patch.setattr(learn, "current_object", lambda _s, key: log.append(("찾기", key)) or items.get(key))
            patch.setattr(learn, "_open", lambda _s, *args: log.append(("열린 안", args)) or is_open)
            for name in ("propose_create", "propose_update", "propose_link"):
                patch.setattr(learn, name, lambda _s, name=name, **kw: log.append((name, repr(sorted(kw.items())))) or name)
            code, make = learn._filer(None, raw, key="lahom/synth", reason="합성", evidence=["case:1"], now=NOW, known="앎", **agent)
            log.append(("코드", code, make is None))
            for item in items.values():
                item.version = 4  # 판 번호는 넣을 때 읽는다
            log.append(make() if make else None)
        return log
    assert run(OLD.learn) == run(NEW.learn)


def _ideas(ids: list[int]) -> dict[str, list[dict[str, Any]]]:
    """두뇌가 낸 안 묶음 — 차례대로 넣는다."""
    alias = {"kind": "alias", "key": "common/door-hinged", "name": "", "text": "", "aliases": ["합성 문짝 처짐"]}
    link = {"kind": "link", "key": "lahom/sit-door", "target_key": "common/door-hinged", "name": "", "text": ""}
    reword = {"kind": "update", "key": "lahom/sit-door", "name": "", "text": "합성 문 처짐 상황 — 사진이 오면 경첩 안내"}
    return {
        "넷 다 들어감": [ask(ids), ask(ids, **alias), ask(ids, **link), ask(ids, **reword)],
        "제품에 이은 새 상황 · 제작 조건": [ask(ids, target_key="common/door-hinged"),
                                 ask(ids, kind="new_build_rule", name="합성 조건", target_key="common/door-hinged")],
        "같은 안 두 번": [ask(ids), ask(ids), ask(ids, **alias), ask(ids, **alias), ask(ids, **link), ask(ids, **link),
                     ask(ids, **reword), ask(ids, **reword)],
        "막힌 것들": [ask(ids, text=SITUATION_TEXT + " 보증 37개월"), ask(ids, why=f"연락처 {PHONE}"), ask(ids, why=""),
                  ask(ids, evidence_turn_ids=[999]), ask(ids, group=5), ask(ids, group=-1), ask(ids, group=True),
                  ask(ids, group="0"), ask(ids, kind="update", key="common/door-hinged"), ask(ids, kind="없는 것"),
                  ask(ids, **{**alias, "aliases": []})],
        "상한 넘김": [ask(ids, name=f"합성 상황 {'가' * n}", text=SITUATION_TEXT + "요" * n) for n in range(1, 24)],
        "없음": [],
    }


@contextlib.contextmanager
def _written(log: list[Any]):
    """DB 문장과 커밋 · 되돌리기를 차례로 적는다."""
    def on_sql(_conn, _cursor, statement, *_rest):
        # 설정 문은 잠그고 읽는 횟수가 다르고, 줄을 만들 때 저장점을 쓴다. 저장된 값은 saved_rows 가 견준다
        if "system_settings" not in statement and "SAVEPOINT" not in statement:
            log.append(statement)
    watch = [(engine, "before_cursor_execute", on_sql), (engine, "commit", lambda _c: log.append("커밋")),
             (engine, "rollback", lambda _c: log.append("되돌리기"))]
    for target, name, call in watch:
        event.listen(target, name, call)
    try:
        yield
    finally:
        for target, name, call in watch:
            event.remove(target, name, call)


@pytest.mark.parametrize("judged", [True, False])
@pytest.mark.parametrize("name", _ideas([]))
def test_a_week_of_photos_leaves_the_same_rows(channel, caplog, name, judged):  # noqa: F811
    def run(learn: Any) -> Any:
        admin = start_over()
        create(db_session, admin, "common/door-hinged", item_type="product_line", layer="common", brand="COMMON",
               name="합성 여닫이")
        create(db_session, admin, "lahom/sit-door", item_type="situation", layer="cs", brand="LAHOM", name="합성 문 처짐",
               text="합성 문 처짐 상황")
        db_session.commit()
        ids = [done_turn("uc-1", 11), done_turn("uc-2", 12, outcome="edited")]
        on()
        client, log = FakeAnthropic({"proposals": _ideas(ids)[name]}), []
        caplog.clear()
        with agent_judge() if judged else contextlib.nullcontext(), caplog.at_level(logging.INFO), _written(log):
            counts = learn.run_photo_learning(db_session, now=NOW, client=client)
        said = [r.getMessage() for r in caplog.records if "사진 학습" in r.getMessage()]
        return counts, log, client.params, said, saved_rows()
    old, new = run(OLD.learn), run(NEW.learn)
    assert old == new
    if judged and name == "넷 다 들어감":
        assert old[0]["filed"] == 4
    if judged and name == "상한 넘김":
        assert old[0]["filed"] == 10 and old[0]["blocked"]["cap"] == 10


@pytest.mark.parametrize("error", [None, StoreError("합성"), ValueError("합성")])
def test_an_error_while_filing_is_counted_or_raised_the_same(monkeypatch, error):
    class Coded(StoreError):
        code = "SYNTH_CODE"

    def run(learn: Any, raised: Any) -> Any:
        def make() -> None:
            if raised is not None:
                raise raised
        groups = [learn.PhotoGroup("site_photo", "defect", ({"turn_id": 1, "chat_id": "a", "staff": 1},
                                                            {"turn_id": 2, "chat_id": "b", "staff": 2}))]
        keys_seen: list[Any] = []
        with monkeypatch.context() as patch:
            patch.setattr(learn, "_filer", lambda _s, _raw, **kw: keys_seen.append(kw) or (None, make))
            got = outcome(learn.file_proposals, None, [ask([1, 2]), ask([1, 2])], groups, week="2026-W45", now=NOW, known="")
        return got, keys_seen
    for raised in (error, Coded("합성")):
        assert run(OLD.learn, raised) == run(NEW.learn, raised)


# ── 그림 미리 읽기 ───────────────────────────────────────────────────────
CHATS = [(f"uc-{n}", NOW - datetime.timedelta(minutes=n)) for n in range(1, 6)]
TICKS = {
    "다 읽음": {}, "파일 정보 없음": {"uc-2": False}, "기다리는 상담 없음": {"chats": []},
    "앞서 못 얻은 상담": {"skip": 2}, "꺼짐": {"on": False}, "대표 아님": {"leader": False}, "처음부터 멈춤": {"stop": 0},
    "첫 상담 앞에서 멈춤": {"stop": 1}, "둘째 상담 앞에서 멈춤": {"stop": 2},
    "읽다가 멈춤": {"uc-2": "멈춤"}, "채널톡 한도": {"uc-2": "한도"}, "채널톡 오류": {"uc-2": "오류"},
    "모두 오류": {"uc-1": "오류", "uc-2": "오류", "uc-3": "오류"}, "모르는 오류": {"uc-2": "모름"},
}


@pytest.mark.parametrize("given_reader", [True, False])
@pytest.mark.parametrize("name", TICKS)
def test_a_tick_of_reading_ahead_is_the_same(monkeypatch, caplog, name, given_reader):
    scene = TICKS[name]

    def run(side: Any) -> Any:
        ahead, log = side.preread, []
        errors = {"멈춤": side.loop.PassStopped(), "한도": side.read.ChannelRateLimited("합성", retry_after=1),
                  "오류": side.read.ChannelReadError("합성", status=503), "모름": KeyError("합성")}

        def one_chat(_session, chat_id, *, result, reader, now, cfg, stop, deps):
            log.append(("상담", chat_id, reader, now, cfg, type(stop).__name__, deps))
            result.read += 1
            what = scene.get(chat_id, True)
            if what in errors:
                raise errors[what]
            return what

        @contextlib.contextmanager
        def lock(_bind, key):
            log.append(("잠금", key))
            yield scene.get("leader", True)
            log.append("잠금 풂")

        class Stop(side.loop.StopFlag):
            asked = 0

            def is_set(self) -> bool:
                self.asked += 1
                log.append("멈춤 확인")
                return "stop" in scene and self.asked > scene["stop"]
        session = SimpleNamespace(commit=lambda: log.append("커밋"), rollback=lambda: log.append("되돌리기"), get_bind=lambda: None)
        memory = ahead.PrereadMemory()
        for chat_id, at in CHATS[:scene.get("skip", 0)]:
            memory.remember(chat_id, at)
        with monkeypatch.context() as patch:
            patch.setattr(ahead, "read_settings", lambda _s, log: "설정")
            patch.setattr(ahead, "switched_on", lambda _s, _cfg: scene.get("on", True))
            patch.setattr(ahead, "_waiting_chats", lambda _s, now: log.append(("고르기", now)) or scene.get("chats", CHATS))
            patch.setattr(ahead, "_one_chat", one_chat)
            patch.setattr(ahead, "leader_lock", lock)
            patch.setattr(ahead, "OpenApiReader", lambda sleep: "새 읽기 도우미")
            caplog.clear()
            got = outcome(ahead.run_preread_tick, session, memory=memory, stop=Stop(), now=NOW,
                          reader="받은 도우미" if given_reader else None, client="두뇌", transport="길")
        return got, log, list(memory.seen.items()), [(r.levelname, r.getMessage()) for r in caplog.records]
    old = run(OLD)
    assert old == run(NEW)
    assert (old[0][0] == "오류") is (name == "모르는 오류")
