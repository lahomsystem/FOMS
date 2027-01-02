"""출고 설정을 저장하다 드물게 부딪힐 때의 답을 본다."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.ship_setup.service import reference_save as new_save
from foms.core.settings import SettingConflictError
from foms.services import shipment_reference as old_save
from tests.areas.ship_setup.seeds import VERSION, add_settings, lists, save


def test_second_receipt_with_same_number_is_500(pair, monkeypatch) -> None:
    """열쇠 없이 저장하다 영수증 번호가 겹치면 둘 다 되돌리고 500 을 준다."""
    fixed = uuid.UUID(int=77)
    for module in (old_save, new_save):
        monkeypatch.setattr(module, "uuid", SimpleNamespace(uuid4=lambda: fixed, UUID=uuid.UUID))
    first, second = pair(add_settings, [save(lists()), save(lists(site_extra=["다른 것"]), version=VERSION + 1)])
    assert (first[0], second[0]) == (200, 500)


def test_setting_changed_while_writing_is_conflict(app, monkeypatch) -> None:
    """저장하는 사이에 다른 쪽이 먼저 쓰면 새 코드는 지금 판 번호를 담은 겹침 오류를 낸다."""

    def beaten(*_args, **_kwargs):
        raise SettingConflictError(7)

    monkeypatch.setattr(new_save, "write_setting", beaten)
    with app.app_context(), pytest.raises(new_save.ShipmentReferenceConflictError) as raised:
        new_save.update_shipment_reference_lists(
            db_session, actor_user_id=1, payload=lists(), if_match_version=0,
        )
    assert raised.value.current_version == 7
