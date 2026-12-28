"""주문 만들기 · 붙이기 · 되돌리기 · 추가 결제 기록 · 집 요약 · 거부 글 틀이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink, Order, SystemSetting, User
from tests.areas.naver.samples import EXPECTED, data, link, order, runner, snapshot
from tests.areas.naver.shop import PHONES, Calls, all_of, fill
from tests.support.naver_twin import DB, pair

PROMOTION = "promotion:"
TEMPLATES = "reject_templates:"
COUPONS = [
    {"couponDiscountAmount": 5000, "naverBurdenRatio": 0, "couponClassCode": "A"},
    {"couponDiscountAmount": 3000, "naverBurdenRatio": 100},
    {"couponDiscountAmount": 2000}, "깨진 쿠폰", {"couponDiscountAmount": None, "naverBurdenRatio": 30},
]


@pytest.fixture
def people(app) -> tuple[int, int]:
    """만든 사람과 처음 담당할 계정."""
    actor = User(username="bogi", password="x", name="보기직원", role="ADMIN")
    owner = User(username="damdang", password="x", name="보기담당", role="STAFF", team="SALES", is_active=True)
    db_session.add_all([actor, owner])
    db_session.commit()
    return actor.id, owner.id


def _priced(raw: dict[str, Any], amount: Any = 890000, **more: Any) -> dict[str, Any]:
    """주문으로 옮길 수 있게 칸을 채운 원본."""
    made = copy.deepcopy(raw)
    made["order"].update(orderDate="2026-09-14T10:00:00.000+09:00", paymentDate="2026-09-14T10:05:00.000+09:00")
    made["productOrder"].update(quantity=2, productOption="색상: 화이트 / 폭: 2400",
                                sellerProductCode="BOGI-2400", totalPaymentAmount=amount, **more)
    return made


def _house(order_no: str, amounts: list[Any], state: str | None = None, *, owner: Order | None = None,
           relation: str = "NEW", status: str | None = None, phone: str = PHONES[0]) -> list[ExternalOrderLink]:
    """한 집의 상품주문을 금액마다 하나씩 심는다."""
    rows = []
    for item, amount in enumerate(amounts):
        row = link(owner, order_no, item, state, relation=relation, phone=phone, mirror=False)
        row.raw_snapshot = _priced(row.raw_snapshot, amount)
        if status:
            row.sync_status = status
        rows.append(row)
    db_session.commit()
    return rows


# ── 요약 ─────────────────────────────────────────────────────────────────────

def _raws() -> list[Any]:
    raws: list[Any] = [None, "글자", [], {}, {"order": {}}, {"productOrder": None}, {"productOrder": "깨짐"},
                       {"order": "깨짐", "productOrder": {"productOrderId": "1"}}, {"productOrder": {"productOrderId": 3}},
                       {"productOrder": {"quantity": "2", "totalPaymentAmount": "7"}}, {"낯선": 1}]
    for state, kind in [(None, "CANCEL"), ("CANCEL_REQUEST", "CANCEL"), ("CANCEL_DONE", "CANCEL"),
                        ("RETURN_REJECT", "RETURN"), ("RETURN_DONE", "RETURN"), ("EXCHANGE_REQUEST", "EXCHANGE")]:
        raws.append(_priced(snapshot(state, "S1", "I1", kind=kind), appliedCoupons=COUPONS, placeOrderStatus="OK",
                            shippingDueDate="2026-09-20T23:59:59.0+09:00"))
        raws.append(_priced(snapshot(state, "S1", "I1", kind=kind), None, appliedCoupons="깨짐", productName=None,
                            placeOrderStatus="NOT_YET", shippingAddress=None))
    raws.append(_priced(snapshot(None, "S", "I"), appliedCoupons=[{"couponDiscountAmount": "숫자 아님"}]))
    raws.append(_priced(snapshot(None, "S", "I"), productOrderId="", appliedCoupons=COUPONS))
    raws.append({"order": [1], "productOrder": {"productOrderId": "9", "appliedCoupons": COUPONS}})
    return raws


@pytest.mark.parametrize("name", ["summarize_snapshot", "_coupon_facts"])
def test_원본_요약이_같다(app, name) -> None:
    old, new = pair(PROMOTION + name)
    answers = []
    for raw in _raws():
        got = []
        for function in (old, new):
            try:
                got.append(function(copy.deepcopy(raw)))
            except Exception as error:  # noqa: BLE001 — 어떤 오류든 두 쪽이 같은지 견준다
                got.append([type(error).__name__, str(error)])
        assert got[0] == got[1]
        assert not isinstance(got[1], dict) or list(got[0]) == list(got[1])
        answers.append(got[1])
    assert any(isinstance(one, dict) and one.get("coupon_seller_burden") for one in answers)


def test_빈_요약은_부를_때마다_새것이다(app) -> None:
    for name in ("summarize_snapshot", "_coupon_facts"):
        new = pair(PROMOTION + name)[1]
        new(None)["coupon_count"] = 99
        assert new(None)["coupon_count"] == 0


@pytest.mark.parametrize("seed", range(3))
def test_난수_가게의_집_요약이_같다(app, twin, seed) -> None:
    _orders, links = fill(seed + 70, 20)
    calls: Calls = [((), {"link_id": one.id, "relations": relations})
                    for one in links for relations in (None, ("ADDON", "REPAY"), ("NEW",))]
    calls.append(((), {"link_id": 999999}))
    twin.same(all_of(PROMOTION + "summarize_link_household", calls), DB)


def test_집을_묶는_차례와_범위가_같다(app, twin) -> None:
    rows = _house("H1", [1000, 2000, "9"], owner=order(), relation="ADDON")
    other = _house("H1x", [500], phone=PHONES[1])[0]
    other.external_order_no = "H1"
    lonely = _house("H2", [700])[0]
    lonely.external_order_no = "  "
    db_session.commit()
    ids = [one.id for one in (*rows, other, lonely)]

    def grouped(name: str) -> tuple[Callable, Callable]:
        return runner(PROMOTION + name, [
            lambda function, session, one=one: [row.id for row in function(session, session.get(ExternalOrderLink, one))]
            for one in ids])
    seen = twin.same(grouped("_group_siblings_for_attach"), DB)
    assert seen.result[0] == ids[:3]
    twin.same(grouped("_group_siblings"), DB)
    twin.same(all_of(PROMOTION + "summarize_link_household", [((), {"link_id": one}) for one in ids]), DB)


# ── 주문 만들기 ───────────────────────────────────────────────────────────────

def test_만들_수_있는_줄인지_같다(app) -> None:
    old, new = pair(PROMOTION + "is_promotable")
    for order_id in (None, 0, 3):
        for status in ("COLLECTED", "PENDING_REVIEW", "LINKED", "FAILED", "SKIPPED", None, ""):
            row = ExternalOrderLink(order_id=order_id, sync_status=status)
            assert old(row) == new(row)


def test_결제액을_예약금으로_옮기는_것이_같다(app) -> None:
    old, new = pair(PROMOTION + "apply_paid_amount_as_deposit")
    items = [{"price": 100000}, {"price": "250,000"}, "깨짐", {"price": None}, {}]
    for given in (None, "글자", {}, {"items": None}, {"items": items}, {"items": items, "naver": {}},
                  {"items": items, "naver": {"a": 1}, "payment": {"deposit": 5, "deposit_confirmed": True, "b": 2}},
                  {"items": [{"price": 0}], "payment": {"deposit": 70000}, "naver": {}},
                  {"items": [], "payment": {"deposit": 0}, "naver": "깨짐"}, {"items": items, "payment": "깨짐"}):
        mine, yours = copy.deepcopy(given), copy.deepcopy(given)
        for _ in range(2):
            assert old(mine) == new(yours)
            assert mine == yours
            assert not isinstance(mine, dict) or [list(mine), list(mine.get("payment") or [])] == \
                [list(yours), list(yours.get("payment") or [])]


def _promote(people: tuple[int, int], *links: ExternalOrderLink | int) -> tuple[Callable, Callable]:
    ids = [one if isinstance(one, int) else one.id for one in links]
    return runner(PROMOTION + "promote_link_to_order", [
        lambda function, session, one=one: function(session, link_id=one, actor_user_id=people[0],
                                                    owner_user_id=people[1])
        for one in ids])


def test_주문을_한_번만_만든다(people, twin) -> None:
    rows = _house("N1", [890000, 15000, "20000"])
    stranger = _house("N1x", [3000], phone=PHONES[1])[0]
    stranger.external_order_no = "N1"
    broken = _house("N1y", [3000])[0]
    broken.external_order_no, broken.raw_snapshot = "N1", None
    held = _house("N1z", [40000], status="PENDING_REVIEW")[0]
    held.external_order_no, held.failure_reason = "N1", "전에 막힌 까닭"
    held.raw_snapshot = _priced(rows[0].raw_snapshot, 40000, productOrderId="P-Z")
    db_session.commit()
    seen = twin.same(_promote(people, rows[1], rows[0], held), DB)
    assert [answer[1] for answer in seen.result] == [True, False, False]
    db_session.expire_all()
    assert db_session.get(ExternalOrderLink, stranger.id).order_id is None


def test_주문_만들기를_막는_까닭이_같다(people, twin) -> None:
    done = _house("B1", [1000], status="FAILED")[0]
    empty = _house("B2", [1000])[0]
    empty.raw_snapshot = {}
    text = _house("B3", [1000])[0]
    text.raw_snapshot = "글자"
    claims = [_house(f"C{number}", [1000, 2000], state)[1] for number, state in
              enumerate(["CANCEL_REQUEST", "CANCEL_DONE", "CANCEL_REJECT"])]
    reason = _house("C9", [1000], "CANCEL_REQUEST")[0]
    raw = copy.deepcopy(reason.raw_snapshot)
    raw["cancel"]["cancelReason"] = "INTENT_CHANGED"
    reason.raw_snapshot = raw
    nameless = _house("B4", [1000])[0]
    raw = copy.deepcopy(nameless.raw_snapshot)
    raw["productOrder"].pop("shippingAddress")
    raw["order"].clear()
    nameless.raw_snapshot = raw
    other = _house("B5", [1000])[0]
    other.channel = "OTHER"
    db_session.commit()
    seen = twin.same(_promote(people, done, empty, text, *claims, reason, nameless, other, 999999), DB)
    assert sum(answer[0] == "PromotionError" for answer in seen.result) >= 8
    db_session.expire_all()
    assert db_session.get(ExternalOrderLink, nameless.id).sync_status == "PENDING_REVIEW"


# ── 붙이기와 되돌리기 ─────────────────────────────────────────────────────────

def _attach(link_id: int, order_id: Any, relation: str = "ADDON", **more: Any) -> Callable:
    return lambda function, session: function(session, link_id=link_id, order_id=order_id, relation=relation, **more)


@pytest.mark.parametrize("relation", ["ADDON", "REPAY"])
@pytest.mark.parametrize("document", [
    None, {}, {"payment": {"deposit": 100000}}, {"payments": {"deposit": 50000}, "naver_linked": True},
    {"pricing": "깨짐"}, {"pricing": {"extra_payments": "깨짐", "naver_deposit_base": "9"}},
    {"pricing": {"extra_payments": [{"external_id": "P-A1-0"}, "깨짐"], "naver_deposit_base": 7, "total": 1}},
], ids=["없음", "빔", "예약금", "표시 있음", "깨진 금액", "깨진 기록", "적은 기록"])
def test_붙이고_다시_붙이는_것이_같다(people, twin, relation, document) -> None:
    target = order(data=document)
    rows = _house("A1", [120000, None, 5000])
    more = _house("A2", [30000])[0]
    twin.same(runner(PROMOTION + "attach_link_to_order", [
        _attach(rows[1].id, target.id, relation, actor_user_id=people[0]),
        _attach(rows[0].id, str(target.id), relation, actor_user_id=people[0]),
        _attach(more.id, target.id, relation),
    ]), DB)


@pytest.mark.parametrize("paid", [[], [{"external_id": "P-A1-0"}, {"external_id": "낯선"}, "깨짐"],
                                  [{"external_id": f"P-A1-{item}"} for item in range(3)]], ids=["없음", "섞임", "전부"])
@pytest.mark.parametrize("relation", ["NEW", "ADDON", "REPAY"])
def test_떼어_내는_것이_같다(people, twin, paid, relation) -> None:
    target = order(data=data(naver_linked=True, pricing={"extra_payments": paid, "naver_deposit_base": 4}))
    rows = _house("A1", [120000, None, 5000], owner=target, relation=relation)
    last, loose = rows[2].id, _house("A2", [30000])[0].id
    twin.same(runner(PROMOTION + "detach_link_from_order", [
        lambda function, session: function(session, link_id=last, actor_user_id=people[0]),
        lambda function, session: function(session, link_id=last),
        lambda function, session: function(session, link_id=loose),
        lambda function, session: function(session, link_id=999999),
    ]), DB)


@pytest.mark.parametrize("change", [{"order_id": None}, {"relation": "REPAY"}, {"sync_status": "COLLECTED"},
                                    {"failure_reason": "까닭"}, {}],
                         ids=["주문", "관계", "상태", "까닭", "그대로"])
def test_일부만_바뀐_집을_다시_붙이는_것이_같다(people, twin, change) -> None:
    target = order(data=data(naver_linked=True, pricing={"extra_payments": [
        {"external_id": "P-R1-0"}, {"external_id": "P-R1-1"}]}))
    rows = _house("R1", [1000, 2000], owner=target, relation="ADDON")
    for name, value in change.items():
        setattr(rows[1], name, value)
    db_session.commit()
    seen = twin.same(runner(PROMOTION + "attach_link_to_order",
                            [_attach(rows[0].id, target.id, actor_user_id=people[0])]), DB)
    assert seen.result[0][2:] == (bool(change),)


def test_붙이기를_막는_까닭과_휴지통에서_푸는_것이_같다(people, twin) -> None:
    target, alive, trashed = order(), order(), order(trashed=True)
    softly = order()
    softly.deleted_at = "2026-09-05 10:00:00"
    held = _house("K1", [1000], owner=alive)[0]
    freed = _house("K2", [1000, 2000], owner=trashed)[0]
    addon = _house("K3", [1000], owner=trashed, relation="ADDON")[0]
    lost = _house("K4", [1000], owner=order())[0]
    claimed = _house("K5", [1000, 2000], "CANCEL_REQUEST")[1]
    ended = _house("K6", [1000], "CANCEL_DONE")[0]
    fresh = _house("K7", [1000])[0]
    lost.order_id = None
    db_session.commit()
    calls = [_attach(one.id, target.id, relation) for one in (held, addon, claimed, ended, freed, lost)
             for relation in ("ADDON", "REPAY")]
    calls += [_attach(fresh.id, one) for one in (trashed.id, softly.id, 999999)]
    calls += [_attach(fresh.id, target.id, "NEW"), _attach(fresh.id, target.id, ""), _attach(999999, target.id)]
    seen = twin.same(runner(PROMOTION + "attach_link_to_order", calls), DB).result
    text = " ".join(str(answer) for answer in seen)
    for piece in ("이미 다른 주문", "추가결제로 붙일 수 없습니다", "붙일 수 없는 관계", "붙일 주문을 찾을 수 없습니다"):
        assert piece in text


def _undo(link_id: int, actor: int, *, admin: bool = False, **more: Any) -> tuple[Callable, Callable]:
    call = lambda function, session: function(session, link_id=link_id, actor_user_id=actor, is_admin=admin, **more)  # noqa: E731
    return runner(PROMOTION + "undo_created_order", [call, call])


@pytest.mark.parametrize("status", ["RECEIVED", "MEASURE", "COMPLETED", "없는단계"])
@pytest.mark.parametrize(("admin", "note"), [(False, ""), (False, " 잘못 "), (True, ""), (True, None), (True, "  "),
                                             (True, " 잘못 만듦 "), (True, "가" * 700)])
def test_만든_주문을_되돌리는_것이_같다(people, twin, status, admin, note) -> None:
    rows = _house("U1", [1000, 2000], owner=order(status, data=data()))
    rows[1].failure_reason = "남은 까닭"
    db_session.commit()
    seen = twin.same(_undo(rows[1].id, people[0], admin=admin, note=note), DB)
    done = status == "RECEIVED" or (admin and bool((note or "").strip()))
    assert isinstance(seen.result[0], dict) is done, seen.result


def test_되돌리기를_막는_까닭이_같다(people, twin) -> None:
    waiting = {EXPECTED: {"at": "2026-09-14 10:00", "by": 1, "note": "메모"}}
    expected = _house("V1", [1000], owner=order(data=waiting))[0]
    expected_trash = _house("V2", [1000], owner=order(data=waiting, trashed=True))[0]
    shared_order = order()
    shared = _house("V3", [1000], owner=shared_order)[0]
    _house("V3b", [1000, 5], owner=shared_order, relation="ADDON")
    addon = _house("V4", [1000], owner=order(), relation="ADDON")[0]
    loose = _house("V5", [1000])[0]
    late_trash = _house("V6", [1000], owner=order("MEASURE", trashed=True))[0]
    seen = []
    for one in (expected, expected_trash, shared, addon, loose, late_trash):
        seen.append(twin.same(_undo(one.id, people[0]), DB).result[0])
    seen.append(twin.same(_undo(999999, 0), DB).result[0])
    text = " ".join(str(answer) for answer in seen)
    for piece in ("재결제 예정", "다른 네이버 결제 2건", "주문 만들기로 생긴 건이 아닙니다", "수집 기록을 찾을 수 없습니다"):
        assert piece in text
    assert seen[5]["trashed"] is False


def test_표시와_기록_지우기가_주문이_없어도_같다(app, twin) -> None:
    for name, call in {
        "_stamp_link_marker": lambda function, session: function(None),
        "_drop_extra_payments": lambda function, session: function(None, []),
        "_erase_extra_payments": lambda function, session: function(session, order_id=None, links=[], actor_user_id=None),
    }.items():
        twin.same(runner(PROMOTION + name, [call]), DB)


# ── 거부 글 틀 ────────────────────────────────────────────────────────────────

GOOD = [{"label": "이름", "text": " 문장 "}, {"label": "이름", "text": "바뀐 문장"}, {"text": "이름 없는 " + "긴 문장 " * 9},
        {"label": None, "text": "이름이 빈 문장"}, {"label": "다음", "text": "끝"}]
BAD = [None, "글자", {"label": 3, "text": "a"}, {"label": "a", "text": 3}, {"label": "a", "text": "  "},
       {"label": "a" * 21, "text": "b"}, {"label": "a", "text": "가" * 5000}]


def test_글_틀을_고르는_것이_같다(app) -> None:
    old, new = pair(TEMPLATES + "sanitize_templates")
    many = [{"label": f"{number}", "text": "글"} for number in range(30)]
    limits = [{"label": "a" * 20, "text": "가" * size} for size in (100, 200, 300, 500, 1000, 2000)]
    for given in (None, {}, "글", [], GOOD, BAD, [*BAD, *GOOD], many, [*many[:19], many[0], *many[19:]], limits,
                  *[[one] for one in limits]):
        assert old(copy.deepcopy(given)) == new(copy.deepcopy(given))


@pytest.mark.parametrize("saved", [([], 3), (BAD, 2), (GOOD, 4), (GOOD, None), ({"a": 1}, 0)],
                         ids=["빔", "깨짐", "있음", "판 없음", "낯선 모양"])
def test_글_틀을_읽고_저장하는_것이_같다(app, twin, saved) -> None:
    db_session.add(SystemSetting(setting_key="naver_return_reject_templates", setting_value=saved[0],
                                 version=saved[1]))
    db_session.commit()
    twin.same(runner(TEMPLATES + "load_templates", [lambda function, session: function(session)]), DB)
    twin.same(runner(TEMPLATES + "templates_version", [lambda function, session: function(session)]), DB)
    twin.same(runner(TEMPLATES + "save_templates", [
        lambda function, session: function(session, items=GOOD, actor_user_id=1, if_match_version=99),
        lambda function, session: function(session, items=BAD),
        lambda function, session: function(session, items=GOOD, if_match_version=0),
        lambda function, session: function(session, items=GOOD[-1:], if_match_version="4"),
        lambda function, session: function(session, items=[{"label": "새", "text": "글"}]),
    ]), DB)


def test_글_틀을_처음_저장할_때(app) -> None:
    """줄이 없을 때는 옛것과 새것이 남기는 저장점 수가 달라 돌려준 값과 저장된 줄만 견준다."""
    seen = []
    for module_side in (0, 1):
        load, version, save = (pair(TEMPLATES + name)[module_side]
                               for name in ("load_templates", "templates_version", "save_templates"))
        before = (load(db_session), version(db_session))
        answer = save(db_session, items=GOOD, actor_user_id=1, if_match_version=0)
        row = db_session.get(SystemSetting, "naver_return_reject_templates")
        seen.append((before, answer, row.setting_value, row.version, row.description,
                     load(db_session), version(db_session)))
        db_session.rollback()
    assert seen[0] == seen[1]
    assert seen[1][1]["version"] == seen[1][3] == 1


def test_먼저_저장된_판_번호를_오류에_싣는다(app) -> None:
    old, new = pair(TEMPLATES + "RejectTemplateConflict")
    assert (str(old("글", current_version="3")), old("글", current_version="3").current_version) == \
        (str(new("글", current_version="3")), new("글", current_version="3").current_version)


def test_되돌린_주문은_휴지통에_있다(people, twin) -> None:
    owner = order(data=data())
    row = _house("Z", [1000], owner=owner)[0]
    seen = twin.same(_undo(row.id, people[0]), DB)
    assert seen.result[0]["trashed"] is True
    db_session.expire_all()
    assert db_session.get(Order, owner.id).deleted_at
