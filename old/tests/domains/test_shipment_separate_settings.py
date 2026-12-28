"""출고 설정 '별도 시공' 상자 — 저장 · 검증 · 읽기 · 설정 화면(설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §5).

- 칸이 없으면 저장값 보존 · 빈 목록이면 비움(시공자 마스터 · AS 기사와 같은 규칙).
- 종류는 ``partner`` · ``outsource`` 둘뿐(그 밖 400) · 정규화 이름 중복 422.
- 시공자 목록과 같은 이름은 422 "이미 시공자에 있는 이름이에요"(사장님 2026-12-03 답 "저장할 때 막기") — 양쪽 방향.
- 옛 저장값(칸 없음) = 빈 목록.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.erp_shipment_settings import (
    ERP_SHIPMENT_SETTINGS_KEY,
    load_erp_shipment_settings,
    normalize_separate_installers,
)
from tests.support import ship_setup_paths
from tests.support.ship_setup_paths import (
    SEPARATE_OVERLAP_MESSAGE,
    ShipmentReferenceDuplicateError,
    ShipmentReferenceSchemaError,
    project_to_legacy_shape,
    validate_reference_payload,
)
from models import SystemSetting
from tests.support.area_paths import ROOT
from tests.support.asset_urls import hashed_asset_ref

API = "/api/erp/shipment-settings"
PAGE = "/erp/shipment-settings"
HANGER = {"name": "가짜행거외주", "kind": "outsource"}
BUSAN = {"name": "가짜부산지사", "kind": "partner"}
WORKER = {"name": "가짜시공자", "capacity": 20, "off_dates": []}


def _seed(value: dict, version: int = 3) -> None:
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=version))
    db_session.commit()


def _stored() -> dict:
    db_session.expire_all()
    return db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one().setting_value


def _save(client, body: dict, version: int):
    return client.post(API, json=body, headers={"If-Match": str(version), "X-Requested-With": "XMLHttpRequest"})


# --------------------------------------------------------------------------- #
# 검증(순수)
# --------------------------------------------------------------------------- #
def test_validate_keeps_key_only_when_sent() -> None:
    assert "separate_installers" not in validate_reference_payload({})
    assert validate_reference_payload({"separate_installers": []})["separate_installers"] == []
    got = validate_reference_payload({"separate_installers": [
        {"name": " 가짜행거외주 ", "kind": "outsource"}, {"name": "  ", "kind": "partner"}, BUSAN]})
    assert got["separate_installers"] == [HANGER, BUSAN]


@pytest.mark.parametrize(
    "bad",
    [
        [{"name": "가짜", "kind": "load"}],          # 지방 상차는 상자에 없다(저절로 판정)
        [{"name": "가짜", "kind": ""}],
        [{"name": "가짜"}],
        ["가짜"],                                     # 종류 없는 글 줄
        [{"name": "가" * 201, "kind": "partner"}],
        [{"name": f"가짜{i}", "kind": "partner"} for i in range(51)],
        "가짜",
    ],
)
def test_validate_rejects_bad_shape_400(bad) -> None:
    with pytest.raises(ShipmentReferenceSchemaError) as err:
        validate_reference_payload({"separate_installers": bad})
    assert err.value.status_code == 400


def test_validate_rejects_normalized_duplicates_422() -> None:
    with pytest.raises(ShipmentReferenceDuplicateError) as err:
        validate_reference_payload({"separate_installers": [
            {"name": "Hanger", "kind": "outsource"}, {"name": " hanger ", "kind": "partner"}]})
    assert err.value.status_code == 422
    # 대조군: 50개 · 200자는 받는다
    ok = validate_reference_payload({"separate_installers": [{"name": f"가짜{i}", "kind": "partner"} for i in range(50)]})
    assert len(ok["separate_installers"]) == 50
    assert validate_reference_payload({"separate_installers": [{"name": "가" * 200, "kind": "partner"}]})


# --------------------------------------------------------------------------- #
# 읽기 — 옛 저장값 호환
# --------------------------------------------------------------------------- #
def test_read_projection_and_old_saved_value() -> None:
    from foms.services.erp_shipment_settings import _project_loaded_settings

    assert project_to_legacy_shape({})["separate_installers"] == []
    assert _project_loaded_settings({"construction_workers": [WORKER]})["separate_installers"] == []
    loaded = _project_loaded_settings({"separate_installers": [
        HANGER, {"name": "가짜행거외주", "kind": "partner"}, {"name": "가짜이상", "kind": "load"}, "가짜글", BUSAN]})
    assert loaded["separate_installers"] == [HANGER, BUSAN]
    assert normalize_separate_installers(None) == [] and normalize_separate_installers({"name": "x"}) == []


def test_loader_default_has_empty_list(app, monkeypatch, tmp_path) -> None:
    from foms.services import erp_shipment_settings

    # 저장 행이 없으면 옛 JSON 파일을 옮겨 오는 길이 있다 — 없는 파일로 막아 기본값 길만 본다.
    monkeypatch.setattr(erp_shipment_settings, "ERP_SHIPMENT_SETTINGS_PATH", str(tmp_path / "none.json"))
    with app.test_request_context("/"):
        assert load_erp_shipment_settings()["separate_installers"] == []
    _seed({"construction_workers": [WORKER]})
    with app.test_request_context("/"):
        assert load_erp_shipment_settings()["separate_installers"] == []


# --------------------------------------------------------------------------- #
# 저장 API — 보존 · 비움 · 겹침 422(양쪽 방향)
# --------------------------------------------------------------------------- #
def test_save_preserves_when_absent_and_clears_on_empty(auth_client) -> None:
    _seed({"construction_workers": [WORKER]})
    assert _save(auth_client, {"separate_installers": [HANGER, BUSAN]}, 3).status_code == 200
    assert _stored()["separate_installers"] == [HANGER, BUSAN]
    assert _save(auth_client, {"construction_time": ["10:00"]}, 4).status_code == 200  # 칸 없음 = 보존
    assert _stored()["separate_installers"] == [HANGER, BUSAN]
    assert _stored()["construction_workers"] == [WORKER]
    assert _save(auth_client, {"separate_installers": []}, 5).status_code == 200  # 빈 목록 = 비움
    assert _stored()["separate_installers"] == []


def test_save_rejects_kind_400_and_duplicate_422(auth_client) -> None:
    _seed({})
    bad = _save(auth_client, {"separate_installers": [{"name": "가짜", "kind": "load"}]}, 3)
    assert bad.status_code == 400 and bad.get_json()["success"] is False
    dup = _save(auth_client, {"separate_installers": [HANGER, {"name": "가짜행거외주 ", "kind": "partner"}]}, 3)
    assert dup.status_code == 422 and dup.get_json()["success"] is False
    assert "separate_installers" not in _stored()


def test_separate_name_already_in_workers_is_blocked(auth_client) -> None:
    """별도 상자만 저장 — 요청에 시공자 칸이 없으면 저장된 시공자와 견준다."""
    _seed({"construction_workers": [WORKER]})
    resp = _save(auth_client, {"separate_installers": [{"name": " 가짜시공자", "kind": "outsource"}]}, 3)
    assert resp.status_code == 422
    body = resp.get_json()
    assert body["success"] is False and body["error"] == SEPARATE_OVERLAP_MESSAGE == "이미 시공자에 있는 이름이에요"
    assert "separate_installers" not in _stored()
    # 같은 요청에 시공자 칸이 같이 오면 요청 값과 견준다 — 시공자에서 빼면 저장된다(대조군)
    ok = _save(auth_client, {"construction_workers": [], "separate_installers": [{"name": "가짜시공자", "kind": "outsource"}]}, 3)
    assert ok.status_code == 200 and _stored()["separate_installers"] == [{"name": "가짜시공자", "kind": "outsource"}]


def test_worker_name_already_in_separate_box_is_blocked(auth_client) -> None:
    """시공자 목록만 저장 — 별도 상자에 이미 있는 이름이 들어오면 같은 글로 막는다."""
    _seed({"construction_workers": [WORKER], "separate_installers": [HANGER]})
    resp = _save(auth_client, {"construction_workers": [WORKER, {"name": "가짜행거외주", "capacity": 10}]}, 3)
    assert resp.status_code == 422 and resp.get_json()["error"] == SEPARATE_OVERLAP_MESSAGE
    assert _stored()["construction_workers"] == [WORKER]
    # 같은 요청 두 칸이 겹쳐도 막는다
    both = _save(auth_client, {"construction_workers": [{"name": "가짜부산지사"}], "separate_installers": [BUSAN]}, 3)
    assert both.status_code == 422
    # 대조군: 겹치지 않으면 둘 다 저장된다 · 둘 다 안 보내면 견주지 않는다
    assert _save(auth_client, {"construction_workers": [WORKER], "separate_installers": [HANGER, BUSAN]}, 3).status_code == 200
    assert _save(auth_client, {"site_extra": ["가짜주소"]}, 4).status_code == 200


# --------------------------------------------------------------------------- #
# 설정 화면 — '시공자' 탭 'AS 기사' 옆 상자
# --------------------------------------------------------------------------- #
def test_settings_page_renders_the_box(auth_client) -> None:
    _seed({"construction_workers": [WORKER], "as_technicians": ["가짜AS"], "separate_installers": [BUSAN, HANGER]})
    html = auth_client.get(PAGE).get_data(as_text=True)
    tab = html.split('id="tab-settings-workers"', 1)[1]
    assert tab.index('id="list-as_technicians"') < tab.index('id="list-separate_installers"')
    box = tab.split('id="list-separate_installers"', 1)[0].rsplit('<div class="card shadow-sm">', 1)[1]
    assert "별도 시공</div>" in box
    assert ("우리 시공팀이 가지 않는 시공을 적어요. 여기 이름을 시공자로 고른 주문은 출고 건수와 남은 자수에서 빠지고 따로 모여요."
            in box)
    assert "지방 상차는 적지 않아도 돼요. 지방 주문에 상차 예정일이 있으면 저절로 별도 시공으로 들어가요." in box
    rows = tab.split('id="list-separate_installers"', 1)[1].split("</ul>", 1)[0]
    assert rows.count('class="list-group-item d-flex gap-2 align-items-center px-0 separate-installer-row"') == 2
    assert 'value="가짜부산지사" placeholder="이름 (예: 행거 외주팀)"' in rows
    assert 'name="sep-kind-1" value="partner" checked>협력사 지방 시공' in rows
    assert 'name="sep-kind-2" value="outsource" checked>외주 시공' in rows
    assert 'name="sep-kind-1" value="outsource">외주 시공' in rows  # 고르지 않은 쪽은 안 켜진다
    assert 'data-key="separate_installers"' in tab and 'style="' not in rows
    if ship_setup_paths.READ_LISTS:
        script = (ROOT / ship_setup_paths.READ_LISTS).read_text(encoding="utf-8")
        assert "if (listOf('separate_installers')) out.separate_installers = separateInstallers();" in script
    else:
        script = html.split("function collectSettings()", 1)[1]
        assert "document.getElementById('list-separate_installers')" in script and "out.separate_installers = [];" in script
    assert "asset_url(" not in html and hashed_asset_ref(ship_setup_paths.SCREEN_CSS) in html


def test_settings_page_without_saved_box_renders_empty_list(auth_client) -> None:
    _seed({"construction_workers": [WORKER]})
    html = auth_client.get(PAGE).get_data(as_text=True)
    rows = html.split('id="list-separate_installers"', 1)[1].split("</ul>", 1)[0]
    assert "separate-installer-row" not in rows
    assert 'data-key="separate_installers"><i class="fas fa-plus me-1"></i>추가</button>' in html
