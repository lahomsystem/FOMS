"""회사 지식 — 제안함 '저절로' 카드를 사람 손 없이 넣고(밤마다), 한 주에 한 번 다시 확인하는 관리자 스크립트(설계 글
``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 5 · D360 ~ D364).

**기본은 미리 돌려 보기다**: 저장점 안에서 넣어 보고 되돌린 뒤 수만 낸다(글 · 이름 · 금액은 내지 않는다). ``--apply`` 를 줘야 쓴다.

- 기본(밤마다): 가르기(:func:`foms.services.brain.sure.lane_of`)가 ``auto`` 로 가른 열린 카드만, 기존 반영 길로 ``--limit`` 장(기본 30)까지.
  금액 · 수량 · 필요 · 제외 · 사장님 결정 · 답 틀 글은 한 번도 넣지 않는다(가르기가 한 장씩으로 보낸다). 자세히는
  :mod:`foms.services.brain.auto_lane`.
- ``--weekly``(한 주에 한 번): 지난 7일에 저절로 넣은 연결 5장을 다시 확인 카드로 올리고, 같은 종류에서 사람이 '아니요'를 2장 넘게
  하면 그 종류의 저절로 넣기를 끈다. 자세히는 :mod:`foms.services.brain.auto_recheck`.
- ``--turn-on 종류`` 끈 종류를 다시 켠다(그 뒤의 '아니요'만 다시 센다).
- 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정을 그대로 쓴다 — local · staging 밖은
  ``--i-have-owner-approval`` 없이 쓰지 않는다(미리 돌려 보기는 쓰기 0 이라 막지 않는다).

12-08 사장님 결정으로 FOMS-cron 에 걸었다 — 따로 등록하는 것이 아니라 ``tools/cron/nightly.py`` 의 ``NIGHTLY_STEPS`` 두 단계다
(밤마다 ``--apply``, 월요일 밤만 ``--weekly --apply --only-weekday 0``). cron 이 한국 02:00 한 번만 돌아 두 단계 다 그 시각에 돈다.
``--only-weekday`` 는 한국 날짜의 요일(월 0 ~ 일 6)이 다르면 아무것도 하지 않고 정상 종료한다(주 1회를 매일 밤 단계에서 거르는 장치).

사용 예 (Git Bash)::

    python scripts/maintenance/brain_auto_lane.py
    python scripts/maintenance/brain_auto_lane.py --apply --limit 30
    python scripts/maintenance/brain_auto_lane.py --weekly --apply
"""
import argparse
import importlib.util
import json
import os
import sys
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain.auto_lane import LIMIT, run_auto  # noqa: E402
from foms.services.brain.auto_recheck import run_weekly  # noqa: E402
from foms.services.brain.auto_switch import turn_on  # noqa: E402
from foms.services.brain.errors import BrainError  # noqa: E402
from foms.services.datetime_kst import get_today_kst, now_utc_naive  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1


def _knowledge_tool() -> Any:
    """기준 답 관리자 스크립트(환경 판정 · 멈춤 까닭)를 그대로 불러 쓴다."""
    path = os.path.join(ROOT, "tools", "ops", "cs_agent_knowledge.py")
    spec = importlib.util.spec_from_file_location("cs_agent_knowledge_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _knowledge_tool()
Refused = TOOL.Refused


def parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    """CLI 인자."""
    parser = argparse.ArgumentParser(description="master brain — put in the cards the lane model calls 'auto' "
                                                 "(nightly) and recheck them weekly (default dry-run).")
    parser.add_argument("--apply", action="store_true", help="실제로 쓴다(기본은 미리 돌려 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 쓸 때 꼭: 사장님이 미리 돌려 본 수를 보고 하라고 했다")
    parser.add_argument("--limit", type=int, default=LIMIT, help=f"한 번에 넣는 카드 수 상한(기본 {LIMIT})")
    parser.add_argument("--weekly", action="store_true", help="한 주 다시 확인(5장 올리기 · 아니요가 많은 종류 끄기)")
    parser.add_argument("--only-weekday", dest="only_weekday", type=int, choices=range(7), metavar="0-6",
                        help="한국 날짜의 요일(월 0 ~ 일 6)이 이 값이 아니면 아무것도 하지 않고 정상 종료(밤 러너의 주 1회용)")
    parser.add_argument("--turn-on", dest="turn_on", metavar="KIND", help="끈 연결 종류를 다시 켠다(예 applies_to)")
    return parser.parse_args(argv)


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 넣음 · 켬), 1 = 쓰지 않고 멈춤(운영 막기 · 인자 꼴).
    """
    args = parse_args(argv)
    if args.only_weekday is not None and get_today_kst().weekday() != args.only_weekday:
        _print({"ok": True, "applied": False, "skipped": "weekday", "only_weekday": args.only_weekday})
        return EXIT_OK
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 쓰지 않는다")
        if args.limit < 0:
            raise Refused("ARGS", "--limit 은 0 이상")
        with app.app_context():
            try:
                now = now_utc_naive()
                if args.turn_on:
                    turn_on(db_session, args.turn_on, now=now)
                    (db_session.commit if args.apply else db_session.rollback)()
                    out.update(applied=bool(args.apply), turned_on=args.turn_on)
                elif args.weekly:
                    out.update(run_weekly(db_session, now=now, apply=args.apply))
                else:
                    out.update(run_auto(db_session, now=now, limit=args.limit, apply=args.apply))
            finally:
                db_session.rollback()  # 미리 돌려 보기 · 멈춤의 트랜잭션을 닫는다(쓴 것은 이미 커밋)
                db_session.remove()
    except (Refused, BrainError) as exc:
        out.update(ok=False, error=getattr(exc, "code", "ERROR"), message=str(exc))
        _print(out)
        return EXIT_REFUSED
    out["ok"] = True
    _print(out)
    return EXIT_OK


def _print(out: dict) -> None:
    """JSON 출력(PS-ENC-01 — cp949 콘솔에서도 한글이 깨지지 않게 UTF-8 로)."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    sys.exit(run())
