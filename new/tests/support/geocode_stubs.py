"""지오코드 시험 도우미 — Order 스텁과 가짜 변환기 심기(복사본을 모았다)."""

from __future__ import annotations

from types import SimpleNamespace


def stub_geocode_order(default_address, **over):
    """지오코드 컬럼만 가진 Order 스텁. 호출부가 `over` 로 칸을 덮어쓴다."""
    base = dict(
        id=1, address=default_address, lat=None, lng=None,
        geocode_status=None, geocoded_at=None, address_hash=None,
        is_erp_order=False, structured_data=None,
    )
    base.update(over)
    return SimpleNamespace(**base)


def install_fake_converter(monkeypatch, fake):
    """실 변환기를 `fake` 로 교체한다(카카오 호출 금지). `fake` 를 돌려준다."""
    monkeypatch.setenv("KAKAO_REST_API_KEY", "test-key")
    monkeypatch.setattr(
        "foms.services.common.address_converter.FOMSAddressConverter",
        lambda *a, **kw: fake,
    )
    return fake
