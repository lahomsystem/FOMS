"""나눠 시공 주문의 날짜 완료 표시 하나를 지우는 운영 도구(Opus 검토 빈틈 7).

밤 자동 넘김이나 잘못 누른 [12/16 제작 완료]를 화면 없이 되돌릴 때 쓴다. "주문 번호 + 날짜" 하나만 지운다.
판정 · 지우기 · 기록은 :mod:`foms.services.production.date_done_clear` 에 있다.

* 기본은 미리 보기 — 지울 표시(누가 · 언제 · 어느 길로)만 찍고 아무것도 안 쓴다.
* ``--apply --actor-user-id <처리자>`` — 실제로 지운다(버전 +1 · 주문 이력에 ``PRODUCTION_DATE_UNCOMPLETED`` 한 줄, ``source=ops_cli``).
* 생산 단계 주문만 지운다. 시공 대기로 넘어간 주문은 화면의 [완료 취소]로 되돌린다(날짜 표시도 함께 지워진다).
* 앱을 띄우지 않고 DB 세션만 연다(``exclude_blank_drawing_sheets.py`` 와 같은 방식) — 알림 · 외부 발송이 깨어나지 않는다.
  DB 주소는 환경변수로만 받는다(``DATABASE_URL`` · ``PG*`` — :func:`prepare_database_url_env`).

사용:
    python tools/ops/clear_production_date_done.py --order-id 6385 --date 2026-12-16
    python tools/ops/clear_production_date_done.py --order-id 6385 --date 2026-12-16 --apply --actor-user-id <처리자 user id>
"""

from __future__ import annotations

import argparse
import datetime
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from foms.services.db_url_resolver import prepare_database_url_env, sqlalchemy_url  # noqa: E402
from foms.services.production import date_done_clear as clearing  # noqa: E402
from models import User  # noqa: E402

MESSAGES = {
    clearing.NOT_FOUND: "주문을 찾지 못했습니다(없거나 삭제된 주문).",
    clearing.NOT_PRODUCTION: "생산 단계 주문이 아니라 건너뜁니다(지금 단계 {stage}). 시공 대기면 화면의 [완료 취소]로 되돌리세요.",
    clearing.NO_MARK: "그 날 완료 표시가 없습니다. 지울 것이 없습니다.",
    clearing.WOULD_CLEAR: "지울 표시: {who} · {at} · {source}. 실제로 지우려면 --apply --actor-user-id <처리자 user id> 를 붙이세요.",
    clearing.CLEARED: "지웠습니다: {who} · {at} · {source}. 주문 이력에 남겼습니다.",
}


def parse_day(raw: str) -> str:
    """``YYYY-MM-DD`` 만 받는다(없는 날이면 argparse 오류)."""
    try:
        return datetime.date.fromisoformat(raw.strip()).isoformat()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"날짜는 2026-12-16 꼴로 적어 주세요: {raw}") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="나눠 시공 주문의 날짜 완료 표시 하나를 지운다(기본은 미리 보기)")
    parser.add_argument("--order-id", type=int, required=True, help="주문 번호")
    parser.add_argument("--date", type=parse_day, required=True, help="지울 날(YYYY-MM-DD)")
    parser.add_argument("--apply", action="store_true", help="실제로 지운다")
    parser.add_argument("--actor-user-id", type=int, default=None, help="처리자 user id(--apply 때 필수)")
    return parser


def _run(session: Session, args: argparse.Namespace) -> int:
    actor = None
    if args.apply:
        actor = session.get(User, args.actor_user_id)
        if actor is None:
            print(f"처리자 user id {args.actor_user_id} 를 찾지 못했습니다.", file=sys.stderr)
            return 2
    result = clearing.clear_date_mark(session, args.order_id, args.date, actor, apply=bool(args.apply))
    entry = result["entry"] or {}
    text = MESSAGES[result["status"]].format(stage=result["stage"], who=entry.get("by_name") or "-",
                                             at=entry.get("at") or "-", source=entry.get("source") or "-")
    print(f"[{'적용' if args.apply else '미리 보기'}] 주문 #{args.order_id} · {args.date}")
    print(f"  {text}")
    return 0 if result["status"] in (clearing.WOULD_CLEAR, clearing.CLEARED, clearing.NO_MARK) else 1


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
            return _run(session, args)
    finally:
        engine.dispose()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
