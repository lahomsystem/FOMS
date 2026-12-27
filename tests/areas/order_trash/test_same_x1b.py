"""PC 에서 지우고 되살리는 화면과 주문을 지우는 알맹이가 옛 코드와 같은지 본다. 같은 이야기를 두 벌로 돌려 견준다."""

from __future__ import annotations

import datetime
import inspect
from typing import Any

import pytest
from flask import Request, g, make_response, session

from db import db_session
from foms.areas.order_trash.routes import page as new_page
from foms.areas.order_trash.service import soft_delete as new_core
from foms.areas.order_trash.service import trash_rows as new_rows
from foms.areas.order_trash.service import web_delete as new_delete
from foms.core.area import one_job
from foms.services.common import dashboard_cache
from foms.services.notifications import production_change
from foms.services.orders import soft_delete as old_core
from foms.web.orders import trash as old_page
from models import OrderEvent, User
from tests.areas.order_trash import test_same_x1a as one

both, broken, GONE, MISSING = one.both, one.broken, one.GONE, one.MISSING
FIRST_ORDER, FIRST_USER = 1_170_001, 1_070_001
CACHE, APPLY, FINISH = ("invalidate_dashboard_caches_after_delete_transition", "apply_production_change_alert",
                        "finalize_production_change_alert")
WHY = {"reason_code": " other ", "reason_note": " 두 번 들어온 주문 "}
Shown = tuple[int, str | None, list[Any], Any]


def ready(desk: one.Desk) -> one.Desk:
    """이 시험이 쓰는 번호로 시작하고, 캐시 비우기와 이유 읽는 때를 적어 둔다."""
    desk.next_order, desk.next_user = FIRST_ORDER, FIRST_USER
    read_form = Request._load_form_data

    def noted(request: Request) -> None:
        desk.log.append("본문 읽음")
        read_form(request)

    desk.patch.setattr(Request, "_load_form_data", noted)
    desk.patch.setattr(dashboard_cache, CACHE, desk.emptied.append)
    return desk


def swap(desk: one.Desk, name: str, value: Any) -> None:
    """옛 코드와 새 코드에서 같은 이름을 부르는 자리를 바꿔 끼운다."""
    if name == CACHE:
        desk.patch.setattr(dashboard_cache, name, value)
    elif not desk.is_new:
        desk.patch.setattr(production_change if name in (APPLY, FINISH) else old_page, name, value)
    else:
        for place in (new_delete, new_rows, new_page):
            if hasattr(place, name):
                desk.patch.setattr(place, name, value)


def press(desk: one.Desk, view: str, *args: Any, user: int | None, url: str = "/", **sent: Any) -> Shown:
    """화면을 한 번 부르고 상태 번호 · 돌아갈 주소 · 알림 글 · 본문을 준다. 나간 SQL 과 커밋 자리도 적는다."""
    db_session.remove()
    found: list[dict[str, Any]] = []
    place = new_page if desk.is_new else old_page
    desk.patch.setattr(place, "render_template", lambda name, **values: found.append({"화면": name.replace("order_trash/", "orders/"), **values}) or "본문")
    with desk.app.test_request_context(url, method="GET" if view == "trash" else "POST", **sent), one_job():
        session["user_id"] = user
        g.current_user = db_session.get(User, user) if user else None
        with one._Watch(desk.log):
            response = make_response(inspect.unwrap(getattr(place, view))(*args))
        flashes = session.get("_flashes", [])
    desk.log.append(f"끝나고 남은 것 {one.plain(list(db_session.new) + list(db_session.dirty))}")
    db_session.rollback()  # 커밋하지 않은 것은 남지 않아야 한다
    body = [{**values, "orders": [vars(row) for row in values["orders"]]} for values in found]
    return response.status_code, response.headers.get("Location"), flashes, (body, response.headers.get("X-FOMS-GNAV-FRAGMENT"))


@pytest.mark.parametrize("stage", ["RECEIVED", "PRODUCTION"])
@pytest.mark.parametrize("form", [{}, WHY, {"reason_code": "made_up"}, {"reason_code": "other"}])
def test_delete_from_the_list(both: one.Both, stage: str, form: dict[str, str]) -> None:
    def story(desk: one.Desk) -> Any:
        ready(desk)
        user, order = desk.user(), desk.order(stage)
        desk.user("STAFF", "PRODUCTION", "이영희")
        url = "/?search=장&page=2&filter_phone=010&other=1"
        return [press(desk, "delete_order", number, user=user, url=url, data=form) for number in (order, order, MISSING)]

    answers, rows, emptied, logged = both(story)
    assert [flashes[0][0] for _, _, flashes, _ in answers] == ["success", "error", "error"]
    assert "page=2" in answers[0][1] and "other" not in answers[0][1] and "?" not in answers[1][1]
    assert emptied == ["order_delete"] and not logged and len(rows["security_logs"]) == 1
    assert ("두 번 들어온 주문" in rows["security_logs"][0]) == (form is WHY)
    assert ("notifications" in rows) == (stage == "PRODUCTION")


@pytest.mark.parametrize("name", [APPLY, FINISH, CACHE])
def test_side_work_fails_but_the_order_is_deleted(both: one.Both, name: str) -> None:
    def story(desk: one.Desk) -> Any:
        ready(desk)
        swap(desk, name, broken)
        return press(desk, "delete_order", desk.order("PRODUCTION"), user=desk.user(), data=WHY)

    (_, _, flashes, _), rows, _, logged = both(story)
    assert flashes[0][0] == "success" and "'deleted_at': None" not in rows["orders"][0]
    assert [line[:2] for line in logged] == [("foms.web.orders.trash", "WARNING")]


def test_finish_is_told_what_was_made(both: one.Both) -> None:
    def story(desk: one.Desk) -> Any:
        told: list[Any] = []
        ready(desk)
        swap(desk, FINISH, lambda _db, made, *, created_new: told.append((made and len(made), created_new)))
        user = desk.user()
        for stage in ("PRODUCTION", "RECEIVED"):
            press(desk, "delete_order", desk.order(stage), user=user)
        swap(desk, APPLY, broken)
        press(desk, "delete_order", desk.order("PRODUCTION"), user=user)
        return told

    told, *_ = both(story)
    assert told[0][0] and told[0][1] is True and told[2] == (None, False)


@pytest.mark.parametrize("name", ["soft_delete_order", "record_action_reason", "log_access", "get_user_by_id"])
def test_delete_crash_is_told(both: one.Both, name: str) -> None:
    def story(desk: one.Desk) -> Any:
        ready(desk)
        swap(desk, name, broken)
        return press(desk, "delete_order", desk.order("PRODUCTION"), user=desk.user(), url="/?page=3", data=WHY)

    (_, where, flashes, _), rows, emptied, logged = both(story)
    assert not one.was_there_before(logged[-1]) and "일부러 낸 실패" in logged[-1][3]
    assert flashes == [("error", "주문 삭제 중 오류가 발생했습니다: 일부러 낸 실패")] and "page=3" in str(where)
    assert ("'deleted_at': None" in rows["orders"][0]) == (name != "log_access") == (not emptied)


def test_delete_by_someone_unknown(both: one.Both) -> None:
    """로그인한 번호가 없거나, 번호는 있는데 그 사람을 못 찾을 때."""
    def story(desk: one.Desk) -> Any:
        ready(desk)
        nobody = press(desk, "delete_order", desk.order(), user=None)
        swap(desk, "get_user_by_id", lambda _number: None)
        return [nobody, press(desk, "delete_order", desk.order("PRODUCTION"), user=desk.user())]

    answers, rows, *_ = both(story)
    assert answers[1][2][0][0] == "success" and "담당자: Unknown user" in rows["security_logs"][-1]


def test_reason_is_handed_over_trimmed(both: one.Both) -> None:
    def story(desk: one.Desk) -> Any:
        told: list[Any] = []
        ready(desk)
        swap(desk, "record_action_reason", lambda _db, **more: told.append((more["code"], more["note"])) or ("other", ""))
        press(desk, "delete_order", desk.order(), user=desk.user(), data=WHY)
        return told

    told, *_ = both(story)
    assert told == [("other", "두 번 들어온 주문")]


@pytest.mark.parametrize("url", ["/trash", "/trash?search=이영희", "/trash?search=1200", "/trash?search=없는글",
                                 "/trash?view=nav-fragment", "/trash?search=010-1111"])
def test_trash_page(both: one.Both, url: str) -> None:
    item = {"standard": " 1200 ", "color": "회색", "handle": "", "misc": 3}

    def story(desk: one.Desk) -> Any:
        ready(desk)
        for day, columns in enumerate([
            {"customer_name": "이영희"}, {"phone": "010-1111-2222", "is_erp_order": False, "options": "{}"},
            {"structured_data": {"items": [item]}}, {"structured_data": {"items": item}, "options": "옛 옵션"},
            {"structured_data": {"items": ["글"]}, "options": "ERP Order"}, {"structured_data": '{"items": []}'},
            {"status": "DRAFT"}, {"structured_data": None, "options": "-"},
        ], start=1):
            desk.order(**{**columns, "deleted_at": f"2026-01-{day % 5 + 1:02d} 00:00:00"})
        desk.order(customer_name="이영희")
        return press(desk, "trash", user=desk.user(), url=url)

    (status, _, _, (screens, fragment)), *_ = both(story)
    count = {"이영희": 1, "1200": 2, "없는글": 0, "010-1111": 1}.get(url.partition("search=")[2], 8)
    assert status == 200 and len(screens[0]["orders"]) == count and fragment == ("1" if "fragment" in url else None)


def test_restore_chosen(both: one.Both) -> None:
    def story(desk: one.Desk) -> Any:
        ready(desk)
        user, draft = desk.user(), desk.order(status="DRAFT", **GONE)
        chosen = [desk.order(**GONE), desk.order(status="DELETED", original_status="MEASURE", **GONE),
                  desk.order(status="DELETED", **GONE), desk.order(), draft, MISSING]
        return [press(desk, "restore_orders", user=user, data={"selected_order": numbers})
                for numbers in ([], [draft], chosen, [MISSING], ["가나다"])]

    answers, rows, emptied, _ = both(story)
    assert [[kind for kind, _ in flashes] for _, _, flashes, _ in answers] == [
        ["warning"], ["warning"], ["success", "warning"], ["success"], ["error"]]
    assert "3개 주문" in answers[2][2][0][1] and emptied == ["order_restore"] * 3
    assert len(rows["security_logs"]) == 6 and sum("'deleted_at': None" in row for row in rows["orders"]) == 4


def test_restore_crash_is_undone(both: one.Both) -> None:
    def story(desk: one.Desk) -> Any:
        ready(desk)
        swap(desk, "restore_order", broken)
        chosen = [desk.order(status="DELETED", **GONE), desk.order(**GONE)]
        return press(desk, "restore_orders", user=desk.user(), data={"selected_order": chosen})

    (_, _, flashes, _), rows, emptied, logged = both(story)
    assert not one.was_there_before(logged[-1]) and "일부러 낸 실패" in logged[-1][3]
    assert flashes[0][0] == "error" and not emptied and "security_logs" not in rows
    assert not any("'deleted_at': None" in row for row in rows["orders"])


CORE_ASKS: list[tuple[str, dict[str, Any]]] = [
    ("restore_order", {}), ("soft_delete_order", {"expected_version": 9}),
    ("soft_delete_order", {"reason": "잘못 받음", "expected_version": 3, "idempotency_key": "열쇠"}),
    ("soft_delete_order", {"reason": "또 지움"}), ("restore_order", {"reason": "되살림", "expected_version": 3}),
    ("restore_order", {"reason": "되살림", "idempotency_key": "열쇠"}), ("restore_order", {}),
    ("soft_delete_order", {"reason": "다른 까닭", "idempotency_key": "열쇠"}), ("soft_delete_order", {}),
    ("restore_order", {"now": datetime.datetime(2026, 3, 4, 5, 6, 7)}), ("restore_order", {"order_id": MISSING}),
    ("soft_delete_order", {"order_id": MISSING}), ("soft_delete_order", {"now": datetime.datetime(2026, 3, 4, 5, 6, 7)}),
]


def test_core_there_and_back(both: one.Both) -> None:
    """지우고 되살리기를 거듭한다. 판 번호가 다르거나 없는 주문이면 같은 예외가 나야 한다."""
    exact: list[Any] = []

    def story(desk: one.Desk) -> Any:
        core = new_core if desk.is_new else old_core
        ready(desk)
        order, user, found = desk.order("PRODUCTION", mutation_version=3), desk.user(), []
        with one._Watch(desk.log):
            for name, more in CORE_ASKS:
                try:
                    done = getattr(core, name)(db_session, **{"order_id": order, "actor_user_id": user, **more})
                    found.append(repr(done))
                    assert desk.log[-1] != "커밋"
                    db_session.commit()
                except Exception as exc:
                    found.append((type(exc).__name__, str(exc)))
                    db_session.rollback()
        times = db_session.query(OrderEvent.created_at).order_by(OrderEvent.id).all()
        exact.append((db_session.get(one.Order, order).deleted_at, [str(at) for (at,) in times][-2:]))
        return found

    found, rows, *_ = both(story)
    assert exact == [("2026-03-04 05:06:07", ["2026-03-04 05:06:07"] * 2)] * 2 and len(rows["order_events"]) == 5
    assert found[0] == found[3] == found[6] == "None" and found[1][0] == found[4][0] == "RevisionConflictError"
    assert found[10] == found[11] == ("OrderNotFoundError", f"order not found: {MISSING}")


def test_core_closes_open_remakes(both: one.Both) -> None:
    """지울 때만 재시공 건을 닫는다. 넘기는 사람과 때도 같아야 한다."""
    def story(desk: one.Desk) -> Any:
        core, told, when = new_core if desk.is_new else old_core, [], datetime.datetime(2026, 3, 4)
        desk.patch.setattr(core, "close_remake_on_order_cancel",
                           lambda order, **more: told.append((order.id, more["actor_user_id"], str(more["now"].date()))))
        order = ready(desk).order(structured_data=None)
        for name in ("soft_delete_order", "restore_order"):
            getattr(core, name)(db_session, order_id=order, actor_user_id=7, now=when)
            db_session.commit()
        return told

    told, *_ = both(story)
    assert told == [(FIRST_ORDER, 7, "2026-03-04")]


def test_words_for_the_screen() -> None:
    """지운 때와 까닭을 화면 글로 바꾼 것이 같다."""
    class Paper:
        def __init__(self, **values: Any) -> None:
            self.status, self.deleted_at, self.structured_data = "RECEIVED", None, None
            self.__dict__.update(values)

    stamp, note = "2026-01-02 03:04:05", {"delete": {"deleted_at": "2026-05-06 07:08:09", "reason": " 두 번 받음 "}}
    papers = [None, Paper(), Paper(structured_data=note), Paper(deleted_at=stamp), Paper(status="DELETED"),
              Paper(deleted_at=stamp, structured_data=note), Paper(status="DELETED", structured_data=note),
              Paper(deleted_at=stamp, structured_data={"delete": "글"})]
    assert [new_core.read_order_trash(p) for p in papers] == [old_core.read_order_trash(p) for p in papers]
    assert new_core.read_order_trash(papers[6])["trashed_note"] == "두 번 받음"
