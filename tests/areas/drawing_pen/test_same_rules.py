"""펜 저장의 작은 규칙마다 옛것과 새것에 같은 값을 주고 답 · 거절 · 바뀐 문서를 견준다."""

from __future__ import annotations

import copy
import io
import json
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from PIL import Image

from foms.services.auth import partner_scope
from foms.areas.drawing_pen.service import final_pen_save as new_save
from foms.services.orders import final_pen_save as old_save
from foms.services.production.drawing_note_write import MAX_OBJECTS
from tests.support.short_ids import short

A, B, C = "orders/7/drawing/a.png", "orders/7/drawing/b.png", "orders/7/drawing/c.pdf"
PEN = {"type": "pen", "points": [10, 10, 200, 10], "stroke": "#e11d1d", "strokeWidth": 3}
MARKED = {"key": A, "filename": "a.png", "pen_base_key": " base.png ", "pen_note_key": " note.json "}


def _png(color: tuple[int, int, int, int]) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (8, 6), color).save(out, "PNG")
    return out.getvalue()


def _answer(work: Callable[[Any], Any], side: Any) -> tuple[Any, ...]:
    """답을 받는다. 거절이면 코드 · 상태 · 글을, 다른 오류면 이름을 받는다."""
    try:
        return "답", work(side)
    except side.FinalPenRefusal as refusal:
        return "거절", refusal.code, refusal.status, refusal.message, str(refusal)
    except Exception as err:  # noqa: BLE001 — 옛것이 넘어지면 새것도 같은 모양으로 넘어져야 한다
        return "오류", type(err).__name__


def _same(work: Callable[[Any], Any]) -> tuple[Any, ...]:
    """옛것과 새것의 답이 같은지 보고 그 답을 준다."""
    old, new = _answer(work, old_save), _answer(work, new_save)
    assert new == old
    return new


def _order(*, stage: Any = "CONFIRM", status: Any = "CONFIRMED", org: Any = None, **doc: Any) -> Any:
    doc = {"workflow": {"stage": stage}, "drawing_status": status, **doc}
    return SimpleNamespace(structured_data=doc, status="RECEIVED", is_erp_beta=True, partner_org_id=org)


def test_words_and_numbers_are_the_same():
    """화면에 보이는 글 · 상태 번호 · 이어받는 칸은 옛것과 글자까지 같다."""
    for name in ("SWITCH_ENV", "TRANSFER_NOTE", "IDENTITY_FIELDS", "PEN_BASE_FIELD", "PEN_NOTE_FIELD",
                 "MESSAGES", "_STATUS"):
        assert getattr(new_save, name) == getattr(old_save, name), name
    for code in old_save.MESSAGES:
        def _refuse(side: Any, code: str = code) -> None:
            raise side.FinalPenRefusal(code)
        assert _same(_refuse)[0] == "거절"


@pytest.mark.parametrize(("value", "on"), [(None, False), ("1", True), ("0", False), ("", False)])
def test_switch_is_the_same(monkeypatch, value, on):
    """펜 저장 스위치는 값이 없으면 꺼져 있다."""
    monkeypatch.delenv("FOMS_DRAWING_FINAL_PEN", raising=False)
    if value is not None:
        monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", value)
    assert _same(lambda side: side.enabled()) == ("답", on)


@pytest.mark.parametrize(("order", "final"), [
    (_order(), True),
    (_order(stage="고객컨펌"), True),
    (_order(stage="PRODUCTION"), False),
    (_order(status="TRANSFERRED"), False),
    (_order(status=""), False),
    (_order(org=3), False),
    (_order(source="PARTNER"), False),
    (_order(source="NAVER_SMARTSTORE"), True),
    (SimpleNamespace(structured_data=None), False),
    (SimpleNamespace(), False),
], ids=["확정", "한글 단계", "생산", "전달만 됨", "상태 없음", "협력사 회사", "협력사 표시", "네이버", "문서 없음", "칸 없음"])
def test_final_step_is_the_same(order, final):
    """고객컨펌 단계에서 확정된 우리 주문만 최종 도면을 펜으로 저장한다."""
    assert _same(lambda side: side.is_final_step(order)) == ("답", final)


@pytest.mark.parametrize("mark", ["partner_org_id", "source"])
def test_either_partner_rule_is_enough(monkeypatch, mark):
    """협력사인지 보는 규칙 둘 가운데 하나만 맞아도 막는다. 협력사가 제작을 요청하면 우리 주문처럼 연다."""
    monkeypatch.setattr(partner_scope, "is_partner_order", lambda order: mark == "partner_org_id")
    monkeypatch.setattr(partner_scope, "is_partner_sd", lambda sd: mark == "source")
    order = _order()
    assert _same(lambda side: side.is_final_step(order)) == ("답", False)
    order.structured_data = {**order.structured_data, "blueprint": {"customer_confirmed": True}}
    assert _same(lambda side: side.is_final_step(order)) == ("답", True)


UPLOADED = [{"action": "TRANSFER", "final_upload": True, "files": [{"key": B}]}]
SHEETS = {
    "여러 장": {"drawing_current_files": [MARKED, {"key": B, "filename": "b.png"}, {"key": C, "filename": "c.pdf"}],
             "drawing_transfer_history": UPLOADED},
    "열쇠에 빈칸": {"drawing_current_files": [{**MARKED, "key": f" {A} "}, {"key": f"{B} "}]},
    "열쇠가 숫자": {"drawing_current_files": [{**MARKED, "key": 12}, {"key": None}, {"key": ""}]},
    "표시가 반쪽": {"drawing_current_files": [{"key": A, "pen_base_key": "base.png"}, {"key": B, "pen_note_key": "n"}]},
    "글자 줄이 섞임": {"drawing_current_files": [A, MARKED]},
    "목록이 아님": {"drawing_current_files": {"key": A}},
    "목록이 글자": {"drawing_current_files": A},
    "없음": {},
}


@pytest.mark.parametrize("doc", SHEETS.values(), ids=SHEETS)
def test_sheets_are_the_same(doc):
    """펜 화면의 장 목록이 순서 · 주소 · 저장 여부까지 같다."""
    got = _same(lambda side: side.sheets(SimpleNamespace(structured_data=copy.deepcopy(doc))))
    if doc is SHEETS["여러 장"]:
        assert [(row["saved"], row["pen"], row["is_image"]) for row in got[1]] == [
            (False, True, True), (True, False, True), (False, False, False)]


@pytest.mark.parametrize("doc", [None, ["x"], "x"])
def test_sheets_of_a_broken_document(doc):
    """주문 문서가 묶음이 아니면 장이 없다."""
    assert _same(lambda side: side.sheets(SimpleNamespace(structured_data=doc))) == ("답", [])
    assert _same(lambda side: side.sheets(SimpleNamespace())) == ("답", [])


@pytest.mark.parametrize("entry", [
    MARKED, None, "a", {}, {"pen_base_key": "b"}, {"pen_note_key": "n"}, {"pen_base_key": "  ", "pen_note_key": "n"},
    {"pen_base_key": "b", "pen_note_key": " "}, {"pen_base_key": 3, "pen_note_key": "n"},
    {"pen_base_key": "b", "pen_note_key": 3},
])
def test_pen_marks_are_the_same(entry):
    """처음 그림과 기록이 둘 다 있어야 펜으로 쓴 장이다."""
    want = ("base.png", "note.json") if entry is MARKED else ("", "")
    assert _same(lambda side: side.pen_marks(entry)) == ("답", want)


@pytest.mark.parametrize("value", [f" {A} ", "", "   ", None, 3, ["a"], "k" * 500, "k" * 501, " " + "k" * 500 + " "], ids=short)
def test_clean_key_is_the_same(value):
    """빈 글과 500자를 넘는 글은 받지 않는다."""
    ok = isinstance(value, str) and 0 < len(value.strip()) <= 500
    assert _same(lambda side: side.clean_key(value))[0] == ("답" if ok else "거절")


@pytest.mark.parametrize(("order", "key", "seen", "want"), [
    (_order(drawing_current_files=[{"key": A}, {"key": B}]), B, "", 2),
    (_order(drawing_current_files=[{"key": A}, {"key": B}]), B, B, 2),
    (_order(drawing_current_files=[{"key": A}, {"key": B}]), B, A, "NOTE_CHANGED"),
    (_order(drawing_current_files=[{"key": A}]), B, "", "DRAWING_NOT_CURRENT"),
    (_order(drawing_current_files=[{"key": C}]), C, "", "NOT_AN_IMAGE"),
    (_order(status="TRANSFERRED", drawing_current_files=[{"key": A}]), A, B, "NOT_FINAL_STEP"),
])
def test_check_sheet_is_the_same(order, key, seen, want):
    """단계, 연 뒤 바뀜, 지금 도면, 그림 여부를 같은 차례로 본다."""
    assert _same(lambda side: side.check_sheet(order, key, seen))[1] == want


def test_ink_size_limit_is_the_same():
    """펜 기록은 한도까지 받고 한 글자라도 넘으면 막는다."""
    limit = old_save.MAX_INK_BYTES
    assert new_save.MAX_INK_BYTES == limit
    for ink, want in ((None, "BAD_REQUEST"), (b"", "BAD_REQUEST"), (b"x" * limit, None), (b"x" * (limit + 1), "NOTE_TOO_LARGE")):
        got = _same(lambda side, ink=ink: side.read_ink(ink))
        assert got[1] == (want or ink)


@pytest.mark.parametrize("body", [
    {}, {"objects": None, "base_w": 0}, {"objects": [], "base_w": 1478, "base_h": 1035},
    {"objects": [PEN], "base_w": 1478, "base_h": 1035}, {"objects": [PEN], "base_h": 1035},
    {"objects": [PEN], "base_w": 1478}, {"objects": [PEN], "base_w": 1, "base_h": 2}, {"objects": {}, "base_w": 1, "base_h": 1},
    {"objects": "", "base_w": 1, "base_h": 1}, {"objects": [{"type": "없는 것"}], "base_w": 1, "base_h": 1},
    {"objects": [PEN] * (MAX_OBJECTS + 1), "base_w": 1, "base_h": 1},
])
def test_clean_note_is_the_same(body):
    """빈 목록은 다 지운 것이고, 칸이 없으면 옛 화면이다. 꼴이 틀리면 막는다."""
    got = _same(lambda side: side.clean_note(copy.deepcopy(body)))
    if len(body.get("objects") or []) > MAX_OBJECTS:
        assert got[1:3] == ("NOTE_TOO_LARGE", 413)


def test_unknown_refusal_becomes_a_known_one(monkeypatch):
    """남의 규칙이 모르는 코드로 거절하면 아는 코드로 바꿔 답한다."""
    def _refuse(*_args: Any) -> None:
        raise old_save.NoteRefusal("BAD_REQUEST") from None

    for side in (old_save, new_save):
        monkeypatch.setattr(side, "_STATUS", {**side._STATUS})
        monkeypatch.setattr(side, "clean_objects", _refuse)
        monkeypatch.setattr(side, "compose_note_png", _refuse)
        monkeypatch.setattr(side, "get_storage", lambda: _Storage({A: b"x"}))
    assert _same(lambda side: side.clean_note({"objects": [PEN]}))[1] == "BAD_REQUEST"
    assert _same(lambda side: side.store_final_picture(7, A, 1, b"x"))[1] == "BAD_REQUEST"

    def _odd(*_args: Any) -> None:
        refusal = old_save.NoteRefusal("BAD_REQUEST")
        refusal.code = "처음 보는 코드"
        raise refusal

    for side in (old_save, new_save):
        monkeypatch.setattr(side, "clean_objects", _odd)
        monkeypatch.setattr(side, "compose_note_png", _odd)
    assert _same(lambda side: side.clean_note({"objects": [PEN]}))[1] == "BAD_REQUEST"
    assert _same(lambda side: side.store_final_picture(7, A, 1, b"x"))[1] == "SAVE_FAILED"


@pytest.mark.parametrize("doc", [
    {"drawing_current_files": [MARKED]}, {"drawing_current_files": [{"key": A}]}, {"drawing_current_files": [{**MARKED, "key": f" {A} "}]},
    {"drawing_current_files": ["글자", {"key": None}, {"key": B}]}, {"drawing_current_files": "글자"}, {}, None, [MARKED],
])
def test_base_and_entry_are_the_same(doc):
    """펜으로 쓴 장은 처음 그림을, 아니면 그 장을 바탕으로 쓴다. 준 줄을 고쳐도 문서는 그대로다."""
    _same(lambda side: side.base_of(SimpleNamespace(structured_data=doc), A))
    before = copy.deepcopy(doc)

    def _touch(side: Any) -> Any:
        entry = side.current_entry(doc, A)
        kept = copy.deepcopy(entry)
        entry["고침"] = True
        return kept

    _same(_touch)
    assert doc == before


class _Storage:
    """올리고 지운 것을 적는 가짜 저장소."""

    def __init__(self, files: dict[str, Any], *, answer: Any = None, broken: bool = False) -> None:
        self.files, self.answer, self.broken = files, answer, broken
        self.uploads: list[Any] = []
        self.deleted: list[str] = []

    def read_file_bytes(self, key: str) -> Any:
        """둔 바이트를 준다."""
        if self.broken:
            raise OSError("읽지 못함")
        return self.files.get(key)

    def upload_file(self, body: Any, name: str, folder: str) -> Any:
        """올린 것을 적고 정해 둔 답을 준다."""
        self.uploads.append((body.read(), name, folder))
        return self.answer

    def delete_file(self, key: str) -> None:
        """지운 것을 적는다."""
        self.deleted.append(key)
        if self.broken:
            raise OSError("지우지 못함")


def _with_storage(monkeypatch: Any, make: Callable[[], _Storage], work: Callable[[Any], Any]) -> tuple[Any, _Storage]:
    """두 쪽에 저장소를 하나씩 주고, 답과 저장소에 한 일이 같은지 본다."""
    stores = {old_save: make(), new_save: make()}
    logs: dict[Any, list[str]] = {old_save: [], new_save: []}
    for side, store in stores.items():
        monkeypatch.setattr(side, "get_storage", lambda store=store: store)
        monkeypatch.setattr(side, "log_handled_exception", logs[side].append)
    got = _same(work)
    old, new = stores[old_save], stores[new_save]
    assert (new.uploads, new.deleted) == (old.uploads, old.deleted)
    assert logs[new_save] == logs[old_save]
    return got, new


GOOD = {"key": A, "base_key": "base.png", "objects": [PEN], "base_w": 1478, "base_h": 1035}


@pytest.mark.parametrize(("raw", "ok"), [
    (json.dumps(GOOD).encode(), True), (json.dumps({**GOOD, "objects": []}).encode(), True),
    (json.dumps({"key": A, "base_key": "base.png", "objects": []}).encode(), True),
    (json.dumps({**GOOD, "key": B}).encode(), False), (json.dumps({**GOOD, "base_key": "x"}).encode(), False),
    (json.dumps({**GOOD, "objects": None}).encode(), False), (b"[]", False), (b"{", False), (b"", False),
    (None, False), (b"\xff\xfe", False),
], ids=short)
def test_read_note_is_the_same(monkeypatch, raw, ok):
    """그 장의 기록일 때만 준다. 못 읽거나 다른 장의 기록이면 빈 기록으로 열지 않고 막는다."""
    order = _order(drawing_current_files=[MARKED])
    got, _store = _with_storage(monkeypatch, lambda: _Storage({"note.json": raw}), lambda side: side.read_note(order, A))
    assert got[0] == ("답" if ok else "거절")
    if not ok:
        assert got[1] == "NOTE_READ_FAILED"


def test_read_note_without_a_note(monkeypatch):
    """표시가 없는 장은 기록이 없고, 지금 도면이 아니면 막고, 저장소가 고장 나면 못 불러왔다고 한다."""
    plain = _order(drawing_current_files=[{"key": A}])
    assert _with_storage(monkeypatch, lambda: _Storage({}), lambda side: side.read_note(plain, A))[0] == ("답", None)
    assert _with_storage(monkeypatch, lambda: _Storage({}), lambda side: side.read_note(plain, B))[0][1] == "DRAWING_NOT_CURRENT"
    marked = _order(drawing_current_files=[MARKED])
    got, _store = _with_storage(monkeypatch, lambda: _Storage({}, broken=True), lambda side: side.read_note(marked, A))
    assert got[1] == "NOTE_READ_FAILED"


ANSWERS = [{"success": True, "key": "올린 것"}, {"success": False, "key": "올린 것"}, {"success": True}, {"success": True, "key": 5},
           {"key": "올린 것"}, None]


@pytest.mark.parametrize("answer", ANSWERS)
def test_uploads_are_the_same(monkeypatch, answer):
    """그림과 기록을 같은 이름 · 같은 자리 · 같은 내용으로 올리고, 못 올리면 막는다."""
    ok = bool(answer and answer.get("success") and answer.get("key"))
    note = {"objects": [PEN], "base_w": 1478, "base_h": 1035, "글": "한글"}
    got, store = _with_storage(monkeypatch, lambda: _Storage({}, answer=answer),
                               lambda side: side.store_note("7", 2, B, A, note))
    assert got[1] == (str(answer["key"]) if ok else "SAVE_FAILED")
    assert store.uploads[0][1:] == ("drawing2_final_pen.json", "orders/7/drawing")
    files = {A: _png((10, 20, 30, 255))}
    got, store = _with_storage(monkeypatch, lambda: _Storage(files, answer=answer),
                               lambda side: side.store_final_picture("7", A, 3, _png((200, 0, 0, 90))))
    assert got[1] == (str(answer["key"]) if ok else "SAVE_FAILED")
    assert store.uploads[0][1:] == ("drawing3_final_pen.png", "orders/7/drawing")


@pytest.mark.parametrize(("raw", "ink"), [(None, _png((0, 0, 0, 0))), (b"", _png((0, 0, 0, 0))), (b"x", _png((0, 0, 0, 0))),
                                          (_png((1, 2, 3, 255)), b"x")], ids=short)
def test_bad_pictures_are_refused_the_same(monkeypatch, raw, ink):
    """처음 그림을 못 읽거나 펜 기록이 그림이 아니면 올리지 않는다."""
    got, store = _with_storage(monkeypatch, lambda: _Storage({A: raw}), lambda side: side.store_final_picture(7, A, 1, ink))
    assert got[0] == "거절" and not store.uploads


def test_discard_is_the_same(monkeypatch):
    """빈 이름은 건너뛰고, 하나를 못 지워도 나머지를 지운다."""
    for broken in (False, True):
        _got, store = _with_storage(monkeypatch, lambda broken=broken: _Storage({}, broken=broken),
                                    lambda side: side.discard_picture(A, "", B))
        assert store.deleted == [A, B]


def test_transfer_files_are_the_same():
    """전달에 넘기는 파일 줄이 이름까지 같다."""
    assert _same(lambda side: side.transfer_files(B, 4, A))[1] == [{"key": B, "filename": "도면4_최종.png", "replace_of": A}]


OLD_ROW = {"key": A, "sheet_id": "s1", "sig": {"v": [1]}, "item_uids": ["u1"], "그 밖": 1}
DOCS = {
    "새 줄이 있음": {"drawing_current_files": ["글자", {"key": C}, {"key": B, "filename": "b"}, {"key": B, "둘째": 1}]},
    "새 줄이 없음": {"drawing_current_files": [{"key": A}]},
    "목록이 아님": {"drawing_current_files": {"key": B}},
    "빈 문서": {},
    "공장을 파일로 정함": {"drawing_current_files": [{"key": B}], "drawing_factory": {"files": {A: "factory2"}}},
    "공장을 시트로 정함": {"drawing_current_files": [{"key": B}], "drawing_factory": {"sheets": {"s1": "factory2"}, "files": {}}},
    "공장 칸이 깨짐": {"drawing_current_files": [{"key": B}], "drawing_factory": "글자"},
    "공장의 파일 칸이 깨짐": {"drawing_current_files": [{"key": B}], "drawing_factory": {"sheets": None, "files": ["x"]}},
}
ROWS = {"다 있음": OLD_ROW, "칸이 빔": {"key": A, "sheet_id": "", "sig": {}, "item_uids": []}, "없는 칸": {"key": A}, "빈 값": {"key": A, "sheet_id": None}}


@pytest.mark.parametrize("row", ROWS.values(), ids=ROWS)
@pytest.mark.parametrize("doc", DOCS.values(), ids=DOCS)
def test_identity_and_marks_are_the_same(doc, row):
    """바꿔 끼운 줄이 옛 줄의 신원과 공장을 이어받고 펜 표시가 붙는다. 문서가 키 차례까지 같다."""
    def _change(side: Any) -> str:
        sd, old = copy.deepcopy(doc), copy.deepcopy(row)
        side.keep_identity(old, B)(sd)
        side.mark_pen(B, "base.png", "note.json")(sd)
        old.setdefault("sig", {})["나중에 고침"] = True
        return json.dumps(sd, ensure_ascii=False)

    assert _same(_change)[0] == "답"


@pytest.mark.parametrize("factory", ["factory1", "factory2", "main", None])
def test_factory_follows_the_picture(monkeypatch, factory):
    """옛 줄과 새 줄의 공장이 달라지면 새 열쇠를 옛 공장에 적고, 이미 적힌 것은 그대로 둔다."""
    for side in (old_save, new_save):
        monkeypatch.setattr(side, "sheet_factory", lambda sd, entry: factory if entry.get("key") == A else "다른 공장")
    for before in ({}, {"drawing_factory": {"sheets": {"s": "x"}, "files": {"k": "y"}, "그 밖": 1}}, {"drawing_factory": {"files": None}},
                   {"drawing_factory": []}):
        def _change(side: Any, before: dict[str, Any] = before) -> str:
            sd = {"drawing_current_files": [{"key": B}], **copy.deepcopy(before)}
            side.keep_identity(dict(OLD_ROW), B)(sd)
            return json.dumps(sd, ensure_ascii=False)
        assert json.loads(_same(_change)[1])["drawing_factory"]["files"][B] == factory


def test_picked_identity_is_the_same():
    """더한 새 장과 지금 없는 장은 건너뛰고, 고른 장마다 처음 만난 줄의 신원을 이어받는다."""
    old_files = ["글자", {"key": f" {A} ", "sheet_id": "s1"}, {"key": A, "sheet_id": "둘째"}, {"key": C, "sig": "c"}, {"key": "NEW", "sig": "n"}]
    picks = {"n1": A, "n2": "NEW", "n3": "없는 것", "n4": C}

    def _change(side: Any) -> str:
        sd = {"drawing_current_files": [{"key": key} for key in picks]}
        files = copy.deepcopy(old_files)
        step = side.keep_picked_identity(picks, files)
        files[1]["sheet_id"] = "나중에 고침"
        step(sd)
        return json.dumps(sd, ensure_ascii=False)

    rows = json.loads(_same(_change)[1])["drawing_current_files"]
    assert rows == [{"key": "n1", "sheet_id": "s1"}, {"key": "n2"}, {"key": "n3"}, {"key": "n4", "sig": "c"}]
