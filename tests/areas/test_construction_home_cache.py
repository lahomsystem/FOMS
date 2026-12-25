"""시공 화면의 두 캐시(위쪽 숫자 · 첨부 수)를 옛 코드와 새 코드가 같은 칸에 담는지 본다."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.construction_home.service import counts as new_counts
from foms.web.construction import dashboard as old_page
from models import Order
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401 — 시험마다 캐시를 비운다
from tests.support.session_pin_login import login_pinned
from tests.support.users import create_user

_URL = "/erp/construction/dashboard"
_SLICES = {"summary_counts", "attachment_counts"}


def _seed() -> None:
    """시공할 집과 끝난 집을 하나씩 넣는다."""
    for stage in ("CONSTRUCTION", "COMPLETED"):
        db_session.add(Order(
            received_date="2026-06-01", customer_name="홍길동", phone="010-0000-0001", address="서울시 중구 1",
            product="붙박이장", is_erp_order=True, erp_stage_code=stage,
            structured_data={"workflow": {"stage": stage}, "flags": {"urgent": True}},
        ))
    db_session.commit()


def _slices(client: Any, monkeypatch: pytest.MonkeyPatch, module: Any, query: str) -> dict[str, Any]:
    """화면을 한 번 열어 캐시마다 (칸 이름, 지문, 시간, 쪽 이름, 담은 값)을 모은다."""
    prints: dict[str, Any] = {}
    seen: dict[str, Any] = {}
    make_key, load = module.build_dashboard_cache_key, module.get_or_compute_dashboard_slice

    def key_spy(page: str, slice_name: str, fingerprint: dict[str, Any]) -> str:
        """지문을 적어 두고 원래 함수를 부른다."""
        prints[slice_name] = fingerprint
        return make_key(page, slice_name, fingerprint)

    def load_spy(key: str, ttl: int, compute: Any, **names: Any) -> Any:
        """칸 이름과 시간을 적어 두고 원래 함수를 부른다."""
        blob = load(key, ttl, compute, **names)
        seen[names["slice_name"]] = (key, prints[names["slice_name"]], ttl, names["page"], blob)
        return blob

    with monkeypatch.context() as patch:
        if module is new_counts:
            patch.setenv("FOMS_NEW_AREAS", "construction_home")
            patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
        else:
            patch.delenv("FOMS_NEW_AREAS", raising=False)
        patch.setattr(module, "build_dashboard_cache_key", key_spy)
        patch.setattr(module, "get_or_compute_dashboard_slice", load_spy)
        assert client.get(f"{_URL}{query}").status_code == 200
    return seen


@pytest.mark.parametrize("team", ["SALES", "CONSTRUCTION"])
@pytest.mark.parametrize("query", ["?view=fragment", "?view=fragment&mine=1", "?view=fragment&stage=시공완료"])
def test_both_codes_share_the_same_cache_cells(
    client: Any, monkeypatch: pytest.MonkeyPatch, team: str, query: str
) -> None:
    """누가 어떤 목록을 열어도 두 코드의 칸 이름 · 지문 · 시간 · 담은 값이 같다."""
    _seed()
    login_pinned(client, create_user("home_cache", role="STAFF", team=team, name="김철수", password="x"))
    old = _slices(client, monkeypatch, old_page, query)
    new = _slices(client, monkeypatch, new_counts, query)
    assert set(old) == _SLICES
    assert new == old
