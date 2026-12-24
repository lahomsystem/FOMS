"""지난 상담 사례를 회사 지식에 한 번 잇는 관리자 스크립트(설계 글 ``docs/plans/2026-12-12-case-to-knowledge-link-design.md`` 2 · 4절).

하루 걸음(:func:`foms.services.brain.case_link.run_case_link`)이 쓰는 같은 조각 — 사례 고르기 · 뜻 벡터 · 후보 다섯 · AI 확인 ·
적기 · 되돌리기 — 을 그대로 불러 쓴다. 판정 글 · 기준은 다시 짜지 않았다.

- **기본은 미리 보기다**: 사례 칸 · 벡터 표에는 한 줄도 적지 않는다. 다만 AI 확인은 부르므로 **돈은 든다**(``--max-usd`` 로 막는다).
  벡터가 아직 없는 사례는 미리 보기에서 판정하지 않고 ``no_vector`` 로만 센다(``--embed --apply`` 로 먼저 채운다).
  ``--apply`` 를 줘야 사례 칸 · 벡터를 적는다. 운영(local · staging 밖)에서는 ``--i-have-owner-approval`` 도 있어야 한다.
- 건마다 커밋한다(멈췄다 다시 돌려도 이어진다 — 적힌 사례는 다시 안 묻는다). 돈 상한 · 준비 안 됨은 멈춤으로 끝낸다.
- 하루 걸음의 스위치(``case_link_enabled``)는 보지 않는다 — 스위치를 켜기 *전에* 재 보려는 길이다. 긴급 정지 · 초안 끔 · 학습 돈 상한 없음은
  하루 걸음처럼 막는다.
- **모드**(하나만): 기본 잇기 · ``--eval N`` 정답을 아는 사례로 판정만(안 적음) · ``--undo-version N [--drop-conf 등급]`` ·
  ``--embed`` 빠진 사례 벡터만 채우기.
- 출력은 JSON 한 덩어리 — 숫자 · 코드뿐이다(손님 글 · 이름 · 지식 글 · 지식 키 없음).

사용 예 (Git Bash)::

    python scripts/maintenance/brain_case_link_backfill.py --eval 225
    python scripts/maintenance/brain_case_link_backfill.py --embed --limit 1000 --apply
    python scripts/maintenance/brain_case_link_backfill.py --limit 100 --max-usd 2 --apply
    railway ssh -s WORKER -e production -- python scripts/maintenance/brain_case_link_backfill.py --limit 100 --apply --i-have-owner-approval
"""
import argparse
import datetime
import importlib.util
import json
import os
import sys
from collections import Counter
from decimal import Decimal
from typing import Any, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)

from sqlalchemy import func, select  # noqa: E402

from app import app  # noqa: E402
from db import DB_URL, db_session  # noqa: E402
from foms.persistence.brain.models import BrainChange  # noqa: E402
from foms.platform.sentry_setup import resolve_environment  # noqa: E402
from foms.services.brain import case_link as link  # noqa: E402
from foms.services.brain.case_backrefs import CASE_REF  # noqa: E402
from foms.services.brain.case_link_judge import CONF_HIGH, CONF_LOW, CONF_MID, CONF_NONE, Verdict, judge_case  # noqa: E402
from foms.services.brain.chat_settings import EMBED_FIELD, read_chat_settings  # noqa: E402
from foms.services.brain.constants import CHANGE_APPLIED  # noqa: E402
from foms.services.brain.embed_sources import case_text, case_todo  # noqa: E402
from foms.services.brain.embeddings import EmbedUnavailable, estimate_cost, off_reason as embed_off_reason  # noqa: E402
from foms.services.cs_agent.brain_spend import BrainNotReady, SpendCapReached  # noqa: E402
from foms.services.cs_agent.case_material import case_pair  # noqa: E402
from foms.services.cs_agent.case_memory import LEARNING_OUTCOMES  # noqa: E402
from foms.services.cs_agent.handoff_learn_settings import CASE_LINK_FIELD  # noqa: E402
from foms.services.cs_agent.learning_brain import OFF_SWITCH, off_reason  # noqa: E402
from foms.services.cs_agent.state import KST  # noqa: E402
from foms.services.datetime_kst import now_kst  # noqa: E402
from models import CsAgentTurn  # noqa: E402

EXIT_OK, EXIT_REFUSED, EXIT_NOT_READY = 0, 1, 3
BATCH, EVERY = 20, 100_000  # 한 묶음 사례 수 · '전부'를 뜻하는 큰 수
CONFS = (CONF_HIGH, CONF_MID, CONF_LOW, CONF_NONE, link.SKIP)


def _knowledge_tool() -> Any:
    """기준 답 관리자 스크립트(환경 판정 · 멈춤 까닭)를 그대로 불러 쓴다."""
    path = os.path.join(ROOT, "tools", "ops", "cs_agent_knowledge.py")
    spec = importlib.util.spec_from_file_location("cs_agent_knowledge_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = _knowledge_tool()
Refused = TOOL.Refused


def _day(text: str) -> datetime.datetime:
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        raise argparse.ArgumentTypeError("--since 는 YYYY-MM-DD") from None


def parse_args(argv: Optional[list] = None) -> argparse.Namespace:
    """CLI 인자."""
    parser = argparse.ArgumentParser(description="past CS cases -> company knowledge link backfill (default preview: writes "
                                                 "nothing, still asks the AI and costs money).")
    parser.add_argument("--apply", action="store_true", help="사례 칸 · 벡터에 실제로 적는다(기본은 미리 보기)")
    parser.add_argument("--i-have-owner-approval", dest="owner_approval", action="store_true",
                        help="local · staging 밖(운영)에 적을 때 꼭: 사장님이 미리 본 수를 보고 적으라고 했다")
    parser.add_argument("--limit", type=int, default=100, help="이번에 다룰 사례 수 상한(기본 100)")
    parser.add_argument("--max-usd", dest="max_usd", type=Decimal, default=None,
                        help="AI 확인 누적 돈(달러)이 이 값에 닿으면 멈춘다(마지막 한 건만큼 넘을 수 있다)")
    parser.add_argument("--since", type=_day, default=link.SINCE, help="이 날(UTC) 뒤 사례만(기본 운영 사례 시작일)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--eval", type=int, metavar="N", help="정답을 아는 사례 N건으로 판정만 한다(안 적음)")
    mode.add_argument("--undo-version", dest="undo_version", type=int, metavar="N", help="그 판이 적은 칸을 비운다(--apply)")
    mode.add_argument("--embed", action="store_true", help="빠진 사례 벡터만 채운다(--apply 없으면 수만 센다)")
    parser.add_argument("--drop-conf", dest="drop_conf", choices=CONFS, help="--undo-version 에서 이 확신 등급만 비운다")
    return parser.parse_args(argv)


class Halt(Exception):
    """이번 몫을 멈추는 까닭 코드(돈 상한 · 준비 안 됨 · 벡터 못 만듦)."""


def _ready(session: Any) -> Any:
    """학습 길 준비 확인 — 스위치만 건너뛴다. 막히면 :class:`Halt`."""
    off, cfg = off_reason(session, CASE_LINK_FIELD)
    if off not in (None, OFF_SWITCH):
        session.rollback()
        raise Halt(f"off_{off}")
    return cfg


def _embed_ready(session: Any) -> Any:
    chat_cfg = read_chat_settings(session)
    reason = embed_off_reason(session, chat_cfg, EMBED_FIELD)
    if reason is not None:
        session.rollback()
        raise Halt(f"embed_off_{reason}")
    return chat_cfg


def _ask(session: Any, question: str, answer: str, vector: list, *, topics: list, cfg: Any, now: datetime.datetime,
         client: Any) -> tuple[list, Optional[Verdict]]:
    """(후보, 판정) — 후보가 없으면 ``([], None)``. 돈 상한 · 준비 안 됨은 :class:`Halt`."""
    found = link.candidates(session, vector)
    if not found:
        return [], None
    try:
        return found, judge_case(session, question=question, answer=answer, cands=found, topics=topics, cfg=cfg, now=now,
                                 client=client)
    except (BrainNotReady, SpendCapReached) as exc:
        raise Halt(f"brain_{exc.code}") from None


def _usable(rows: list) -> tuple[list, dict]:
    """(사용할 ``(번호, 질문, 답)``, 번호 → 사례 글) — 가림 · 글 없음은 뺀다."""
    items, bodies = [], {}
    for turn_id, question, answer in rows:
        pair, body = case_pair(question or "", answer or ""), case_text(question, answer)
        if pair is not None and body is not None:
            items.append((turn_id, pair[0], pair[1]))
            bodies[turn_id] = body
    return items, bodies


# ── 잇기 ─────────────────────────────────────────────────────────────────
class Linker:
    """사례를 묶음으로 읽어 후보 → AI 확인 → (apply 이면) 적기. 건마다 커밋한다."""

    def __init__(self, session: Any, args: argparse.Namespace, now: datetime.datetime, client: Any) -> None:
        self.session, self.args, self.now, self.client = session, args, now, client
        self.cfg = _ready(session)
        self.chat_cfg = _embed_ready(session) if args.apply else read_chat_settings(session)
        self.day = now.astimezone(KST).date().isoformat()
        self.seen: set[int] = set()
        self.topics = link._known_topics(session)  # noqa: SLF001 — 하루 걸음과 같은 주제 이름 목록
        self.spent = Decimal(0)
        self.counts: Counter = Counter()
        self.conf: Counter = Counter()

    def _skip(self, turn_id: int) -> None:
        self.counts["skipped"] += 1
        if self.args.apply:
            link.write_link(self.session, turn_id, Verdict(None, link.SKIP, None, Decimal(0)), day=self.day)

    def _one(self, turn_id: int, question: str, answer: str, vector: list) -> None:
        cap = self.args.max_usd
        if cap is not None and self.spent >= cap:
            raise Halt("max_usd")
        found, verdict = _ask(self.session, question, answer, vector, topics=self.topics, cfg=self.cfg, now=self.now,
                              client=self.client)
        if not found:
            self.counts["no_cand"] += 1
            return
        if verdict is None:
            self.counts["failed"] += 1
            return
        self.spent += verdict.cost
        self.counts["judged"] += 1
        keyed = verdict.key is not None and verdict.conf in link.COUNTED_CONF
        if self.args.apply and not link.write_link(self.session, turn_id, verdict, day=self.day):
            self.counts["raced"] += 1  # 다른 길이 먼저 적었다
            return
        self.conf[verdict.conf] += 1
        self.counts["keyed"] += int(keyed)
        if verdict.topic and verdict.topic not in self.topics:
            self.topics.append(verdict.topic)

    def _batch(self, rows: list) -> None:
        for turn_id, _q, _a in rows:
            self.seen.add(turn_id)
        items, bodies = _usable(rows)
        for turn_id, _q, _a in rows:
            if turn_id not in bodies:
                self._skip(turn_id)
        have = link.case_vectors(self.session, bodies)
        if self.args.apply and bodies:
            try:
                have = link._fill_vectors(self.session, bodies, have, cfg=self.chat_cfg, now=self.now)  # noqa: SLF001
            except EmbedUnavailable as exc:
                self.session.rollback()
                raise Halt(f"embed_{exc.code}") from None
        for turn_id, question, answer in items:
            if turn_id in have:
                self._one(turn_id, question, answer, have[turn_id])
            else:
                self.counts["no_vector"] += 1  # 미리 보기는 벡터를 만들지 않는다 — --embed 로 먼저

    def run(self) -> dict[str, Any]:
        since, limit = self.args.since, max(1, self.args.limit)
        before = len(link.pending_cases(self.session, since=since, limit=EVERY))
        halted = None
        try:
            while len(self.seen) < limit:
                rows = link.pending_cases(self.session, since=since, limit=min(BATCH, limit - len(self.seen)),
                                          skip=self.seen)
                if not rows:
                    break
                self._batch(rows)
        except Halt as exc:
            halted = str(exc)
        if self.conf and self.args.apply:
            link.refresh_summary(self.session, self.now)
        self.session.rollback()  # 미리 보기 · 멈춤의 열린 트랜잭션을 닫는다(적은 것은 건마다 이미 커밋)
        left = len(link.pending_cases(self.session, since=since, limit=EVERY)) if self.args.apply else before
        judged = self.counts["judged"]
        out = {"mode": "link", "seen": len(self.seen), "pending_before": before, "judged": judged,
               "by_conf": {k: self.conf.get(k, 0) for k in (CONF_HIGH, CONF_MID, CONF_LOW, CONF_NONE)},
               "keyed": self.counts["keyed"], "skipped": self.counts["skipped"], "no_cand": self.counts["no_cand"],
               "no_vector": self.counts["no_vector"], "failed": self.counts["failed"], "raced": self.counts["raced"],
               "spent_usd": str(self.spent), "halted": halted, "remaining": left,
               "remaining_usd_estimate": str((self.spent / judged * left).quantize(Decimal("0.01"))) if judged else None}
        return out


# ── 정답으로 재기 ────────────────────────────────────────────────────────
def known_answers(session: Any) -> dict[int, set[str]]:
    """사례 번호 → 정답 지식 키 모음(반영된 제안의 근거에 ``case:<번호>`` 가 있고 그 제안의 지식 키)."""
    out: dict[int, set[str]] = {}
    for key, evidence in session.execute(select(BrainChange.item_key, BrainChange.evidence).where(
            BrainChange.status == CHANGE_APPLIED, BrainChange.item_key.isnot(None))):
        for ref in evidence if isinstance(evidence, list) else []:
            if isinstance(ref, str) and ref.startswith(CASE_REF) and ref[len(CASE_REF):].isdigit():
                out.setdefault(int(ref[len(CASE_REF):]), set()).add(key)
    return out


def _known_rows(session: Any, ids: list[int]) -> list[tuple[int, Optional[str], Optional[str]]]:
    rows: list = []
    for start in range(0, len(ids), 500):
        rows += session.execute(select(CsAgentTurn.id, CsAgentTurn.masked_question, CsAgentTurn.staff_reply_masked).where(
            CsAgentTurn.id.in_(ids[start:start + 500]), CsAgentTurn.outcome.in_(LEARNING_OUTCOMES),
            CsAgentTurn.held_out.is_(False), CsAgentTurn.masked_question.isnot(None),
            CsAgentTurn.staff_reply_masked.isnot(None))).all()
    return sorted(((int(i), q, a) for i, q, a in rows), reverse=True)


def run_eval(session: Any, args: argparse.Namespace, now: datetime.datetime, client: Any) -> dict[str, Any]:
    """정답을 아는 사례 N건을 판정만 한다(아무것도 적지 않는다 — 벡터가 없는 사례는 건너뛰고 수만 센다)."""
    cfg = _ready(session)
    answers = known_answers(session)
    items, _bodies = _usable(_known_rows(session, sorted(answers)))
    have = link.case_vectors(session, [i for i, _q, _a in items])
    ready = [item for item in items if item[0] in have]
    table: dict[str, Counter] = {k: Counter() for k in (CONF_HIGH, CONF_MID, CONF_LOW, CONF_NONE)}
    counts: Counter = Counter()
    spent, halted = Decimal(0), None
    try:
        for turn_id, question, answer in ready[:max(1, args.eval)]:
            if args.max_usd is not None and spent >= args.max_usd:
                raise Halt("max_usd")
            found, verdict = _ask(session, question, answer, have[turn_id], topics=[], cfg=cfg, now=now, client=client)
            if not found:
                counts["no_cand"] += 1
                continue
            if verdict is None:
                counts["failed"] += 1
                continue
            spent += verdict.cost
            counts["in_candidates"] += int(bool(answers[turn_id] & {c.key for c in found}))
            result = "none" if verdict.key is None else "right" if verdict.key in answers[turn_id] else "wrong"
            table[verdict.conf][result] += 1
    except Halt as exc:
        halted = str(exc)
    session.rollback()
    by_conf = {k: {"right": c["right"], "wrong": c["wrong"], "none": c["none"],
                   "right_rate": round(c["right"] / sum(c.values()), 3) if c else None} for k, c in table.items()}
    keyed = [table[c] for c in link.COUNTED_CONF]
    right, wrong = sum(c["right"] for c in keyed), sum(c["wrong"] for c in keyed)
    total = sum(sum(c.values()) for c in table.values())
    return {"mode": "eval", "known_cases": len(answers), "usable": len(items), "no_vector": len(items) - len(ready),
            "evaluated": total, "right": sum(c["right"] for c in table.values()),
            "wrong": sum(c["wrong"] for c in table.values()), "none": sum(c["none"] for c in table.values()),
            "keyed_right_rate": round(right / (right + wrong), 3) if right + wrong else None, "by_conf": by_conf,
            "answer_in_candidates": counts["in_candidates"], "no_cand": counts["no_cand"], "failed": counts["failed"],
            "spent_usd": str(spent), "halted": halted}


# ── 되돌리기 · 벡터 채우기 ───────────────────────────────────────────────
def run_undo(session: Any, args: argparse.Namespace, now: datetime.datetime) -> dict[str, Any]:
    """그 판이 적은 칸을 비운다(``--apply``). 미리 보기는 비울 줄 수만 센다."""
    if args.apply:
        cleared = link.undo_version(session, args.undo_version, conf=args.drop_conf)  # 요약도 다시 센다
    else:
        stmt = select(func.count()).select_from(CsAgentTurn).where(
            CsAgentTurn.knowledge_link.isnot(None), CsAgentTurn.knowledge_link["v"].as_integer() == int(args.undo_version))
        if args.drop_conf:
            stmt = stmt.where(CsAgentTurn.knowledge_link["conf"].as_string() == args.drop_conf)
        cleared = int(session.execute(stmt).scalar() or 0)
        session.rollback()
    return {"mode": "undo", "version": args.undo_version, "drop_conf": args.drop_conf, "cleared": cleared}


def run_embed_missing(session: Any, args: argparse.Namespace, now: datetime.datetime) -> dict[str, Any]:
    """빠진(또는 글이 바뀐) 사례 벡터만 채운다. 미리 보기는 수 · 어림 돈만."""
    todo = case_todo(session, max(1, args.limit))
    out: dict[str, Any] = {"mode": "embed", "missing": len(todo)}
    if not args.apply:
        session.rollback()
        return {**out, "embedded": 0, "estimate_usd": str(estimate_cost([body for _k, _v, body in todo]))}
    chat_cfg = _embed_ready(session)
    try:
        link._fill_vectors(session, {int(k): body for k, _v, body in todo}, {}, cfg=chat_cfg, now=now)  # noqa: SLF001
    except EmbedUnavailable as exc:
        session.rollback()
        return {**out, "embedded": None, "halted": f"embed_{exc.code}"}
    return {**out, "embedded": len(todo), "halted": None}


# ── 진입점 ───────────────────────────────────────────────────────────────
def _check(args: argparse.Namespace, environment: str) -> None:
    if args.limit < 1 or (args.eval is not None and args.eval < 1) or (args.max_usd is not None and args.max_usd < 0):
        raise Refused("BAD_NUMBER", "--limit · --eval 은 1 이상, --max-usd 는 0 이상")
    if args.drop_conf and args.undo_version is None:
        raise Refused("DROP_CONF_NEEDS_UNDO", "--drop-conf 는 --undo-version 과만 쓴다")
    if args.apply and args.eval is not None:
        raise Refused("EVAL_NEVER_WRITES", "--eval 은 적지 않는다(--apply 와 같이 쓰지 않는다)")
    if args.apply and TOOL.needs_owner_approval(environment) and not args.owner_approval:
        raise Refused("OWNER_APPROVAL_REQUIRED",
                      f"{environment} 에는 사장님 승인 표시(--i-have-owner-approval) 없이 적지 않는다")


def run(argv: Optional[list] = None, client: Any = None) -> int:
    """CLI 진입점.

    Returns:
        0 = 정상(미리 보기 · 적음 · 돈 상한에서 멈춤 포함), 1 = 적지 않고 막음(운영 승인 · 인자 꼴),
        3 = 준비 안 됨으로 멈춤(긴급 정지 · 돈 줄 · 의미 찾기 등).
    """
    args = parse_args(argv)
    environment = TOOL.target_environment(resolve_environment(), DB_URL, os.environ.get("RAILWAY_PROJECT_NAME"),
                                          os.environ.get("RAILWAY_SERVICE_ID"))
    out: dict = {"environment": environment, "applied": bool(args.apply)}
    try:
        _check(args, environment)
        with app.app_context():
            try:
                now = now_kst()
                if args.undo_version is not None:
                    out.update(run_undo(db_session, args, now))
                elif args.embed:
                    out.update(run_embed_missing(db_session, args, now))
                elif args.eval is not None:
                    out.update(run_eval(db_session, args, now, client))
                else:
                    out.update(Linker(db_session, args, now, client).run())
            except Halt as exc:
                out.update(mode="halted", halted=str(exc))
            finally:
                db_session.rollback()
                db_session.remove()
    except Refused as exc:
        out.update(ok=False, error=exc.code, message=str(exc))
        _print(out)
        return EXIT_REFUSED
    out["ok"] = True
    _print(out)
    return EXIT_NOT_READY if out.get("halted") not in (None, "max_usd") else EXIT_OK


def _print(out: dict) -> None:
    """JSON 출력(PS-ENC-01 — cp949 콘솔에서도 한글이 깨지지 않게 UTF-8 로)."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str), flush=True)


if __name__ == "__main__":
    sys.exit(run())
