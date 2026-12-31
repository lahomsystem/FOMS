"""마법사에 저장해 둔 시트 · 협력사 옵션 · 수정 요청 파일 올리기 · 자리 계산을 옛것과 새것에 똑같이 시키고 견준다."""

from __future__ import annotations

import copy
import io
import json
import random
from collections.abc import Callable
from dataclasses import asdict
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g, session

import foms.api.drawing.erp_orders_drawing as old
import foms.areas.drawing_handoff.routes.transfer as new_routes
import foms.areas.drawing_handoff.service.transfer as new
import foms.areas.drawing_handoff.service.transfer_plan as new_plan
import foms.services.orders.drawing_transfer_plan as old_plan
from db import db_session
from models import User
from tests.areas.drawing_confirm.revision_sides import row, steps
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer, upload  # noqa: F401 — 준비물
from tests.security.partner_fixtures import world  # noqa: F401 — 협력사 준비물
from tests.security.test_partner_item_options import _item, priced  # noqa: F401 — 단가표 준비물
from tests.security.test_partner_option_review import _partner_order
from tests.support.drawing_fix_transfer_seed import key, patch, sd_of, seed_pending

FILES = "foms.api.drawing.erp_orders_drawing.get_storage", "foms.areas.drawing_handoff.routes.transfer.get_storage"


def _wizard(order_id: int, *pending: str, blank: tuple[str, ...] = (), versions: int = 0) -> None:
    """임시본을 넣고, ``blank`` 시트에서 그림을 지우고, 지난 판 줄을 채운다."""
    seed_pending(order_id, *pending)
    wizard = copy.deepcopy(sd_of(order_id)["drawing_wizard"])
    for sheet in wizard["sheets"]:
        if sheet["id"] in blank:
            sheet["objects"] = []
    if versions:
        folder = f"orders/{order_id}/drawing_wizard/versions"
        wizard["versions"] = [{"v": n, "sheet_id": "s0", "key": f"{folder}/v{n}_s0.json"} for n in range(1, versions + 1)]
    patch(order_id, drawing_wizard=wizard)


@pytest.mark.parametrize("picked", [["s0"], ["s0", "s1"], ["s1", "없는 시트"], ["없는 시트"], ["", None, "s0"], [7]])
@pytest.mark.parametrize("blank", [(), ("s0",), ("s0", "s1")])
@pytest.mark.parametrize("with_file", [False, True])
def test_saved_sheets(transfer: Any, crew: Any, picked: list[Any], blank: tuple[str, ...], with_file: bool) -> None:
    oid = drawn_order(None, crew.drawer)
    _wizard(oid, "s0", "s1", blank=blank, versions=40)
    body = {"pending_sheet_ids": picked, "files": [upload(oid, "a")] if with_file else None, "note": "저장본"}
    seen = transfer.send(crew.drawer, oid, body)
    if picked == ["s0"] and not blank:
        assert steps(seen, "올림") and "s0" not in row(seen, oid)["drawing_wizard"]["pending"]
        names = [step if isinstance(step, str) else step[0] for step in seen["trace"]]
        if "지움" in names:
            assert names.index("commit") < names.index("지움")


def test_saved_sheets_are_kept_when_refused(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    _wizard(oid, "s0", versions=40)
    seen = transfer.send(crew.sales, oid, {"pending_sheet_ids": ["s0"]})
    assert seen["answer"][0][0] == 403 and not steps(seen, "지움", "올림")


@pytest.mark.parametrize("headers", [{}, {"If-Match": '"999"'}, {"Idempotency-Key": "a" * 40}])
@pytest.mark.parametrize("name", ["drawer", "sales"])
def test_after_service_order(transfer: Any, crew: Any, headers: dict[str, str], name: str) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage="COMPLETED")
    _wizard(oid, "s0", "s1")
    body = {"pending_sheet_ids": ["s0"], "note": "AS 도면"}
    seen = transfer.send(getattr(crew, name), oid, body, body, headers=headers)
    assert [f["key"] for f in row(seen, oid)["drawing_current_files"]] == [key(oid, "s0"), key(oid, "s1")]


@pytest.mark.parametrize("change", ["없음", "까닭 없음", "까닭 있음", "없는 제품", "저장본과 함께"])
def test_partner_options(app: Any, priced: Any, transfer: Any, crew: Any, change: str) -> None:
    oid, uids = _partner_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])], crew.drawer.id)
    entry = {"lines": [{"key": "r4", "qty": 2}], **({} if change == "까닭 없음" else {"reason": "통이 좁음"})}
    options = None if change == "없음" else {"없는 제품" if change == "없는 제품" else uids[0]: entry}
    body = {"files": [upload(oid, "a")], "partner_options": options, "note": "옵션"}
    if change == "저장본과 함께":
        patch(oid, drawing_wizard={"v": 1, "sheets": [{"id": "s0", "name": "시트", "objects": [{"id": "o"}]}], "pending": {}})
        seed_pending(oid, "s0")
        body["pending_sheet_ids"] = ["s0"]
    seen = transfer.send(crew.drawer, oid, body)
    assert seen["answer"][0][0] == (400 if change in ("까닭 없음", "없는 제품") else 200), seen["answer"]


def _view(transfer: Any, name: str, who: Any, order_id: int, make: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """두 view 를 한 번씩 부른다. 파일은 한 번 읽으면 닳아서 ``make`` 로 쪽마다 새로 만든다."""
    def run(module: Any) -> list[Any]:
        """로그인한 사람으로 view 를 부른다."""
        with transfer.app.test_request_context("/", method="POST", **make()):
            if who:
                session["user_id"], g.current_user = who.id, db_session.get(User, who.id)
            answer = transfer.app.make_response(getattr(module, name)(order_id))
            return [answer.status_code, answer.get_json(silent=True), answer.headers.get("Location")]

    return transfer.compare(lambda: run(old), lambda: run(new_routes))


@pytest.mark.parametrize("filename", ["사진.png", "영상.mp4", "도면.pdf", "", None])
@pytest.mark.parametrize("answer", [None, {"success": False}, {"success": True}])
def test_uploading_reference_file(transfer: Any, crew: Any, filename: str | None, answer: Any) -> None:
    transfer.upload_answer = answer
    oid = drawn_order("CONFIRMED", crew.drawer)
    for number in (oid, oid + 77):
        seen = _view(transfer, "api_drawing_gateway_upload", crew.sales, number,
                     lambda: {"data": {} if filename is None else {"file": (io.BytesIO(b"abc"), filename)}})
    if filename:
        assert seen["answer"][0] == 404


@pytest.mark.parametrize("found", ["정상", "없는 파일", "남의 주문", "이름 없음", "열쇠 없음", "없는 주문", "빈 본문", "깨진 본문"])
def test_file_uploaded_by_browser(transfer: Any, crew: Any, found: str) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer)
    number = oid + 77 if found == "없는 주문" else oid
    place = f"orders/{number + (found == '남의 주문')}/drawing_gateway/revisions/a.png"
    transfer.stored = set() if found == "없는 파일" else {place}
    body = {"key": None if found == "열쇠 없음" else place, "filename": "" if found == "이름 없음" else "a.png"}
    send = {"json": None if found == "빈 본문" else body} if found != "깨진 본문" else {"data": "{", "content_type": "application/json"}
    seen = _view(transfer, "api_drawing_gateway_complete", crew.sales, number, lambda: send)
    want = {"정상": 200, "없는 파일": 404, "없는 주문": 404}.get(found, 400)
    assert seen["answer"][0] == want
    assert len(seen["tables"]["security_logs"]) == (1 if want == 200 else 0)


@pytest.mark.parametrize("name", ["api_drawing_gateway_upload", "api_drawing_gateway_complete"])
@pytest.mark.parametrize("who", ["viewer", None, "sales"])
def test_storage_breaks_or_no_right(transfer: Any, crew: Any, name: str, who: str | None) -> None:
    """옛 올리기 주소는 넘어진 까닭을 적지 않았다. 새 주소가 적는 한 줄만 따로 받아 두고 나머지를 견준다."""
    oid = drawn_order("CONFIRMED", crew.drawer)

    def crash() -> None:
        raise OSError("저장소에 닿지 못함")

    for target in FILES:
        transfer.patch.setattr(target, crash)
    told: list[str] = []
    transfer.patch.setattr(new_routes, "logger", SimpleNamespace(warning=lambda text, **_more: told.append(text)))
    body = {"key": f"orders/{oid}/drawing_gateway/revisions/a.png", "filename": "a.png"}
    seen = _view(transfer, name, who and getattr(crew, who), oid,
          lambda: {"json": body} if name.endswith("complete") else {"data": {"file": (io.BytesIO(b"a"), "a.png")}})
    assert told == (["도면 파일 올리기 실패"] if name.endswith("upload") and seen["answer"][0] == 500 else [])


def _random_case(pick: random.Random) -> tuple[list[Any], dict[str, Any]]:
    """아무 도면 목록과 고른 값들. 시트가 겹치거나 신원이 없는 파일도 섞고, 열쇠의 글자 차례는 도면 차례와 다르다."""
    def files(head: str, most: int) -> list[dict[str, Any]]:
        out = []
        for n in pick.sample(range(most), pick.randint(0, most)):
            sheet = pick.choice([None, "s0", "s1", "s2", ""])
            out.append({"key": f"{head}{n}", "filename": f"{head}{n}.png", **({} if sheet is None else {"sheet_id": sheet})})
        return out

    was, now = files("o", 4), files("n", 3)
    keys = [f["key"] for f in was] + ["없음", "NEW"]
    document = {"drawing_wizard": {"sheets": [{"id": s, "name": s} for s in pick.sample(["s0", "s1", "s2"], pick.randint(0, 3))]}}
    picks = pick.choice([None, {}, {f["key"]: pick.choice(keys) for f in now}])
    return [was, now, document], {
        "drawing_status": pick.choice(["PENDING", "TRANSFERRED", "RETURNED", "CONFIRMED"]), "hotfix": pick.random() < .5,
        "mode": pick.choice(["", "append", "APPEND", "REPLACE", "REPLACE_ALL", None]),
        "replace_target_keys": pick.sample(keys, pick.randint(0, 2)) if pick.random() < .4 else [],
        "is_retransfer": pick.random() < .3, "picks": picks}


def _planned(module: Any, args: list[Any], options: dict[str, Any]) -> tuple[Any, str]:
    """계산한 자리와, 계산하면서 넘긴 값을 바꾸지 않았는지 볼 글."""
    args, options = copy.deepcopy(args), copy.deepcopy(options)
    plan = module.plan_transfer_files(*args, **options)
    return plan, json.dumps([asdict(plan), args, options], ensure_ascii=False)


def _old_mode(plan: Any, old_count: int, picked: bool) -> str:
    """옛 함수 한가운데 있던 셈. 따로 부를 수 없어 그대로 옮겨 적었다."""
    mode, targets, sheets_changed = plan.mode, plan.replace_target_keys, plan.sheet_replaced_numbers
    if picked and mode != "REPLACE_ALL":
        return "REPLACE" if plan.replaced_numbers else "APPEND"
    appending = (mode or "APPEND").upper() == "APPEND"
    if (plan.is_retransfer and not plan.other_sheet_only and not targets and appending and old_count <= 1) or (
            sheets_changed and appending):
        return "REPLACE"
    return mode if mode else ("REPLACE" if targets or sheets_changed else "APPEND")


def test_places_of_random_transfers() -> None:
    pick = random.Random(19)
    errors = set()
    for _ in range(4000):
        case = _random_case(pick)
        plan, got = _planned(new_plan, *case)
        assert got == _planned(old_plan, *case)[1], case
        errors.add(plan.error)
        for count in (len(case[0][0]), pick.randint(0, 2)):
            for picked in (False, True):
                assert new.shown_mode(plan, count, picked=picked) == _old_mode(plan, count, picked), (plan, count, picked)
    assert len(errors) == 6  # 거절 다섯 가지와 거절 없음이 모두 나왔다


@pytest.mark.parametrize("body", ["null", "{}", "[]", "{"])
def test_sending_an_empty_body(transfer: Any, crew: Any, body: str) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    seen = _view(transfer, "api_order_transfer_drawing", crew.drawer, oid, lambda: {"data": body, "content_type": "application/json"})
    assert seen["answer"][0] == (500 if body == "{" else 200), seen["answer"]
