"""고친 까닭과 사진: 옛 함수와 새 함수에 같은 일을 차례로 시켜 답 · SQL · 커밋 · 되돌림 · 저장된 줄을 견준다."""

from __future__ import annotations

import datetime
import importlib
import io
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from db import db_session
from models import CsAgentTurn, CsAgentTurnPhoto, SystemSetting, User
from tests.areas.ai_staff.evals_pair import watched
from tests.areas.assistant.old_and_new import outcome
from tests.areas.assistant.saved_rows import saved_rows, start_over

OLD = importlib.import_module("foms.services.cs_agent.edit_detail")
NEW = importlib.import_module("foms.areas.assistant.service.edit.detail")
OLD_FILES = importlib.import_module("foms.services.cs_agent.edit_photos")
NEW_FILES = importlib.import_module("foms.areas.assistant.schemas.edit.photos")
SETTINGS = importlib.import_module("foms.services.cs_agent.settings")
TURNS = importlib.import_module("foms.services.cs_agent.turns")

SENT = datetime.datetime(2026, 9, 2, 0, 0)
DAY = datetime.timedelta(hours=24)
SECOND = datetime.timedelta(seconds=1)
WRITER, OTHER, ADMIN = 901, 902, 903
FIRST, NOT_EDITED, NO_SENDER, ONLY_STARTED, ONLY_UPDATED = 71, 72, 73, 74, 75


def at(moment: datetime.datetime) -> datetime.datetime:
    """시간대가 붙은 시각."""
    return moment.replace(tzinfo=datetime.timezone.utc)


def picture(mode: str = "RGB", color: Any = (200, 30, 30), size: tuple[int, int] = (64, 48), kind: str = "JPEG", **save: Any) -> bytes:
    """지어낸 그림 한 장."""
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, format=kind, **save)
    return out.getvalue()


class Store:
    """메모리에만 두는 가짜 저장소. 한 일을 차례로 적는다."""

    storage_type = "r2"

    def __init__(self, seen: list[Any], *, fails: tuple[str, ...] = ()) -> None:
        self.seen, self.fails, self.kept = seen, fails, {}

    def put_private_bytes(self, key: str, data: bytes, content_type: str) -> bool:
        self.seen.append(("올림", key.rsplit("/", 1)[0], key[-4:], len(data), content_type))
        self.kept[key] = data
        return "올리기" not in self.fails

    def read_file_bytes(self, key: str) -> Any:
        self.seen.append("읽음")
        return self.kept.get(key)

    def delete_file(self, key: str) -> bool:
        self.seen.append(("지움", key in self.kept))
        return "지우기" not in self.fails


def ground(*, on: bool = True, photos: bool = True) -> None:
    """직원 셋과 차례 다섯(보낸 때가 적힌 꼴이 저마다 다르다)."""
    start_over()
    for number, role in ((WRITER, "STAFF"), (OTHER, "STAFF"), (ADMIN, "ADMIN")):
        db_session.add(User(id=number, username=f"pair-{number}", password="x", role=role, team="CS", name="홍길동", is_active=True))
    db_session.merge(SystemSetting(setting_key=TURNS.SWITCH_KEY, setting_value={"loop": "on" if on else "off", "draft": "memo"}, version=1))
    db_session.merge(SystemSetting(setting_key=SETTINGS.SETTINGS_KEY, version=1, setting_value={
        **SETTINGS.DEFAULTS, OLD.DETAIL_FIELD: True, OLD.PHOTOS_FIELD: photos}))
    before = SENT - datetime.timedelta(days=9)
    turns = {FIRST: ("edited", WRITER, SENT, before, before), NOT_EDITED: ("as_is", WRITER, SENT, before, before),
             NO_SENDER: ("edited", None, SENT, before, before), ONLY_STARTED: ("edited", WRITER, None, SENT, before),
             ONLY_UPDATED: ("edited", WRITER, None, None, SENT)}
    for number, (kind, sender, sent, started, updated) in turns.items():
        db_session.add(CsAgentTurn(id=number, brand="LAHOM", chat_id=f"pair-{number}", last_user_message_id=f"m-{number}",
                                   state="posted", outcome=kind, sent_by_user_id=sender, sent_at=sent,
                                   send_started_at=started, updated_at=updated))
    db_session.commit()


def steps() -> list[tuple[str, dict[str, Any]]]:
    """차례로 시킬 일."""
    todo: list[tuple[str, dict[str, Any]]] = []
    people = {name: SimpleNamespace(id=number, role=role)
              for name, number, role in (("쓴 사람", WRITER, "STAFF"), ("남", OTHER, "STAFF"), ("관리자", ADMIN, " admin "))}

    def do(name: str, who: str = "쓴 사람", when: datetime.datetime = SENT, turn: int = FIRST, **rest: Any) -> None:
        todo.append((name, {"turn_id": turn, "user": people[who], "now": at(when), **rest}))

    for turn in (FIRST, NOT_EDITED, NO_SENDER, ONLY_STARTED, ONLY_UPDATED, 999):
        for when in (SENT + DAY, SENT + DAY + SECOND):
            do("save_detail", when=when, turn=turn, detail="선반 깊이를 다르게 안내함")
    for who in ("남", "관리자"):
        do("save_detail", who, SENT + 3 * DAY, detail="다시 적음")
    for detail in (None, 7, "가" * OLD.MAX_DETAIL, "가" * (OLD.MAX_DETAIL + 1), "연락은 " + "-".join(("010", "7" * 4, "3" * 4)), "  "):
        do("save_detail", detail=detail)
    for turn in (NOT_EDITED, NO_SENDER):
        do("add_photo", turn=turn, data=picture(), no_personal=True)
    do("add_photo", data=b"", no_personal=True)
    same = picture()
    for count, data in enumerate((same, same, *(picture(color=(n, n, n)) for n in range(OLD.MAX_PHOTOS)))):
        do("add_photo", "관리자" if count == 2 else "쓴 사람", SENT + SECOND * count, data=data, no_personal=count % 2 == 0)
    for seq in (1, 2, 9):
        for who, when in (("쓴 사람", SENT + DAY), ("쓴 사람", SENT + DAY + SECOND), ("남", SENT), ("관리자", SENT + 3 * DAY)):
            do("photo_for_view", who, when, seq=seq)
    for who, seq in (("남", 1), ("쓴 사람", 9), ("쓴 사람", 1), ("쓴 사람", 1)):
        do("delete_photo", who, seq=seq)
    do("photo_for_view", seq=1)
    for _again in range(2):  # 지운 자리만큼만 더 들어간다. 지운 사진과 같은 사진은 다시 올릴 수 있다
        do("add_photo", data=same, no_personal=True)
    return todo


def played(module: ModuleType, *, fails: tuple[str, ...] = (), **state: bool) -> list[Any]:
    """처음부터 끝까지 시키고, 일마다 답과 그사이 일어난 일을 모은다. 끝에는 저장된 줄을 붙인다."""
    ground(**state)
    found: list[Any] = []
    with watched(OLD, NEW) as seen:
        store = Store(seen, fails=fails)
        for number, (name, given) in enumerate(steps()):
            extra = {} if name == "save_detail" else {"storage": store}
            answer = outcome(getattr(module, name), db_session, **given, **extra)
            found.append((number, name, answer, list(seen)))
            seen.clear()
            db_session.expire_all()
    rows = saved_rows()
    for photo in rows.get("cs_agent_turn_photos", []):
        photo["storage_key"] = photo["storage_key"] and photo["storage_key"].rsplit("/", 1)[0]  # 끝은 무작위 이름이다
    return [*found, rows]


def codes(found: list[Any]) -> set[str]:
    """나온 결과 코드."""
    return {answer[1][1]["code"] for _number, _name, answer, _seen in found[:-1]
            if answer[0] == "답" and answer[1][0] == "DetailResult"}


@pytest.mark.parametrize(("state", "expected"), [
    ({}, {"saved", "cleared", "not_found", "not_edited", "not_yours", "too_late", "bad_request", "detail_private",
          "photo_empty", "photo_saved", "photo_same", "photo_full", "photo_deleted"}),
    ({"on": False}, {"detail_off", "photo_off"}),
    ({"photos": False}, {"saved", "photo_off"}),
    ({"fails": ("올리기",)}, {"store_failed"}),
    ({"fails": ("지우기",)}, {"delete_failed"}),
], ids=["그대로", "비상 정지", "사진 끔", "올리기 실패", "지우기 실패"])
def test_every_step_is_the_same_in_both_places(app: Any, state: dict[str, Any], expected: set[str]) -> None:
    old, new = played(OLD, **state), played(NEW, **state)
    for before, after in zip(old, new, strict=True):
        assert after == before
    assert expected <= codes(old)


def test_a_clash_on_the_same_number_removes_the_uploaded_file(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    found = []
    for module in (OLD, NEW):
        ground()
        monkeypatch.setattr(module, "_next_seq", lambda *_args: 1)
        user = SimpleNamespace(id=WRITER, role="STAFF")
        with watched(OLD, NEW) as seen:
            store = Store(seen)
            answers = [outcome(module.add_photo, db_session, turn_id=FIRST, user=user, data=picture(color=(n, 0, 0)), no_personal=True,
                               now=at(SENT), storage=store) for n in (1, 2)]
            found.append((answers, list(seen), db_session.query(CsAgentTurnPhoto).count()))
    assert found[1] == found[0]
    assert found[0][0][1][1][1]["code"] == "busy" and ("지움", True) in found[0][1]


@pytest.mark.parametrize("data", [
    picture(size=(3000, 1500)), picture("RGBA", (9, 9, 9, 40), kind="PNG"), picture("LA", (9, 40), kind="PNG"),
    picture("P", 3, kind="PNG", transparency=3), picture("P", 3, kind="PNG"), picture("L", 90, kind="WEBP"), picture(kind="GIF"),
    picture()[:200], b"x" * 40, b"x" * OLD_FILES.MAX_BYTES, b"x" * (OLD_FILES.MAX_BYTES + 1),
], ids=["큰 사진", "투명", "흑백 투명", "팔레트 투명", "팔레트", "웹피", "움짤", "잘림", "그림 아님", "꽉 찬 크기", "넘친 크기"])
def test_redrawing_gives_the_same_bytes(data: bytes) -> None:
    assert outcome(NEW_FILES.redraw, data) == outcome(OLD_FILES.redraw, data)


@pytest.mark.parametrize("room", [0, 1])
def test_the_pixel_limit_is_the_same_at_its_edge(monkeypatch: pytest.MonkeyPatch, room: int) -> None:
    for files in (OLD_FILES, NEW_FILES):
        monkeypatch.setattr(files, "MAX_PIXELS", 64 * 48 - room)
    answer = outcome(NEW_FILES.redraw, picture())
    assert answer == outcome(OLD_FILES.redraw, picture())
    assert answer[0] == ("오류" if room else "답")
