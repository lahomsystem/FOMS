"""도면이 연 제작 시작 되돌리기 시험의 도우미. 이름은 모두 지어낸 값이다."""
from __future__ import annotations

from db import db_session
from foms.services.production_home_read_model import build_production_home, production_home_counts
from models import ProductionRun, User
from tests.domains.test_production_home_query_count import _count_queries
from tests.support.production_marks_paths import module
from tests.support.production_part_claim_seed import make_user, mark


def _kim():
    return make_user("김재단", part="cut")


def _release(client, order, j: int = 0, part: str = "cut"):
    """화면이 보내는 몸 — 내가 작업 중인 칸 [시작 취소](본 내 몫 = 작업 중)."""
    return mark(client, order, j, part, "release", "need", seen_me="held")


def _data(resp) -> dict:
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _home(person) -> tuple[list[dict], dict]:
    db_session.expire_all()
    rows, _stats = build_production_home(db_session, db_session.get(User, person.id))
    return rows, production_home_counts(rows)


def _home_row(rows: list[dict], oid: int) -> dict:
    return next(r for r in rows if r["id"] == oid)


def _runs(oid: int) -> list[tuple[str, bool]]:
    db_session.expire_all()
    found = db_session.query(ProductionRun).filter_by(order_id=oid).order_by(ProductionRun.started_at).all()
    return [(r.status, bool(r.is_current)) for r in found]
# 쿼리 수 — 취소 길에서만 는다(시작 · 완료 · 다른 표시가 남은 취소는 0 추가)
#: 실측(2026-11-27, SQLite 레인) — 되돌림 판정을 끈 값(= 고치기 전) → 켠 값.
#: 작업 시작 7 → 7 · 완료 6 → 6 · 다른 도면이 남은 시작 취소 6 → 6 · 작업 시트로 연 주문의 마지막 시작 취소 6 → 8(회차 · 마지막 시작 이벤트
#: 읽기 2) · 되돌림 6 → 18(읽기 2 + 주문 쓰기 한 번 10 — 주문 다시 잠금 · 저장 훅 3 · 주문 UPDATE · 영수증 · 읽기 자원 · 이벤트 INSERT ·
#: 되돌림 감사 INSERT · 회차 UPDATE). 첫 카드 제작 시작이 더하는 것과 같은 크기다(그쪽은 회차 INSERT, 이쪽은 회차 UPDATE).
READ_ONLY_EXTRA = 2
ROLLBACK_EXTRA_CAP = 14


def _measure(client, monkeypatch, prepare, press, *, planner: bool) -> int:
    with monkeypatch.context() as patch:
        if not planner:
            patch.setattr(module("part_mark_write"), "plan_start_rollback", lambda *args, **kwargs: None)
        order = prepare()
        resp, n = _count_queries(lambda: press(order))
    assert resp.status_code == 200, resp.get_json()
    return n
