"""폰 출고 세부 창 — 시공팀이 보면 할 일 단추(도면 창구 등) · [QR 라벨] · 아래 [주문 열기] 줄을 안 낸다(사장님 2026-12-10).

다른 팀(출고 · CS)과 관리자는 그대로 보인다. 패킹 창 높이는 부트스트랩 기본 30vh 가 아니라 78vh.
견본 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

from pathlib import Path

from tests.domains.test_shipment_phone_schedule import _d, _login, _seed, _sheet


def test_시공팀은_QR_라벨과_주문_열기가_없다(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True, team="CONSTRUCTION")
    body = _sheet(client, ids["ready"], _d(0))
    assert "패킹 열기" in body
    assert "QR 라벨" not in body and "주문 열기" not in body and "ship-ph-sheet__foot" not in body
    assert "ship-ph-todo" not in body


def test_다른_팀은_그대로_보인다(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True, team="CS")
    body = _sheet(client, ids["ready"], _d(0))
    assert "QR 라벨" in body and "주문 열기" in body


def test_패킹_창은_아래꼴일_때_78vh():
    css = Path("static/css/components/foms-packing.css").read_text(encoding="utf-8")
    assert ".foms-packing-sheet.offcanvas-bottom {\n  height: calc(78vh / var(--foms-ui-zoom, 1));" in css
