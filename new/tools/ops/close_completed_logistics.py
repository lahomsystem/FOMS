"""완료된 주문에 남은 '설치예정 · 출고 대기' 표시를 닫는 정리 스크립트(설계서 2026-12-21-close-logistics-on-complete).

이제는 완료를 누르면 물류 겹이 함께 닫힌다. 그 전에 완료된 주문 가운데 상태 칸이 아직 SCHEDULED ·
SHIPPED_PENDING 으로 남아 완료 탭에서 빠진 주문(운영 12-21 기준 6367 한 건)을 같은 정식 전이로 닫는다.

* 기본은 dry-run — 대상 주문 번호와 지금 물류 값만 찍는다. 고객 이름 · 전화 · DB 주소는 찍지 않는다.
* ``--apply`` 를 줄 때만 쓴다. 앱의 정본 :func:`close_logistics_on_complete`(SET_LOGISTICS_STATUS → NONE)를
  그대로 써서 전이 영수증 · 이벤트가 남고, 상태 칸은 계산으로 '완료'가 된다.
* ``--order-id`` 를 주면 그 주문만 본다. 주문 한 건마다 따로 커밋한다.

사용:
    python tools/ops/close_completed_logistics.py
    python tools/ops/close_completed_logistics.py --order-id 6367 --apply --actor-user-id <처리자 user id>
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from foms.services.db_url_resolver import prepare_database_url_env, sqlalchemy_url  # noqa: E402
from foms.services.orders.cs_complete_service import close_logistics_on_complete  # noqa: E402
from foms.services.orders.order_transition_service import TransitionError  # noqa: E402
from foms.services.orders.revision import RevisionError  # noqa: E402
from foms.services.orders.state_axes import read_logistics, read_main_stage  # noqa: E402
from models import Order, User  # noqa: E402

#: 옛 상태 칸에 남아 물류 겹으로 읽히는 값.
STUCK_STATUSES = ("SCHEDULED", "SHIPPED_PENDING")


def candidates(session: Session, order_id: Optional[int] = None) -> list[dict[str, Any]]:
    """본 흐름은 완료인데 물류 겹이 남은 주문(번호와 물류 값만)."""
    query = select(Order).where(Order.not_deleted_filter()).where(Order.status.in_(STUCK_STATUSES))
    if order_id is not None:
        query = query.where(Order.id == order_id)
    rows = session.scalars(query.order_by(Order.id)).all()
    return [{"order_id": o.id, "logistics": read_logistics(o)}
            for o in rows if read_main_stage(o) == "COMPLETED" and read_logistics(o) != "NONE"]


def run(session: Session, *, apply: bool, actor_user_id: Optional[int] = None,
        order_id: Optional[int] = None) -> dict[str, Any]:
    """대상을 살피고(dry-run) ``apply`` 면 물류 겹을 닫는다.

    Returns:
        ``{"rows", "closed", "failed"}`` — ``rows`` 는 :func:`candidates` 결과, 나머지는 주문 번호 목록.
    """
    if apply:
        if actor_user_id is None:
            raise ValueError("--apply 에는 --actor-user-id 가 필요합니다.")
        if session.get(User, actor_user_id) is None:
            raise ValueError(f"처리자 user id {actor_user_id} 를 찾지 못했습니다.")
    rows = candidates(session, order_id)
    closed: list[int] = []
    failed: list[int] = []
    if apply:
        for row in rows:
            order = session.get(Order, row["order_id"])
            try:
                close_logistics_on_complete(session, order, actor_user_id)
            except (TransitionError, RevisionError):
                session.rollback()
                failed.append(row["order_id"])
                continue
            session.commit()
            closed.append(row["order_id"])
    return {"rows": rows, "closed": closed, "failed": failed}


def print_report(result: dict[str, Any], *, apply: bool) -> None:
    """건수와 주문 번호만 찍는다."""
    rows = result["rows"]
    mode = "적용" if apply else "미리 보기(dry-run)"
    listed = ", ".join(f"#{r['order_id']}({r['logistics']})" for r in rows) or "없음"
    print(f"[{mode}] 완료됐는데 설치예정 · 출고 대기 표시가 남은 주문 {len(rows)}건: {listed}")
    if apply:
        print(f"  닫음 {len(result['closed'])}건: " + (", ".join(f"#{i}" for i in result["closed"]) or "없음"))
        if result["failed"]:
            print(f"  닫지 못함 {len(result['failed'])}건: " + ", ".join(f"#{i}" for i in result["failed"]))
    elif rows:
        print("실제로 닫으려면 --apply --actor-user-id <처리자 user id> 를 붙이세요.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="완료된 주문에 남은 설치예정 · 출고 대기 표시를 닫는다(기본 dry-run)")
    parser.add_argument("--apply", action="store_true", help="실제로 닫는다")
    parser.add_argument("--actor-user-id", type=int, default=None, help="처리자 user id(--apply 때 필수)")
    parser.add_argument("--order-id", type=int, default=None, help="이 주문만 본다")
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
                result = run(session, apply=args.apply, actor_user_id=args.actor_user_id,
                             order_id=args.order_id)
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 2
    finally:
        engine.dispose()
    print_report(result, apply=args.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
