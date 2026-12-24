"""AS 영업 전달 배정 — 프리랜서 실측 일정 거절 · 전달 담당 바꾸기(set_manager) 계약.

공용 준비 함수는 ``test_sales_delivery_api`` 것을 그대로 쓴다.
"""

from db import db_session
from tests.domains.test_sales_delivery_api import (
    _add_measurement_row,
    _assigned_pair,
    _create_order,
    _link,
    _login_as_admin,
    _post,
    _system_texts,
)
from tests.support.users import create_user


# ---------------------------------------------------------------------------
# 프리랜서 실측 일정 거절 · 전달 담당 바꾸기(set_manager)
# ---------------------------------------------------------------------------


def _seed_staff_list(names: list[str]) -> None:
    """출고 설정 '실측 담당' 명단을 심는다."""
    from models import SystemSetting
    from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY

    db_session.add(SystemSetting(
        setting_key=ERP_SHIPMENT_SETTINGS_KEY,
        setting_value={"measurement_manager": [{"name": n, "sort_order": i + 1}
                                               for i, n in enumerate(names)]}))
    db_session.commit()


def _seed_freelancer(match_name: str) -> None:
    from foms.services.sales_commission.settings import load_settings, save_freelancer

    user = create_user(f"sd-fl-{match_name}", name=f"프리랜서계정-{match_name}",
                       role="STAFF", team="SALES", returns="user")
    save_freelancer(
        db_session, user.id,
        {"match_name": match_name, "start_month": "2020-01", "tax_type": "NONE", "active": True},
        base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()


def test_assign_to_freelancer_measurement_is_rejected(client):
    """기준 실측 주문 담당이 켜진 프리랜서면 400 — 링크가 만들어지지 않는다. 우리 직원은 통과(대조군)."""
    _login_as_admin(client, "sd-fl-assign")
    _seed_freelancer("박프리")
    as_id = _create_order()
    free_ref = _create_order(status="MEASURE", manager_name="박프리", manager_in_sd="박프리")
    _add_measurement_row(free_ref, "2026-09-15")
    own_ref = _create_order(status="MEASURE", manager_name="박실측", manager_in_sd="박실측")
    _add_measurement_row(own_ref, "2026-09-15")

    res = _post(client, as_id, {"action": "assign", "ref_order_id": free_ref})

    assert res.status_code == 400
    assert res.get_json()["message"] == "프리랜서 실측 일정에는 태울 수 없습니다."
    assert _link(as_id) is None
    assert _post(client, as_id, {"action": "assign", "ref_order_id": own_ref}).status_code == 200


def test_set_manager_changes_ref_manager_and_logs_once(client):
    """담당을 바꾸면 ref_manager 만 바뀌고 로그 1줄. 같은 이름을 다시 보내면 로그가 늘지 않는다."""
    as_id, _ref_id = _assigned_pair(client, "sd-setmgr")
    _seed_staff_list(["박실측", "김영업"])
    before_link = dict(_link(as_id))
    before_logs = len(_system_texts(as_id))

    res = _post(client, as_id, {"action": "set_manager", "manager_name": "김영업"})

    assert res.status_code == 200 and res.get_json()["success"] is True
    link = _link(as_id)
    assert link["ref_manager"] == "김영업"
    assert {k: v for k, v in link.items() if k != "ref_manager"} == \
        {k: v for k, v in before_link.items() if k != "ref_manager"}
    texts = _system_texts(as_id)
    assert len(texts) == before_logs + 1
    assert texts[-1] == "전달 담당 변경: 박실측 → 김영업"

    again = _post(client, as_id, {"action": "set_manager", "manager_name": "김영업"})
    assert again.status_code == 200
    assert _link(as_id)["ref_manager"] == "김영업"
    assert len(_system_texts(as_id)) == before_logs + 1


def test_set_manager_rejects_name_outside_list_and_freelancer(client):
    """명단 밖 이름 · 프리랜서 이름은 400 — ref_manager 는 그대로."""
    as_id, _ref_id = _assigned_pair(client, "sd-setmgr-bad")
    _seed_staff_list(["박실측", "김영업", "박프리"])
    _seed_freelancer("박프리")

    for bad in ("없는사람", "박프리", ""):
        res = _post(client, as_id, {"action": "set_manager", "manager_name": bad})
        assert res.status_code == 400, bad
        assert res.get_json()["message"] == "고를 수 없는 담당입니다."
    assert _link(as_id)["ref_manager"] == "박실측"


def test_set_manager_without_link_is_409(client):
    """링크가 없는 AS 건은 담당을 바꿀 수 없다(409)."""
    _login_as_admin(client, "sd-setmgr-nolink")
    _seed_staff_list(["김영업"])
    as_id = _create_order()

    res = _post(client, as_id, {"action": "set_manager", "manager_name": "김영업"})

    assert res.status_code == 409
    assert _link(as_id) is None


def test_set_manager_after_delivered_is_409(client):
    """전달을 마친 건은 담당을 바꿀 수 없다(409) — ref_manager 는 그대로."""
    as_id, _ref_id = _assigned_pair(client, "sd-setmgr-done")
    _seed_staff_list(["박실측", "김영업"])
    assert _post(client, as_id, {"action": "deliver"}).status_code == 200

    res = _post(client, as_id, {"action": "set_manager", "manager_name": "김영업"})

    assert res.status_code == 409
    assert _link(as_id)["ref_manager"] == "박실측"
