"""상담 장면 — 같은 씨앗을 심고 옛 바퀴나 새 바퀴를 돌려, 남은 줄 · 바깥에 보낸 것 · 돌려준 값을 모은다.

지금은 늘 2026-11-02(월) 10시 KST 이고, 글은 모두 지어낸 것이다."""

from __future__ import annotations

import datetime
import importlib
from collections.abc import Callable
from functools import partial
from types import SimpleNamespace
from typing import Any, NamedTuple

import pytest
from sqlalchemy import select

from db import db_session
from foms.services import channel_client, channel_token_cache
from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY, SEND_LINE_HEAD, send_path
from models import CsAgentTurn, Notification, NotificationPushSubscription, NotificationUserState, SystemSetting
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.areas.assistant.support.outbound import Doors
from tests.domains.test_cs_drafting import DRAFT, NOTE, customer
from tests.domains.test_cs_send import posted, user
from tests.support import cs_image_support as pictures
from tests.support.assistant_paths import _MODULES, send, settings, turns
from tests.support.cs_agent_fakes import FakeClock, api_message, at, entity, inbound, naive, weekdays_only

NOW = at(2, 10)
SIDES = ("옛것", "새것")
MEASURED = frozenset({"latency_ms", "total_ms", "ms"})
ANSWERS = {
    "intent": "hours", "evidence_ids": ["shelf-depth"], "handoff": False, "handoff_reason": "none",
    "staff_note": NOTE, "draft": DRAFT, "done": True,
    **pictures.answer(pictures.room("안방", pictures.wall(2700, 3000), target="named")),
}
ENV = {
    "CHANNEL_OPENAPI_KEY_LAHOM": "key-lahom", "CHANNEL_OPENAPI_SECRET_LAHOM": "secret-lahom",
    "CHANNEL_OPENAPI_KEY_HAUD": "key-haud", "CHANNEL_OPENAPI_SECRET_HAUD": "secret-haud",
    "FOMS_CS_MEMO_TEST_CHAT_IDS": "uc-1,uc-2,uc-3,uc-4,uc-5", "ANTHROPIC_API_KEY": "synthetic-placeholder",
    "FOMS_CS_BRAIN_DAILY_USD": "5", "FOMS_BASE_URL": "https://foms.example", "CS_WAM_APP_ID": "synthetic-app",
    "FOMS_WEB_PUSH_ENABLED": "1", "VAPID_PRIVATE_KEY": "synthetic-vapid",
}


class Scene(NamedTuple):
    """장면 하나. ``left`` 는 바퀴마다 끝나고 남아야 할 차례의 (상태, 다시 쓰기, 보냄) — 장면이 정말 벌어졌다는 증거다."""

    seed: Callable[[Doors], None]
    left: dict[str, list[tuple[Any, ...]]]
    mode: str = "memo"
    loop_on: bool = True
    settings: dict[str, Any] = {}
    broken: dict[str, int] = {}
    during_ai: Callable[[Doors], None] | None = None
    answers: dict[str, Any] = {}
    later: tuple[int, ...] = (0,)  # 바퀴를 돌릴 때(지금에서 몇 초 뒤)


def prepare(monkeypatch: pytest.MonkeyPatch) -> None:
    """열쇠와 주소를 가짜 값으로 채우고, 쉬는 시간을 없앤다."""
    for name in ("FOMS_ENV", "RAILWAY_PROJECT_NAME", "RAILWAY_ENVIRONMENT", "VOYAGE_API_KEY", "REDIS_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    fakes = [(channel_client, "CHANNEL_APP_SECRET", "synthetic-secret"), (channel_client, "CHANNEL_ID", "201824"),
             (channel_token_cache, "_client", lambda: None)]
    fakes += [(module(name, side), "_sleep", lambda _seconds: None) for side in SIDES for name in ("brain", "memo")]
    for place, name, value in fakes:
        monkeypatch.setattr(place, name, value)


def module(name: str, side: str) -> Any:
    """짧은 이름의 옛 모듈이나 새 모듈."""
    return importlib.import_module(_MODULES[name][SIDES.index(side)])


def _say(doors: Doors, chat: str, number: str, when: datetime.datetime, person: str, text: str, **extra: Any) -> None:
    """이미 있는 상담에 글 하나를 더한다(가짜 채널톡과 수신 기록 두 곳)."""
    doors.messages[chat].append(api_message(number, when, person, text, **extra))
    inbound(100 + sum(map(len, doors.messages.values())), entity(number, when, person, text, chat=chat, **extra))


def _question(doors: Doors) -> None:
    """상담 셋 — 두 상담은 표에 있고, 한 상담은 수신 기록에만 있다."""
    customer(doors)
    customer(doors, "uc-2", text="합성 배송은 언제 되나요", when=at(2, 9, 20))
    doors.chat("uc-3")
    _say(doors, "uc-3", "m-uc-3", at(2, 9, 40), "user", "합성 영업시간이 궁금해요")


def _wrote_more(doors: Doors) -> None:
    """앞 초안 알림을 아직 안 읽었는데 손님이 더 썼다."""
    link, staff = send_path(posted(doors), "uc-1"), db_session.scalars(select(NotificationPushSubscription.user_id)).one()
    db_session.add(Notification(id=1, notification_type=NOTIFY_DRAFT_READY, target_type="USER", target_user_id=staff,
                                title="합성 앞 알림", message=f"{SEND_LINE_HEAD} {link}", is_read=False))
    db_session.flush()
    db_session.add(NotificationUserState(notification_id=1, user_id=staff, recipient_source="user"))
    db_session.commit()
    _say(doors, "uc-1", "m-more", at(2, 9, 50), "user", "선반을 하나 더 넣을 수 있나요")


def _staff_first(doors: Doors) -> None:
    """초안을 올린 상담과 아직 초안이 없는 상담에 직원이 먼저 답했다."""
    posted(doors)
    customer(doors, "uc-2")
    for chat in ("uc-1", "uc-2"):
        _say(doors, chat, f"staff-{chat}", at(2, 9, 30), "manager", "합성 선반 깊이는 350mm 로 만들어 드려요")


def _rewrite(doors: Doors) -> None:
    """부탁 둘 — 방금 한 것과, 하다가 멈춘 지 오래된 것."""
    for chat, state, when in (("uc-1", "requested", at(2, 9, 59)), ("uc-2", "working", at(2, 9, 30))):
        row = db_session.get(CsAgentTurn, posted(doors, chat))
        row.rewrite_state, row.rewrite_note_masked = state, "더 짧게 써 주세요"
        row.rewrite_requested_at = row.updated_at = naive(when)
    db_session.commit()


def _sending(doors: Doors) -> None:
    """보냄 확인 중 넷 — 상담에 있음 · 없고 오래됨 · 없고 방금 · 보내다 멈춤."""
    for chat, state, minute, arrived in (("uc-1", "unknown", 58, True), ("uc-2", "unknown", 40, False),
                                         ("uc-3", "unknown", 58, False), ("uc-4", "sending", 57, True)):
        turn_id, when = posted(doors, chat), at(2, 9, minute)
        row = db_session.get(CsAgentTurn, turn_id)
        row.send_state, row.send_started_at = state, naive(when)
        db_session.commit()
        if arrived:
            sent = api_message(f"sent-{chat}", when, "bot", DRAFT, requestId=send.request_id_for(turn_id))
            doors.messages[chat].append(sent)


def _asked_again(doors: Doors) -> None:
    """상담 셋 — 직원이 답한 뒤 또 물음 · 직원 답으로 끝남 · 열흘 넘게 묵음."""
    staff, again = ("manager", "합성 답이에요", {}), ("user", "합성 색도 고를 수 있나요", {})
    customer(doors, more=[("staff-1", at(2, 9, 10), *staff), ("again-1", at(2, 9, 20), *again)])
    customer(doors, "uc-2", more=[("staff-2", at(2, 9, 10), *staff)])
    customer(doors, "uc-4", when=at(2, 9) - datetime.timedelta(days=12))


def _is_it_ai(doors: Doors) -> None:
    """'AI 인가요' 둘 — 한 상담에는 넘김 메모가 벌써 있다."""
    for chat in ("uc-1", "uc-2"):
        customer(doors, chat, text="혹시 AI 인가요?")
    doors.messages["uc-2"].append(api_message("memo-old", at(2, 9), "bot", "[AI 초안 없음] 합성", options=["private"]))


def _photo(doors: Doors) -> None:
    plan = doors.files["plan"] = pictures.encoded(pictures.plan_image())
    customer(doors, text="도면 보내드려요 안방 붙박이장 문의요", extra={"files": [pictures.file_item("plan", plan)]})


def _cuts_in(person: str, text: str) -> Callable[[Doors], None]:
    return lambda doors: _say(doors, "uc-1", f"cut-{person}", at(2, 9, 59), person, text)


def _seen(*states: str, tick: tuple[str, ...] = ()) -> dict[str, list[tuple[Any, ...]]]:
    """두 바퀴가 끝낸 차례의 상태 — ``tick`` 은 빠른 바퀴만 다를 때."""
    return {"pass": [(state, None, None) for state in states], "tick": [(state, None, None) for state in tick or states]}


#: 장면 이름 → 장면. ``left`` 의 바퀴마다 한 번씩 돈다.
SCENES = {
    "새 질문에 초안과 메모": Scene(_question, _seen(*["posted"] * 3)),
    "손님이 더 씀": Scene(_wrote_more, _seen("posted", "posted", tick=("superseded", "posted"))),
    "초안 쓰는 사이 손님이 더 씀": Scene(customer, _seen("skipped", "posted", tick=("superseded", "posted")),
                       during_ai=_cuts_in("user", "아 깊이 말고 높이요"), later=(0, 60)),
    "직원이 먼저 답함": Scene(_staff_first, _seen("posted")),
    "초안 쓰는 사이 직원이 답함": Scene(customer, _seen("skipped", tick=("staff_replied",)),
                       during_ai=_cuts_in("manager", "제가 답해 드릴게요"), later=(0, 60)),
    "다시 쓰기 부탁": Scene(_rewrite, {"tick": [("posted", "done", None), ("posted", "failed", None)]}),
    "보냄 확인 중 맞추기": Scene(_sending, {wheel: [("posted", None, end) for end in ("sent", "failed", "unknown", "sent")]
                                  for wheel in ("pass", "tick")}, later=(0, 1)),
    "AI 오류": Scene(customer, _seen("failed"), broken={"ai": 500}, later=(0, 1200)),
    "채널톡 읽기 오류": Scene(customer, _seen("failed"), broken={"read": 503}),
    "메모 쓰기 오류": Scene(customer, _seen("failed"), broken={"memo": 400, "app": 400}),
    "메모 받았는지 모름": Scene(customer, _seen("posting"), broken={"memo": 502, "app": 502}, later=(0, 1200)),
    "스위치 꺼짐": Scene(_question, {"pass": [], "tick": [], "preread": []}, loop_on=False),
    "배우기만": Scene(_question, _seen(*["skipped"] * 3), mode="learn"),
    "배우기만 하는 사진 상담": Scene(_photo, _seen("skipped"), mode="learn", settings={"image_read_mode": "note"}),
    "직원 답 뒤 또 물음": Scene(_asked_again, _seen("posted")),
    "AI 인지 물음": Scene(_is_it_ai, _seen("posted", "skipped")),
    "넘김 메모": Scene(customer, _seen("skipped"), settings={"handoff_memo_enabled": True},
                   answers={"handoff": True, "handoff_reason": "unsure", "draft": "", "evidence_ids": []}),
    "저장만": Scene(_question, _seen(*["stored"] * 3), mode="store"),
    "사진 있는 상담": Scene(_photo, {**_seen("posted"), "preread": []},
                      settings={"image_read_mode": "note", "quote_calc_enabled": True}),
    "말 끝났는지 묻기": Scene(customer, {"tick": [("posted", None, None)]}, settings={"turn_end_mode": "on"}),
    "말이 덜 끝남": Scene(lambda doors: customer(doors, text="합성 문의", when=at(2, 9, 59) + datetime.timedelta(seconds=30)),
                    {"tick": [("posted", None, None)]}, settings={"turn_end_mode": "on"}, answers={"done": False},
                    later=(0, 20)),
}


def without_clock(value: Any) -> Any:
    """진짜 시계로 잰 것(걸린 시간)만 '잰 시간'으로 바꾼다. 재지 못해 빈 칸은 그대로 둔다."""
    if isinstance(value, dict):
        return {key: "잰 시간" if key in MEASURED and isinstance(item, (int, float)) else without_clock(item)
                for key, item in value.items()}
    return [without_clock(item) for item in value] if isinstance(value, list) else value


def plant(doors: Doors, scene: Scene, wheel: str) -> None:
    """표를 비우고 장면을 심는다."""
    start_over()
    switch = {"loop": "on" if scene.loop_on else "off", "draft": scene.mode}
    values = {**settings.DEFAULTS, "send_buttons_enabled": True, "staff_push_enabled": True,
              "realtime_enabled": wheel != "pass", **scene.settings}
    db_session.add_all([
        SystemSetting(setting_key=turns.SWITCH_KEY, setting_value=switch),
        SystemSetting(setting_key=settings.SETTINGS_KEY, setting_value=values),
        NotificationPushSubscription(user_id=user().id, endpoint="https://push.example/1", p256dh="p", auth="a")])
    db_session.commit()
    doors.answers, doors.broken = {**ANSWERS, **scene.answers}, dict(scene.broken)
    scene.seed(doors)
    doors.during_ai = partial(scene.during_ai, doors) if scene.during_ai else None


def turn_wheel(wheel: str, side: str, now: datetime.datetime, memory: Any) -> Any:
    """바퀴를 한 번 돌리고 요약을 돌려준다. AI · 채널톡 · 알림은 진짜 길 그대로다."""
    clock = FakeClock()
    reader = module("channel_read", side).OpenApiReader(
        budget=module("read_budget", side).LocalChannelBudget(clock=clock), sleep=clock.sleep)
    name, call = {"pass": ("loop", "run_pass"), "tick": ("realtime", "run_tick"),
                  "preread": ("image_preread", "run_preread_tick")}[wheel]
    extra = {"sleep": clock.sleep} if wheel == "preread" else {"is_business_day": weekdays_only}
    extra |= {} if wheel == "pass" else {"memory": memory}
    return getattr(module(name, side), call)(db_session, reader=reader, now=now, clock=clock, **extra).summary()


def run(monkeypatch: pytest.MonkeyPatch, scene: Scene, wheel: str, side: str) -> SimpleNamespace:
    """장면 하나를 한쪽 코드로 돌린 결과 — 돌려준 값 · 남은 줄 · 바깥에 보낸 것 · 차례의 끝 모습."""
    with monkeypatch.context() as patch:
        prepare(patch)
        doors = Doors().install(patch)
        channel_client._token_cache.clear()
        plant(doors, scene, wheel)
        before = saved_rows()
        memory = (module("image_preread", side).PrereadMemory() if wheel == "preread"
                  else module("realtime_memory", side).TickMemory())
        returned = [outcome(turn_wheel, wheel, side, NOW + datetime.timedelta(seconds=wait), memory)
                    for wait in scene.later]
        rows = without_clock(saved_rows())
        last = db_session.execute(select(CsAgentTurn.state, CsAgentTurn.rewrite_state, CsAgentTurn.send_state,
                                         CsAgentTurn.last_user_message_id).order_by(CsAgentTurn.id)).all()
    assert not doors.unknown, doors.unknown
    return SimpleNamespace(returned=returned, before=before, rows=rows, sent=doors.sent, doors=doors,
                           left=[tuple(row[:3]) for row in last], asked=[row[3] for row in last])
