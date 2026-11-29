"""회사 지식 — 능력 질문 정리 카드(묶음 · '필요' · 정한 결정 기록 · 옛 결정 잇기)를 승인 대기에 올리는 관리자 스크립트(설계 글
``docs/specs/2026-11-29-brain-cq-ruler_SPEC.md`` 4단계 · 사장님 11-29 '추천대로' — 하루 10장 · 한 장씩).

**기본은 미리 돌려 보기다**: 저장소 밖 계획 파일(묶음은 ``broader_plan.json`` · 나머지는 ``requires_decided_plan.json``)을 읽어
``--kind`` 갈래의 카드를 저장점 안에서 끝까지 만들어 보고 되돌린 뒤 **수만** 낸다(만들 수 · 남은 수 · 막힌 까닭 코드별 수 · 이을
연결 수 — 글 · 이름 · 금액은 내지 않는다). ``--apply`` 를 줘야 넣는다. **넣어도 카드일 뿐이다** — 사장님이 승인 대기에서 한 장씩
봐야 반영된다(한꺼번에 · 폰 승인 없음).

- ``group``: 계산기 옵션 묶음마다 묶음 카드 하나(카드 차례 값 순 — 옵션 하나뿐인 묶음은 뒤 · 아래 옵션이 아직 없는 묶음은 '이을
  지식 없음'으로 넘긴다 — 9절 질문 6 · 7). 만드는 길은 :func:`foms.services.brain.bundle_plan.propose_group`.
- ``requires``: 남김(``keep``) 줄의 시작 지식마다 '필요' 연결 카드 하나(하우드 끝은 뺀다 · 여쭐 줄은 넘긴다). '둘 가운데 하나'
  줄은 첫 끝으로 카드를 내고 둘째 끝은 그 카드의 고를 곳([G] [H] [둘 다 + 한 줄] — 9절 질문 8).
- ``decision``: 새 결정 하나 = 결정 기록 카드 하나. 글은 계획 줄이 가리키는 학습 폴더 줄(``경로:줄``)을 그대로 읽고 금액 자리는
  '〔금액〕'(:func:`foms.services.brain.bundle_plan.mask_amounts` — 9절 질문 9). ``--hold``(기본 D10 — 9절 질문 12, 먼저 여쭘)는 넘긴다.
- ``decision-link``: 옛 결정에 더 이을 지식마다 연결 카드 하나.
- **하루 상한** ``--max-per-day``(기본 10 — 사장님 하루 20장 가운데 되채우기 몫, 되채우기가 멈춘 동안 이 카드가 쓴다 · 9절 질문 11):
  그날(한국 날) 이 스크립트 · 되채우기가 올린 카드를 함께 세어 남은 만큼만. 다시 돌려도 열린 같은 카드는 또 만들지 않는다.
- ``--withdraw``: 열린 능력 질문 정리 카드를 모두 거둔다(되돌리기 — 반영 · 거절된 카드는 그대로, 거둔 카드는 하루 수에서 뺀다).
- 운영 막기는 기준 답 스크립트(``tools/ops/cs_agent_knowledge.py``)의 환경 판정 — local · staging 밖은 ``--i-have-owner-approval`` 없이
  넣지 않는다(미리 돌려 보기는 쓰기 0 이라 막지 않는다).

사용 예 (Git Bash)::

    python scripts/maintenance/brain_cq_cards.py --kind group --plan <broader_plan.json>
    python scripts/maintenance/brain_cq_cards.py --kind requires --plan <requires_decided_plan.json> --apply
"""
import argparse
import datetime
import importlib.util
import json
import os
import sys
from collections import Counter
from typing import Any, Callable, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain.bundle_plan import (  # noqa: E402
    bundle_plan, cards_today, mask_amounts, propose_cq_link, propose_decision, propose_group, withdraw,
)
from foms.services.brain.constants import CARDS_PER_DAY, RECHECK_PER_DAY  # noqa: E402
from foms.services.brain.errors import BrainError, BrainGateError  # noqa: E402
from foms.services.brain.store import current_object, kst_day  # noqa: E402
from foms.services.cs_agent.handoff_learning_backfill import asked_today  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1
KINDS = ("group", "requires", "decision", "decision-link")
#: 하루 몫 — 되채우기 몫(다시 보기 몫을 뺀 나머지)을 되채우기가 멈춘 동안 이 카드가 쓴다(9절 질문 11).
CQ_PER_DAY = CARDS_PER_DAY - RECHECK_PER_DAY
HOLD = ("D10",)
#: 카드 까닭(고정 글 — 계획 파일의 글을 DB 에 옮기지 않는다).
#: 카드의 'AI 가 낸 이유' 줄에 그대로 보인다 — 사장님이 읽는 말만(질문 번호 · 설계 글 이름을 넣지 않는다. 운영 11-29 화면에서 고침).
REASONS = {"group": "견적 계산기에서 같은 종류인 옵션들을 하나의 옵션 분류로 모읍니다.",
           "requires": "반드시 함께 있어야 하는 조합입니다.",
           "decision": "사장님이 질문 창에서 답하신 내용을 결정 기록으로 남깁니다.",
           "decision-link": "예전 사장님 결정을 그 결정으로 정해진 지식과 연결합니다."}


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
    parser = argparse.ArgumentParser(description="master brain — file competency-question cards (group · requires · "
                                                 "decision record · old decision links) for the owner (default dry-run).")
    parser.add_argument("--kind", choices=KINDS, help="올릴 카드 갈래(--withdraw 가 아니면 꼭)")
    parser.add_argument("--plan", help="계획 JSON 경로(저장소 밖 — --withdraw 가 아니면 꼭)")
    parser.add_argument("--withdraw", action="store_true",
                        help="열린 능력 질문 정리 카드를 모두 거둔다(되돌리기 — 반영된 것은 그대로). --apply 없으면 수만")
    parser.add_argument("--apply", action="store_true", help="실제로 카드를 올린다(기본은 미리 돌려 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 넣을 때 꼭: 사장님이 미리 돌려 본 수를 보고 넣으라고 했다")
    parser.add_argument("--max-per-day", dest="max_per_day", type=int, default=CQ_PER_DAY,
                        help=f"그날(한국 날) 올리는 카드 상한(기본 {CQ_PER_DAY} — 되채우기 카드와 함께 센다)")
    parser.add_argument("--hold", default=",".join(HOLD), help="넘길 결정 번호(쉼표 — 기본 D10, 먼저 여쭘)")
    return parser.parse_args(argv)


def read_plan(path: str) -> dict:
    """계획 파일(UTF-8 JSON — 앞 BOM 은 된다). 오류에는 파일 글을 싣지 않는다."""
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            plan = json.load(handle)
    except (OSError, ValueError):
        raise Refused("PLAN_UNREADABLE", "계획 파일을 읽지 못했다(경로 · JSON 꼴)") from None
    if not isinstance(plan, dict):
        raise Refused("PLAN_UNREADABLE", "계획 파일이 JSON 객체가 아니다")
    return plan


def read_said(source: Any) -> Optional[str]:
    """``경로:줄`` → 그 줄 글(목록 머리 ``- `` 뗌). 못 읽으면 ``None``(글은 어디에도 찍지 않는다)."""
    path, _sep, number = str(source or "").rpartition(":")
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            lines = handle.read().splitlines()
        line = lines[int(number) - 1].strip()
    except (OSError, ValueError, IndexError):
        return None
    return line[2:].strip() if line.startswith("- ") else line or None


def _jobs(kind: str, plan: dict, hold: frozenset, said: Callable[[Any], Optional[str]]) -> list[tuple[str, Callable]]:
    """계획 → (키, 만들기 함수(session, now) → 이을 연결 수) 목록 — 카드 차례대로."""
    reason = REASONS[kind]
    jobs: list[tuple[str, Callable]] = []
    if kind == "group":
        for g in sorted((g for g in plan.get("groups") or [] if isinstance(g, dict)), key=lambda g: g.get("card_order") or 999):
            jobs.append((f"group:{g.get('calc_category_id')}", lambda s, now, g=g: _group(s, g, reason, now)))
    elif kind == "requires":
        for row in (r for r in plan.get("requires") or [] if isinstance(r, dict) and r.get("verdict") == "keep"):
            ends, items = list(row.get("to_keys") or []), [f"item:{k}" for k in row.get("evidence_keys") or []]
            for start in row.get("from_keys") or []:
                jobs.append((f"requires:{start}", lambda s, now, a=start, b=ends[0] if ends else "", e=items:
                             _link(s, "requires", a, b, e, reason, now)))
    elif kind == "decision":
        for row in (r for r in (plan.get("decided_by") or {}).get("new_decisions") or [] if isinstance(r, dict)):
            if row.get("decision_no") in hold:
                jobs.append((f"hold:{row.get('decision_no')}", None))
                continue
            jobs.append((f"decision:{row.get('new_key')}", lambda s, now, r=row: _decision(s, r, said, reason, now)))
    else:
        for row in (r for r in (plan.get("decided_by") or {}).get("existing_decisions_link_only") or [] if isinstance(r, dict)):
            for start in row.get("links_decided_by") or []:
                jobs.append((f"link:{start}", lambda s, now, a=start, b=row.get("decision_key") or "":
                             _link(s, "decided_by", a, b, [], reason, now)))
    return jobs


def _group(session: Any, g: dict, reason: str, now: datetime.datetime) -> int:
    card = propose_group(session, calc_id=g.get("calc_category_id"), label=g.get("label") or "", reason=reason, now=now)
    return len(bundle_plan(session, card, kst_day(now)).links)


def _link(session: Any, kind: str, start: str, end: str, evidence: list, reason: str, now: datetime.datetime) -> int:
    row = current_object(session, start)
    if row is not None and row.brand not in ("LAHOM", "COMMON"):
        raise BrainGateError(["brand"])  # 하우드 끝은 잇지 않는다(D317)
    propose_cq_link(session, kind=kind, start=start, end=end, evidence=evidence, reason=reason, now=now)
    return 1


def _decision(session: Any, row: dict, said: Callable[[Any], Optional[str]], reason: str, now: datetime.datetime) -> int:
    line = said(row.get("literal_source"))
    if not line:
        raise BrainGateError(["said_unreadable"])
    card = propose_decision(session, key=row.get("new_key") or "", name=row.get("topic") or row.get("decision_no") or "",
                            said=mask_amounts(line), decision_no=row.get("decision_no") or "",
                            decided_on=row.get("decided_on") or "", links=row.get("links_decided_by") or [],
                            reason=reason, now=now)
    return len(bundle_plan(session, card, kst_day(now)).links)


def _code(exc: BrainError) -> list[str]:
    """막힌 까닭 코드(글 없음)."""
    if isinstance(exc, BrainGateError):
        return [f"gate_{name}" for name in exc.failed]
    return [exc.code.removeprefix("BRAIN_").lower()]


def run_cards(session: Any, kind: str, plan: dict, *, now: datetime.datetime, apply: bool, max_per_day: int = CQ_PER_DAY,
              hold: tuple = HOLD, said: Callable[[Any], Optional[str]] = read_said) -> dict:
    """카드를 만든다(모듈 설명). ``apply`` 가 아니면 저장점째 되돌린다(쓰기 0). 수 · 코드만 돌려준다."""
    if max_per_day < 0:
        raise Refused("MAX_PER_DAY", "--max-per-day 는 0 이상")
    blocked: Counter = Counter()
    made = left = links = 0
    backfill = asked_today(session, now.replace(tzinfo=datetime.timezone.utc))  # 되채우기는 시간대 있는 시각을 받는다
    room = max(0, max_per_day - cards_today(session, now) - backfill)
    jobs = _jobs(kind, plan, frozenset(hold), said)
    outer = session.begin_nested()
    try:
        for _key, job in jobs:
            if job is None:
                blocked["hold"] += 1
                continue
            if made >= room:
                left += 1
                continue
            try:
                with session.begin_nested():
                    links += job(session, now)
                made += 1
            except BrainError as exc:
                blocked.update(_code(exc))
    finally:
        if apply:
            outer.commit()
        else:
            outer.rollback()
    if apply:
        session.commit()
    return {"applied": bool(apply), "kind": kind, "cards": len(jobs), "made": made, "left": left, "room": room,
            "links": links, "blocked": dict(sorted(blocked.items()))}


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 넣음), 1 = 쓰지 않고 멈춤(운영 막기 · 계획 파일 · 인자 꼴).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 넣지 않는다")
        if not args.withdraw and not (args.kind and args.plan):
            raise Refused("ARGS", "--kind 와 --plan 이 있어야 한다(거두기는 --withdraw)")
        plan = None if args.withdraw else read_plan(args.plan)
        hold = tuple(part.strip() for part in str(args.hold or "").split(",") if part.strip())
        with app.app_context():
            try:
                if args.withdraw:
                    out.update(withdraw(db_session, now=now_utc_naive(), apply=args.apply))
                else:
                    out.update(run_cards(db_session, args.kind, plan, now=now_utc_naive(), apply=args.apply,
                                         max_per_day=args.max_per_day, hold=hold))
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
