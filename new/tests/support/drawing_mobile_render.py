"""모바일 v3 셸로 도면 작업실 전체 응답 받기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations


def render_full(client, order, monkeypatch, user, query=""):
    """응답 전체(데스크톱 본문 + 모바일 partial)."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    response = client.get(f"/erp/drawing-workbench/{order.id}{query}")
    assert response.status_code == 200
    return response.get_data(as_text=True)
