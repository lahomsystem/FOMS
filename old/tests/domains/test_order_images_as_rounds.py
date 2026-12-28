"""주문 이미지 섹션 'AS' 에 도면팀이 보낸 AS 도면이 나온다(설계서 2026-12-24-as-request-drawer-flow §4, 시안 ③).

파일을 첨부로 복사하지 않고 읽기만 한다. 최근 차수가 먼저 나오고, 그만둔 차수와 보내지 않은 파일은 나오지 않는다.
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.orders.as_round_images import add_as_rounds, as_round_images
from models import Order, OrderAttachment
from tests.domains.test_as_log_attachments import _as_order, _login_user

ROOT = Path(__file__).resolve().parents[2]
STAFF = SimpleNamespace(role="STAFF", team="CS")


def _file(key: str, name: str, filename: str) -> dict:
    return {"key": key, "name": name, "filename": filename, "sheet_id": key}


def _round(rid: str, status: str, files: list, at: str = "", by: str = "", **more) -> dict:
    history = [{"action": "TRANSFER", "at": at, "by_name": by, "files": files}] if at else []
    return {"round_id": rid, "status": status, "files": files, "history": history, **more}


def _rounds() -> list[dict]:
    """1차 확인함 · 그만둔 차수 · 2차 보냄(보내기 전 파일 한 장이 더 있다). 차수 번호는 그만둔 차수를 세지 않는다."""
    return [
        _round("r1", "CONFIRMED", [_file("orders/1/a1.png", "1. 붙박이장 AS", "a1.png")],
               "2026-12-20T01:05:00", "김대수"),
        _round("r2", "CANCELLED", [_file("orders/1/gone.png", "그만둔 도면", "gone.png")],
               "2026-12-21T01:00:00", "이도면"),
        _round("r3", "TRANSFERRED",
               [_file("orders/1/c1.jpg", "문짝-수정.jpg", "문짝-수정.jpg"),
                _file("orders/1/c2.pdf", "옆면-치수.pdf", "옆면-치수.pdf")],
               "2026-12-24T05:10:00", "이도면",
               drafts=[_file("orders/1/secret-draft.png", "아직 안 보낸 도면", "secret-draft.png")]),
    ]


def _sd(rounds: list | None = None) -> dict:
    return {"as_drawing": {"rounds": _rounds() if rounds is None else rounds}}


def _order_with(rounds: list, items: list | None = None) -> Order:
    order = _as_order()
    sd = copy.deepcopy(order.structured_data)
    sd["as_drawing"] = {"rounds": rounds}
    if items is not None:
        sd["items"] = items
    order.structured_data = sd
    db_session.commit()
    return order


def _photo(order: Order, name: str = "현장사진.jpg") -> int:
    att = OrderAttachment(order_id=order.id, filename=name, file_type="image", category="as",
                          storage_key=f"orders/{order.id}/as/{name}", file_size=10)
    db_session.add(att)
    db_session.commit()
    return att.id


# --------------------------------------------------------------------------
# 읽기 함수
# --------------------------------------------------------------------------

def test_recent_round_first_without_cancelled_round_or_drafts():
    sd = _sd()
    before = copy.deepcopy(sd)
    got = as_round_images(sd, STAFF)

    assert [[f["name"] for f in r["files"]] for r in got] == [["문짝-수정.jpg", "옆면-치수.pdf"], ["1. 붙박이장 AS"]]
    text = json.dumps(got, ensure_ascii=False)
    assert "gone.png" not in text and "secret-draft" not in text
    assert sd == before, "읽기만 해야 한다"


def test_sent_label_is_korean_time_with_right_particle():
    got = as_round_images(_sd(), STAFF)
    assert [r["sent_label"] for r in got] == ["12/24 14:10 · 이도면이 보냄", "12/20 10:05 · 김대수가 보냄"]


def test_sent_label_leaves_out_unknown_values():
    files = [_file("orders/1/x.png", "x", "x.png")]
    assert as_round_images(_sd([_round("r1", "TRANSFERRED", files)]), STAFF)[0]["sent_label"] == ""


def test_file_urls_come_from_key_and_pdf_has_no_picture():
    rounds = _rounds()
    rounds[2]["files"][0]["view_url"] = "https://evil.example/x"
    picture, pdf = as_round_images(_sd(rounds), STAFF)[0]["files"]
    assert picture["view_url"] == "/api/files/view/orders/1/c1.jpg"
    assert picture["download_url"] == "/api/files/download/orders/1/c1.jpg"
    assert (picture["is_image"], picture["is_pdf"]) == (True, False) and picture["thumbnail_url"]
    assert (pdf["is_image"], pdf["is_pdf"], pdf["thumbnail_url"]) == (False, True, None)


@pytest.mark.parametrize("user", [None, SimpleNamespace(role="PARTNER", team=None), SimpleNamespace(role="partner")])
def test_partner_or_nobody_gets_nothing(user):
    assert as_round_images(_sd(), user) == []


@pytest.mark.parametrize("sd", [None, {}, {"as_drawing": None}, {"as_drawing": {"rounds": []}}])
def test_order_without_as_drawing_is_empty(sd):
    assert as_round_images(sd, STAFF) == []


def test_as_category_is_made_only_when_there_are_rounds():
    cats: list[dict] = []
    add_as_rounds(cats, [])
    assert cats == []
    add_as_rounds(cats, as_round_images(_sd(), STAFF))
    assert [(c["key"], c["count"], c["items"]) for c in cats] == [("as", 3, [])]


# --------------------------------------------------------------------------
# 첨부 목록 API
# --------------------------------------------------------------------------

def test_attachment_api_adds_rounds_and_keeps_attachments(client):
    _login_user(client, "as-img-cs", role="STAFF", team="CS")
    plain, order = _as_order(), _order_with(_rounds())
    _photo(plain)
    photo_id = _photo(order)
    plain_id, order_id = plain.id, order.id  # 요청이 끝나면 세션이 닫힌다

    without = client.get(f"/api/orders/{plain_id}/attachments").get_json()
    body = client.get(f"/api/orders/{order_id}/attachments").get_json()

    assert without["as_rounds"] == []
    assert [a["id"] for a in body["attachments"]] == [photo_id], "AS 도면이 첨부 목록에 섞이면 안 된다"
    assert set(body["attachments"][0]) == set(without["attachments"][0])
    assert [len(r["files"]) for r in body["as_rounds"]] == [2, 1]
    assert "secret-draft" not in json.dumps(body, ensure_ascii=False)
    assert db_session.query(OrderAttachment).filter_by(order_id=order_id).count() == 1, "첨부로 복사하지 않는다"


# --------------------------------------------------------------------------
# 폰 주문 상세
# --------------------------------------------------------------------------

@pytest.mark.parametrize("items", [None, [{"product_name": "붙박이장"}],
                                   [{"product_name": "붙박이장"}, {"product_name": "냉장고장"}]],
                         ids=["제품 없음", "제품 하나", "제품 둘"])
@pytest.mark.parametrize("with_photo", [True, False], ids=["사진 있음", "도면만"])
def test_phone_detail_shows_rounds_once(client, items, with_photo):
    _login_user(client, "as-img-phone", role="ADMIN", team="CS")
    order = _order_with(_rounds(), items)
    if with_photo:
        _photo(order)

    html = client.get(f"/erp/orders/{order.id}/mobile").get_data(as_text=True)

    assert html.count("도면팀 AS 도면 · ") == 2, "차수 묶음은 한 번씩만 나온다"
    assert html.index("문짝-수정.jpg") < html.index("1. 붙박이장 AS")
    assert "12/24 14:10 · 이도면이 보냄" in html
    assert "gone.png" not in html and "secret-draft" not in html
    total = 4 if with_photo else 3
    assert f"첨부 {total}건 · AS {total}" in html
    assert ('<div class="foms-as-img__sub">AS 사진</div>' in html) is with_photo


def test_phone_detail_without_as_drawing_is_unchanged(client):
    _login_user(client, "as-img-phone0", role="ADMIN", team="CS")
    order = _as_order()
    _photo(order)
    html = client.get(f"/erp/orders/{order.id}/mobile").get_data(as_text=True)
    assert "현장사진" in html and "foms-as-img" not in html


# --------------------------------------------------------------------------
# 주문 화면 그리기(JS)
# --------------------------------------------------------------------------

def _section_html(rounds: list, photos: list) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node 없음")
    script = """
const fs = require('fs');
global.window = global;
global.document = {addEventListener() {}};
global.erpAsKindBadgeHtml = () => '';
global.erpCanDeleteAttachment = (a) => a.can_delete !== false;
(0, eval)(fs.readFileSync(process.argv[1], 'utf8'));
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
window.erpAsRounds.set(input.rounds);
console.log(JSON.stringify({count: window.erpAsRounds.count(), html: window.erpAsRounds.sectionHtml('AS', input.photos)}));
"""
    out = subprocess.run([node, "-e", script, str(ROOT / "static/js/orders/erp-order-as-rounds.js")],
                         input=json.dumps({"rounds": rounds, "photos": photos}), capture_output=True,
                         encoding="utf-8", check=True)
    return json.loads(out.stdout)


PHOTO = {"id": 7, "filename": "현장사진.jpg", "file_type": "image", "view_url": "/v/7"}


def test_section_counts_drawings_and_photos_and_only_photos_can_be_deleted():
    got = _section_html(as_round_images(_sd(), STAFF), [PHOTO])
    html = got["html"]
    assert got["count"] == 3 and '<span class="badge bg-primary">4</span>' in html
    assert html.index("· 2차") < html.index("· 1차") < html.index("AS 사진")
    assert html.count('foms-as-img__badge">AS 도면<') == 3
    assert html.count(">삭제<") == 1 and "erpDeleteAttachment('7')" in html
    assert 'foms-as-img__pic--pdf" data-as-round-file="1"' in html


def test_photo_card_keeps_download():
    """AS 도면이 생겨도 AS 사진을 내려받는 길은 그대로 있다."""
    html = _section_html(as_round_images(_sd(), STAFF), [dict(PHOTO, download_url="/d/7")])["html"]
    assert html.count('href="/d/7"') == 1


def test_section_without_photos_has_no_photo_heading():
    html = _section_html(as_round_images(_sd(), STAFF), [])["html"]
    assert "AS 사진" not in html and "없습니다" not in html


def test_section_escapes_names():
    bad = '<img src=x onerror=alert(1)>"'
    rounds = as_round_images(_sd([_round("r1", "TRANSFERRED", [_file("orders/1/x.png", bad, bad)],
                                         "2026-12-24T05:10:00", bad)]), STAFF)
    html = _section_html(rounds, [dict(PHOTO, filename=bad)])["html"]
    assert "<img src=x" not in html and "&lt;img src=x" in html


@pytest.mark.parametrize("value", [None, [], "x"])
def test_new_order_or_old_answer_has_no_rounds(value):
    assert _section_html(value, [])["count"] == 0
