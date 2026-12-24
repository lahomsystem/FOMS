"""AI 시험 — 시험 문제(시험용으로 떼어 둔 상담 차례)마다 사장님이 확인한 능력 질문 번호를 설정 한 줄에 넣는 관리자 스크립트(설계 글
``docs/specs/2026-11-29-brain-cq-ruler_SPEC.md`` 2단계 · 5.3 · 사장님 11-29 '정답 지식 초안과 같은 목록에서 틀린 번호만').

**기본은 미리 돌려 보기다**: 확인된 번호 파일(저장소 밖 JSON — ``{"items": [{"turn_id": <차례 번호>, "cq": ["S05", …]}, …]}``,
빈 목록 = '번호 없음'으로 확인됨)을 읽어 막기를 다 본 뒤 **수만** 낸다(문제 수 · 번호 있음 · 없음 · 닿는 질문 수 · 새로 · 바뀜 —
글 · 이름 없음). ``--apply`` 를 줘야 넣는다. 넣는 곳은 SystemSetting :data:`foms.services.ai_staff.evals_cq.TAGS_KEY` 한 줄
(``tags`` · ``confirmed_at`` · ``confirmed_by``)이고, 있던 번호에 더한다(같은 차례는 새 값 — ``--replace`` 면 통째로 바꾼다).

- 막기(하나라도 걸리면 아무것도 쓰지 않는다): 모르는 질문 번호 · 문제당 셋 이상 · 시험용 차례가 아닌 차례 · 같은 차례 두 번 · 꼴.
- ``--apply`` 는 ``--confirmed-by <사람 번호>`` 가 꼭 — 켜진 내부 ADMIN(번호를 확인해 준 사장님)이어야 한다.
- 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정 — local · staging 밖은 ``--i-have-owner-approval``
  없이 넣지 않는다(미리 돌려 보기는 쓰기 0 이라 막지 않는다). 감사 줄 ``AI_STAFF_EVAL_CQ_TAGS``(수만).

사용 예 (Git Bash — 표준 입력 ``<`` 은 PowerShell 5.x 에 없다)::

    python scripts/maintenance/eval_cq_tags.py --tags <확인된 번호 JSON>
    python scripts/maintenance/eval_cq_tags.py --tags <확인된 번호 JSON> --apply --confirmed-by <사장님 번호>
    railway ssh -s web -e production -- python scripts/maintenance/eval_cq_tags.py --tags - < <확인된 번호 JSON>
"""
import argparse
import datetime
import importlib.util
import json
import os
import sys
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm.attributes import flag_modified  # noqa: E402

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.ai_staff.evals_cq import MAX_TAGS, TAGS_KEY, read_tags  # noqa: E402
from foms.services.audit_writer import normalize_security_detail  # noqa: E402
from foms.services.brain.ontology_cqs import CQS  # noqa: E402
from foms.services.brain.scope import viewer_of  # noqa: E402
from foms.services.brain.store import kst_day  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402
from models import CsAgentTurn, SecurityLog, SystemSetting, User  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1
AUDIT = "AI_STAFF_EVAL_CQ_TAGS"
KNOWN = frozenset(cq.cq_id for cq in CQS)
_DESCRIPTION = "AI 직원 — 시험 문제(차례 번호)마다 사장님이 확인한 능력 질문 번호(설계 글 2026-11-29-brain-cq-ruler 5.3 — 글 없음)"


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
    parser = argparse.ArgumentParser(description="AI exam — store owner-confirmed competency-question numbers per held-out "
                                                 "exam turn into one setting row (default dry-run, counts only).")
    parser.add_argument("--tags", required=True, help="확인된 번호 JSON 경로(저장소 밖 — '-' 는 표준 입력)")
    parser.add_argument("--apply", action="store_true", help="실제로 넣는다(기본은 미리 돌려 보기)")
    parser.add_argument("--confirmed-by", dest="confirmed_by", type=int, help="번호를 확인해 준 사장님(ADMIN) 번호")
    parser.add_argument("--replace", action="store_true", help="있던 번호를 통째로 바꾼다(기본은 더한다)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 넣을 때 꼭: 사장님이 미리 돌려 본 수를 보고 넣으라고 했다")
    return parser.parse_args(argv)


def read_items(path: str) -> list:
    """번호 파일(UTF-8 JSON — 앞 BOM 은 된다). ``-`` 이면 표준 입력. 오류에는 파일 글을 싣지 않는다."""
    try:
        if path == "-":
            plan = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        else:
            with open(path, "r", encoding="utf-8-sig") as handle:
                plan = json.load(handle)
    except (OSError, ValueError):
        raise Refused("TAGS_UNREADABLE", "번호 파일을 읽지 못했다(경로 · JSON 꼴)") from None
    if not isinstance(plan, dict) or not isinstance(plan.get("items"), list):
        raise Refused("TAGS_UNREADABLE", "번호 파일이 items 목록이 있는 JSON 객체가 아니다")
    return plan["items"]


def checked(session: Any, items: list) -> dict[int, list[str]]:
    """막기를 다 본 번호(차례 번호 → 질문 번호들). 하나라도 걸리면 :class:`Refused`(까닭 코드 · 줄 차례만)."""
    out: dict[int, list[str]] = {}
    for at, item in enumerate(items, 1):
        turn = item.get("turn_id") if isinstance(item, dict) else None
        cqs = item.get("cq") if isinstance(item, dict) else None
        if not isinstance(turn, int) or isinstance(turn, bool) or turn <= 0 or not isinstance(cqs, list):
            raise Refused("TAGS_SHAPE", f"{at}번째 줄의 꼴이 틀렸다(turn_id 정수 · cq 목록)")
        if turn in out:
            raise Refused("TAGS_TWICE", f"{at}번째 줄 — 같은 차례가 두 번 있다")
        if len(cqs) > MAX_TAGS:
            raise Refused("TAGS_TOO_MANY", f"{at}번째 줄 — 문제 하나에 질문 번호는 {MAX_TAGS}개까지")
        if not all(isinstance(c, str) and c in KNOWN for c in cqs):
            raise Refused("TAGS_UNKNOWN_CQ", f"{at}번째 줄 — 모르는 질문 번호가 있다")
        out[turn] = list(dict.fromkeys(cqs))
    held = set(session.scalars(select(CsAgentTurn.id).where(CsAgentTurn.id.in_(sorted(out)),
                                                              CsAgentTurn.held_out.is_(True)))) if out else set()
    stray = [turn for turn in out if turn not in held]
    if stray:
        raise Refused("TAGS_NOT_HELD_OUT", f"시험용으로 떼어 둔 차례가 아닌 것이 {len(stray)}개 있다")
    return out


def _owner(session: Any, user_id: Optional[int]) -> int:
    """확인한 사람 — 켜진 내부 ADMIN 이어야 한다."""
    user = session.get(User, int(user_id)) if isinstance(user_id, int) else None
    viewer = viewer_of(user) if user is not None else None
    if viewer is None or not viewer.internal or not viewer.is_admin or viewer.user_id is None:
        raise Refused("CONFIRMED_BY", "--confirmed-by 는 켜진 사장님(ADMIN) 번호여야 한다")
    return int(viewer.user_id)


def run_tags(session: Any, items: list, *, now: datetime.datetime, apply: bool, confirmed_by: Optional[int] = None,
             replace: bool = False) -> dict:
    """막기 → 수 → (``apply`` 면) 설정 한 줄 + 감사 한 줄. 수 · 코드만 돌려준다(커밋은 ``apply`` 일 때 여기서)."""
    wanted = checked(session, items)
    before = {} if replace else read_tags(session)
    after = {**before, **{turn: tuple(cqs) for turn, cqs in wanted.items()}}
    counts = {"items": len(wanted), "with_cq": sum(1 for c in wanted.values() if c),
              "no_cq": sum(1 for c in wanted.values() if not c),
              "cqs_touched": len({c for cqs in wanted.values() for c in cqs}),
              "new": sum(1 for t in wanted if t not in before),
              "changed": sum(1 for t, c in wanted.items() if t in before and tuple(c) != before[t]),
              "total_after": len(after)}
    if not apply:
        return {"applied": False, **counts}
    owner = _owner(session, confirmed_by)
    row = session.get(SystemSetting, TAGS_KEY, populate_existing=True)
    if row is None:
        row = SystemSetting(setting_key=TAGS_KEY, setting_value={}, description=_DESCRIPTION)
        session.add(row)
    row.setting_value = {"tags": {str(t): list(c) for t, c in sorted(after.items())},
                         "confirmed_at": kst_day(now).isoformat(), "confirmed_by": owner}
    flag_modified(row, "setting_value")
    session.add(SecurityLog(user_id=owner, action=AUDIT, target_type="system_setting", target_id=None,
                            message=f"AI 시험 능력 질문 번호 {counts['items']}문제",
                            detail=normalize_security_detail({**counts, "replace": bool(replace)})))
    session.commit()
    return {"applied": True, **counts}


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 넣음), 1 = 쓰지 않고 멈춤(운영 막기 · 번호 파일 · 막기 · 인자 꼴).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 넣지 않는다")
        items = read_items(args.tags)
        with app.app_context():
            try:
                out.update(run_tags(db_session, items, now=now_utc_naive(), apply=args.apply,
                                    confirmed_by=args.confirmed_by, replace=args.replace))
            finally:
                db_session.rollback()  # 미리 돌려 보기 · 멈춤의 트랜잭션을 닫는다(넣은 것은 이미 커밋)
                db_session.remove()
    except Refused as exc:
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
