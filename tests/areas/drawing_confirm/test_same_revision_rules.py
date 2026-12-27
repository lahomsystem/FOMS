"""수정 요청을 읽고 고치는 규칙을 옛 함수와 새 함수에 똑같이 시키고 견준다."""

from __future__ import annotations

import itertools
from types import SimpleNamespace
from typing import Any

import pytest

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 순환 없이 열린다
from foms.api.drawing import erp_orders_revision as old_routes
from foms.areas.drawing_confirm.service import revision as new_revision
from foms.areas.drawing_confirm.service import revision_edit as new_edit
from foms.areas.drawing_confirm.service import revision_files as new_files
from foms.areas.drawing_confirm.service import revision_source as new_source
from foms.services.orders import drawing_revision_edit as old_edit
from foms.services.orders import drawing_revision_files as old_files
from foms.services.orders import drawing_revision_source as old_source
from tests.areas.drawing_as.rule_sides import both
from tests.support.short_ids import short

MINE = "orders/7/drawing_gateway/"
SHEETS = [{"key": "k/a"}, "글", {"key": " k/b "}, {"key": ""}, {"key": "k/a"}]
REQUEST = {"action": "REQUEST_REVISION", "by_user_id": 3, "note": "줄여 주세요", "at": "2026-12-01 00:00:00"}
WHERE_FROM: list[Any] = [None, "", " ", "customer", " customer ", "sales", "모름", 3]
HOW: list[Any] = [None, "", "phone", " kakao ", "store", "편지", ["phone"]]


@pytest.mark.parametrize("name", ["a.png", "A.JPG", "a.heic", "a.mp4", "A.MOV", "a.pdf", "a", "가짜.webm"])
def test_files_are_kept_and_shown_the_same(name):
    """사진 · 영상 · 그 밖의 파일로 나누는 것과, 다시 보여 줄 때의 주소 · 작은 그림이 같다."""
    for shown_name in (None, "", "  ", 3, " 붙임.mp4 ", "가" * 255 + "나"):
        files = [{"key": MINE + name, "filename": shown_name}]
        both(old_files.normalize_revision_files, new_files.normalize_revision_files, 7, files)
        both(old_files.revision_reference_display_rows, new_files.revision_reference_display_rows, 7, files)


@pytest.mark.parametrize("key", [None, 3, "", " ", "a.png", f"{MINE}a.png ", "orders/70/drawing_gateway/a.png",
                                 "orders/7/drawing/a.png", MINE, f"{MINE}../a.png", f"{MINE}a b.png", f"/{MINE}a.png"], ids=short)
def test_files_of_others_stay_hidden_the_same(key):
    """이 주문의 도면 화면에서 올린 파일이 아니면 몇 개인지만 센다."""
    files = [{"key": key, "filename": "a.png", "view_url": "http://example.com"}, "글", None, {}, {"key": f"{MINE}ok.png"}]
    for order_id in (7, "7", None, 0, 70):
        both(old_files.is_revision_reference_key, new_files.is_revision_reference_key, order_id, key)
        both(old_files.normalize_revision_files, new_files.normalize_revision_files, order_id, files)
        both(old_files.revision_reference_display_rows, new_files.revision_reference_display_rows, order_id, files)
    rows, hidden = new_files.revision_reference_display_rows(7, files)
    assert ([row["key"] for row in rows], hidden) == ([f"{MINE}ok.png"], 4)


@pytest.mark.parametrize("files", [None, "글", {}, [], [{"key": f"{MINE}a.png"}] * 20, [{"key": f"{MINE}a.png"}] * 21], ids=short)
def test_file_lists_are_the_same(files):
    """목록이 아니거나 비었거나 스무 개를 넘을 때가 같다."""
    both(old_files.revision_reference_display_rows, new_files.revision_reference_display_rows, 7, files)
    both(old_files.normalize_revision_files, new_files.normalize_revision_files, 7, files)
    both(old_edit.parse_revision_edit_body, new_edit.parse_revision_edit_body, 7, {"files": files})
    both(old_edit.edit_revision_prefill, new_edit.edit_revision_prefill, 7, {**REQUEST, "files": files})


@pytest.mark.parametrize("source", WHERE_FROM, ids=short)
@pytest.mark.parametrize("via", HOW, ids=short)
def test_source_words_are_the_same(source, via):
    """출처와 받은 경로를 읽는 규칙과, 화면 · 알림에 붙는 말이 같다."""
    entry = {"source": source, "received_via": via}
    both(old_source.parse_revision_source, new_source.parse_revision_source, entry)
    both(old_edit.parse_revision_edit_body, new_edit.parse_revision_edit_body, 7, entry)
    both(old_source.received_via_label, new_source.received_via_label, entry)
    both(old_source.notification_message_prefix, new_source.notification_message_prefix, entry)
    for edited in (True, False):
        both(old_source.notification_title, new_source.notification_title, entry, edited=edited)
    for round_no in (2, 1, 0, -1, None):
        both(old_source.revision_source_tag, new_source.revision_source_tag, entry, round_no)
    for team in ("SALES", " CS ", "DRAWING", "PRODUCTION", "없는팀", "", None):
        both(old_source.staff_request_tag, new_source.staff_request_tag, entry, team)


def test_what_the_tags_say():
    """붙는 말 몇 가지는 글자까지 못 박는다."""
    entry = {"source": "customer", "received_via": "kakao"}
    assert new_source.revision_source_tag(entry, 1) == "고객 요청 · 1차 · 카톡 답장"
    assert (new_source.staff_request_tag({}, "SALES"), new_source.staff_request_tag(entry, "SALES")) == ("수정 요청 · 영업", "")


@pytest.mark.parametrize("value", [None, "글", [], 3])
def test_no_request_is_the_same(value):
    """요청이 아예 없거나 꼴이 틀려도 빈 답이 같다."""
    for name, args in (("parse_revision_source", ()), ("received_via_label", ()), ("request_rounds", ()),
                       ("revision_source_tag", (1,)), ("staff_request_tag", ("SALES",))):
        both(getattr(old_source, name), getattr(new_source, name), value, *args)
    both(old_edit.edit_revision_prefill, new_edit.edit_revision_prefill, 7, value)
    both(old_edit.editable_revision_request, new_edit.editable_revision_request, value)
    both(old_edit.is_requester, new_edit.is_requester, SimpleNamespace(id=3), value)


STEPS: list[Any] = [{"action": "TRANSFER"}, {"action": "REQUEST_REVISION"}, {"action": "CONFIRM_RECEIPT"}, {"action": "그 밖"}, "글"]


def test_history_is_counted_the_same():
    """이력이 어떤 차례로 쌓여도 몇 차 요청인지와, 취소한 뒤 돌아갈 상태가 같다."""
    for history in itertools.chain.from_iterable(itertools.product(STEPS, repeat=n) for n in range(5)):
        both(old_source.request_rounds, new_source.request_rounds, list(history))
        both(old_routes._resolve_revision_restore_status, new_revision.resolve_revision_restore_status, list(history))
    assert new_source.request_rounds([STEPS[1], "글", STEPS[0], STEPS[1], STEPS[1], STEPS[0], STEPS[1]]) == {0: 0, 3: 2, 4: 2, 6: 4}
    assert new_revision.resolve_revision_restore_status([STEPS[0], STEPS[2], "글"]) == "CONFIRMED"


OK = {"customer_ok": True, "customer_ok_via": " phone ", "customer_ok_note": " 좋대요 "}
CONFIRMED = [{"action": "CONFIRM_RECEIPT", "n": 1}, {"action": "CONFIRM_RECEIPT", "n": 2}, "글", {"action": "TRANSFER"}]


@pytest.mark.parametrize("body", [None, "글", {}, {"note": "딴 칸"}, OK, {"customer_ok": 0}, {"customer_ok_via": "편지"},
                                  {"customer_ok_via": 3}, {"customer_ok_note": "가" * 201}, {"customer_ok_note": 3}], ids=short)
def test_customer_ok_is_attached_the_same(caplog, body):
    """고객이 확인해 준 내용을 마지막 도면 확정에만 붙이고, 모르는 경로는 경고를 남기고 버린다."""
    for sd in (None, "글", {}, {"drawing_transfer_history": "글"}, {"drawing_transfer_history": [STEPS[0]]},
               {"drawing_transfer_history": CONFIRMED}):
        caplog.clear()
        both(old_source.attach_customer_ok, new_source.attach_customer_ok, sd, body)
        warned = caplog.messages[:]
        assert warned[: len(warned) // 2] == warned[len(warned) // 2:]


@pytest.mark.parametrize("status", ["RETURNED", "returned", "TRANSFERRED", None])
def test_which_request_may_be_edited_is_the_same(status):
    """도면팀이 확인하지 않은 마지막 요청만 고칠 수 있다."""
    lines: list[Any] = [REQUEST, {**REQUEST, "review_check": {"checked": True}}, {**REQUEST, "review_check": "글"}, STEPS[0], None]
    for history in [None, "글", {}, *map(list, itertools.product(lines, repeat=2))]:
        sd = {"drawing_status": status, "drawing_transfer_history": history}
        both(old_edit.editable_revision_request, new_edit.editable_revision_request, sd)


@pytest.mark.parametrize("user", [None, *(SimpleNamespace(id=n) for n in (3, "3", 4, None, "글"))], ids=short)
def test_who_may_edit_is_the_same(user):
    """요청한 사람 · 담당 영업 · 관리자만 고친다."""
    for by, admin, sales in itertools.product([3, "3", None, "글"], [True, False], [True, False]):
        for entry in (None, {**REQUEST, "by_user_id": by}):
            both(old_edit.is_requester, new_edit.is_requester, user, entry)
            may = both(old_edit.can_edit_revision_request, new_edit.can_edit_revision_request, user, entry,
                       is_admin=admin, sales_side=sales)
            mine = user is not None and str(user.id) == "3" == str(by)
            assert may is (user is not None and entry is not None and (admin or sales or mine))


BODIES: list[Any] = [
    None, {}, {"note": 3}, {"note": " "}, {"note": "넓혀 주세요"}, {"note": REQUEST["note"]}, {"files": []},
    {"files": [{"key": f"{MINE}a.png"}]}, {"files": [{"key": "남의 것"}]}, {"files": 5}, {"files": [{"key": "남의 것"}] * 40}, {"source": "customer", "received_via": "phone"},
    {"received_via": "store"}, {"source": "sales"}, {"target_file_keys": "글"}, {"target_file_keys": [" "]},
    {"target_file_keys": ["k/b"]}, {"target_file_keys": ["k/a", " k/b ", "k/a"]}, {"target_drawing_keys": ["없음"]},
    {"target_file_keys": []}]
REQUESTS: dict[str, dict[str, Any]] = {
    "옛 요청": REQUEST,
    "신원이 적힌 요청": {**REQUEST, "target_idents": [{"key": "k/a"}], "target_drawing_keys": ["k/a"], "edits": [{"note": "처음"}]},
    "고객 요청": {**REQUEST, "source": "customer", "received_via": "kakao", "files": [{"key": f"{MINE}a.png"}, "글"]}}


@pytest.mark.parametrize("body", BODIES, ids=short)
@pytest.mark.parametrize("entry", REQUESTS.values(), ids=REQUESTS)
def test_edit_is_written_the_same(body, entry):
    """본문마다 거절하는 까닭, 고친 요청, 남긴 앞 내용이 같다. 도면 신원도 고른 도면을 따라간다."""
    for sheets, admin in itertools.product((SHEETS, [{"key": "k/a", "sheet_id": "s1"}], [], None), (True, False)):
        sd = {"drawing_status": "RETURNED", "drawing_transfer_history": [STEPS[0], entry], "drawing_current_files": sheets}
        both(_edit(old_edit), _edit(new_edit), sd, body, admin)


def _edit(module: Any) -> Any:
    """본문을 읽어 주문 문서의 요청을 고치고, 고치기 창에 채울 값까지 묻는다."""
    def run(sd: dict[str, Any], body: Any, admin: bool) -> list[Any]:
        """거절하면 그 까닭을 돌려준다."""
        asked, wrong = module.parse_revision_edit_body(7, body)
        if wrong:
            return [wrong]
        user = SimpleNamespace(id=9, name="홍길동")
        done = module.apply_revision_edit(sd, asked, user=user, is_admin=admin, sales_side=False, now_str="2026-12-02 00:00:00")
        return [done, module.edit_revision_prefill(7, done[0])]

    return run


@pytest.mark.parametrize("sd", [{}, {"parties": None}, {"parties": {"customer": {"name": " 홍길동 "}}}, {"parties": {"customer": None}}], ids=short)
def test_customer_name_is_the_same(sd):
    """이름이 없으면 빈 글자다."""
    named = both(old_routes._order_customer_name, new_revision.order_customer_name, sd)
    assert named == ("홍길동" if (sd.get("parties") or {}).get("customer") else "")
