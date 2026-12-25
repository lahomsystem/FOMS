"""AS 기사 목록 · 상세 · 휴대폰 첫 화면을 옛 코드와 새 코드로 열면 자료와 화면 글이 같다."""
from __future__ import annotations

import importlib
import re
from collections.abc import Callable
from typing import Any

import pytest
from flask import g

from db import db_session
from foms.services.common import erp_navigation_contract as enc
from models import OrderAttachment, User
from tests.areas._as_installer_support import BOARD, DETAIL, VERDICT, Scene, codes, day, twice

OLD_PAGE, NEW_PAGE = "foms.web.cs.as_installer_page", "foms.areas.as_installer.routes.page"
_CSRF = re.compile(r'(name="csrf[-_]token" (?:content|value)=")[^"]+')
_FILE_TAG = re.compile(r"""<link rel="stylesheet" href="(?P<style>[^"]+)">|<script[^>]* src="(?P<script>[^"]+)"[^>]*></script>""")
#: 본문 글이나 그린 때에 따라 달라지는 머리글. 있는지만 본다.
_BY_BODY = {"Content-Length", "ETag", "Date"}
#: 묶음 안으로 옮긴 옛 파일 → 묶음.
_BUNDLED = {
    "css/components/foms-as-installer.css": "dist/as-installer.css",
    **dict.fromkeys((f"js/cs/as-installer-{part}.js" for part in ("board", "detail", "verdict")), "dist/as-installer.js"),
}
Edit = Callable[[dict], Any]


def _many_orders(scene: Scene) -> None:
    """지역 · 방문일 · 기사 · 끝난 것이 섞인 AS 들."""
    scene.open_as(address="서울 강남구 역삼동 1", content="<b>[급함]</b>&nbsp;문짝이 처짐\n둘째 줄")
    scene.open_as(address="서울 강남구 역삼동 2", worker="김철수", content="가" * 40)
    scene.open_as(address="경기 성남시 분당구 정자동 3", visit=day(-3))
    scene.open_as(address="경기 성남시 분당구 정자동 4", visit="")
    scene.open_as(address="", visit=day(7))
    scene.open_as(address="부산 해운대구 우동 5", visit=day(-10), worker=None)
    handed = scene.open_as(address="부산 해운대구 우동 6")
    scene.change(handed, lambda sd: sd["shipment"].update(sales_delivery=True))
    scene.order(customer="이영희")  # AS 가 아닌 주문
    finished = scene.open_as(address="인천 연수구 송도동 7")
    scene.login("홍길동")
    assert scene.ask("POST", VERDICT.format(finished), json={"verdict": "resolved", "text": "고침"}) == 200
    scene.answers.clear()


@pytest.mark.parametrize("name", ["홍길동", "김철수", "이영희"])
def test_board(client, monkeypatch, name: str) -> None:
    """기사는 자기 것만, 사무실은 모두 본다. 주 · 보기 · 상태마다 줄과 건수가 같다."""
    def story(scene: Scene) -> None:
        _many_orders(scene)
        scene.login(name)
        for query in ({}, {"view": "region"}, {"view": "없는 보기"}, {"week": day(7)}, {"week": day(-7)},
                      {"week": "틀린 날"}, {"state": "done"}, {"state": "done", "week": day(-7)}, {"state": "없는 상태"}):
            scene.ask("GET", BOARD, query_string=query)

    result = twice(client, monkeypatch, story)
    assert set(codes(result)) == {200}
    first = result["답"][0][3]["data"]
    seen = {"홍길동": (3, 1), "김철수": (1, 0), "이영희": (5, 2)}[name]
    assert (len(first["rows"]), first["overdue_count"]) == seen
    assert len(result["답"][6][3]["data"]["rows"]) == (0 if name == "김철수" else 1)


def test_board_is_closed(client, monkeypatch) -> None:
    """로그인하지 않았거나 걸린 AS 가 없는 시공 기사는 목록을 못 본다."""
    def story(scene: Scene) -> None:
        scene.open_as()
        with client.session_transaction() as sess:
            sess.clear()
        scene.ask("GET", BOARD)
        scene.login("김철수")
        scene.ask("GET", BOARD)

    assert codes(twice(client, monkeypatch, story))[1] in (302, 403)


def _attach(oid: int, name: str, category: str = "as", **columns: Any) -> None:
    db_session.add(OrderAttachment(**{"order_id": oid, "filename": name, "category": category, "file_type": "image",
                                      "file_size": 1, "storage_key": f"orders/{oid}/{name}", **columns}))
    db_session.commit()


def _full_order(scene: Scene) -> int:
    """미결 뒤 2회차이고 사진 · 도면 · 지난 기록이 모두 있는 AS."""
    oid = scene.open_as(visit=day(-1), content="문짝이 처짐 <script>x</script>")
    scene.login("홍길동")
    assert scene.ask("POST", VERDICT.format(oid), json={"verdict": "unresolved", "text": "부품이 없음"}) == 200
    logs: list[dict] = []
    drawing = {"key": f"orders/{oid}/plan.png", "filename": "plan.png"}

    def edit(sd: dict) -> None:
        logs.extend(sd["shipment"]["as_log"])
        sd["shipment"]["as_billing"] = {"type": "paid"}
        sd["schedule"]["as_visit"] = {"date": day(1), "time": "", "availability": {"time": "pm"}}
        sd["drawing_current_files"] = [drawing, {"key": f"orders/{oid}/memo.txt", "filename": "memo.txt"}]
        sd["as_drawing"] = {"rounds": [
            {"round_id": "a", "status": "CONFIRMED", "confirmed_at": "2026-11-20T01:00:00", "files": [drawing],
             "memo": "옆판을 다시 그려 주세요", "opened_by_name": "이영희", "opened_at": "2026-11-19T01:00:00"},
            {"round_id": "b", "status": "CANCELLED", "files": [drawing]}]}
        sd["as_lifecycle"]["cycles"].insert(0, {"cycle_id": "past", "status": "COMPLETED"})

    scene.change(oid, edit)
    decided = next(entry for entry in logs if entry["type"] == "verdict")
    _attach(oid, "photo.jpg")
    _attach(oid, "after.jpg", as_log_id=decided["id"], sort_order=2)
    _attach(oid, "clip.mp4", as_log_id=decided["id"], sort_order=1, file_type="video")
    _attach(oid, "office.png", as_kind="drawing", thumbnail_key=f"orders/{oid}/office_thumb.png")
    _attach(oid, "built.jpg", "construction")
    _attach(oid, "built.pdf", "construction", file_type="file")
    _attach(oid, "measure.jpg", "measurement")
    return oid


def test_full_detail(client, monkeypatch) -> None:
    def story(scene: Scene) -> None:
        oid = _full_order(scene)
        for name in ("홍길동", "이영희"):
            scene.login(name)
            scene.ask("GET", DETAIL.format(oid))

    result = twice(client, monkeypatch, story)
    assert codes(result) == [200, 200, 200]
    page = result["답"][1][3]
    for word in ("2회차 AS", "clip.mp4", "office.png", "plan.png", "built.jpg", "옆판을 다시 그려 주세요", "유상", "부품이 없음", "오후"):
        assert word in page, word
    assert "measure.jpg" not in page and "<script>x" not in page


@pytest.mark.parametrize("visit, edit", [
    ("", None),
    (day(-2), None),
    (day(3), lambda sd: sd["shipment"].update(sales_delivery=True, as_billing={"type": "undecided"})),
    (day(), lambda sd: sd["shipment"].update(as_log=None, as_content=None, construction_workers=None)),
    (day(), lambda sd: sd.pop("as_lifecycle")),
    (day(), lambda sd: sd.update(schedule=None, parties=None, site=None)),
])
def test_detail_with_missing_parts(client, monkeypatch, visit: str, edit: Edit | None) -> None:
    """날짜 미정 · 지난 방문일 · 빈 칸이 많은 옛 주문도 똑같이 그린다."""
    def story(scene: Scene) -> None:
        oid = scene.open_as(visit=visit)
        if edit:
            scene.change(oid, edit)
        for name in ("이영희", "홍길동"):
            scene.login(name)
            scene.ask("GET", DETAIL.format(oid))
            scene.ask("GET", BOARD)

    assert codes(twice(client, monkeypatch, story))[:2] == [200, 200]


def test_detail_warns_when_the_linked_schedule_moved(client, monkeypatch) -> None:
    """맞춰 둔 출고 날짜가 바뀌면 그 말이 상세에 나온다."""
    def story(scene: Scene) -> None:
        base = scene.order(sd={"schedule": {"construction": {"date": day(4)}}}, scheduled_date=day(4))
        oid = scene.open_as(visit=day(2))
        link = {"ref_order_id": base, "ref_kind": "construction", "ref_date": day(2)}
        scene.change(oid, lambda sd: sd["schedule"]["as_visit"].update(schedule_link=link))
        scene.ask("GET", DETAIL.format(oid))

    assert "출고 일정에는" in twice(client, monkeypatch, story)["답"][0][3]


def test_who_may_open_the_detail(client, monkeypatch) -> None:
    """일반 기사는 자기 AS 만 연다. 없는 주문과 AS 가 아닌 주문은 404 다."""
    def story(scene: Scene) -> None:
        others = scene.open_as()
        mine = scene.open_as(worker="김철수")
        plain = scene.order()
        for name in ("김철수", "홍길동", "이영희"):
            scene.login(name)
            for oid in (mine, others, plain, 9999):
                scene.ask("GET", DETAIL.format(oid))

    assert codes(twice(client, monkeypatch, story)) == [200, 403, 404, 404, *[200, 200, 404, 404] * 2]


def _phone_page(scene: Scene, page: Any, name: str, query: str = "", cookie: str = "") -> tuple[int, str, dict] | None:
    """``/erp/as`` 맨 앞에서 부르는 함수를 그 사람으로 바로 부른 답. 요청마다 바뀌는 확인 값은 가린다."""
    headers = {"Cookie": cookie, enc.ERP_SHELL_REQUEST_HEADER: enc.ERP_SHELL_REQUEST_HEADER_ACTIVE}
    with scene.client.application.test_request_context(f"/erp/as{query}", headers=headers):
        g.current_user = db_session.get(User, scene.ids[name])
        response = page.installer_phone_response()
        if response is None:
            return None
        html = _CSRF.sub(r"\1<확인 값>", response.get_data(as_text=True))
        return response.status_code, html, dict(response.headers)


def _with_bundle_names(page: tuple[int, str, dict] | None) -> tuple[int, list[str], dict] | None:
    """옮긴 파일을 싣는 줄은 묶음 이름만 남긴다. 이어진 같은 이름은 하나로 센다. 나머지 줄은 그대로 둔다."""
    if page is None:
        return None
    status, html, headers = page
    lines: list[str] = []
    for line in html.splitlines():
        tag = _FILE_TAG.fullmatch(line.strip())
        name = re.sub(r"^/static/|\?.*$", "", tag["style"] or tag["script"]) if tag else ""
        kept = _BUNDLED.get(name, name if name in _BUNDLED.values() else line)
        if kept == line or lines[-1:] != [kept]:
            lines.append(kept)
    return status, lines, {key: "있음" if key in _BY_BODY else value for key, value in headers.items()}


def test_phone_first_page(client, monkeypatch) -> None:
    """AS 담당 기사의 휴대폰 첫 화면. 사무실과 넓은 화면은 None 이라 사무실 화면을 그린다."""
    pages = [importlib.import_module(name) for name in (OLD_PAGE, NEW_PAGE)]
    for page in pages:
        monkeypatch.setattr(page, "resolve_shell_variant_cached", lambda _uid: "v2")
        monkeypatch.setattr(page, "is_mobile_v2_shell", lambda variant: variant == "v2")
    scene = Scene(client)
    _many_orders(scene)
    seen = []
    for case in (("홍길동",), ("홍길동", f"?{enc.ERP_SHELL_FRAGMENT_QUERY_PARAM}={enc.VIEW_FRAGMENT}"), ("홍길동", "", "foms_vw=wide"),
                 ("김철수", "", "foms_vw=wide"), ("이영희",)):
        old, new = (_with_bundle_names(_phone_page(scene, page, *case)) for page in pages)
        assert old == new, case
        seen.append("없음" if old is None else "전체" if "<!DOCTYPE" in "".join(old[1]) else "조각")
    assert seen == ["전체", "조각", "없음", "전체", "없음"]


@pytest.mark.parametrize("method, url, place", [
    ("GET", BOARD, "routes.board:build_installer_board"),
    ("GET", DETAIL, "routes.page:find_as_order"),
    ("POST", VERDICT, "routes.verdict:parse_body"),
    ("POST", "/api/orders/{}/as/installer-done", "routes.done:load_order"),
    ("PATCH", "/api/orders/{}/as/installer-done", "routes.done:load_order"),
    ("POST", "/api/orders/{}/as/installer-done/cancel", "routes.done:load_order"),
])
@pytest.mark.parametrize("switch, count", [("", 0), ("as_installer", 1)])
def test_switch_picks_the_new_code(client, monkeypatch, method: str, url: str, place: str, switch: str, count: int) -> None:
    """스위치를 켤 때만 새 코드가 답한다."""
    scene = Scene(client)
    oid = scene.open_as()
    scene.login("홍길동")
    where, name = place.split(":")
    module = importlib.import_module(f"foms.areas.as_installer.{where}")
    real, used = getattr(module, name), []

    def spy(*args: Any, **kwargs: Any) -> Any:
        used.append(name)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, spy)
    monkeypatch.setenv("FOMS_NEW_AREAS", switch)
    scene.ask(method, url.format(oid), **({} if method == "GET" else {"json": {}}))
    assert len(used) == count
