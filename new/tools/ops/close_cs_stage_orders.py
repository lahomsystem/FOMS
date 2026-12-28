"""CS 단계에 남은 주문을 완료로 넘기는 정리 스크립트(2026-12-14 사장님 "workflow >cs 확인은 빼자").

시공 완료가 이제 바로 ``COMPLETED`` 로 가므로, 옛 규칙으로 ``CS`` 단계에 머문 주문을 한꺼번에 완료로 넘긴다
(질문 창 답 — "한꺼번에 완료로", AS 가 열린 주문은 남겨 뒀다가 AS 가 끝나면 넘긴다, 넘기기 전에 건수 보고).

* 기본은 dry-run — 넘길 주문 · 남길 주문의 건수와 주문 번호, AS 열림 · 보류 · 남은 제품 여부만 찍는다.
  고객 이름 · 전화 · DB 주소는 찍지 않는다.
* ``--apply`` 를 줄 때만 쓴다. 넘기는 길은 앱의 정본
  :func:`foms.services.orders.construction_finish_service.close_main_flow` 를 그대로 쓴다 — CS 퀘스트 승인
  게이트는 건너뛰고, 차수 닫기 · 진행 기록 · 평면 칸 · 감사 · 전이 영수증 · 이벤트는 CS 완료와 똑같이 남는다.
  보류 중 · AS 가 열린 주문은 건너뛰고 그대로 둔다(CS 단계라 남은 제품 문지기는 쉰다).
* 주문 한 건마다 따로 커밋한다. 중간에 끊겨도 다시 돌리면 남은 것만 넘긴다(이미 완료면 대상이 아니다).
* DB 주소는 환경변수로만 받는다(``DATABASE_URL`` · ``PG*`` — :func:`prepare_database_url_env`).

사용:
    python tools/ops/close_cs_stage_orders.py
    python tools/ops/close_cs_stage_orders.py --apply --actor-user-id <처리자 user id>
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from sqlalchemy import create_engine, or_, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from foms.services.db_url_resolver import prepare_database_url_env, sqlalchemy_url  # noqa: E402
from foms.services.orders.construction_finish_service import (  # noqa: E402
    OPEN_AS_STATUSES,
    close_main_flow,
)
from foms.services.orders.order_transition_service import TransitionError  # noqa: E402
from foms.services.orders.revision import RevisionError  # noqa: E402
from foms.services.orders.state_axes import read_as_status, read_hold, read_main_stage  # noqa: E402
from models import Order, User  # noqa: E402

#: 진행 기록 · 감사에 남길 한 줄.
CLOSE_NOTE = "CS 단계 정리 -> 최종 완료"


def _candidates(session: Session) -> list[Order]:
    """삭제되지 않았고 본 흐름 단계가 CS 인 주문(평면 칸 · status 어느 쪽이든 CS 면 후보, 최종 판정은 workflow)."""
    rows = session.scalars(
        select(Order)
        .where(Order.not_deleted_filter())
        .where(or_(Order.erp_stage_code == "CS", Order.status == "CS"))
        .order_by(Order.id)
    ).all()
    return [o for o in rows if read_main_stage(o) == "CS"]


def classify(order: Order) -> dict[str, Any]:
    """주문 한 건을 넘길지 남길지 가른다(이름 · 전화 없이 번호와 표식만).

    Returns:
        ``{"order_id", "hold", "as_open", "close"}``.
    """
    hold = read_hold(order) == "HELD"
    as_open = read_as_status(order) in OPEN_AS_STATUSES
    return {
        "order_id": order.id,
        "hold": hold,
        "as_open": as_open,
        "close": not (hold or as_open),
    }


def run(session: Session, *, apply: bool, actor_user_id: Optional[int] = None) -> dict[str, Any]:
    """CS 단계 주문을 살피고(dry-run) ``apply`` 면 완료로 넘긴다.

    Args:
        session: DB 세션(``apply`` 면 주문마다 커밋한다).
        apply: True 면 실제로 넘긴다.
        actor_user_id: 처리자 user id(``apply`` 때 필수 — 전이 영수증 작성자).

    Returns:
        ``{"rows", "closed", "skipped", "failed"}`` — ``rows`` 는 :func:`classify` 결과 목록, 나머지는 주문 번호 목록.
    """
    actor = None
    if apply:
        if actor_user_id is None:
            raise ValueError("--apply 에는 --actor-user-id 가 필요합니다.")
        actor = session.get(User, actor_user_id)
        if actor is None:
            raise ValueError(f"처리자 user id {actor_user_id} 를 찾지 못했습니다.")
    rows = [classify(o) for o in _candidates(session)]
    closed: list[int] = []
    skipped: list[int] = [r["order_id"] for r in rows if not r["close"]]
    failed: list[int] = []
    if apply:
        for row in rows:
            if not row["close"]:
                continue
            order = session.get(Order, row["order_id"])
            try:
                done = close_main_flow(session, order, actor_user=actor, actor_user_id=actor.id,
                                       note=CLOSE_NOTE)
            except (TransitionError, RevisionError):
                session.rollback()
                failed.append(row["order_id"])
                continue
            if done:
                session.commit()
                closed.append(row["order_id"])
            else:
                # 살핀 뒤 사람이 보류 · AS 를 건 주문 — 그대로 둔다.
                session.rollback()
                skipped.append(row["order_id"])
    return {"rows": rows, "closed": closed, "skipped": sorted(skipped), "failed": failed}


def _ids(rows: list[dict[str, Any]], key: str) -> str:
    picked = [f"#{r['order_id']}" for r in rows if r[key]]
    return ", ".join(picked) if picked else "없음"


def print_report(result: dict[str, Any], *, apply: bool) -> None:
    """건수와 주문 번호만 찍는다(고객 이름 · 전화 · DB 주소는 찍지 않는다)."""
    rows = result["rows"]
    to_close = [r for r in rows if r["close"]]
    mode = "적용" if apply else "미리 보기(dry-run)"
    print(f"[{mode}] CS 단계 주문 {len(rows)}건 — 완료로 넘길 주문 {len(to_close)}건, 남길 주문 {len(rows) - len(to_close)}건")
    print(f"  넘길 주문: {_ids(rows, 'close')}")
    print(f"  AS 가 열려 있어 남김: {_ids(rows, 'as_open')}")
    print(f"  보류 중이라 남김: {_ids(rows, 'hold')}")
    if apply:
        print(f"  완료로 넘김 {len(result['closed'])}건: "
              + (", ".join(f"#{i}" for i in result["closed"]) or "없음"))
        if result["failed"]:
            print(f"  넘기지 못함(단계가 바뀌었거나 초안) {len(result['failed'])}건: "
                  + ", ".join(f"#{i}" for i in result["failed"]))
    elif to_close:
        print("실제로 넘기려면 --apply --actor-user-id <처리자 user id> 를 붙이세요.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CS 단계에 남은 주문을 완료로 넘긴다(기본 dry-run)")
    parser.add_argument("--apply", action="store_true", help="실제로 완료로 넘긴다")
    parser.add_argument("--actor-user-id", type=int, default=None, help="처리자 user id(--apply 때 필수)")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """엔트리포인트. DB 주소는 환경변수로만 받고 찍지 않는다."""
    args = build_parser().parse_args(argv)
    if args.apply and args.actor_user_id is None:
        print("--apply 에는 --actor-user-id 가 필요합니다.", file=sys.stderr)
        return 2
    url = prepare_database_url_env()
    if not url:
        print("DB 주소 환경변수(DATABASE_URL 또는 PG*)가 없습니다.", file=sys.stderr)
        return 2
    engine = create_engine(sqlalchemy_url(url), future=True)
    try:
        with Session(engine) as session:
            try:
                result = run(session, apply=args.apply, actor_user_id=args.actor_user_id)
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 2
    finally:
        engine.dispose()
    print_report(result, apply=args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
