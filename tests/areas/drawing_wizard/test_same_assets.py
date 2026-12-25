"""그림을 올리고 가져오고 시트 그림을 저장하는 새 주소가 옛 주소와 같은 답을 주고 같은 것을 남기는지 견준다."""

from __future__ import annotations

import hashlib
import io
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest
from PIL import Image

from db import db_session
from foms.api.drawing import wizard as old
from foms.services import image_margin_trim as old_trim
from models import Order, OrderAttachment
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.asking import Asker, Broken, rows, said
from tests.areas.drawing_wizard.test_same_state import ADMIN, AS_ORDER, DRAFTER, WHOLE, _as, _sheet, _with

from foms.areas.drawing_wizard.routes import assets as new  # isort: skip
from foms.areas.drawing_wizard.routes import pending as new_pending  # isort: skip
from foms.areas.drawing_wizard.service import assets as new_rules  # isort: skip
from foms.areas.drawing_wizard.service import blank_sheet as new_blank  # isort: skip
from foms.areas.drawing_wizard.service import common as new_common  # isort: skip
from foms.areas.drawing_wizard.service import image_margin_trim as new_trim  # isort: skip
from foms.services.orders import drawing_blank_sheet as old_blank  # isort: skip

ASSET, IMPORT, SHEET, RAW = ("asset", "import-attachment", "sheet-png", "asset-raw")
NAMES = {ASSET: "api_post_drawing_wizard_asset", IMPORT: "api_post_drawing_wizard_import_attachment",
         SHEET: "api_post_drawing_wizard_sheet_png", RAW: "api_get_drawing_wizard_asset_raw"}
CLOCK = datetime(2026, 3, 11, 9, 5)
LIMIT = 10 * 1024 * 1024
GONE = {"status": "DELETED", "deleted_at": datetime(2026, 3, 1)}


def _picture(size: tuple[int, int] = (120, 80), block: tuple[int, int, int, int] | None = (20, 20, 80, 60), mode: str = "RGB",
             ground: Any = (255, 255, 255), kind: str = "PNG", **save: Any) -> bytes:
    """바탕에 네모 하나를 놓은 그림."""
    image = Image.new(mode, size, ground)
    if block:
        image.paste((9, 9, 9, 255)[:len(image.getbands())] if mode != "L" else 9, block)
    out = io.BytesIO()
    image.save(out, format=kind, **save)
    return out.getvalue()


class Storage:
    """한 일을 차례대로 적는 가짜 저장소."""

    def __init__(self, ask: Any) -> None:
        self.ask, self.fail, self.content = ask, set(), b"\x00photo"
        self.while_uploading: Callable[[], None] = lambda: None

    def _do(self, what: str, *more: Any) -> None:
        self.ask.note((what, *more))
        if what in self.fail:
            raise OSError(f"{what} 멎음")

    def upload_file(self, file_obj: Any, filename: str, folder: str = "uploads") -> dict[str, Any]:
        self._do("올림", folder, filename, getattr(file_obj, "filename", None), hashlib.md5(file_obj.read()).hexdigest())
        self.while_uploading()
        return {"success": False} if "거절" in self.fail else {"success": True, "key": f"{folder}/새-{filename}"}

    def delete_file(self, key: str) -> bool:
        self._do("지움", key)
        return True

    def read_file_bytes(self, key: str) -> bytes | None:
        self._do("읽음", key)
        return self.content


@pytest.fixture
def ask(client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Any:
    asker = Asker(client, monkeypatch, caplog, new)
    asker.storage = Storage(asker)
    for module in (old, new):
        monkeypatch.setattr(module, "get_storage", lambda: asker.storage)
    for module in (old, new_rules):
        monkeypatch.setattr(module, "now_kst", lambda: CLOCK)
    for module in (old, new_common):
        monkeypatch.setattr(module, "invalidate_dashboard_families", lambda *names: asker.note(("캐시 비움", *names)))
    return asker


def _send(ask: Any, what: str, oid: int, who: Any = DRAFTER, content: bytes | None = None, filename: str = "그림.png",
          query: str = "", **form: Any) -> tuple[int, dict[str, Any]]:
    """파일과 양식 값을 올린다."""
    raw = _picture() if content is None else content

    def data() -> dict[str, Any]:
        return {**form, "file": (io.BytesIO(raw), filename)}

    return ask(NAMES[what], "POST", f"/api/orders/{oid}/drawing-wizard/{what}{query}", who, data=data,
               content_type="multipart/form-data")


def _import(ask: Any, oid: int, who: Any = DRAFTER, **kwargs: Any) -> tuple[int, dict[str, Any]]:
    return ask(NAMES[IMPORT], "POST", f"/api/orders/{oid}/drawing-wizard/{IMPORT}", who, **kwargs)


def _raw(ask: Any, oid: int, key: str | None, who: Any = DRAFTER) -> tuple[int, dict[str, Any]]:
    return ask(NAMES[RAW], "GET", f"/api/orders/{oid}/drawing-wizard/{RAW}", who, query_string={} if key is None else {"key": key})


def _photo(oid: int, name: str = "실측.jpg", category: str = "measurement", key: str | None = None) -> str:
    key = key or f"orders/{oid}/photos/{name or '이름없음.jpg'}"
    db_session.add(OrderAttachment(order_id=oid, filename=name, file_type="image", file_size=1, category=category,
                                   storage_key=key, created_at=CLOCK))
    db_session.commit()
    return key


def _done(seen: dict[str, Any]) -> list[Any]:
    """저장소에 한 일과 캐시 비움만 차례대로."""
    return [step[0] for step in seen["steps"] if step[0] in ("올림", "지움", "읽음", "캐시 비움")]


def _pending(seen: dict[str, Any], oid: int) -> Any:
    row, = [r for r in rows(seen, "orders") if r["id"] == oid]
    return row["structured_data"]["drawing_wizard"]["pending"]


def _broken_db(monkeypatch: pytest.MonkeyPatch, *names: str) -> None:
    for module in (old, new):
        monkeypatch.setattr(module, "get_db", lambda: Broken(*names))


# ---- 누가 · 어느 주문 ------------------------------------------------------------------------------


@pytest.mark.parametrize("who", [DRAFTER, ADMIN, ("MANAGER", "CS"), ("STAFF", "PRODUCTION"), ("VIEWER", "DRAWING"), None])
@pytest.mark.parametrize("what", [ASSET, IMPORT, SHEET, RAW])
def test_who(ask: Any, what: str, who: Any) -> None:
    oid = world.order(WHOLE)
    if what == IMPORT:
        status, seen = _import(ask, oid, who, json={"key": _photo(oid)})
    elif what == RAW:
        status, seen = _raw(ask, oid, f"orders/{oid}/drawing_wizard/a.png", who)
    else:
        status, seen = _send(ask, what, oid, who, sheet_id="s-1")
    if who is None:
        assert status == 302 and not _done(seen)
        return
    allowed = what == RAW or who in (DRAFTER, ADMIN, ("VIEWER", "DRAWING"))
    assert status == (200 if allowed else 403)
    assert bool(_done(seen)) is allowed


@pytest.mark.parametrize("changed", [GONE, {"is_erp_order": False}, None])
@pytest.mark.parametrize("what", [ASSET, IMPORT, SHEET, RAW])
def test_no_order(ask: Any, what: str, changed: dict[str, Any] | None) -> None:
    oid = 987654 if changed is None else world.order(WHOLE, **changed)
    if what == IMPORT:
        status, seen = _import(ask, oid, json={"key": "k"})
    elif what == RAW:
        status, seen = _raw(ask, oid, f"orders/{oid}/drawing_wizard/a.png")
    else:
        status, seen = _send(ask, what, oid)
    assert status == 404 and said(seen)["message"] == old._MSG_NOT_FOUND


# ---- 올린 파일 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("what", [ASSET, SHEET])
@pytest.mark.parametrize("data", [{}, {"file": "글자"}, {"file": (b"", "")}])
def test_no_file(ask: Any, what: str, data: dict[str, Any]) -> None:
    def make() -> dict[str, Any]:
        return {k: (io.BytesIO(v[0]), v[1]) if isinstance(v, tuple) else v for k, v in data.items()}

    status, seen = ask(NAMES[what], "POST", f"/api/orders/{world.order(WHOLE)}/drawing-wizard/{what}", DRAFTER, data=make,
                       content_type="multipart/form-data")
    assert (status, said(seen)["message"]) == (400, "파일이 없습니다.")


@pytest.mark.parametrize("what", [ASSET, SHEET])
@pytest.mark.parametrize("filename", ["a.png", "A.PNG", "a.jpg", "a.jpeg", "a.webp", "a.gif", "a.pdf", "a.svg", "png", "a.png.exe", "a."])
def test_extension(ask: Any, what: str, filename: str) -> None:
    status, _ = _send(ask, what, world.order(WHOLE), filename=filename)
    kinds = (".png",) if what == SHEET else (".png", ".jpg", ".jpeg", ".webp", ".gif")
    assert status == (200 if filename.lower().endswith(kinds) and "." in filename else 400)


@pytest.mark.parametrize("what", [ASSET, SHEET])
@pytest.mark.parametrize(("size", "expected"), [(LIMIT, 200), (LIMIT + 1, 400), (0, 200)])
def test_size(ask: Any, what: str, size: int, expected: int) -> None:
    status, seen = _send(ask, what, world.order(WHOLE), content=b"0" * size)
    assert status == expected
    if expected == 400:
        assert said(seen)["message"] == "이미지 용량이 너무 큽니다(최대 10MB)." and not _done(seen)


# ---- 그림 올리기 -----------------------------------------------------------------------------------


@pytest.mark.parametrize("form", [{}, {"trim": "0"}, {"trim": "1"}, {"trim": ""}])
@pytest.mark.parametrize("content", [_picture(), _picture(block=None), _picture(block=(0, 0, 120, 80)), b"not a picture"],
                         ids=["여백", "모두 바탕", "꽉 참", "깨짐"])
def test_asset_margin(ask: Any, form: dict[str, str], content: bytes) -> None:
    """여백이 있는 그림만 자르고, 사람이 자른 그림(trim=0)은 그대로 올린다."""
    oid = world.order(WHOLE)
    status, seen = _send(ask, ASSET, oid, content=content, **form)
    data, cut = said(seen)["data"], content == _picture() and form.get("trim") != "0"
    assert status == 200 and data["trimmed"] is cut and (data.get("width"), data.get("height")) == ((60, 40) if cut else (None, None))
    upload, = [step for step in seen["steps"] if step[0] == "올림"]
    assert (upload[4] == hashlib.md5(content).hexdigest()) is not cut
    detail = rows(seen, "security_logs")[-1]["detail"]
    assert detail.get("trimmed") == ("120x80->60x40" if cut else None)
    assert bool(seen["logs"]) is (content == b"not a picture" and form.get("trim") != "0")
    assert "order_attachments" not in seen["saved"]


@pytest.mark.parametrize("fails", ["올림", "거절"])
@pytest.mark.parametrize("what", [ASSET, SHEET, IMPORT])
def test_upload_fails(ask: Any, what: str, fails: str) -> None:
    ask.storage.fail = {fails}
    oid = world.order(WHOLE)
    status, seen = _import(ask, oid, json={"key": _photo(oid)}) if what == IMPORT else _send(ask, what, oid)
    assert status == 500 and ("오류 발생" in said(seen)["message"]) is (fails == "올림")
    assert _done(seen)[-1] == "올림" and rows(seen, "security_logs") == []


def test_asset_audit_fails(ask: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: Any, **_more: Any) -> None:
        raise RuntimeError("기록 멎음")

    for module in (old, new):
        monkeypatch.setattr(module, "_audit_wizard", broken)
    status, seen = _send(ask, ASSET, world.order(WHOLE))
    assert (status, said(seen)["message"]) == (500, "오류 발생: 기록 멎음")


# ---- 실측 사진 가져오기 ----------------------------------------------------------------------------


@pytest.mark.parametrize("category", ["measurement", "measure_photo", "photo", "drawing", "as_photo"])
def test_import_kind(ask: Any, category: str) -> None:
    oid = world.order(WHOLE)
    status, seen = _import(ask, oid, json={"key": _photo(oid, category=category)})
    assert status == (200 if category in ("measurement", "measure_photo", "photo") else 400)
    if status == 200:
        assert said(seen)["data"]["filename"] == "실측.jpg" and _done(seen)[:2] == ["읽음", "올림"]


def test_import_other_order(ask: Any) -> None:
    status, seen = _import(ask, world.order(WHOLE), json={"key": _photo(world.order(WHOLE))})
    assert (status, said(seen)["message"]) == (400, "해당 주문의 실측 사진이 아닙니다.")


@pytest.mark.parametrize("key", [None, "orders/1/photos/", "사진"])
def test_import_without_name(ask: Any, key: str | None) -> None:
    oid = world.order(WHOLE)
    status, seen = _import(ask, oid, json={"key": _photo(oid, "", key=key)})
    assert status == 200 and said(seen)["data"]["filename"] == {None: "이름없음.jpg", "사진": "사진"}.get(key, "")


def test_import_keeps_the_name_people_gave(ask: Any) -> None:
    """저장 자리의 이름이 달라도 사진에 적힌 이름을 쓴다."""
    oid = world.order(WHOLE)
    status, seen = _import(ask, oid, json={"key": _photo(oid, "거실.jpg", key=f"orders/{oid}/photos/a1b2.jpg")})
    assert status == 200 and said(seen)["data"]["filename"] == "거실.jpg"


@pytest.mark.parametrize("off", [-1, 0, 1])
@pytest.mark.parametrize("kind", ["투명도", "모서리"])
def test_margin_at_the_limit(kind: str, off: int) -> None:
    """어디까지를 투명하다 · 같은 색이라고 볼지는 경계에서도 같다."""
    image = Image.new("RGBA", (120, 80), (255, 255, 255, 0 if kind == "투명도" else 255))
    if kind == "투명도":
        image.paste((9, 9, 9, new_trim.ALPHA_TOLERANCE + off), (10, 10, 100, 70))
    else:
        image.putpixel((0, 0), (255 - new_trim.CORNER_TOLERANCE - off, 255, 255, 255))
    image.paste((9, 9, 9, 255), (20, 20, 80, 60))
    out = io.BytesIO()
    image.save(out, format="PNG")
    was, now = (one.trim_uniform_margins(out.getvalue(), ext=".png") for one in (old_trim, new_trim))
    size = {("투명도", 1): (90, 60), ("모서리", 1): None}.get((kind, off), (60, 40))
    assert (now and (now.width, now.height)) == size
    assert (was and (was.data, was.width, was.height)) == (now and (now.data, now.width, now.height))


@pytest.mark.parametrize("save", [{}, {"transparency": 0}])
def test_margin_of_indexed_colors(save: dict[str, Any]) -> None:
    """색 번호로 적은 PNG 도 자른다. 투명한 색을 정해 두었는지와 상관없다."""
    image = Image.new("P", (120, 80), 0)
    image.putpalette([255, 255, 255, 9, 9, 9])
    image.paste(1, (20, 20, 80, 60))
    out = io.BytesIO()
    image.save(out, format="PNG", **save)
    was, now = (one.trim_uniform_margins(out.getvalue(), ext=".png") for one in (old_trim, new_trim))
    assert (now.width, now.height) == (60, 40) and was.data == now.data


@pytest.mark.parametrize("kwargs", [{}, {"json": {}}, {"json": {"key": ""}}, {"json": {"key": 5}}, {"json": {"key": None}},
                                    {"json": []}, {"json": ["글"]}, {"json": "글"}, {"data": "{", "content_type": "application/json"}])
def test_import_wrong_body(ask: Any, kwargs: dict[str, Any]) -> None:
    status, _ = _import(ask, world.order(WHOLE), **kwargs)
    assert status == (500 if kwargs.get("json") in (["글"], "글") else 400)


def test_import_without_original(ask: Any) -> None:
    ask.storage.content = None
    oid = world.order(WHOLE)
    status, seen = _import(ask, oid, json={"key": _photo(oid)})
    assert (status, said(seen)["message"]) == (404, "실측 사진 원본을 찾을 수 없습니다.")


@pytest.mark.parametrize("what", [IMPORT, SHEET])
def test_rollback_fails_too(ask: Any, monkeypatch: pytest.MonkeyPatch, what: str) -> None:
    oid = world.order(WHOLE)
    key = _photo(oid)
    ask.storage.fail = {"올림"}
    _broken_db(monkeypatch, "rollback")
    status, seen = _import(ask, oid, json={"key": key}) if what == IMPORT else _send(ask, what, oid)
    assert (status, said(seen)["message"]) == (500, "오류 발생: 올림 멎음")
    assert [row[0] for row in seen["logs"]] == ["WARNING", "ERROR"]


@pytest.mark.parametrize("what", [ASSET, IMPORT, SHEET])
def test_no_connection(ask: Any, monkeypatch: pytest.MonkeyPatch, what: str) -> None:
    """DB 를 얻지 못하면 되돌릴 것도 없다."""
    def broken() -> None:
        raise RuntimeError("DB 멎음")

    oid = world.order(WHOLE)
    for module in (old, new):
        monkeypatch.setattr(module, "get_db", broken)
    status, seen = _import(ask, oid, json={"key": "k"}) if what == IMPORT else _send(ask, what, oid)
    assert status == 500 and [row[0] for row in seen["logs"]] == ["ERROR"]


# ---- 시트 그림 저장 --------------------------------------------------------------------------------


@pytest.mark.parametrize("structured", [WHOLE, None, "글", _with(None), _with([1]), _with({"pending": [1]}), _with({"pending": {}, "v": 1}),
                                        _with({"pending": {"s-1": "글", "s-2": {"key": "k"}}}), _with({"pending": {"s-1": {"key": None}}}),
                                        _with({"pending": {"s-1": {"key": 5}}}), _with({"pending": {"s-1": {"key": ["k"]}}})])
def test_sheet_first(ask: Any, structured: Any) -> None:
    oid = world.order(structured)
    status, seen = _send(ask, SHEET, oid, sheet_id="s-1", sheet_name="거실", sig="v1:abc")
    if structured == "글":
        assert status == 500 and "지움" not in _done(seen)
        return
    assert status == 200 and _pending(seen, oid)["s-1"] == {
        "key": f"orders/{oid}/drawing_wizard/exports/새-그림.png", "filename": "그림.png", "at": "2026-03-11 09:05",
        "sheet_name": "거실", "sig": "v1:abc"}
    assert "지움" not in _done(seen) and "order_attachments" not in seen["saved"]
    assert "DRAWING_WIZARD_SHEET_SAVED" in [row["action"] for row in rows(seen, "security_logs")]


@pytest.mark.parametrize(("form", "sheet_id", "name"), [
    ({}, "sheet", "sheet"), ({"sheet_id": "s 1/../한"}, "s1", "s1"), ({"sheet_id": "a" * 45}, "a" * 40, "a" * 40),
    ({"sheet_id": "한글", "sheet_name": ""}, "sheet", "sheet"), ({"sheet_id": "s-1", "sheet_name": "가" * 300}, "s-1", None)])
def test_sheet_label(ask: Any, form: dict[str, str], sheet_id: str, name: str | None) -> None:
    oid = world.order(WHOLE)
    _, seen = _send(ask, SHEET, oid, **form)
    entry = _pending(seen, oid)[sheet_id]
    assert entry["sheet_name"] == (name or "가" * old._MAX_SHEET_NAME_LEN)


@pytest.mark.parametrize("sig", ["", "v1:abc", " v1:abc ", "v1:ABC", "엉뚱", "v1:" + "a" * 33])
def test_sheet_sig(ask: Any, sig: str) -> None:
    oid = world.order(WHOLE)
    _, seen = _send(ask, SHEET, oid, sheet_id="s-1", sig=sig)
    assert _pending(seen, oid)["s-1"].get("sig") == ("v1:abc" if sig.strip() == "v1:abc" else None)


def _saved_before(oid_key: str = "옛것.png", **more: Any) -> tuple[int, str]:
    """시트를 한 번 저장해 둔 주문. ``more`` 는 옛 그림을 쓰는 다른 기록이다."""
    oid = world.order(WHOLE)
    key = f"orders/{oid}/drawing_wizard/exports/{oid_key}"
    more = {name: [{"key": key, "filename": "옛것.png"}] for name in more}
    row = db_session.get(Order, oid)
    row.structured_data = _with({"pending": {"s-1": {"key": key, "sig": "v1:old"}, "s-2": {"key": "남김"}}}, **more)
    db_session.commit()
    return oid, key


@pytest.mark.parametrize("fails", [False, True])
def test_sheet_again(ask: Any, fails: bool) -> None:
    """다시 저장하면 커밋한 뒤에 옛 그림을 지운다. 못 지워도 저장은 된다."""
    ask.storage.fail = {"지움"} if fails else set()
    oid, key = _saved_before()
    status, seen = _send(ask, SHEET, oid, sheet_id="s-1")
    assert status == 200 and list(_pending(seen, oid)) == ["s-1", "s-2"] and "sig" not in _pending(seen, oid)["s-1"]
    assert _done(seen) == ["올림", "캐시 비움", "지움"]
    assert "커밋" in seen["steps"][:seen["steps"].index(("지움", key))]
    assert [row[:2] for row in seen["logs"]] == (
        [("WARNING", f"sheet-png pending stale delete failed ({key}): 지움 멎음")] if fails else [])
    assert ask.traced == [True] * fails


def test_sheet_again_keeps_what_was_sent(ask: Any) -> None:
    """보낸 도면이 쓰는 그림은 지우지 않는다."""
    oid, _ = _saved_before(drawing_current_files=True)
    status, seen = _send(ask, SHEET, oid, sheet_id="s-1")
    assert status == 200 and "지움" not in _done(seen)


def test_sheet_same_place(ask: Any) -> None:
    """저장소가 옛것과 같은 자리를 주면 방금 올린 그림이므로 지우지 않는다."""
    oid, _ = _saved_before("새-그림.png")
    status, seen = _send(ask, SHEET, oid, sheet_id="s-1")
    assert status == 200 and "지움" not in _done(seen)


@pytest.mark.parametrize("who", [DRAFTER, ADMIN])
def test_sheet_assigns_drafter(ask: Any, who: Any) -> None:
    oid = world.order(WHOLE)
    _, seen = _send(ask, SHEET, oid, who, sheet_id="s-1")
    chosen = who == DRAFTER
    assert bool(said(seen)["data"]["auto_assigned"]) is chosen and ("캐시 비움" in _done(seen)) is chosen
    assert ("DRAFTSMAN_ASSIGNED" in [row["action"] for row in rows(seen, "security_logs")]) is chosen


@pytest.mark.parametrize("round_status", [None, "WAITING", "CONFIRMED"])
@pytest.mark.parametrize("sheet_id", ["s-1", "s-9", "s-as"])
def test_sheet_of_finished_order(ask: Any, round_status: str | None, sheet_id: str) -> None:
    """시공이 끝난 주문의 원래 도면은 받지 않고, AS 차수의 시트만 받는다."""
    from foms.areas.drawing_as.service.drawing import SHEET_ROUND_KEY

    oid = world.order(_as(round_status, [_sheet("s-1", 1), _sheet("s-as", 1, **{SHEET_ROUND_KEY: "r-1"})]), **AS_ORDER)
    status, seen = _send(ask, SHEET, oid, sheet_id=sheet_id)
    assert (status == 200) is (round_status == "WAITING" and sheet_id != "s-1")
    if status != 200:
        assert (status, said(seen)["error"]) == (409, "SHEET_LOCKED") and not _done(seen)


@pytest.mark.parametrize("delete_fails", [False, True])
@pytest.mark.parametrize("lost", ["주문", "권한"])
def test_lost_while_uploading(ask: Any, monkeypatch: pytest.MonkeyPatch, lost: str, delete_fails: bool) -> None:
    """올리는 사이 주문이 지워지거나 권한을 잃으면 올린 그림을 지우고 저장하지 않는다."""
    ask.storage.fail = {"지움"} if delete_fails else set()
    oid = world.order(WHOLE)
    asked: list[Any] = []
    ask.before.append(asked.clear)
    if lost == "주문":
        def remove() -> None:
            db_session.execute(Order.__table__.update().where(Order.__table__.c.id == oid).values(**GONE))
            db_session.commit()

        ask.storage.while_uploading = remove
    else:
        for module in (old, new, new_pending):
            monkeypatch.setattr(module, "_can_save_wizard", lambda *_: asked.append(1) or len(asked) == 1)
    status, seen = _send(ask, SHEET, oid)
    assert (status, said(seen)["message"]) == ((404, old._MSG_NOT_FOUND) if lost == "주문" else (403, old._MSG_FORBIDDEN))
    delete, = [i for i, step in enumerate(seen["steps"]) if step[0] == "지움"]
    assert seen["steps"][delete - 1] == "되돌림" and "DRAWING_WIZARD_SHEET_SAVED" not in seen["saved"].get("security_logs", "")
    assert ask.traced == [True] * delete_fails


def test_sheet_sees_what_others_saved(ask: Any) -> None:
    """올리는 사이 다른 사람이 저장한 것을 덮어쓰지 않는다."""
    oid = world.order(WHOLE)

    def other() -> None:
        table = Order.__table__
        db_session.execute(table.update().where(table.c.id == oid).values(structured_data=_with({"pending": {"s-7": {"key": "남"}}})))
        db_session.commit()

    ask.storage.while_uploading = other
    _, seen = _send(ask, SHEET, oid, sheet_id="s-1")
    assert list(_pending(seen, oid)) == ["s-7", "s-1"]


@pytest.mark.parametrize("names", [("commit",), ("commit", "rollback")])
def test_sheet_commit_fails(ask: Any, monkeypatch: pytest.MonkeyPatch, names: tuple[str, ...]) -> None:
    oid, _ = _saved_before()
    _broken_db(monkeypatch, *names)
    status, seen = _send(ask, SHEET, oid, sheet_id="s-1")
    assert (status, said(seen)["message"]) == (500, "오류 발생: commit 멎음")
    assert _pending(seen, oid)["s-1"]["sig"] == "v1:old" and not {"지움", "캐시 비움"} & set(_done(seen))


def test_deletable(monkeypatch: pytest.MonkeyPatch, app: Any) -> None:
    oid = world.order(WHOLE)
    folder = f"orders/{oid}/drawing_wizard/exports"
    sd = _with({}, drawing_current_files=[{"key": f"{folder}/쓰는것.png"}])
    for keys in (None, [], [None, "", 5], [f"{folder}/b.png", f"{folder}/쓰는것.png", None, f"{folder}/a.png", "orders/9/x.png"]):
        world.same(monkeypatch, lambda keys=keys: old._deletable_after(db_session, oid, sd, keys),
                   lambda keys=keys: new_rules._deletable_after(db_session, oid, sd, keys))


# ---- 그림 내용 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["a.png", "A.PNG", "a.jpg", "a.jpeg", "a.webp", "a.gif", "a.json", "a", "../a.png", "a..png"])
def test_raw(ask: Any, name: str) -> None:
    oid = world.order(WHOLE)
    status, seen = _raw(ask, oid, f"orders/{oid}/drawing_wizard/{name}")
    assert status == (400 if ".." in name else 200)
    if status == 200:
        assert seen["body"] == b"\x00photo" and dict(seen["given"][2])["Cache-Control"] == "private, max-age=3600"


@pytest.mark.parametrize("key", [None, "", "/orders/1/a.png", "orders/1/photos/a.png", "orders/999/drawing_wizard/a.png", "a.png"])
def test_raw_wrong_key(ask: Any, key: str | None) -> None:
    status, seen = _raw(ask, world.order(WHOLE), key)
    assert status == 400 and not _done(seen)


def test_raw_missing(ask: Any) -> None:
    ask.storage.content = None
    oid = world.order(WHOLE)
    status, seen = _raw(ask, oid, f"orders/{oid}/drawing_wizard/a.png")
    assert (status, said(seen)["message"]) == (404, "파일을 찾을 수 없습니다.")


# ---- 여백 자르기 · 빈 시트 -------------------------------------------------------------------------

CLEAR = (0, 0, 0, 0)
PICTURES = {
    "여백": (_picture(), ".png", True), "확장자 대문자": (_picture(), ".PNG", True), "확장자 없음": (_picture(), None, False),
    "움직이는 그림": (_picture(), ".gif", False), "빈 내용": (b"", ".png", False), "깨진 그림": (b"xx", ".png", False),
    "JPEG": (_picture(kind="JPEG", quality=95), ".jpg", True), "WEBP": (_picture(kind="WEBP", lossless=True), ".webp", True),
    "해상도": (_picture(dpi=(300, 300)), ".png", True), "흑백": (_picture(mode="L", ground=255), ".png", True),
    "모두 바탕": (_picture(block=None), ".png", False), "여백 없음": (_picture(block=(0, 0, 120, 80)), ".png", False),
    "투명 여백": (_picture(mode="RGBA", ground=CLEAR), ".png", True), "모두 투명": (_picture(mode="RGBA", ground=CLEAR, block=None), ".png", False),
    "투명 없음": (_picture(mode="RGBA", ground=(255, 255, 255, 255)), ".png", True),
    "모서리 하나 다름": (_picture(block=(0, 0, 60, 40)), ".png", False),
    "좁음 31": (_picture(block=(20, 20, 51, 60)), ".png", False), "좁음 32": (_picture(block=(20, 20, 52, 60)), ".png", True),
    "낮음 31": (_picture(block=(20, 20, 80, 51)), ".png", False), "낮음 32": (_picture(block=(20, 20, 80, 52)), ".png", True),
    "거의 꽉 참": (_picture((200, 100), (0, 0, 200, 98)), ".png", False), "조금 남음": (_picture((200, 100), (1, 0, 199, 98)), ".png", True),
    "한 점": (_picture((1, 1), None), ".png", False),
}


@pytest.mark.parametrize("name", PICTURES)
def test_trim(caplog: pytest.LogCaptureFixture, name: str) -> None:
    data, ext, cut = PICTURES[name]
    seen = []
    for code in (old_trim, new_trim):
        caplog.clear()
        found = code.trim_uniform_margins(data, ext=ext)
        seen.append((found and found._asdict(), [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]))
    assert seen[1] == seen[0]
    assert cut is None or (seen[0][0] is not None) is cut


@pytest.mark.parametrize("share", [0.5, 0.25, 0.2500001])
def test_trim_edge_of_share(monkeypatch: pytest.MonkeyPatch, share: float) -> None:
    """남는 넓이가 정해 둔 비율과 꼭 같으면 자르지 않는다."""
    for code in (old_trim, new_trim):
        monkeypatch.setattr(code, "MAX_KEEP_RATIO", share)
    found = [code.trim_uniform_margins(_picture(), ext=".png") for code in (old_trim, new_trim)]
    assert found[0] == found[1] and (found[0] is None) is (share == 0.25)


def test_trim_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("MAX_TRIM_PIXELS", "MIN_SIDE", "MAX_KEEP_RATIO", "CORNER_TOLERANCE", "BACKGROUND_TOLERANCE", "ALPHA_TOLERANCE",
                 "TRIMMABLE_EXTENSIONS", "_FORMAT_BY_EXT"):
        assert getattr(new_trim, name) == getattr(old_trim, name)
    for limit, cut in ((120 * 80, True), (120 * 80 - 1, False)):
        for code in (old_trim, new_trim):
            monkeypatch.setattr(code, "MAX_TRIM_PIXELS", limit)
            assert (code.trim_uniform_margins(_picture(), ext=".png") is not None) is cut


def _text(words: Any, **more: Any) -> dict[str, Any]:
    return {"type": "text", "text": words, **more}


@pytest.mark.parametrize("sheet", [None, [], "글", {}, {"objects": None}, {"objects": "글"}, {"objects": []}, {"objects": [None]},
                                   {"objects": [_text("[SR]")]}, {"objects": [_text(" [EP]\ufeff\u3000")]}, {"objects": [_text("[SR] 1")]},
                                   {"objects": [_text(None)]}, {"objects": [_text("[SR]"), {"type": "rect"}]}, {"objects": [{"type": "rect"}]}])
def test_blank_sheet(sheet: Any) -> None:
    found = [world.tried(lambda code=code: code.is_blank_sheet(sheet)) for code in (old_blank, new_blank)]
    assert found[0] == found[1]
    sd = {"drawing_wizard": {"sheets": [None, {"id": "s-2", "objects": [{"type": "line"}]}, {"id": "s-1", **sheet}]}} \
        if isinstance(sheet, dict) else {"drawing_wizard": sheet}
    for ids in (["s-1", "s-2", "없음"], ["s-2"], []):
        both = [world.tried(lambda code=code, ids=ids: sorted(code.blank_sheet_ids(sd, ids))) for code in (old_blank, new_blank)]
        assert both[0] == both[1]


def test_words_are_kept() -> None:
    for name in ("PRESET_TEXTS", "_EDGE_CHARS", "NO_SHEET_TO_SEND_MESSAGE"):
        assert getattr(new_blank, name) == getattr(old_blank, name)
    for name in ("DRAWING_WIZARD_SHEET_PNG_POLICY_ID", "_MAX_ASSET_BYTES", "_ALLOWED_ASSET_EXTENSIONS", "_ASSET_RAW_MIMETYPES"):
        assert getattr(new, name) == getattr(old, name)
