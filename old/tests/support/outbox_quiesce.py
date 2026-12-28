"""PG 시험 도우미 — 남이 남긴 outbox 를 가라앉힌다(복사본을 모았다)."""

from __future__ import annotations

from sqlalchemy import text

from foms.services.datetime_kst import now_utc_naive


def quiesce_outbox(pg_engine) -> None:
    """다른 테스트가 남긴 PENDING/PROCESSING/DEAD outbox 를 recent DONE 으로 중립화한다."""
    now = now_utc_naive()
    with pg_engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE domain_side_effect_outbox "
                "SET status='DONE', completed_at=:now, dead_at=NULL, "
                "    lease_owner_hash=NULL, lease_token=NULL, lease_expires_at=NULL "
                "WHERE status IN ('PENDING','PROCESSING','DEAD')"
            ),
            {"now": now},
        )
