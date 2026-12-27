"""지방 주문 대시보드 '도면·계약서 보냄' 표시 줄 계약(화면 쪽).

build_share_status(서버 쪽 판정)는 가짜로 바꿔 끼우고, 배지·단추가 그려지는지만 본다.
"""

from __future__ import annotations

from pathlib import Path

from tests.domains.drawing_transfer_helpers import _create_order, _login, _make_user
from tests.support.regional_paths import SHARE_STATUS_SCRIPT, SHARE_STATUS_SOURCE
from tests.support.share_paths import patch_target

ROOT = Path(__file__).resolve().parents[2]


def _fake(monkeypatch, status: dict) -> None:
    monkeypatch.setattr(*patch_target("dashboard_build_share_status"),
                        lambda db, orders, user: {o.id: dict(status) for o in orders})


def _st(**kw) -> dict:
    base = {
        "state": None, "sent_at": None, "auto": True, "trigger_label": "도면팀 넘김",
        "phone_tail": "6789", "haud": False, "error_label": None, "ask": None, "can_act": True,
        "waiting_fix": False,
    }
    base.update(kw)
    return base


def _body(client, monkeypatch, status: dict, role: str = "ADMIN") -> str:
    _fake(monkeypatch, status)
    user = _make_user(role=role, team="SALES", username=f"rshare-{role.lower()}")
    _login(client, user)
    _create_order(stage="DRAWING", status="DRAWING", is_regional=True)
    return client.get("/regional_dashboard").get_data(as_text=True)


def test_sent_badge(client, monkeypatch) -> None:
    body = _body(client, monkeypatch, _st(state="sent", sent_at="12/06 14:20"))
    assert "✓ 도면·계약서 보냄 12/06 14:20" in body
    assert "저절로 보냄 · 도면팀 넘김 · 받는 번호 끝 6789" in body
    assert "하우드 채널톡에서 확인" not in body
    assert 'data-mode="' not in body


def test_haud_badge(client, monkeypatch) -> None:
    body = _body(client, monkeypatch, _st(state="sent", sent_at="12/06 14:20", haud=True))
    assert "하우드 채널톡에서 확인" in body


def test_in_flight_badge(client, monkeypatch) -> None:
    assert "보내는 중" in _body(client, monkeypatch, _st(state="in_flight"))


def test_failed_badge_and_retry_button(client, monkeypatch) -> None:
    body = _body(client, monkeypatch, _st(state="failed", error_label="휴대폰 번호 없음"))
    assert "못 보냄 · 휴대폰 번호 없음" in body
    assert 'data-mode="retry"' in body and "다시 보내기" in body


def test_ask_badge_and_button(client, monkeypatch) -> None:
    ask = {"reason_label": "고친 도면 나옴", "round": 2, "first_sent_at": "12/01 10:00"}
    body = _body(client, monkeypatch, _st(ask=ask, haud=True))
    assert "고친 도면 나옴 · 아직 안 보냄" in body
    assert 'data-mode="ask"' in body and 'data-round="2"' in body
    assert 'data-first-sent="12/01 10:00"' in body and 'data-haud="1"' in body
    assert f"{SHARE_STATUS_SCRIPT}?v=" in body and 'id="erpRshareModal"' in body


def test_waiting_fix_hides_send_buttons(client, monkeypatch) -> None:
    ask = {"reason_label": "추가 도면 나옴", "round": 1, "first_sent_at": None}
    body = _body(client, monkeypatch, _st(ask=ask, waiting_fix=True))
    assert "고친 도면 기다림" in body
    assert ">보낼까요?</button>" not in body and 'data-mode="' not in body
    assert "아직 안 보냄" not in body


def test_waiting_fix_hides_retry_button(client, monkeypatch) -> None:
    body = _body(client, monkeypatch, _st(state="failed", error_label="x", waiting_fix=True))
    assert "고친 도면 기다림" in body and "다시 보내기" not in body and 'data-mode="' not in body


def test_non_admin_sees_no_button_or_ask(client, monkeypatch) -> None:
    ask = {"reason_label": "고친 도면 나옴", "round": 2, "first_sent_at": None}
    body = _body(client, monkeypatch, _st(state="failed", error_label="x", ask=ask, can_act=False), role="STAFF")
    assert "못 보냄 · x" in body
    assert 'data-mode="' not in body
    assert "아직 안 보냄" not in body


def test_dashboard_renders_when_builder_raises(client, monkeypatch) -> None:
    def boom(db, orders, user):
        raise RuntimeError("x")

    monkeypatch.setattr(*patch_target("dashboard_build_share_status"), boom)
    _login(client, _make_user(role="ADMIN", team="SALES", username="rshare-boom"))
    _create_order(stage="DRAWING", status="DRAWING", is_regional=True)
    assert client.get("/regional_dashboard").status_code == 200


def test_js_has_no_jquery_or_confirm() -> None:
    js = (ROOT / SHARE_STATUS_SOURCE).read_text(encoding="utf-8")
    assert "$(" not in js and "jQuery" not in js and "confirm(" not in js
    assert len(js.splitlines()) <= 300


def test_js_first_ask_title_is_not_resend() -> None:
    js = (ROOT / SHARE_STATUS_SOURCE).read_text(encoding="utf-8")
    assert "고객에게 도면을 보낼까요?" in js and "직접 올린 도면을 보낼까요?" in js
