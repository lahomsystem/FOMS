"""재단 '기본'과 작업이 한 장에 같이 있는 규칙(사장님 2026-12-23) — ``POST /api/production/part-marks``.

기본 도면에도 재단할 조립장 · 커스텀장이 있어, 한 사람이 [기본]을 누른 장에 다른 사람이 [재단 같이 작업]을 누르고, 거꾸로 작업 중인
장에 [기본]도 누른다. 되돌리면 실패: 기본인 장 같이 작업을 409 로 거절 · 작업 취소가 기본까지 지움 · 조립 '조립 없음'에도 허용 ·
검수 완료 장을 다시 미완료로 돌림. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from tests.support.production_part_claim_seed import finish, login, make_order, make_user, mark, row


def _state(oid: int, key: str, part: str = "cut") -> tuple:
    r = row(oid, key, part)
    return r.state, r.basic_by_name, [m["name"] for m in (r.holders or [])]


def _basic_then_join(client):
    order = make_order(1)
    lee, kim = make_user("이시영", part="cut"), make_user("김재단", part="cut")
    login(client, lee)
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    login(client, kim)
    res = mark(client, order, 0, "cut", "join", "basic")
    assert res.status_code == 200, res.get_json()
    return order, lee, kim


def test_join_on_basic_keeps_basic_and_release_returns_to_basic(client):
    order, _, _ = _basic_then_join(client)
    assert _state(order.id, order.keys[0]) == ("NEED", "이시영", ["김재단"])
    assert mark(client, order, 0, "cut", "release", "need").status_code == 200
    saved = row(order.id, order.keys[0], "cut")
    assert (saved.state, saved.done_by_name) == ("BASIC", "이시영")  # 끝낸 사람은 취소한 사람이 아니라 기본 누른 사람


def test_done_keeps_basic_name(client):
    order, _, _ = _basic_then_join(client)
    assert mark(client, order, 0, "cut", "done", "need").status_code == 200
    assert _state(order.id, order.keys[0]) == ("DONE", "이시영", ["김재단"])


def test_basic_on_working_sheet_keeps_worker_and_second_basic_is_refused(client):
    order = make_order(1)
    lee, kim, choi = (make_user(n, part="cut") for n in ("이시영", "김재단", "최재단"))
    login(client, kim)
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    login(client, lee)
    assert mark(client, order, 0, "cut", "basic", "need").status_code == 200
    assert _state(order.id, order.keys[0]) == ("NEED", "이시영", ["김재단"])
    login(client, choi)
    late = mark(client, order, 0, "cut", "basic", "need")
    assert late.status_code == 409 and "이시영이 먼저 기본으로 했어요" in str(late.get_json())


def test_basic_undo_still_clears_when_nobody_works(client):
    order = make_order(1)
    login(client, make_user("이시영", part="cut"))
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    assert mark(client, order, 0, "cut", "undo", "basic").status_code == 200
    saved = row(order.id, order.keys[0], "cut")
    assert saved is None or (saved.state, saved.basic_by_name) == ("NONE", None)


def test_assemble_none_does_not_mix_with_work(client):
    order = make_order(1)
    lee, kim = make_user("이조립", part="assemble"), make_user("김조립", part="assemble")
    login(client, lee)
    assert mark(client, order, 0, "assemble", "basic", "none").status_code == 200
    login(client, kim)
    assert mark(client, order, 0, "assemble", "join", "basic").status_code in (400, 409)
    assert _state(order.id, order.keys[0], "assemble")[0] == "BASIC"


def test_join_is_refused_after_inspect_done(client):
    order = make_order(1)
    login(client, make_user("이시영", part="cut"))
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200
    login(client, make_user("박반장", lead=True))
    for part in ("assemble", "inspect"):  # 엣지는 보기만
        res = finish(client, order, 0, part)
        assert res.status_code == 200, (part, res.get_json())
    login(client, make_user("김재단", part="cut"))
    res = mark(client, order, 0, "cut", "join", "basic")
    assert res.status_code == 409 and "검수" in str(res.get_json())
    assert _state(order.id, order.keys[0])[0] == "BASIC"
