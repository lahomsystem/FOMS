"""회사 지식 — 두 벌 지식을 하나로 합치는 '합치기 카드'를 승인 대기에 올리는 관리자 스크립트(설계 글
``docs/specs/2026-11-29-brain-merge-card_SPEC.md`` 5절 · 사장님 11-29 "합치기 카드 새로 만들기" · "라홈만 하자").

**기본은 미리 돌려 보기다**: 묶음 파일(저장소 밖 JSON — 사람 세션이 지식 전체를 읽어 만든 것)
``{"groups": [{"keep": "<키>", "retire": ["<키>", …], "text": "<남길 글, 없으면 지금 글>", "why": "<까닭>"}]}`` 을 읽어 묶음마다
합치기 카드를 저장점 안에서 끝까지 만들어 보고 되돌린 뒤 **수만** 낸다(만들 수 · 막힌 까닭 코드별 수 · 옮김 / 뺌 / 그대로 연결
수 — 글 · 이름 · 금액은 내지 않는다). ``--apply`` 를 줘야 넣는다. **넣어도 카드일 뿐이다** — 사장님이 승인 대기에서 한 장씩 봐야
반영된다(바로 넣지 않고 한꺼번에 승인하지 않는다).

- 만드는 길은 :func:`foms.services.brain.merge_plan.propose_merge` 하나(막기 · 숫자 · 다른 이름 규칙은 그 모듈 머리말).
- 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정을 그대로 쓴다 — local · staging 밖은
  ``--i-have-owner-approval`` 없이 넣지 않는다(미리 돌려 보기는 쓰기 0 이라 막지 않는다).
- **하루 상한** ``--max-per-day``(기본 10): 그날(한국 날) 이미 만든 합치기 카드 수를 세어 넘는 묶음은 ``left`` 로만 센다.
  다시 돌려도 열린 같은 카드는 또 만들지 않는다(``already_open``).

사용 예 (Git Bash — 표준 입력 ``<`` 은 PowerShell 5.x 에 없다)::

    python scripts/maintenance/brain_merge_cards.py --groups <묶음 JSON>
    python scripts/maintenance/brain_merge_cards.py --groups <묶음 JSON> --apply --max-per-day 5
    railway ssh -s web -e production -- python scripts/maintenance/brain_merge_cards.py --groups - < <묶음 JSON>
"""
import argparse
import datetime
import importlib.util
import json
import os
import sys
from collections import Counter
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from sqlalchemy import func, select  # noqa: E402

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.persistence.brain.models import BrainChange  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain.constants import CHANGE_OPEN, MERGE_ACTION  # noqa: E402
from foms.services.brain.errors import BrainError, BrainGateError, BrainMergeBlockedError  # noqa: E402
from foms.services.brain.merge_plan import plan_moves, propose_merge  # noqa: E402
from foms.services.brain.store import current_object, kst_day  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1
MAX_PER_DAY = 10
_KST = datetime.timedelta(hours=9)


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
    parser = argparse.ArgumentParser(description="master brain — file merge cards (keep one, retire the copies) from a "
                                                 "session-made groups file for the owner to approve (default dry-run).")
    parser.add_argument("--groups", required=True, help="묶음 JSON 경로(저장소 밖 — '-' 는 표준 입력)")
    parser.add_argument("--apply", action="store_true", help="실제로 카드를 올린다(기본은 미리 돌려 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 넣을 때 꼭: 사장님이 미리 돌려 본 수를 보고 넣으라고 했다")
    parser.add_argument("--max-per-day", dest="max_per_day", type=int, default=MAX_PER_DAY,
                        help=f"그날(한국 날) 올리는 합치기 카드 수 상한(기본 {MAX_PER_DAY})")
    return parser.parse_args(argv)


def read_groups(path: str) -> list:
    """묶음 파일(UTF-8 JSON — 앞 BOM 은 된다). ``-`` 이면 표준 입력. 오류에는 파일 글을 싣지 않는다."""
    try:
        if path == "-":
            plan = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        else:
            with open(path, "r", encoding="utf-8-sig") as handle:
                plan = json.load(handle)
    except (OSError, ValueError):
        raise Refused("GROUPS_UNREADABLE", "묶음 파일을 읽지 못했다(경로 · JSON 꼴)") from None
    if not isinstance(plan, dict) or not isinstance(plan.get("groups"), list):
        raise Refused("GROUPS_UNREADABLE", "묶음 파일이 groups 목록이 있는 JSON 객체가 아니다")
    return plan["groups"]


def made_today(session: Any, now: datetime.datetime) -> int:
    """그날(한국 날) 이미 만든 합치기 카드 수."""
    start = datetime.datetime.combine(kst_day(now), datetime.time()) - _KST
    return int(session.execute(select(func.count(BrainChange.id)).where(
        BrainChange.action == MERGE_ACTION, BrainChange.created_at >= start)).scalar() or 0)


def _open_card(session: Any, keep: Any) -> bool:
    """그 남길 지식에 열린 합치기 카드가 이미 있나(다시 돌려도 겹치지 않게)."""
    return session.execute(select(BrainChange.id).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.action == MERGE_ACTION,
        BrainChange.item_key == keep).limit(1)).first() is not None


def _codes(exc: BrainError) -> list[str]:
    """막힌 까닭 코드(글 없음)."""
    if isinstance(exc, BrainMergeBlockedError):
        return list(exc.reasons)
    if isinstance(exc, BrainGateError):
        return [f"gate_{name}" for name in exc.failed]
    return [exc.code.removeprefix("BRAIN_").lower()]


def _one(session: Any, group: Any, now: datetime.datetime, links: Counter) -> None:
    """묶음 하나 — 카드 하나를 만들고 그 연결 가름을 센다(꼴이 틀리면 BrainError)."""
    if not isinstance(group, dict):
        raise BrainMergeBlockedError(["group_shape"])
    text = group.get("text") if isinstance(group.get("text"), str) and group.get("text").strip() else None
    propose_merge(session, keep=group.get("keep"), retire=group.get("retire"), text=text,
                  reason=group.get("why") if isinstance(group.get("why"), str) else "", now=now)
    keep = current_object(session, group["keep"])
    retired = [current_object(session, key) for key in group["retire"]]
    links.update(move.verdict for move in plan_moves(session, keep, retired, kst_day(now)))


def run_groups(session: Any, groups: list, *, now: datetime.datetime, apply: bool,
               max_per_day: int = MAX_PER_DAY) -> dict:
    """묶음마다 카드를 만든다(모듈 설명). ``apply`` 가 아니면 저장점째 되돌린다(쓰기 0). 수 · 코드만 돌려준다."""
    if max_per_day < 0:
        raise Refused("MAX_PER_DAY", "--max-per-day 는 0 이상")
    blocked, links = Counter(), Counter()
    made = left = 0
    room = max(0, max_per_day - made_today(session, now))
    outer = session.begin_nested()
    try:
        for group in groups:
            keep = group.get("keep") if isinstance(group, dict) else None
            if isinstance(keep, str) and _open_card(session, keep):
                blocked["already_open"] += 1
                continue
            if made >= room:
                left += 1
                continue
            try:
                with session.begin_nested():
                    _one(session, group, now, links)
                made += 1
            except BrainError as exc:
                blocked.update(_codes(exc))
    finally:
        if apply:
            outer.commit()
        else:
            outer.rollback()
    if apply:
        session.commit()
    return {"applied": bool(apply), "groups": len(groups), "made": made, "left": left, "room": room,
            "blocked": dict(sorted(blocked.items())), "links": {k: links.get(k, 0) for k in ("move", "drop", "stay")}}


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 넣음), 1 = 쓰지 않고 멈춤(운영 막기 · 묶음 파일 · 인자 꼴).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 넣지 않는다")
        groups = read_groups(args.groups)
        with app.app_context():
            try:
                out.update(run_groups(db_session, groups, now=now_utc_naive(), apply=args.apply,
                                      max_per_day=args.max_per_day))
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
