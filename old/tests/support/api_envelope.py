"""API 응답 봉투 확인 도우미 — AI 직원 · ERP 할 일 시험 네 파일의 같은 복사본(`_data` · `_body`)을 모았다."""

from __future__ import annotations


def private_envelope(resp, status=200):
    """상태 코드 · no-store 머리글 · {success, data, error} 모양을 확인하고 본문을 돌려준다."""
    assert resp.status_code == status, resp.get_data(as_text=True)
    assert resp.headers["Cache-Control"] == "private, no-store"
    body = resp.get_json()
    assert set(body) == {"success", "data", "error"}
    return body
