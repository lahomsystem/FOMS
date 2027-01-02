"""협력사 도면 승인 · 수정 요청 주소가 옛 코드와 새 코드에서 같게 답하고 같은 줄을 남기는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.api import partner as old_api
from foms.areas.partner_portal.routes import drawing as new_api
from foms.services.orders.revision import RevisionConflictError
from tests.areas.partner_portal.routes_kit import (
    boom,
    form_request,
    json_request,
    order_of,
    outside_for,
    status_of,
)
from tests.security.partner_fixtures import world  # noqa: F401

APPROVE = (old_api.approve_drawing, new_api.approve_drawing)
REVISE = (old_api.request_revision, new_api.request_revision)
ALERT = "apply_drawing_customer_confirmed_alert"


@pytest.mark.parametrize("broken", [False, True])
def test_approve_with_and_without_team_alert(app, world, broken):
    order_id = order_of(app, world, "confirm")
    outside = outside_for(app)
    if broken:
        for place in ("foms.services.notifications.drawing_customer_confirmed",
                      "foms.areas.drawing_confirm.service.customer_confirmed"):
            outside.twin.swap(f"{place}:{ALERT}", boom(RuntimeError("알림 칸 없음")))
    seen, _events = outside.same(APPROVE, order_id, request=json_request({}), user_id=world["partner_a"])
    assert status_of(seen) == 200


@pytest.mark.parametrize("error", [RevisionConflictError({1: 2})])
def test_approve_when_order_changed(app, world, error):
    order_id = order_of(app, world, "confirm")
    outside = outside_for(app)
    outside.twin.swap("foms.services.partners.drawing_confirm:approve_partner_drawing", boom(error))
    outside.twin.swap("foms.areas.partner_portal.service.drawing_confirm:approve_partner_drawing", boom(error))
    seen, _events = outside.same(APPROVE, order_id, request=json_request({}), user_id=world["partner_a"])
    assert status_of(seen) == 409


PHOTOS = {
    "too_many": ([("photos", f"{n}.jpg", b"x") for n in range(11)], 400),
    "heic": ([("photos", "a.heic", b"not a picture")], 400),
    "extension": ([("photos", "a.exe", b"x")], 400),
    "no_extension": ([("photos", "abc", b"x")], 400),
    "too_big": ([("photos", "a.jpg", b"x" * 20)], 400),
    "ok": ([("photos", "a.jpg", b"x")], 200),
    "none": ([], 200),
}


@pytest.mark.parametrize("case", sorted(PHOTOS))
def test_revision_photos(app, world, case):
    files, status = PHOTOS[case]
    order_id = order_of(app, world, "transferred")
    outside = outside_for(app)
    if case == "too_big":
        outside.twin.swap("foms.api.files.common:get_erp_media_max_size", lambda _name: 10)
    request = form_request([("note", "문짝 색을 바꿔 주세요")], files)
    seen, _events = outside.same(REVISE, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == status


def test_revision_when_upload_fails(app, world):
    order_id = order_of(app, world, "transferred")
    outside = outside_for(app)
    outside.storage.upload_answer = {"success": False}
    request = form_request([("note", "고쳐 주세요")], [("photos", "a.png", b"x")])
    seen, _events = outside.same(REVISE, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == 502


@pytest.mark.parametrize("who", ["partner_b", "partner_a"])
def test_revision_of_another_company_or_without_note(app, world, who):
    order_id = order_of(app, world, "transferred")
    outside = outside_for(app)
    seen, _events = outside.same(REVISE, order_id, request=form_request([("note", "")], []), user_id=world[who])
    assert status_of(seen) in (400, 404)


def test_revision_when_order_changed(app, world):
    order_id = order_of(app, world, "transferred")
    outside = outside_for(app)
    for place in ("foms.services.partners.revision", "foms.areas.partner_portal.service.revision"):
        outside.twin.swap(f"{place}:request_partner_revision", boom(RevisionConflictError({order_id: 2})))
    request = form_request([("note", "고쳐 주세요")], [])
    seen, _events = outside.same(REVISE, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == 409


def test_revision_success_tells_the_drawing_team(app, world):
    order_id = order_of(app, world, "transferred")
    outside = outside_for(app)
    request = form_request([("note", "손잡이 위치")], [("photos", "a.jpg", b"x")])
    seen, _events = outside.same(REVISE, order_id, request=request, user_id=world["partner_a"])
    said: Any = seen.queue
    assert status_of(seen) == 200 and said
