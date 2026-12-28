"""설치 시공비 설정 저장 — 기준 주소 좌표를 서버가 찾아 채우기(설계서 §5.1.4, 12-10)."""
from __future__ import annotations

from tests.domains.test_installer_pay_api import PAY_SETTINGS, URL, _client, _save_settings  # noqa: F401


def test_settings_fills_origin_coords_when_address_changes(app, monkeypatch):
    """화면은 기준 주소를 고치면 좌표를 비워 보낸다 — 서버가 찾아 채워야 운임 셈이 멈추지 않는다."""
    from tests.support.crew_pay_paths import settings_api
    calls = []
    monkeypatch.setattr(settings_api, "_geocode", lambda addr: calls.append(addr) or (37.5, 126.5))
    client, _ = _client(app)
    payload = dict(PAY_SETTINGS, origin={"address": "가짜시 본사로 2", "lat": None, "lng": None})
    assert _save_settings(client, payload).status_code == 200
    origin = client.get(f"{URL}/settings").get_json()["data"]["settings"]["origin"]
    assert origin == {"address": "가짜시 본사로 2", "lat": 37.5, "lng": 126.5} and calls == ["가짜시 본사로 2"]
    # 좌표가 이미 있으면 다시 찾지 않는다
    payload = dict(PAY_SETTINGS, origin={"address": "가짜시 본사로 2", "lat": 37.5, "lng": 126.5})
    assert _save_settings(client, payload, version=1).status_code == 200 and calls == ["가짜시 본사로 2"]


def test_settings_origin_not_found_is_400_and_not_saved(app, monkeypatch):
    from tests.support.crew_pay_paths import settings_api
    client, _ = _client(app)
    payload = dict(PAY_SETTINGS, origin={"address": "없는 주소", "lat": None, "lng": None})
    monkeypatch.setattr(settings_api, "_geocode", lambda addr: (None, None))
    resp = _save_settings(client, payload)
    assert resp.status_code == 400 and "위치를 찾지 못했습니다" in resp.get_json()["error"]

    def boom(addr):
        raise RuntimeError("열쇠 없음")
    monkeypatch.setattr(settings_api, "_geocode", boom)
    resp = _save_settings(client, payload)
    assert resp.status_code == 400 and "잠시 뒤" in resp.get_json()["error"]
    assert client.get(f"{URL}/settings").get_json()["data"]["version"] == 0
