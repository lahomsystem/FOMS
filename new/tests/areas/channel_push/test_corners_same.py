"""드물게 생기는 자리(권한 · 빈 칸 · 딱 한도)의 답이 옛 코드와 같은지 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.api.channel import channel_integration as old
from foms.areas.channel_push.routes import health, preview, push, quote_image
from foms.areas.channel_push.service import as_message, manager_room
from foms.services import channel_as_message as old_as
from foms.services import channel_manager_room as old_room
from tests.areas.channel_push.outside import open_outside, seed_order, seed_user
from tests.areas.channel_push.push_desk import Desk, both
from tests.areas.channel_push.test_preview_same import _as_document, _attach, _look
from tests.areas.channel_push.test_quote_image_same import _press
from tests.areas.channel_push.test_room_texts_same import _entry, _order, _same

ROLES = ("ADMIN", "MANAGER", "STAFF", "VIEWER")
PUSH = (old.api_channel_push_manual, push.api_channel_push_manual)
PAGES: dict[str, tuple[Any, str, str, tuple[str, ...]]] = {
    "보낸 기록": ((old.api_channel_admin_delivery_status, health.api_channel_admin_delivery_status), "delivery-status", "GET", ROLES[:2]),
    "미리 보기": ((old.api_channel_push_preview, preview.api_channel_push_preview), "push-preview", "GET", ROLES[:3]),
    "보내기": (PUSH, "push-manual", "POST", ROLES[:3]),
    "견적서": ((old.api_channel_push_estimate, quote_image.api_channel_push_estimate), "push-estimate", "POST", ROLES[:3]),
}


@pytest.fixture
def outside(app: Any) -> Any:
    return open_outside(app)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("page", PAGES)
def test_들어올_수_있는_사람이_같다(outside, page, role) -> None:
    views, path, method, allowed = PAGES[page]
    seen, _ = outside.same(views, request={"path": f"/api/channel/{path}", "method": method}, user_id=seed_user(role))
    assert (seen.result.status_code != 302) is (role in allowed)


@pytest.mark.parametrize("body", ["null", "", "{", "[]", "0", "[1]", '"글"'])
def test_보내기에_온_몸이_이상해도_같은_답이다(outside, body) -> None:
    request = {"path": "/api/channel/push-manual", "method": "POST", "data": body, "content_type": "application/json"}
    outside.same(PUSH, request=request, user_id=seed_user())


def test_보낸_기록은_따로_정하지_않으면_쉰_개다(outside) -> None:
    from db import db_session
    from models import ChannelDeliveryLog

    db_session.add_all([ChannelDeliveryLog(event_key=f"e-{number}", source_type="order", source_id=number, target_type="group",
                                           target_id="room-1", status="sent") for number in range(52)])
    db_session.commit()
    views, path, *_ = PAGES["보낸 기록"]
    seen, _ = outside.same(views, request={"path": f"/api/channel/{path}"}, user_id=seed_user("ADMIN"))
    assert len(seen.result.get_json()["recent_logs"]) == 50


def test_미리_보기_파일의_빈_칸과_그림이_아닌_파일이_같다(outside) -> None:
    order_id = seed_order(_as_document())
    _attach(order_id, "as", 4, as_log_id="al_1", filename=lambda number: "" if number == 1 else f"{number}",
            file_type=lambda number: ["image", "", "video", "file"][number],
            storage_key=lambda number: f"orders/as/{number}.{['jpg', 'jpg', 'mp4', 'pdf'][number]}",
            thumbnail_key=lambda number: "thumb/2" if number == 2 else None)
    status, body, events = _look(outside, order_id=order_id, push_kind=" as ")
    assert status == 200 and [file["is_image"] for file in body["files"]] == [True, True, False, False]
    assert body["files"][1]["filename"] == "file" and len([one for one in events if one[0] == "주소"]) == 2


def test_이번_회차_파일이_없으면_지난번_뒤로_올린_것을_고른다(outside) -> None:
    order_id = seed_order(_as_document(channeltalk_push_as={"pushed": True, "cycle_id": "c-1", "max_attachment_id": 2}))
    _attach(order_id, "as", 4)
    files = _look(outside, order_id=order_id)[1]["files"]
    assert [file["selected"] for file in files] == [True, True, False, False]


def test_한_바이트짜리_그림은_비어_있는_것과_다르게_답한다(outside, monkeypatch) -> None:
    monkeypatch.setenv("CHANNEL_GROUP_ESTIMATE", "room-e")
    status, body, *_ = _press(outside, seed_order({}), (b"\x89", "a.png", "image/png"))
    assert status == 400 and "올바른 PNG" in body["message"]


@pytest.mark.parametrize("log", [
    [{"type": "memo", "text": "숫자 시각", "ts": 3}, _entry(1, "memo", "글자 시각")], [_entry(1, "memo", "가" * 3000)], 5, {"text": "글"}])
def test_AS_기록이_이상하거나_아주_길어도_글이_같다(log) -> None:
    _same(old_as.build_as_push_text, as_message.build_as_push_text, _order({"shipment": {"as_content": "소음", "as_log": log}}))


@pytest.mark.parametrize("names", [None, ["이영희"], [" 이영희 "], ["이영희", "김철수"]])
@pytest.mark.parametrize("written", ["이영희", " 이영희 ", "이영희, 김철수", "김/철수", "None", 7])
def test_담당자_이름에_빈칸이_있어도_같은_방을_찾는다(outside, written, names) -> None:
    from db import db_session

    for number, name in enumerate([" 이영희 ", "김철수", " 김/철수 ", ""]):
        seed_user(name=name, channel_drawing_group_id=f" room-{number} ")
    order = SimpleNamespace(manager_name=written, structured_data={"parties": {"manager": {"names": names}}} if names else {})
    before, after = (str(home.resolve_manager_room(db_session, order)) for home in (old_room, manager_room))
    assert after == before


def test_확장자나_종류가_없는_첨부와_자리가_빈_첨부가_같다(app) -> None:
    rows = [("a", "video", "글"), ("b", "", "글"), ("c.pdf", "file", "글"), ("", "video", "글"), ("d.png", "image", "")]

    def story(desk: Desk) -> Any:
        desk.order(1, {}, [{"category": "measurement", "storage_key": place and f"d/{number}", "filename": name, "file_type": kind}
                           for number, (name, kind, place) in enumerate(rows)])
        return desk.press(order_id=1, push_kind="measurement", text="글")

    (body, _), desk, _ = both(app, story)
    assert body["files_count"] == 4
    assert [each["mime"] for each in desk.sent[0]["dto"]["files"]][:2] == ["video/mp4", "image/jpeg"]
