"""발주사 로고 주소: 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import io
import json
from typing import Any

import pytest

from db import db_session
from foms.api.shipment import orderer_logos as old_view
from foms.areas.ship_setup.service import logos as new_logos
from foms.services import storage as storage_place
from foms.services.shipment import orderer_logos as old_logos
from models import SystemSetting
from tests.areas.ship_setup.seeds import LOGOS, MANAGER, SHIPPER, add_setting
from tests.areas.shipment.switch_pair import Call, Person

KEY = "orderer_logos"
ROWS = [
    {"id": "aa", "name": "가짜발주", "storage_key": "orderer_logos/a.png", "updated_at": "1"},
    {"id": "bb", "name": "가짜발주 지점", "storage_key": "orderer_logos/b.JPG"},
    {"id": "cc", "name": "가짜붙박이", "builtin": "benissimo-logo.png", "updated_at": "seed"},
    {"id": "dd", "name": "없는그림", "builtin": "no-such.png"}, {"id": "ee", "name": "  ", "storage_key": "x/lost.webp"},
    {"id": "ff", "name": "모르는꼴", "storage_key": "x/a.bin"},
]
SAVED = {"items": [*ROWS, "글자", {"id": "gg", "name": "그림 없음"}, {"name": "번호 없음", "storage_key": "k"}]}


class FakeStorage:
    """올린 것을 적어 두는 가짜 저장소."""

    def __init__(self) -> None:
        self.result: dict[str, Any] = {"success": True, "key": "orderer_logos/new.webp"}
        self.uploads: list[tuple] = []

    def upload_file(self, file: Any, filename: str, folder: str) -> dict[str, Any]:
        self.uploads.append((file.read(), filename, folder))
        return self.result

    def read_file_bytes(self, key: str) -> bytes | None:
        return None if "lost" in key else f"그림 {key}".encode()


@pytest.fixture(autouse=True)
def storage(monkeypatch) -> FakeStorage:
    fake = FakeStorage()
    for place in (old_view, storage_place):
        monkeypatch.setattr(place, "get_storage", lambda: fake)
    return fake


def _seed() -> None:
    add_setting(KEY, SAVED)


def _form(path: str = "", *, who: Person | None = SHIPPER, name: str | None = None, file: tuple[int, str] | None = None) -> Call:
    """이름과 그림을 담은 폼. ``file`` 은 (크기, 파일 이름)이다."""
    def build() -> dict[str, Any]:
        data: dict[str, Any] = {} if name is None else {"name": name}
        if file is not None:
            data["file"] = (io.BytesIO(b"x" * file[0]), file[1])
        return {"data": data, "content_type": "multipart/form-data"}

    return Call(who, "POST", LOGOS + path, build=build)


def _delete(logo_id: str, who: Person | None = SHIPPER) -> Call:
    return Call(who, "DELETE", f"{LOGOS}/{logo_id}")


def _items() -> list[dict[str, Any]]:
    return db_session.query(SystemSetting).filter_by(setting_key=KEY).one().setting_value["items"]


@pytest.mark.parametrize("value", [SAVED, {"items": []}, {"items": "글자"}, {}, [], None])
def test_목록(pair, value) -> None:
    (status, _text), = pair(lambda: add_setting(KEY, value), [Call(SHIPPER, "GET", LOGOS)])
    assert status == 200


def test_저장한_적이_없으면_기본_세_줄이다(pair) -> None:
    (_, text), = pair(lambda: None, [Call(SHIPPER, "GET", LOGOS)])
    assert [item["id"] for item in json.loads(text)["data"]["items"]] == ["benissimo", "areon", "isaac"]


@pytest.mark.parametrize("who", [MANAGER, Person("가짜영업", team="SALES"), Person("가짜보기", role="VIEWER"), None])
def test_권한(pair, who) -> None:
    pair(_seed, [Call(who, "GET", LOGOS), Call(who, "GET", f"{LOGOS}/aa/image"), _form(who=who, name="새발주", file=(3, "a.png")),
                 _form("/aa", who=who, name="바꾼발주"), _delete("bb", who)])


def test_올리기(pair, storage) -> None:
    (status, _text), = pair(_seed, [_form(name="  새   발주 ", file=(3, " 로고.PNG "))])
    assert status == 200
    assert _items()[-1]["name"] == "새 발주"
    assert storage.uploads[0] == storage.uploads[1]
    assert storage.uploads[0][0] == b"xxx"


def test_처음_올리면_기본_세_줄_뒤에_붙는다(pair) -> None:
    pair(lambda: None, [_form(name="새발주", file=(3, "a.jpeg"))])
    assert [item["id"] for item in _items()][:3] == ["benissimo", "areon", "isaac"]
    assert len(_items()) == 4


@pytest.mark.parametrize(("name", "file", "status"), [
    ("새발주", None, 400), ("새발주", (3, ""), 400), (None, (3, "a.png"), 400), ("  ", (3, "a.png"), 400),
    ("가" * 40, (3, "a.webp"), 200), ("가" * 41, (3, "a.webp"), 400), ("가짜발주", (3, "a.png"), 400),
    ("새발주", (3, "a.gif"), 400), ("새발주", (3, "png"), 400), ("새발주", (0, "a.png"), 400),
    ("새발주", (2 * 1024 * 1024, "a.jpg"), 200), ("새발주", (2 * 1024 * 1024 + 1, "a.jpg"), 400),
])
def test_올릴_수_있는_것과_없는_것(pair, name, file, status) -> None:
    (got, _text), = pair(_seed, [_form(name=name, file=file)])
    assert got == status
    assert (len(_items()) > len(ROWS)) == (status == 200 or len(SAVED["items"]) == len(_items()))


@pytest.mark.parametrize(("count", "status"), [(49, 200), (50, 400)])
def test_쉰_개까지_올린다(pair, count, status) -> None:
    rows = [{"id": f"n{number}", "name": f"가짜{number}", "storage_key": "k.png"} for number in range(count)]
    (got, _text), = pair(lambda: add_setting(KEY, {"items": rows}), [_form(name="새발주", file=(3, "a.png"))])
    assert got == status


@pytest.mark.parametrize("result", [{"success": False}, {"success": True}, {"success": True, "key": ""}, {"key": "k"}])
def test_저장소가_탈나면_502(pair, storage, result) -> None:
    storage.result = result
    answers = pair(_seed, [_form(name="새발주", file=(3, "a.png")), _form("/aa", file=(3, "a.png"))])
    assert [status for status, _text in answers] == [502, 502]


@pytest.mark.parametrize(("logo_id", "name", "file", "status"), [
    ("aa", "바꾼 이름", None, 200), ("aa", "가짜발주", None, 200), ("cc", None, (3, "a.png"), 200),
    ("cc", "바꾼 이름", (3, "a.png"), 200), ("aa", "가짜발주 지점", None, 400), ("aa", "", None, 400), ("aa", None, None, 400),
    ("aa", None, (3, "a.txt"), 400), ("zz", "바꾼 이름", None, 404),
])
def test_고치기(pair, logo_id, name, file, status) -> None:
    (got, _text), = pair(_seed, [_form(f"/{logo_id}", name=name, file=file)])
    assert got == status
    if status == 200 and file:
        assert "builtin" not in next(row for row in _items() if row["id"] == logo_id)


def test_지우기(pair) -> None:
    answers = pair(_seed, [_delete("aa"), _delete("aa"), _delete("zz"), Call(SHIPPER, "GET", LOGOS)])
    assert [status for status, _text in answers] == [200, 404, 404, 200]
    assert "aa" not in [row["id"] for row in _items()]


@pytest.mark.parametrize(("logo_id", "status"), [
    ("aa", 200), ("bb", 200), ("cc", 200), ("dd", 404), ("ee", 404), ("ff", 200), ("zz", 404),
])
def test_그림(pair, logo_id, status) -> None:
    (got, _text), = pair(_seed, [Call(SHIPPER, "GET", f"{LOGOS}/{logo_id}/image")])
    assert got == status


@pytest.mark.parametrize(("orderer", "managers", "expected"), [
    ("가짜발주 지점 오산", [], "bb"), ("가짜발주 오산", ["가짜붙박이"], "aa"), ("모름", ["", "담당 가짜붙박이"], "cc"),
    ("모름", [], None), (None, [None], None), ("  ", ["모름"], None),
])
def test_주문에_맞는_로고_고르기(orderer, managers, expected) -> None:
    for logos in (old_logos, new_logos):
        assert logos.resolve_orderer_logo_id(ROWS, orderer, managers) == expected


@pytest.mark.parametrize("manager", [
    None, "글자", {}, {"name": "가짜갑"}, {"name": " ", "names": ["가짜을", 3, "", None]}, {"name": "가짜갑", "names": "글자"},
])
def test_담당자_이름들(manager) -> None:
    assert new_logos.manager_names_of(manager) == old_logos.manager_names_of(manager)


def test_도면_마법사에_줄_로고_단추() -> None:
    assert new_logos.logo_options(ROWS) == old_logos.logo_options(ROWS)
    assert len(new_logos.logo_options(ROWS)) == len(ROWS) - 1


def test_DB_없이_부르면_기본_세_줄의_사본이다() -> None:
    first, second = new_logos.load_entries(None), new_logos.load_entries(None)
    assert first == second == old_logos.load_entries(None)
    first[0]["name"] = "바뀜"
    assert new_logos.load_entries(None) == second
