"""회사 지식 밤 쓸기 — 딸린 연결이 못 들어간 것을 다시 넣고, 그래도 안 이어진 지식은 연결 카드로 올린다
(설계 글 ``docs/specs/2026-12-11-born-links_SPEC.md`` 4절 · 5절 차례 5).

**기본은 미리 돌려 보기다**(쓰기 0 — 저장점 안에서 끝까지 돌려 보고 되돌린 뒤 수만 낸다). ``--apply`` 를 줘야 쓴다.

1. **딸린 연결 다시 넣기** — 최근 반영된 만들기 제안이 실은 딸린 연결(``link:`` · ``link_to:`` 근거 줄) 가운데 아직 안 들어간 것을,
   만들기 반영이 쓰는 같은 함수(:func:`foms.services.brain.born_apply.run_born`)로 다시 넣는다. 상대가 그 뒤에 생긴 경우도 이
   길이 넣는다. 이미 있는 연결은 건너뛰고(여러 번 돌려도 같은 결과), 끝이 아직 없으면 기다린다. **되살리지 않는다** — 같은 연결이
   앞서 있었거나(닫힌 것 포함) 거절 · 지움 · 다시 보기에서 닫은 이력이 있으면 넣지 않는다(사람이 뺀 연결이 밤마다 돌아오지 않게).
   사람 없이 넣는 범위는 반영 규칙 그대로이고, 카드로 남기게 되는 것은 그날 상한(``--max-per-day``) 안에서만 올리며 열린 같은
   카드가 있으면 또 만들지 않는다. 새 만들기부터 :data:`SCAN_LIMIT` 건씩 끊어 읽으며 고칠 거리가 있는 것만 다시 돌린다(오래된 것이 상한을
   먹지 않게). 줄의 끝이 아직 되돌릴 수 있는 묶음 카드가 만든 항목이면 건너뛴다(``bundle_kept`` — 묶음이 일부러 미룬 줄이라, 이으면 묶음
   되돌리기가 '그 뒤 바뀜'으로 막힌다).
2. **안 이어진 지식 카드** — 그래도 연결이 하나도 없는 살아 있는 지식은 :mod:`foms.services.brain.orphan_candidates` 의 후보로
   연결 카드를 올린다. 올리는 길은 되채우기와 같은 제안 길(:func:`foms.services.cs_agent.handoff_learning_backfill.run_backfill` —
   거르기 · 열린 같은 제안 건너뛰기 · 하루 상한)이고 모두 사장님이 보는 카드로만 간다(바로 넣지 않는다). 하루 상한
   ``--max-per-day``(기본 10 — ``brain_link_backfill.py`` 와 같은 몫)는 1 에서 만든 딸린 연결 카드와 그날 이미 올린 카드를 뺀 만큼이다.

운영 막기는 ``brain_auto_lane.py`` 와 같다 — local · staging 밖은 ``--i-have-owner-approval`` 없이 쓰지 않는다.
출력은 수만 낸다(이름 · 글 없음).

사용 예 (Git Bash)::

    python scripts/maintenance/brain_link_sweep.py
    python scripts/maintenance/brain_link_sweep.py --apply --i-have-owner-approval
"""
import argparse
import contextlib
import datetime
import importlib.util
import json
import os
import sys
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from sqlalchemy import Text, cast, func, or_, select, text  # noqa: E402

from app import app  # noqa: E402
from db import DB_URL, db_session, engine  # noqa: E402
from foms.persistence.brain.models import BrainChange  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain import apply as apply_host  # noqa: E402
from foms.services.brain.apply import AUTO_ACTION, AutoLearn  # noqa: E402
from foms.services.brain.auto_lane import admin_viewer  # noqa: E402
from foms.services.brain.born_apply import Born, run_born  # noqa: E402
from foms.services.brain.born_links import BORN_ACTION, BORN_CHILD, SCAN_LIMIT, WAIT_DAYS, parse, revived  # noqa: E402
from foms.services.brain.constants import (  # noqa: E402
    BUNDLE_ACTIONS, CARDS_PER_DAY, CHANGE_APPLIED, OP_CREATE, RECHECK_PER_DAY,
)
from foms.services.brain.bundle_apply import undoable  # noqa: E402
from foms.services.brain.errors import BrainError  # noqa: E402
from foms.services.brain.orphan_candidates import load_context, report_from  # noqa: E402
from foms.services.brain.proposals import link_target_type  # noqa: E402
from foms.services.brain.store import current_link, current_object, kst_day  # noqa: E402
from foms.services.cs_agent.handoff_learning_backfill import run_backfill  # noqa: E402
from foms.services.cs_agent.handoff_learning_link_prompt import KINDS  # noqa: E402
from foms.services.datetime_kst import now_utc_naive  # noqa: E402
from models import User  # noqa: E402

EXIT_OK, EXIT_REFUSED = 0, 1
#: 하루 사장님 카드 20장 가운데 되채우기 몫(``brain_link_backfill.py`` 의 상한과 같다).
SWEEP_PER_DAY = CARDS_PER_DAY - RECHECK_PER_DAY
WHY_TEXT, WHY_EMBED = "지식 글에 그 이름이 나옴", "내용이 가까운 지식"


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
    parser = argparse.ArgumentParser(description="master brain — nightly sweep: re-put born links, then offer link "
                                                 "cards for still-unlinked items (default dry-run).")
    parser.add_argument("--apply", action="store_true", help="실제로 쓴다(기본은 미리 돌려 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 쓸 때 꼭: 사장님이 미리 돌려 본 수를 보고 하라고 했다")
    parser.add_argument("--max-per-day", dest="max_per_day", type=int, default=SWEEP_PER_DAY,
                        help=f"그날(한국 날) 안 이어진 지식 카드 상한(기본 {SWEEP_PER_DAY})")
    return parser.parse_args(argv)


def _fixable(session: Any, change: BrainChange) -> Optional[str]:
    """딸린 줄 가운데 양 끝이 다 있는데 연결만 없고, 앞서 있었거나 거절 · 되돌린 이력도 없는 것이 있나 — 없으면 ``None``(다시 돌릴 까닭이 없다).

    있으면 ``"fix"``. 단 그 줄의 끝(또는 시작)이 아직 되돌릴 수 있는 묶음 카드가 만든 항목이면 ``"bundle"`` — 묶음 카드가 일부러 미룬 줄이라
    여기서 이으면 묶음 되돌리기가 '그 뒤 바뀜'으로 막힌다(건너뛴다)."""
    found = None
    for line in parse(change.evidence):
        start, end = line.ends(change.item_key)
        if (current_object(session, start) is not None and link_target_type(session, end) is not None
                and current_link(session, line.kind, start, end) is None
                and revived(session, line.kind, start, end) is None):
            if undoable(session, start) or undoable(session, end):
                return "bundle"
            found = "fix"
    return found


def _recent_changes(session: Any, since: datetime.datetime):
    """최근 반영된 딸린 줄 있는 만들기 제안을 새 것부터 :data:`SCAN_LIMIT` 건씩 끊어 읽는다(오래된 줄이 영영 안 잡히지 않게 — 한 번에 전체 읽기 없음)."""
    last = None
    while True:
        query = select(BrainChange).where(
            BrainChange.op == OP_CREATE, BrainChange.status == CHANGE_APPLIED, BrainChange.created_at >= since,
            BrainChange.rollback_of_version.is_(None),
            or_(BrainChange.action.is_(None), BrainChange.action.notin_(BUNDLE_ACTIONS)),
            cast(BrainChange.evidence, Text).contains('"link', autoescape=True))
        if last is not None:
            query = query.where(BrainChange.id < last)
        batch = session.execute(query.order_by(BrainChange.id.desc()).limit(SCAN_LIMIT)).scalars().all()
        if not batch:
            return
        yield batch
        last = batch[-1].id


def born_cards_today(session: Any, now: datetime.datetime) -> int:
    """그날(한국 날 자정부터) 딸린 연결이 사장님께 카드로 남긴 수 — 상태와 상관없이(열림 · 거절 · 사람이 승인 · 거둠).
    사람 없이 바로 들어간 연결(닫은 액션 ``born`` · ``auto_learn``)은 카드가 아니라 세지 않는다."""
    start = datetime.datetime.combine(kst_day(now), datetime.time()) - datetime.timedelta(hours=9)
    card = or_(BrainChange.status != CHANGE_APPLIED, BrainChange.decided_action.is_(None),
               BrainChange.decided_action.notin_((BORN_CHILD, AUTO_ACTION)))
    return int(session.execute(select(func.count(BrainChange.id)).where(
        BrainChange.action == BORN_ACTION, BrainChange.created_at >= start, card)).scalar() or 0)


def rerun_born(session: Any, *, now: datetime.datetime, apply: bool, max_cards: int = SWEEP_PER_DAY) -> dict[str, int]:
    """최근 반영된 만들기 제안의 못 넣은 딸린 연결을 다시 넣는다(모듈 설명 1). 수만 돌려준다.

    제안마다 저장점을 따로 연다 — 꼭 있어야 하는 연결이 못 들어가는 제안은 그 저장점만 되돌리고 건너뛴다.
    ``apply`` 가 아니면 제안마다 되돌린다(쓰기 0). ``max_cards`` 는 그날 딸린 연결이 사장님께 남기는 카드 상한 — 넘기게 되는 제안은
    되돌리고 ``capped`` 로 센다(내일 다시)."""
    out = {"scanned": 0, "redone": 0, "linked": 0, "waiting": 0, "cards": 0, "dropped": 0, "existed": 0, "skipped": 0,
           "capped": 0, "errors": 0, "bundle_kept": 0}
    viewer = admin_viewer(session)
    if viewer is None:
        return {**out, "no_admin": 1}
    since = now - datetime.timedelta(days=WAIT_DAYS)
    auto = AutoLearn(viewer.user_id)
    approvers: dict[int, Any] = {}
    carded = born_cards_today(session, now)  # 그날 이미 남은 카드 + 이번에 남기는 카드
    for batch in _recent_changes(session, since):  # 새 것부터 끊어 읽는다 — 고칠 거리가 있는 것만 다시 돌린다
        for change in batch:
            out["scanned"] += 1
            state = _fixable(session, change)
            if state == "bundle":
                out["bundle_kept"] += 1
            elif state is not None:
                out["redone"] += 1
                carded = _redo(session, change, out, carded, viewer=viewer, auto=auto, approvers=approvers, now=now,
                               apply=apply, max_cards=max_cards)
        if out["redone"] >= SCAN_LIMIT:  # 하룻밤에 다시 돌리는 제안 수의 천장
            break
    return out


def _redo(session: Any, change: BrainChange, out: dict[str, int], carded: int, *, viewer: Any, auto: Any,
          approvers: dict[int, Any], now: datetime.datetime, apply: bool, max_cards: int) -> int:
    """제안 하나의 못 넣은 딸린 연결을 저장점 안에서 다시 넣는다. 오늘 남긴 카드 수(``carded``)를 갱신해 돌려준다."""
    # 사람이 승인한 만들기는 그 사람 이름으로(승인한 만들기에 딸린 연결이다) · 사람 없이 반영된 만들기는 사람 없는 길로 넣는다
    human = None
    if change.decided_by is not None:
        human = approvers.get(change.decided_by) or session.get(User, change.decided_by)
        approvers[change.decided_by] = human
        if human is None or not human.is_active:
            out["errors"] += 1
            return carded
    nested = session.begin_nested()
    try:
        born: Born = run_born(session, change, human, actor_id=human.id if human else viewer.user_id, now=now,
                              as_import=False, auto=None if human else auto, host=apply_host, fresh=False)
    except BrainError:
        nested.rollback()
        out["errors"] += 1
        return carded
    if born.cards and carded + born.cards > max_cards:  # 하루 카드 상한 — 이 제안은 되돌리고 내일 다시
        nested.rollback()
        out["capped"] += 1
        return carded
    if not apply:
        nested.rollback()
    else:
        nested.commit()
        session.commit()
    for name in ("linked", "waiting", "cards", "dropped", "skipped"):
        out[name] += getattr(born, name)
    out["existed"] += born.existed
    return carded + born.cards


def orphan_plan(session: Any) -> dict[str, Any]:
    """안 이어진 지식마다 가장 나은 후보 하나를 되채우기 계획 줄로 만든다(허용 짝이 있는 후보만).

    글자 맞춤이 있는 후보를 앞에 둔다(:func:`foms.services.brain.orphan_candidates.candidates` 의 차례 그대로). 방향 ``in`` 이면
    상대가 시작이다. 계획은 모두 ``mid`` — 사장님이 보는 카드로만 간다."""
    ctx = load_context(session)
    report = report_from(session, ctx)
    links = []
    for item in report["orphans"]:
        for cand in item["candidates"]:
            pick = next((a for a in cand["allowed"] if a["kind"] in KINDS), None)
            if pick is None:
                continue
            start, end = (item["key"], cand["key"]) if pick["direction"] == "out" else (cand["key"], item["key"])
            links.append({"from": start, "kind": pick["kind"], "to": end, "sure": "mid",
                          "why": WHY_TEXT if "text" in cand["via"] else WHY_EMBED})
            break
    return {"links": links, "orphans": report["summary"]["orphans"]}


def sweep(session: Any, *, now: datetime.datetime, apply: bool, max_per_day: int = SWEEP_PER_DAY) -> dict[str, Any]:
    """밤 쓸기 한 번(모듈 설명). ``now`` 는 시간대 없는 UTC(지식 쪽 규약). ``apply`` 가 아니면 쓰기 0."""
    base = born_cards_today(session, now)
    born = rerun_born(session, now=now, apply=apply, max_cards=max_per_day)
    plan = orphan_plan(session)
    left = max(0, max_per_day - base - born["cards"])  # 그날 이미 남은 딸린 연결 카드 + 이번에 남긴 카드를 뺀 만큼
    out: dict[str, Any] = {"born": born, "orphans": plan["orphans"], "orphan_plan": len(plan["links"])}
    if plan["links"]:
        aware = now.replace(tzinfo=datetime.timezone.utc)  # 되채우기 길은 시간대 있는 시각만 받는다
        out["cards"] = run_backfill(session, [{"links": plan["links"]}], now=aware, apply=apply, only="ask",
                                    max_per_day=left)
    return out


LOCK_KEY = "brain_link_sweep"  # 세션 잠금 키(문자열 → hashtext) — 밤 단계가 겹쳐 돌아도 카드가 겹치지 않게 한 번에 하나만


@contextlib.contextmanager
def single_run(apply: bool):
    """쓰는 실행을 한 번에 하나로 세운다 — 따로 연 연결의 세션 advisory lock(``tools/ops/purge_audit_logs.py`` 와 같은 방식).

    못 잡으면 ``False`` 를 내고 그 실행은 아무것도 안 쓴다. 미리 돌려 보기 · PostgreSQL 이 아닌 DB 는 잠그지 않고 ``True``.
    """
    if not apply or engine.dialect.name != "postgresql":
        yield True
        return
    with engine.connect() as conn:
        got = bool(conn.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), {"k": LOCK_KEY}).scalar())
        conn.commit()  # 세션 잠금은 트랜잭션을 닫아도 남는다 — 'idle in transaction' 으로 두지 않는다
        try:
            yield got
        finally:
            if got:
                conn.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), {"k": LOCK_KEY})
                conn.commit()


def run(argv: Optional[list] = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 돌려 보기 · 씀), 1 = 쓰지 않고 멈춤(운영 막기 · 인자 꼴).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": False}
    try:
        if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
            raise Refused("OWNER_APPROVAL_REQUIRED",
                          f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 쓰지 않는다")
        if args.max_per_day < 0:
            raise Refused("ARGS", "--max-per-day 는 0 이상")
        with app.app_context(), single_run(args.apply) as got:
            try:
                if got:
                    out.update(sweep(db_session, now=now_utc_naive(), apply=args.apply, max_per_day=args.max_per_day))
                    out["applied"] = bool(args.apply)
                else:
                    out["skipped"] = "다른 쓸기가 돌고 있어 건너뜀"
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
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str), flush=True)


if __name__ == "__main__":
    sys.exit(run())
