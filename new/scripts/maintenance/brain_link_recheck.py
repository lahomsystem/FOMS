"""회사 지식 — 11월 13일 측정 계정이 대신 승인한 ⑥ 연결을 사장님이 다시 보게 '다시 보기 카드'를 올리는 관리자 스크립트(설계 글
``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 3단계 · 사장님 11-29 "추천대로 만들기" · 원장 D318).

**기본은 미리 돌려 보기다**: 표본(기본 30장 — 시작 글에 대상 이름이 없는 것 20 + 있는 것 10, 짝마다 고르게 · 씨앗 값 고정)을
골라 저장점 안에서 카드를 만들어 보고 되돌린 뒤 **수만** 낸다(글 · 이름 · 금액은 내지 않는다). ``--apply`` 를 줘야 넣는다.
**넣어도 카드일 뿐이다** — 사장님이 승인 대기 ⑥ 에서 한 장씩 맞아요 · 옮기기 · 빼기를 고른다.

- 고르는 법 · 카드 꼴 · 하루 상한 · 재는 것은 :mod:`foms.services.brain.link_recheck` 머리말.
- 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정을 그대로 쓴다 — local · staging 밖은
  ``--i-have-owner-approval`` 없이 넣지 않는다(미리 돌려 보기는 쓰기 0 이라 막지 않는다).
- **하루 상한** ``--max-per-day``(기본 10 — 사장님 하루 20장 가운데 다시 보기 몫): 그날(한국 날) 이미 올린 다시 보기 카드 수를
  빼고 남은 만큼만 올린다. 다시 돌려도 이미 카드를 만든 연결은 또 만들지 않는다.
- ``--withdraw`` 열린 다시 보기 카드를 모두 닫는다(되돌리기 — 설계 글 8절). ``--report`` 맞음 · 틀림 · 옮김 수와 윌슨 아래 끝.

사용 예 (Git Bash)::

    python scripts/maintenance/brain_link_recheck.py
    python scripts/maintenance/brain_link_recheck.py --apply --max-per-day 10
    python scripts/maintenance/brain_link_recheck.py --report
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
from foms.services.brain.constants import RECHECK_PER_DAY  # noqa: E402
from foms.services.brain.errors import BrainError  # noqa: E402
from foms.services.brain.link_recheck import SAMPLE_SIZE, SEED, report, run_recheck, withdraw  # noqa: E402
from foms.services.brain.metrics import measure_ids  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402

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
    parser = argparse.ArgumentParser(description="master brain — file recheck cards for the rule links the measurement "
                                                 "account approved on 2026-11-13 (default dry-run).")
    parser.add_argument("--apply", action="store_true", help="실제로 카드를 올린다(기본은 미리 돌려 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 넣을 때 꼭: 사장님이 미리 돌려 본 수를 보고 넣으라고 했다")
    parser.add_argument("--max-per-day", dest="max_per_day", type=int, default=RECHECK_PER_DAY,
                        help=f"그날(한국 날) 올리는 다시 보기 카드 수 상한(기본 {RECHECK_PER_DAY})")
    parser.add_argument("--size", type=int, default=SAMPLE_SIZE, help=f"표본 수(기본 {SAMPLE_SIZE})")
    parser.add_argument("--seed", type=int, default=SEED, help="씨앗 값(같은 값이면 같은 표본)")
    parser.add_argument("--withdraw", action="store_true", help="열린 다시 보기 카드를 모두 닫는다")
    parser.add_argument("--report", action="store_true", help="결과 수 · 윌슨 아래 끝만 낸다(쓰기 0)")
    return parser.parse_args(argv)


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 넣음 · 결과), 1 = 쓰지 않고 멈춤(운영 막기 · 인자 꼴).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        writes = args.apply and not args.report
        if writes and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 넣지 않는다")
        if args.max_per_day < 0 or args.size < 1:
            raise Refused("ARGS", "--max-per-day 는 0 이상 · --size 는 1 이상")
        with app.app_context():
            try:
                now = now_utc_naive()
                if args.report:
                    out.update(report(db_session))
                elif args.withdraw:
                    out.update(withdraw(db_session, now=now, apply=writes))
                else:
                    out.update(run_recheck(db_session, now=now, measure=measure_ids(db_session), apply=writes,
                                           max_per_day=args.max_per_day, size=args.size, seed=args.seed))
            finally:
                db_session.rollback()  # 미리 돌려 보기 · 멈춤의 트랜잭션을 닫는다(넣은 것은 이미 커밋)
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
