"""생산 불량 ④단계 — 영업 담당 · 관리자 알림(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §5 · §8-1 ④,
사장님 답 133 "영업 담당과 관리자까지").

* 받는 사람(§5-2): 주문 담당 명단 가운데 켜진 계정과 이름이 맞는 사람 모두 (관리자는 2026-12-14 부터 받지 않는다). 이름이 하나도 안 맞으면(협력사 주문 · 라홈 ·
  하우드 · 빈 칸) 영업팀 전체로 퍼뜨리지 않고 아무도 받지 않는다. 협력사 계정 · 꺼진 계정 · 연결 없는 프리랜서는 0. 알린 사람이 관리자여도
  그 사람 종에는 줄이 없다. 발주사 칸으로만 걸린 켜진 프리랜서(개인영업)도 받는다(2026-12-02
  사장님 답 185 — 도면 알림과 같은 함수). 직접 등록 줄만 있는 켜진 프리랜서도 받는다(답 188). 꺼진 프리랜서 · 다른 주문의 발주사 프리랜서는 0.
* 알림 줄은 하나(``target_manager_name`` 만, ``target_role`` 없음), 받는 사람 상태는 알리기 tx 안에서, 폰 · 실시간은 커밋 뒤(§5-1).
* 글(§5-5 '가'): 종 제목 "[생산] 불량 — 정하늘", 종 본문 "주문 #N — 파손 · 엣지 박엣지가 알렸어요", 폰 배너 "생산 불량 · 정하늘" /
  "주문 #N (정하늘) 불량을 알렸어요 — 눌러서 확인해 주세요". 메모는 어디에도 싣지 않고, 폰 배너에는 사유도 없다(§2-2 의 8 · §5-3).
* 폰(§5-3): 새 종류가 P1 · high, 누르면 생산 첫 화면 '불량' 탭, 종 목록 링크도 같은 주소.
* 스위치 ``FOMS_PRODUCTION_DEFECT_NOTIFY``(§5-6, 기본 꺼짐): 꺼지면 알림 줄 0 · 쿼리 0. 같은 열쇠로 다시 온 요청은 알림을 또 만들지 않는다.

되돌리면 실패: 스위치 기본이 켜짐 · 담당 아닌 영업 · 꺼진 계정 · 협력사 · 연결 없는 프리랜서가 받음 · 이름이 안 맞을 때 영업팀 전체로 퍼짐 ·
관리자가 받음 · 같은 열쇠 두 번에 알림 두 줄 · 메모 · 사유가 폰 배너에 실림 · P1 · high 목록에 없음(넣어도 조용히 안 나감) · 누르면 다른 곳.
이름은 모두 지어낸 값이다(박반장 · 박엣지 · 정관리 · 서하나 · 정하늘).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.api.notifications import _resolve_notification_deep_link
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.notifications import push_sender
from foms.services.notifications import production_defect_notice as defect_notice
from foms.services.notifications import realtime_notifications
from foms.services.production import defect_board
from foms.services.production.nav_target import PRODUCTION_DEFECTS_HREF
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER, clear_snapshot_cache
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import Notification, NotificationUserState, Order, OrderFreelancerLink, PartnerOrg, User
from tests.support.production_floor_alarm_seed import count_queries
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_order, make_user
from tests.support.production_roles import LOOK, label

NOTIFY = defect_board.NOTIFY_ENV
TYPE = "PRODUCTION_DEFECT_ALERT"
MEMO = "문짝 모서리가 찍혔어요"


@pytest.fixture(autouse=True)
def _notify_on(monkeypatch):
    monkeypatch.setenv(NOTIFY, "on")


@pytest.fixture()
def sent(monkeypatch):
    """폰 · 실시간 알림을 가짜로 받는다 — ``push`` = enqueue 한 알림 번호, ``emits`` = (받는 사람, 실을 것). 바깥으로는 아무것도 안 나간다."""
    box = SimpleNamespace(push=[], emits=[])
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, **k: box.push.append(nid))
    monkeypatch.setattr(realtime_notifications, "emit_erp_notification_to_users",
                        lambda ids, data: box.emits.append((set(ids), data)))
    return box


@pytest.fixture()
def people(app):
    """담당 영업 둘 · 같은 팀 다른 영업(대조군) · 관리자 둘 · 꺼진 관리자 · 담당과 이름이 같은 꺼진 계정 · 협력사 계정 · CS · 알리는 사람."""
    partner = PartnerOrg(name="가짜협력사")
    db_session.add(partner)
    db_session.commit()
    gone_admin = make_user("정꺼짐", role="ADMIN", team=None)
    gone_sales = make_user("서하나", team="SALES")  # 이름은 담당과 같은데 꺼진 계정
    for person in (gone_admin, gone_sales):
        db_session.get(User, person.id).is_active = False
    db_session.commit()
    return SimpleNamespace(
        sales=make_user("서하나", team="SALES"), sales2=make_user("서두리", team="SALES"),
        other_sales=make_user("서다른", team="SALES"), admin=make_user("정관리", role="ADMIN", team=None),
        admin2=make_user("정관둘", role="ADMIN", team="CS"), gone_admin=gone_admin, gone_sales=gone_sales,
        partner_user=make_user("서두리", team="SALES", role="PARTNER", partner_org_id=partner.id), cs=make_user("최상담", team="CS"),
        lead=make_user("박반장", lead=True), edge=make_user("박엣지", part="edge"),
    )


def _order(*managers: str, partner: bool = False, customer: str = "정하늘", orderer: str | None = None) -> int:
    manager = {"name": managers[0], "names": list(managers)} if managers else {"name": ""}
    extra = {"parties": {"customer": {"name": customer}, "manager": manager}}
    if orderer is not None:
        extra["parties"]["orderer"] = {"name": orderer}
    if partner:
        extra["source"] = PARTNER_SOURCE_MARKER
    return make_order(1, extra=extra).id


def _freelancer(account: str = "가짜영업P", match: str = "가짜프리P", *, active: bool = True) -> int:
    """켜진(또는 꺼진) 프리랜서 하나 — 계정 이름과 맞출 이름이 다르다. 사람 번호."""
    person = make_user(account, team="SALES")
    save_freelancer(db_session, person.id, {"match_name": match, "start_month": "2020-01", "tax_type": "NONE",
                                            "active": active},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    clear_snapshot_cache(db_session)
    return person.id


def _relations(order_id: int, user_id: int) -> set[str]:
    rows = db_session.query(OrderFreelancerLink.relation).filter_by(order_id=order_id, user_id=user_id)
    return {str(rel) for (rel,) in rows}


def _report(client, order_id: int, *, reason: str = "파손", key: str | None = None, **body):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"/api/orders/{order_id}/production/defect", json={"reason": reason, **body}, headers=headers)


def _alerts(order_id: int) -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=order_id, notification_type=TYPE).order_by(Notification.id).all()


def _states(note: Notification) -> set[int]:
    return {s.user_id for s in db_session.query(NotificationUserState).filter_by(notification_id=note.id)}


def _admins(people) -> set[int]:
    """관리자는 불량 알림을 받지 않는다(2026-12-14 사장님 "둘 다 끄기"). 대조군으로 두 관리자가 상태에 없는지는 따로 본다."""
    return set()


# --------------------------------------------------------------------------- #
# 스위치(§5-6)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value", [None, "", "off", "0"])
def test_notify_switch_is_off_by_default(monkeypatch, value):
    monkeypatch.delenv(NOTIFY, raising=False)
    if value is not None:
        monkeypatch.setenv(NOTIFY, value)
    assert NOTIFY == "FOMS_PRODUCTION_DEFECT_NOTIFY"
    assert defect_board.notify_on() is False


def test_notify_switch_turns_on():
    assert defect_board.notify_on() is True


# --------------------------------------------------------------------------- #
# 받는 사람(§5-2)
# --------------------------------------------------------------------------- #
def test_report_alerts_every_matching_sales_manager_but_no_admin(client, sent, people):
    oid = _order("서하나", "서두리")
    login(client, people.edge)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert (note.title, note.message) == ("[생산] 불량 — 정하늘", f"주문 #{oid} — 파손 · 엣지 박엣지가 알렸어요")
    assert (note.target_role, note.target_team, note.is_urgent, note.created_by_user_id) == (None, None, False, people.edge.id)
    assert _states(note) == {people.sales.id, people.sales2.id} | _admins(people)
    # 대조군 — 같은 영업팀이지만 담당 아님 · 꺼진 계정 둘 · 같은 이름 협력사 계정 · CS · 알린 사람(파트 계정) · 반장 띠 받는 반장
    assert not _states(note) & {people.admin.id, people.admin2.id, people.other_sales.id, people.gone_admin.id, people.gone_sales.id, people.partner_user.id,
                                people.cs.id, people.edge.id, people.lead.id}
    assert sent.push == [note.id]
    [(ids, data)] = sent.emits
    assert ids == _states(note)  # 종 숫자 실시간 = 받는 사람 상태 그대로
    assert (data["notification_id"], data["notification_type"], data["order_id"]) == (note.id, TYPE, oid)
    assert "interrupt" not in data  # 확인 창(지금 공장 도면 수정 요청 등급)이 아니라 종 숫자만(§5-1)


@pytest.mark.parametrize("managers", [("없는사람",), ()])
def test_unmatched_or_empty_manager_goes_to_nobody_not_the_whole_sales_team(client, sent, people, managers):
    oid = _order(*managers)
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert _states(note) == _admins(people)  # 도면 알림의 '영업팀 전체로 되돌리기'는 안 쓴다(§5-2 의 2)
    assert note.message == f"주문 #{oid} — 파손 · 반장 박반장이 알렸어요"


@pytest.mark.parametrize("case", ["partner", "라홈", "하우드"])
def test_partner_lahom_and_hawood_orders_go_to_nobody(client, sent, people, case):
    if case == "partner":
        oid = _order("서하나", partner=True)  # 협력사 주문 — 담당 이름이 우리 영업과 같아도 영업 몫은 없음
        named = people.sales
    else:
        named = make_user(case, team="CS")  # 이름이 맞는 켜진 직원 계정이 있어도
        oid = _order(case)
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert _states(note) == _admins(people) and named.id not in _states(note)


def test_freelancer_gets_it_only_for_a_linked_order(client, sent, people):
    freelancer = make_user("가짜영업N", team="SALES")
    save_freelancer(db_session, freelancer.id, {"match_name": "가짜프리N", "start_month": "2020-01", "tax_type": "NONE",
                                                "active": True},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    own = _order("가짜프리N")  # 맞출 이름 = 저장 훅이 연결 줄을 만든다
    other = _order("가짜영업N")  # 계정 이름만 같은 남의 주문 — 연결 없음
    assert db_session.query(OrderFreelancerLink).filter_by(order_id=own, user_id=freelancer.id).count() == 1
    assert db_session.query(OrderFreelancerLink).filter_by(order_id=other, user_id=freelancer.id).count() == 0
    login(client, people.lead)
    assert _report(client, own).status_code == 200 and _report(client, other).status_code == 200
    [mine], [theirs] = _alerts(own), _alerts(other)
    assert _states(mine) == {freelancer.id} | _admins(people)
    assert _states(theirs) == _admins(people)


@pytest.mark.parametrize("managers", [("서하나",), ("없는사람",), ()])
def test_orderer_freelancer_gets_the_alert_too(client, sent, people, managers):
    """사장님 답 185 "받게 하기" — 발주사 칸으로만 걸린 켜진 프리랜서(개인영업)도 받는다. 맞는 담당 · 관리자는 그대로."""
    fl = _freelancer()
    oid = _order(*managers, orderer="가짜프리P")
    assert _relations(oid, fl) == {REL_ORDERER}  # 담당 칸에는 그 사람 이름 없음 — 발주사 칸으로만 걸렸다
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    staff = {people.sales.id} if managers == ("서하나",) else set()
    assert note.target_manager_name == ", ".join((["서하나"] if staff else []) + ["가짜프리P"])
    assert _states(note) == staff | {fl} | _admins(people)
    assert not _states(note) & {people.other_sales.id, people.sales2.id}  # 영업팀 전체로 퍼지지 않는다
    [(ids, _data)] = sent.emits
    assert ids == _states(note)


@pytest.mark.parametrize("off", ["설정", "계정"])
def test_switched_off_orderer_freelancer_does_not_get_it(client, sent, people, off):
    fl = _freelancer(active=off != "설정")
    if off == "계정":
        db_session.get(User, fl).is_active = False
        db_session.commit()
        clear_snapshot_cache(db_session)
    oid = _order("없는사람", orderer="가짜프리P")
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert (note.target_manager_name, _states(note)) == (None, _admins(people))


def test_creator_only_freelancer_gets_it_and_orderer_of_another_order_does_not(client, sent, people):
    """직접 등록 줄만 있는 켜진 프리랜서도 받는다(사장님 답 188). 다른 주문의 발주사 프리랜서는 안 받는다(대조군)."""
    fl = _freelancer()
    fl2 = _freelancer("가짜영업Q", "가짜프리Q")
    other = _order("없는사람", orderer="가짜프리Q")
    oid = _order("없는사람")
    db_session.add(OrderFreelancerLink(order_id=oid, user_id=fl, relation=REL_CREATOR))
    db_session.commit()
    assert _relations(other, fl2) == {REL_ORDERER} and _relations(oid, fl) == {REL_CREATOR}
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert (note.target_manager_name, _states(note)) == ("가짜프리P", _admins(people) | {fl})


@pytest.mark.parametrize("case", ["partner", "라홈", "하우드"])
def test_partner_lahom_and_hawood_orders_stay_empty_with_an_orderer_freelancer(client, sent, people, case):
    fl = _freelancer()
    oid = _order("서하나", partner=True, orderer="가짜프리P") if case == "partner" else _order(case, orderer="가짜프리P")
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert _states(note) == _admins(people) and fl not in _states(note)


def test_admin_reporter_does_not_get_a_line_in_own_bell(client, sent, people):
    oid = _order("서하나")
    login(client, people.admin)
    assert _report(client, oid, reason="기타").status_code == 200
    [note] = _alerts(oid)
    assert _states(note) == {people.sales.id} and note.message == f"주문 #{oid} — 기타 · 관리자 정관리가 알렸어요"


def test_admin_named_as_order_manager_still_gets_nothing(client, sent, people):
    """관리자 이름이 담당 칸에 있어도 받지 않는다(2026-12-14). 같이 적힌 영업 담당은 그대로 받는다(대조군)."""
    oid = _order("정관리", "정관둘", "서하나")
    login(client, people.lead)
    assert _report(client, oid).status_code == 200
    [note] = _alerts(oid)
    assert _states(note) == {people.sales.id}


# --------------------------------------------------------------------------- #
# 한 번만 · 스위치 꺼짐 · 메모(§4-2 · §5-6 · §2-2 의 8)
# --------------------------------------------------------------------------- #
def test_same_key_twice_makes_one_alert(client, sent, people):
    oid = _order("서하나")
    login(client, people.edge)
    first, second = _report(client, oid, key="k-1"), _report(client, oid, key="k-1")
    assert first.status_code == second.status_code == 200
    assert len(_alerts(oid)) == 1 and len(sent.push) == 1 and len(sent.emits) == 1
    assert _report(client, oid, key="k-2").status_code == 200 and len(_alerts(oid)) == 2  # 대조군: 새 열쇠는 새 알림


def test_switch_off_makes_no_alert_no_push_and_no_query(client, sent, people, monkeypatch):
    monkeypatch.setenv(NOTIFY, "off")
    oid = _order("서하나")
    login(client, people.edge)
    resp = _report(client, oid)
    assert resp.status_code == 200 and sorted(resp.get_json()["data"]) == ["defect_id", "defects", "latest", "total"]
    assert _alerts(oid) == [] and sent.push == [] and sent.emits == []
    order, user = db_session.get(Order, oid), db_session.get(User, people.edge.id)
    assert count_queries(lambda: defect_notice.prepare(db_session, order, user, "파손")) == (None, [])
    forgotten: list = []
    assert count_queries(lambda: defect_notice.announce(db_session, None, forgotten.append)) == (None, [])
    assert forgotten == []


def test_memo_is_not_in_the_alert(client, sent, people, monkeypatch):
    monkeypatch.setenv(defect_board.EXTRA_ENV, "on")
    oid = _order("서하나")
    login(client, people.edge)
    assert _report(client, oid, memo=MEMO).status_code == 200
    [note] = _alerts(oid)
    assert MEMO not in note.title and MEMO not in (note.message or "")
    assert note.message == f"주문 #{oid} — 파손 · 엣지 박엣지가 알렸어요"


# --------------------------------------------------------------------------- #
# 글 · 폰 · 종 링크(§5-3 · §5-5)
# --------------------------------------------------------------------------- #
def test_bell_text_falls_back_without_customer_or_reporter():
    assert defect_notice.title_text("정하늘") == "[생산] 불량 — 정하늘"
    assert defect_notice.title_text("") == "[생산] 불량"
    assert defect_notice.message_text(7, "가공 오류", "반장", "박반장") == "주문 #7 — 가공 오류 · 반장 박반장이 알렸어요"
    assert defect_notice.message_text(7, "파손", "", "") == "주문 #7 — 파손"


def test_push_is_p1_high_without_reason_and_opens_the_defects_tab(app):
    note = Notification(id=91, order_id=5801, notification_type=TYPE, title="[생산] 불량 — 정하늘",
                        message=f"주문 #5801 — 파손 · {label(LOOK)} 박엣지가 알렸어요", is_urgent=False)
    payload = push_sender._build_payload(note, "정하늘")
    assert (payload["title"], payload["body"]) == ("생산 불량", "정하늘 #5801 · 불량을 알렸습니다. 눌러서 확인해 주세요")
    assert "파손" not in payload["title"] + payload["body"] and "박엣지" not in payload["body"]
    assert payload["data"]["deep_link"] == "/erp/notifications/91/open"  # 열면 불량 탭으로 간다
    assert PRODUCTION_DEFECTS_HREF == f"{HOME}?tab=defects"
    assert PRODUCTION_DEFECTS_HREF.endswith(f"tab={defect_board.DEFECTS_TAB}")
    assert push_sender._should_push(note) is True and push_sender._urgency(note) == "high"
    assert TYPE in push_sender._DEFAULT_P1_TYPES and TYPE in push_sender._HIGH_URGENCY_TYPES
    assert _resolve_notification_deep_link(note, {})["deep_link_url"] == f"{PRODUCTION_DEFECTS_HREF}&order=5801&from_alert=1"  # 그 주문 줄을 짚는다
    nameless = push_sender._build_payload(note, "")
    assert (nameless["title"], nameless["body"]) == ("생산 불량", "주문 #5801 · 불량을 알렸습니다. 눌러서 확인해 주세요")
    assert defect_notice.NOTIFICATION_TYPE == TYPE
