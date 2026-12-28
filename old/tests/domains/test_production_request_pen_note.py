"""공장 [도면 수정 요청] 에 내 펜 기록 붙이기 — 서버 검사 · 그림 복사 · 도면팀 요청 카드(설계서 2026-12-19 §5-3 · §6-5 · §6-6 · 4단계).

* 몸 ``pen_note: {note_id}``: 남의 기록 403 ``PEN_FORBIDDEN`` · 고른 도면 밖 · 없는 줄 · 모양 틀림 400 ``BAD_REQUEST`` · 합친 그림이 지워졌으면
  409 ``NOTE_CHANGED``. 글은 생산 쪽 펜 기록 저장이 쓰는 글 그대로. 권한은 지금 수정 요청 규칙 그대로.
* 복사: 그 순간의 합친 그림을 ``orders/<id>/drawing_gateway/revisions`` 로 복사해 요청 줄 ``pen`` 칸에 싣는다(사진 3장 한도와 따로).
  같은 ``Idempotency-Key`` 로 다시 와도 복사는 한 번. 되감기면 복사본을 지운다.
* ``pen_note`` 가 없으면 지금과 한 글자도 같지 않게 달라지지 않는다(``pen`` 칸이 아예 없다).
* 도면팀이 받는 요청 카드: 펜 기록 한 칸이 사진 줄 맨 앞에 — 보라 딱지 · 보라 테두리 · "펜 기록 · 이름"(시안 ⑥). 펜이 없는 요청은 지금 그대로.

되돌리면 실패: 남의 기록으로 200 · 고른 도면 밖 기록으로 200 · 같은 열쇠 두 번에 복사 둘 · 펜 그림이 사진 칸을 먹음 · 되감겨도 복사본이 남음 ·
펜이 없는 요청에 ``pen`` 칸. 이름은 모두 지어낸 값이다(실제 알림 · 저장소 없음 — 가짜로 받는다).
"""
from __future__ import annotations

import copy
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import SQLAlchemyError

from tests.support.production_marks_paths import module
from db import db_session
from foms.services.production.drawing_note_write import MESSAGES
from foms.services.storage import StorageAdapter
from models import Order, OrderAttachment, ProductionDrawingNote, User
from tests.support.drawing_fix_workbench_seed import day, make_order as workbench_order, sd_of, sales_request
from tests.support.drawing_fix_workbench_seed import login as workbench_login, people as workbench_people
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_part_claim_seed import code, fresh, login, make_order, make_user, mark
from tests.support.production_request_pair import Ask, photo_file, same_on_both, wish

request_api = module("drawing_request")
pen_copy = module("request_pen_copy")
URL = "/api/orders/{oid}/production/drawing-request"
PNG = b"\x89PNG\r\n\x1a\nfake-merged-picture"
COPY_FOLDER = "drawing_gateway/revisions"


class PenStorage:
    """읽기 · 올리기 · 지우기를 기록만 하는 가짜 저장소(실제 저장소 손 안 댐). 파일 종류 판정은 진짜 함수 그대로."""

    get_file_type = StorageAdapter.get_file_type

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.uploads: list[str] = []
        self.deleted: list[str] = []
        self.fail_upload = False

    def read_file_bytes(self, key):
        return self.objects.get(key)

    def upload_file(self, file_obj, filename, folder):
        data = file_obj.read()
        if self.fail_upload:
            return {"success": False, "error": "가짜 실패"}
        key = f"{folder}/20261219_120000_{len(self.uploads):08d}_{filename}"
        self.objects[key] = data
        self.uploads.append(key)
        return {"success": True, "key": key}

    def delete_file(self, key):
        self.deleted.append(key)
        self.objects.pop(key, None)
        return True


@pytest.fixture
def sent(monkeypatch):
    box = SimpleNamespace(push=[], emits=[], storage=PenStorage())
    monkeypatch.setattr(request_api, "enqueue_push_for_notification", lambda nid, **k: box.push.append(nid))
    monkeypatch.setattr(request_api, "emit_erp_notification_to_users", lambda ids, data: box.emits.append((set(ids), data)))
    monkeypatch.setattr(request_api, "get_storage", lambda: box.storage)
    monkeypatch.setenv("FOMS_PRODUCTION_PEN_RECORD", "1")  # 펜 기록을 붙이는 길은 펜 기록 스위치가 켜졌을 때만 열린다
    return box


def _pen_writer(person: SimpleNamespace, on: bool = True):
    """계정의 '펜 기록 쓰기' 칸을 켠다(펜 기록을 붙이는 쓰기 문 — 펜 저장 API 와 같은 문)."""
    user = db_session.get(User, person.id)
    user.production_pen_write = on
    db_session.commit()
    return person


@pytest.fixture
def who():
    return SimpleNamespace(lead=_pen_writer(make_user("박반장", lead=True)), part=_pen_writer(factory_user("최조립", part="assemble")),
                           admin=make_user("한관리", team=None, role="ADMIN"), drawer=make_user("김도면", team="DRAWING"))


def _note(seed, sent, owner, *, j: int = 0, owner_name: str | None = None, alive: bool = True) -> SimpleNamespace:
    """내 펜 기록 한 줄 + 합친 그림 첨부(생산 분류) — 저장소에는 그림 바이트를 넣어 둔다."""
    storage_key = f"orders/{seed.id}/production/pen_{owner.id}_{j}.png"
    sent.storage.objects[storage_key] = PNG
    picture = OrderAttachment(order_id=seed.id, filename=f"pen_{j}.png", file_type="image", category="production",
                              storage_key=storage_key, file_size=len(PNG))
    db_session.add(picture)
    db_session.commit()
    row = ProductionDrawingNote(order_id=seed.id, drawing_key=seed.keys[j], drawing_no=j + 1, objects=[{"t": "pen"}],
                                base_w=800, base_h=600, attachment_id=picture.id, owner_user_id=owner.id,
                                owner_name=owner_name or owner.name, updated_by_user_id=owner.id, updated_by_name=owner.name)
    db_session.add(row)
    db_session.commit()
    if not alive:
        picture.deleted_at = db_session.get(Order, seed.id).created_at
        db_session.commit()
    return SimpleNamespace(id=row.id, attachment_id=picture.id, storage_key=storage_key)   # 요청이 세션을 닫아도 읽히게 값만


def _post(client, seed, js, *, pen=None, note: str = "측판 길이가 실측과 달라요", photos=None, idem=None, raw_pen=None):
    body = {"targets": [{"key": seed.keys[j]} for j in js], "note": note}
    if photos is not None:
        body["photos"] = photos
    if pen is not None:
        body["pen_note"] = {"note_id": pen}
    if raw_pen is not None:
        body["pen_note"] = raw_pen
    return client.post(URL.format(oid=seed.id), json=body, headers={"Idempotency-Key": idem} if idem else {})


def _requests(oid: int) -> list[dict]:
    return (fresh(oid).structured_data.get("drawing_fix") or {}).get("requests") or []


# --- 검사(§5-3) ----------------------------------------------------------------------


def test_someone_elses_note_is_refused_with_403(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    before = fresh(seed.id).mutation_version
    login(client, who.admin)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 403 and code(res) == "PEN_FORBIDDEN" and res.get_json()["error"] == MESSAGES["PEN_FORBIDDEN"]
    assert _requests(seed.id) == [] and sent.storage.uploads == [] and fresh(seed.id).mutation_version == before and not sent.push


def test_note_of_another_drawing_than_the_picked_ones_is_400(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead, j=0)
    login(client, who.lead)
    res = _post(client, seed, [1], pen=row.id)                # 기록은 도면 1 · 고른 건 도면 2
    assert res.status_code == 400 and code(res) == "BAD_REQUEST" and res.get_json()["error"] == MESSAGES["BAD_REQUEST"]
    assert _requests(seed.id) == [] and sent.storage.uploads == []
    assert _post(client, seed, [0, 1], pen=row.id).status_code == 200       # 대조군: 도면 1 이 고른 도면에 끼면 된다


@pytest.mark.parametrize("raw", [{"note_id": "7"}, {"note_id": 0}, {"note_id": True}, {"note_id": None}, {}, "7", [7]])
def test_bad_shape_of_pen_note_is_400(client, sent, who, raw):
    seed = make_order(3)
    login(client, who.lead)
    res = _post(client, seed, [0], raw_pen=raw)
    assert res.status_code == 400 and code(res) == "BAD_REQUEST" and _requests(seed.id) == [] and sent.storage.uploads == []


def test_missing_or_other_order_note_is_400_without_saying_which(client, sent, who):
    seed, other = make_order(3), make_order(3)
    row = _note(other, sent, who.lead)
    login(client, who.lead)
    for note_id in (row.id + 999, row.id):                    # 없는 줄 · 다른 주문의 줄
        res = _post(client, seed, [0], pen=note_id)
        assert res.status_code == 400 and code(res) == "BAD_REQUEST"
    assert _requests(seed.id) == [] and sent.storage.uploads == []


def test_deleted_picture_is_409_note_changed(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead, alive=False)
    login(client, who.lead)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 409 and code(res) == "NOTE_CHANGED" and res.get_json()["error"] == MESSAGES["NOTE_CHANGED"]
    assert _requests(seed.id) == [] and sent.storage.uploads == []


def test_part_account_keeps_the_factory_rule_and_own_note_goes_through(client, sent, who):
    """권한은 지금 수정 요청 규칙 그대로 — 파트 계정은 자기 공장 도면만(기본 1공장이라 이 도면은 된다)."""
    seed = make_order(3)
    row = _note(seed, sent, who.part)
    login(client, who.part)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 200, res.get_json()
    assert res.get_json()["data"]["request"]["pen"]["by"] == "최조립"


# --- 복사 ----------------------------------------------------------------------------


def test_copy_goes_under_drawing_gateway_revisions_and_lives_apart_from_the_photos(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    photos = [{"key": f"orders/{seed.id}/{COPY_FOLDER}/p{i}.jpg", "filename": f"p{i}.jpg"} for i in range(3)]
    login(client, who.lead)
    res = _post(client, seed, [0], pen=row.id, photos=photos)           # 사진 3장 한도를 다 채워도 펜 그림은 따로
    assert res.status_code == 200, res.get_json()
    req = res.get_json()["data"]["request"]
    pen = req["pen"]
    assert pen["key"].startswith(f"orders/{seed.id}/{COPY_FOLDER}/") and pen["key"] == sent.storage.uploads[0]
    assert pen["filename"] == "도면1_펜기록_박반장.png" == pen_copy.copy_name(1, "박반장")
    assert (pen["by"], pen["drawing_no"]) == ("박반장", 1) and pen["at"].endswith("Z")
    assert len(req["photos"]) == 3 and all(p["key"] != pen["key"] for p in req["photos"])
    assert sent.storage.objects[pen["key"]] == PNG                        # 그 순간 그림 그대로
    stored = _requests(seed.id)[0]
    assert stored["pen"] == pen and len(stored["photos"]) == 3
    assert row.attachment_id and sent.storage.objects[f"orders/{seed.id}/production/pen_{who.lead.id}_0.png"] == PNG   # 원본은 그대로
    assert sent.storage.deleted == []


def test_the_copy_stays_even_if_the_original_picture_is_saved_again(client, sent, who):
    """보낸 뒤 기록을 다시 저장해 앞 그림이 지운 표시가 돼도, 요청의 복사본은 얼어 있다."""
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    login(client, who.lead)
    pen = _post(client, seed, [0], pen=row.id).get_json()["data"]["request"]["pen"]
    picture = db_session.get(OrderAttachment, row.attachment_id)
    picture.deleted_at = fresh(seed.id).created_at
    db_session.commit()
    sent.storage.objects.pop(picture.storage_key)
    assert sent.storage.objects[pen["key"]] == PNG and _requests(seed.id)[0]["pen"]["key"] == pen["key"]


def test_same_idempotency_key_copies_once(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    login(client, who.lead)
    first = _post(client, seed, [0], pen=row.id, idem="pen-once-1")
    second = _post(client, seed, [0], pen=row.id, idem="pen-once-1")
    assert first.status_code == second.status_code == 200
    assert second.get_json()["data"]["request"]["id"] == first.get_json()["data"]["request"]["id"]
    assert len(sent.storage.uploads) == 1 and len(_requests(seed.id)) == 1 and second.get_json()["data"]["changed"] is False


def test_same_key_replay_survives_the_note_being_saved_again_between(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    login(client, who.lead)
    assert _post(client, seed, [0], pen=row.id, idem="pen-once-2").status_code == 200
    db_session.get(OrderAttachment, row.attachment_id).deleted_at = fresh(seed.id).created_at     # 그 사이 다시 저장
    db_session.commit()
    assert _post(client, seed, [0], pen=row.id, idem="pen-once-2").status_code == 200
    assert len(sent.storage.uploads) == 1 and len(_requests(seed.id)) == 1


def test_different_keys_make_two_requests_two_copies(client, sent, who):
    """대조군: 열쇠가 다르면 요청도 복사도 따로(이미 막힌 도면은 다른 도면으로)."""
    seed = make_order(3)
    first_row, second_row = _note(seed, sent, who.lead, j=0), _note(seed, sent, who.lead, j=1)
    login(client, who.lead)
    assert _post(client, seed, [0], pen=first_row.id, idem="pen-k-1").status_code == 200
    assert _post(client, seed, [1], pen=second_row.id, idem="pen-k-2").status_code == 200
    assert len(sent.storage.uploads) == 2 and len(_requests(seed.id)) == 2


def test_copy_failure_is_500_and_leaves_nothing(client, sent, who):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    sent.storage.fail_upload = True
    login(client, who.lead)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 500 and _requests(seed.id) == [] and sent.storage.deleted == []    # 앱 공통 오류 응답이 500 몸을 바꾼다 — 상태만 본다


def test_rolled_back_request_deletes_its_copy(client, sent, who, monkeypatch):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)

    def boom(*_a, **_k):
        raise SQLAlchemyError("가짜 쓰기 실패")

    monkeypatch.setattr(request_api.floor_alarm, "note", boom)
    login(client, who.lead)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 500 and _requests(seed.id) == []
    assert len(sent.storage.uploads) == 1 and sent.storage.deleted == sent.storage.uploads and sent.storage.objects.keys() == {
        f"orders/{seed.id}/production/pen_{who.lead.id}_0.png"}


def test_helpers_discard_and_parse_are_safe(sent):
    pen_copy.discard_copy(sent.storage, None)
    pen_copy.discard_copy(sent.storage, {"filename": "x"})
    assert sent.storage.deleted == []
    pen_copy.discard_copy(sent.storage, {"key": "orders/1/drawing_gateway/revisions/x.png"})
    assert sent.storage.deleted == ["orders/1/drawing_gateway/revisions/x.png"]
    assert pen_copy.parse_note_id({}) is None and pen_copy.parse_note_id({"pen_note": None}) is None and pen_copy.parse_note_id({"pen_note": {"note_id": 5}}) == 5
    assert pen_copy.copy_name(None, "") == "펜기록.png" and pen_copy.copy_name(2, "김/재:단") == "도면2_펜기록_김재단.png"


@pytest.mark.parametrize("why", ["switch_off", "no_pen_write"])
def test_pen_note_is_403_when_the_switch_is_off_or_the_account_cannot_write(client, sent, who, monkeypatch, why):
    """펜 기록 스위치가 꺼졌거나 '펜 기록 쓰기' 칸이 꺼진 계정은 펜 기록을 붙이지 못한다(403 — 펜 저장 API 와 같은 문)."""
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    if why == "switch_off":
        monkeypatch.setenv("FOMS_PRODUCTION_PEN_RECORD", "off")
    else:
        _pen_writer(who.lead, on=False)
    login(client, who.lead)
    res = _post(client, seed, [0], pen=row.id)
    assert res.status_code == 403 and code(res) == "PEN_FORBIDDEN" and res.get_json()["error"] == MESSAGES["PEN_FORBIDDEN"]
    assert _requests(seed.id) == [] and sent.storage.uploads == [] and not sent.push
    assert _post(client, seed, [0]).status_code == 200    # 대조군: 펜 없이 보내는 지금 요청은 그대로 된다


def test_discard_failure_is_logged_not_swallowed(sent, monkeypatch):
    logged: list[str] = []
    monkeypatch.setattr(pen_copy, "log_handled_exception", logged.append)

    def broken(_key):
        raise OSError("가짜 지우기 실패")

    sent.storage.delete_file = broken
    pen_copy.discard_copy(sent.storage, {"key": "orders/1/drawing_gateway/revisions/x.png"})   # 응답을 바꾸지 않게 예외는 밖으로 안 나간다
    assert len(logged) == 1 and "orders/1/drawing_gateway/revisions/x.png" in logged[0]


# --- 펜이 없으면 지금과 같다 -----------------------------------------------------------


def test_without_pen_note_nothing_changes(client, sent, who):
    seed = make_order(3)
    login(client, who.lead)
    res = _post(client, seed, [0])
    assert res.status_code == 200, res.get_json()
    req = res.get_json()["data"]["request"]
    assert "pen" not in req and "pen" not in _requests(seed.id)[0] and sent.storage.uploads == []
    assert req["photos"] == [] and req["state"] == "open" and len(sent.push) == 1


def test_pen_note_null_is_the_same_as_absent(client, sent, who):
    seed = make_order(3)
    login(client, who.lead)
    res = client.post(URL.format(oid=seed.id), json={"targets": [{"key": seed.keys[0]}], "note": "측판이 달라요", "pen_note": None})
    assert res.status_code == 200 and "pen" not in res.get_json()["data"]["request"] and sent.storage.uploads == []


def test_alarm_goes_to_the_drawing_team_only_not_admins(client, sent, who):
    """알림은 도면팀만(관리자는 도면팀이어도 받지 않는다 — ``skip_admins``) — 펜을 붙여도 같다."""
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    admin_drawer = make_user("한도관", team="DRAWING", role="ADMIN")
    login(client, who.lead)
    assert _post(client, seed, [0], pen=row.id).status_code == 200
    [(recipients, data)] = sent.emits
    assert who.drawer.id in recipients and admin_drawer.id not in recipients and who.admin.id not in recipients
    assert data["interrupt"] is True


# --- 도면팀이 받는 요청 카드(시안 ⑥) ------------------------------------------------------


def _card(client, who_page, *, pen: bool) -> tuple[str, int]:
    oid = workbench_order(3, cdate=day(3), status="RETURNED", history=[sales_request("2026-11-25 02:05:00", targets=[])])
    request = {"id": "fr_p1", "from": "factory", "targets": ["sheet:s1"], "numbers": [2], "note": "측판 길이가 실측과 달라요",
               "photos": [{"key": f"orders/{oid}/{COPY_FOLDER}/p0.jpg", "filename": "측판.jpg"}], "factory": 1,
               "by_user_id": who_page.lead.id, "by_name": "박반장", "at": "2026-11-25T04:40:00Z", "state": "open", "checked": False,
               "checked_by_name": None, "checked_at": None, "resolved": [], "done_at": None, "rejected_by_user_id": None,
               "rejected_by_name": None, "rejected_at": None, "reject_note": None}
    if pen:
        request["pen"] = {"key": f"orders/{oid}/{COPY_FOLDER}/pen_0.png", "filename": "도면2_펜기록_김재단.png", "by": "김재단",
                          "at": "2026-11-25T04:40:00Z", "drawing_no": 2}
    order = db_session.get(Order, oid)
    order.structured_data = {**sd_of(oid), "drawing_fix": {"requests": [request]}}
    db_session.commit()
    workbench_login(client, who_page.staff)
    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)
    start = html.index('id="factory-request-fr_p1"')
    return html[start:html.index("data-dfr-row", start + 40) if "data-dfr-row" in html[start + 40:] else len(html)], oid


@pytest.fixture
def page_people():
    return workbench_people()


def test_card_shows_the_pen_picture_first_with_tag_border_and_name(client, sent, page_people):
    row, oid = _card(client, page_people, pen=True)
    assert row.count("dfr-pen-tag") == 1 and '<span class="badge position-absolute top-0 start-0 m-1 shadow-sm dfr-pen-tag">펜 기록</span>' in row
    assert re.search(r'class="drawing-gateway-thumb-wrap me-2 mb-2 position-relative dfr-pen"', row)
    assert 'title="펜 기록 · 김재단 크게 보기"' in row
    assert re.search(r'<div class="small text-truncate mt-1 dfr-pen-name" title="펜 기록 · 김재단"[^>]*>펜 기록 · 김재단</div>', row)
    pen_url = f'data-view-url="/api/files/view/orders/{oid}/{COPY_FOLDER}/pen_0.png"'
    photo_url = f'data-view-url="/api/files/view/orders/{oid}/{COPY_FOLDER}/p0.jpg"'
    assert row.index(pen_url) < row.index(photo_url) and "측판.jpg" in row                    # 펜이 맨 앞 · 사진은 그대로 뒤
    assert re.search(r'data-index="0"[^>]*\n?[^>]*' + re.escape(pen_url), row) and 'data-index="1"' in row   # 같은 크게 보기 묶음의 0번 · 1번
    assert row.count('data-group-key="factory_request_0"') == 2 and "사유: 측판 길이가 실측과 달라요" in row


def test_card_without_pen_stays_as_today(client, sent, page_people):
    row, _oid = _card(client, page_people, pen=False)
    assert "dfr-pen" not in row and "펜 기록" not in row and "측판.jpg" in row


def test_card_css_has_the_three_pen_blocks_and_no_inline_style_added(client):
    css = open("static/css/contexts/drawing/workbench-fix.css", encoding="utf-8").read()
    assert ".dfr-pen-tag" in css and "#7c3aed" in css and ".dfr-pen .drawing-gateway-thumb" in css and ".dfr-pen-name" in css
    assert "calc(10.5px * var(--foms-fs, 1))" in css and "#6d28d9" in css


# --- 옛 코드와 새 코드 견주기 --------------------------------------------------------------


def _both(app, monkeypatch, caplog, sent, asks, codes) -> list:
    return same_on_both(app, monkeypatch, caplog, lambda: copy.deepcopy(sent.storage), asks, codes)


def test_new_request_saves_and_tells_the_same(app, client, sent, who, monkeypatch, caplog):
    monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", "on")
    seed = make_order(3)
    boss = make_user("한도관", team="DRAWING", role="ADMIN")    # 관리자는 도면팀이어도 알림을 받지 않는다
    login(client, who.part)
    assert mark(client, seed, 0, "assemble", "take", "none").status_code == 200    # 요청한 도면을 만들던 사람
    row = _note(seed, sent, who.lead)
    photos = [{"key": f"orders/{seed.id}/{COPY_FOLDER}/p.jpg", "filename": "측판.jpg"}]
    first = wish(seed, 0, 1, pen_note={"note_id": row.id}, photos=photos)
    asks = [Ask(seed.id, who.lead.id, first, "same-key"), Ask(seed.id, who.lead.id, first, "same-key"),
            Ask(seed.id, who.admin.id, wish(seed, 2))]
    answers, told, states, _logs, _objects, uploads, _deleted, changed = _both(app, monkeypatch, caplog, sent, asks, [200] * 3)
    assert [answer[2]["data"]["changed"] for answer in answers] == [True, False, True]
    assert changed and len(uploads) == 1 and who.drawer.id in [state[1] for state in states] and boss.id not in [state[1] for state in states]
    assert [name for where, name, _args in told if where == "요청"] == [
        "enqueue_push_for_notification", "invalidate_badge_cache_for_user_ids", "emit_erp_notification_to_users",
        "invalidate_after_drawing_revision"] * 2
    assert [args[0] for where, name, args in told if (where, name) == ("알람", "화면")] == [[who.part.id], [who.lead.id]]


def test_new_request_refuses_the_same(app, sent, who, monkeypatch, caplog):
    seed, mixed, waiting = make_order(3), mixed_order(3, f2=(2,)), make_order(1)
    order = db_session.get(Order, waiting.id)
    order.erp_stage_code = order.status = "DRAWING"
    order.structured_data = {**order.structured_data, "workflow": {"stage": "DRAWING"}}
    gone = make_order(1)
    db_session.get(Order, gone.id).status = "DELETED"
    db_session.commit()
    row, dead = _note(seed, sent, who.lead), _note(seed, sent, who.lead, j=1, alive=False)
    lead = who.lead.id
    bad_photo = {"key": "orders/1/other/p.jpg", "filename": "p.jpg"}
    bodies = [(400, None), (400, wish(seed, 0, note="  ")), (400, wish(seed)), (400, {"note": "가", "targets": "x"}),
              (400, wish(seed, 0, photos="x")), (400, wish(seed, 0, photos=[bad_photo] * 4)), (400, wish(seed, 0, photos=[bad_photo])),
              (400, wish(seed, 0, pen_note={"note_id": "7"})), (400, wish(seed, 1, pen_note={"note_id": row.id})),
              (409, wish(seed, 1, pen_note={"note_id": dead.id})), (409, {"note": "가", "targets": [{"key": "없는 도면"}]})]
    asks = [Ask(seed.id, lead, body) for _code, body in bodies]
    asks += [Ask(seed.id, None, wish(seed, 0)), Ask(seed.id, who.drawer.id, wish(seed, 0)),
             Ask(seed.id, who.admin.id, wish(seed, 0, pen_note={"note_id": row.id})), Ask(mixed.id, who.part.id, wish(mixed, 0, 2)),
             Ask(waiting.id, lead, wish(waiting, 0)), Ask(gone.id, lead, wish(gone, 0)), Ask(999999, lead, wish(seed, 0))]
    codes = [code_ for code_, _body in bodies] + [401, 403, 403, 403, 409, 404, 404]
    _answers, told, states, _logs, _objects, uploads, _deleted, changed = _both(app, monkeypatch, caplog, sent, asks, codes)
    assert not changed and told == [] and states == [] and uploads == []


def test_new_request_after_the_first_one_refuses_the_same(app, sent, who, monkeypatch, caplog):
    """한 번 보낸 뒤 다시 온 것: 이미 막힌 도면, 같은 열쇠의 다른 내용, 요청 줄이 지워진 주문."""
    seed, lead = make_order(3), who.lead.id

    def lose_the_line():
        order = db_session.get(Order, seed.id)
        order.structured_data = {**order.structured_data, "drawing_fix": {"requests": []}}
        db_session.flush()

    first = Ask(seed.id, lead, wish(seed, 0), "key-1")
    for again, code_ in ((Ask(seed.id, lead, wish(seed, 0, 1), "key-2"), "REQUEST_BLOCKED"),
                         (Ask(seed.id, lead, wish(seed, 1), "key-1"), None),
                         (Ask(seed.id, lead, wish(seed, 0), "key-1", before=lose_the_line), "REQUEST_CLOSED")):
        answers, *_rest = _both(app, monkeypatch, caplog, sent, [first, again], [200, 409])
        assert code_ in (None, answers[1][2]["data"]["code"])


def test_new_request_that_cannot_be_saved_cleans_up_the_same(app, sent, who, monkeypatch, caplog):
    seed = make_order(3)
    row = _note(seed, sent, who.lead)
    ask = Ask(seed.id, who.lead.id, wish(seed, 0, pen_note={"note_id": row.id}), broken=True)
    _answers, told, _states, logs, _objects, uploads, deleted, changed = _both(app, monkeypatch, caplog, sent, [ask], [500])
    assert not changed and told == [] and len(logs) == 1 and len(uploads) == 1 and deleted == uploads


def test_new_photo_upload_answers_and_stores_the_same(app, sent, who, monkeypatch, caplog):
    seed, other = make_order(2), mixed_order(2, f2=(0, 1))
    part = who.part.id
    asks = [Ask(seed.id, part, photo=photo_file()), Ask(seed.id, part, photo=photo_file("견적.pdf")), Ask(seed.id, part, photo=dict),
            Ask(seed.id, part, photo=photo_file("측판.jpg")),    # 저장소가 준 자리가 이 주문 것이 아니라고 보는 이름
            Ask(seed.id, None, photo=photo_file()), Ask(seed.id, who.drawer.id, photo=photo_file()), Ask(other.id, part, photo=photo_file()),
            Ask(999999, part, photo=photo_file())]
    *_rest, uploads, _deleted, changed = _both(app, monkeypatch, caplog, sent, asks, [200, 400, 400, 400, 401, 403, 403, 404])
    assert changed and len(uploads) == 2
    sent.storage.fail_upload = True
    _answers, _told, _states, logs, *_rest, changed = _both(app, monkeypatch, caplog, sent, asks[:1], [400])
    assert not changed and len(logs) == 1
