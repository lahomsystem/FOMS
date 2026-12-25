"""제안 · 관문 · 반영을 나눈 뒤에도 옛 함수와 같은지 — 답 · DB 에 남은 줄 · 던진 오류를 갈래마다 견준다.

같은 이야기를 옛 모듈과 새 모듈로 저마다 깨끗한 DB 에서 돌리고 남은 것을 통째로 견준다. 자료는 모두 지어낸 것이다.
"""
from __future__ import annotations

import dataclasses
import importlib
import types
from typing import Any, Callable, Optional

import pytest
from sqlalchemy import event, select
from sqlalchemy.dialects import postgresql

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainChangeRequest, BrainLink, BrainObject, BrainRelease
from foms.services.wdcalculator.catalog import Catalog
from models import SecurityLog, SystemSetting
from tests.conftest import _reset_database_to_fresh
from tests.support.brain_support import NOW, REASON, no_conflict, person, synth_catalog, values

NEW = "foms.areas.knowledge.service"
HOMES = {"store": "items", "external": "items", "errors": "items", "merge_plan": "links", "bundle_plan": "links"}
TABLES = (BrainObject, BrainLink, BrainChange, BrainRelease, BrainChangeRequest, SecurityLog, SystemSetting)
AGENT = "agent:cs_handoff_learning"
DOC = {"approved_by": "합성", "approved_at": "2026-10-20"}
CATALOG = Catalog(products=(), option_categories=({"id": 4, "name": "합성 묶음", "options": [
    {"id": 1, "name": "합성 옵션", "price": 0}]},))


def leftovers() -> dict[str, list[dict[str, Any]]]:
    """지식에 딸린 표마다 남은 줄 전부(모든 칸, 번호 차례 — 돌린 때의 시계가 찍히는 칸만 빼고)."""
    db_session.flush()
    db_session.expire_all()
    rows = {t.name: db_session.execute(select(t).order_by(*t.primary_key)).mappings()
            for t in (model.__table__ for model in TABLES)}
    return {name: [{k: v for k, v in row.items() if k not in ("updated_at", "timestamp")} for row in found]
            for name, found in rows.items()}


class Side:
    """옛 모듈이나 새 모듈 한쪽 — 이름으로 모듈을 꺼내고, 그쪽 함수로 재료를 만든다."""

    def __init__(self, new: bool) -> None:
        self._new = new
        _reset_database_to_fresh()
        self.admin = person(db_session, "sp_admin")
        self.staff = person(db_session, "sp_staff", role="STAFF", team="CS")
        self.boss = person(db_session, "sp_boss", role="MANAGER", team="CS")
        self.off = person(db_session, "sp_off", active=False)

    def __getattr__(self, name: str) -> Any:
        home = f"{NEW}.{HOMES.get(name, 'propose')}" if self._new else "foms.services.brain"
        return importlib.import_module(f"{home}.{name}")

    def auto(self, lane: bool = False) -> Any:
        """사람 없이 반영하는 길."""
        return self.apply.AutoLearn(self.admin.id, lane=lane)

    def make(self, key: str, item_type: str = "product_line", *, layer: str = "common", brand: str = "COMMON",
             **vals: Any) -> Any:
        """항목 하나를 만들어 반영한다."""
        made = self.proposals.propose_create(
            db_session, key=key, brand=brand, layer=layer, item_type=item_type, reason=REASON, now=NOW, known="",
            values=values(vals.pop("name", key.split("/")[-1]), **vals),
            proposer=self.proposals.Proposer.user(self.admin.id))
        self.apply.apply_change(db_session, made.id, actor=self.admin, now=NOW)
        return self.store.current_object(db_session, key)

    def tie(self, kind: str, start: str, end: str) -> Any:
        """연결 하나를 제안해 반영한다."""
        made = self.proposals.propose_link(db_session, op="link_add", kind=kind, from_key=start, to_key=end,
                                           reason=REASON, proposer=self.proposals.Proposer.user(self.admin.id), now=NOW)
        return self.apply.apply_change(db_session, made.id, actor=self.admin, now=NOW)

    def row(self, op: str, key: str, by: Optional[str] = None, **columns: Any) -> int:
        """제안 줄을 바로 넣는다 — 제안 단계가 미리 막는 자료도 반영까지 가 보게."""
        columns.setdefault("status", "open")
        columns["fields"] = {k: {"before": None, "after": v} for k, v in (columns.get("fields") or {}).items()}
        change = BrainChange(op=op, item_key=key, grade="B", reason=REASON, created_at=NOW,
                             proposed_by=by or f"user:{self.admin.id}", **columns)
        db_session.add(change)
        db_session.flush()
        return change.id

    def born(self, key: str, item_type: str, *lines: str, by: Optional[str] = None, **columns: Any) -> int:
        """딸린 연결 줄을 실은 만들기 제안."""
        columns.setdefault("layer", "common")
        return self.row("create", key, by, brand="COMMON", item_type=item_type, evidence=list(lines),
                        fields=values(key.split("/")[-1]), action="propose_create", **columns)

    def ties(self, kind: str, start: str, end: str, by: Optional[str] = None, op: str = "link_add",
             **columns: Any) -> int:
        """연결 제안 줄을 바로 넣는다."""
        return self.row(op, start, by, link_kind=kind, link_from=start, link_to=end, **columns)

    def go(self, change_id: int, **how: Any) -> Callable[[], Any]:
        """그 제안의 반영(부르면 돈다)."""
        how.setdefault("actor", self.admin)
        return lambda: self.apply.apply_change(db_session, change_id, now=NOW, **how)


def outcome(call: Callable[[], Any]) -> tuple[str, Any]:
    """답(묶음은 사전으로) 또는 오류의 이름 · 글 · 속성."""
    try:
        answer = call()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
        return type(exc).__name__, (str(exc), dict(vars(exc)))
    return "ok", dataclasses.asdict(answer) if dataclasses.is_dataclass(answer) else answer


def tell(story: Callable[[Side], Any]) -> tuple[Any, dict[str, Any]]:
    """이야기를 옛 쪽 · 새 쪽에서 돌려 같은지 보고 옛 쪽의 (답, 남은 줄)을 돌려준다."""
    heard = []
    for new in (False, True):
        side = Side(new)
        with side.external.catalog_source(synth_catalog), side.ai_gates.judge_source(no_conflict):
            call = story(side)
            before, asked = leftovers(), []

            def ask(state: Any) -> None:
                asked.append(str(state.statement.compile(dialect=postgresql.dialect())))
            event.listen(db_session, "do_orm_execute", ask)
            answer = outcome(call)
            event.remove(db_session, "do_orm_execute", ask)
            heard.append((answer, before, leftovers(), asked))
    old, new_ = heard
    assert old[1] == new_[1]
    assert old[0] == new_[0]
    assert old[2] == new_[2]
    assert old[3] == new_[3], "DB 에 묻는 차례나 줄을 잠그는 자리가 다르다"
    return old[0], old[2]


def world(side: Side) -> Side:
    """연결 이야기의 바탕 — 유형마다 하나씩."""
    side.make("common/door")
    side.make("common/slide")
    side.make("common/rule", "build_rule")
    side.make("common/spec", "spec")
    side.make("common/term", "term")
    side.make("common/opt", "option")
    side.make("option/group-4", "option", name="합성 묶음")
    side.make("common/hidden", "term", visibility="admin")
    side.make("common/secret", "build_rule", visibility="admin")
    side.make("common/say", "template", layer="cs", payload={"doc_id": "sp_say", "intents": ["synth"], **DOC})
    side.make("common/price", "price_rule", checked_at="2026-11-01", payload={"doc_id": "sp_price", **DOC})
    return side


STORIES: dict[str, tuple[Callable[[Side], Any], str, str]] = {}


def expect(name: str, said: str = "") -> Callable[[Callable[[Side], Any]], Callable[[Side], Any]]:
    """이야기 하나를 싣는다 — 옛 쪽이 이 결과 · 이 글로 끝나야 그 갈래를 정말 지난 것이다."""
    def keep(story: Callable[[Side], Any]) -> Callable[[Side], Any]:
        STORIES[story.__name__] = (story, name, said)
        return story
    return keep


def tales(name: str, said: str, **stories: Callable[[Side], Any]) -> None:
    """같은 결과로 끝나는 짧은 이야기 여럿."""
    for title, story in stories.items():
        STORIES[title] = (story, name, said)


# ── 반영하는 길 고르기 ────────────────────────────────────────────────────
tales("BrainTargetError", "열린 제안이 아니다",
      no_such=lambda s: s.go(999),
      closed_one=lambda s: s.go(s.born("common/a", "term", status="rejected"), as_import=True))
tales("BrainTargetError", "옮기기 반영은",
      import_of_other=lambda s: s.go(s.born("common/a", "term"), as_import=True),
      import_before_auto=lambda s: s.go(s.born("common/a", "term"), as_import=True, auto=s.auto(True)))
tales("BrainPermissionError", "가르기 저절로",
      lane_creates=lambda s: s.go(s.born("common/a", "term", by=AGENT), auto=s.auto(True)),
      lane_import=lambda s: s.go(s.born("common/a", "term", by="import"), as_import=True, auto=s.auto(True)),
      lane_card=lambda s: s.go(world(s).ties("uses", "common/spec", "common/term", action="link_recheck"),
                               auto=s.auto(True)))
tales("BrainPermissionError", "학습 에이전트의",
      auto_import=lambda s: s.go(s.born("common/a", "term", by="import"), as_import=True, auto=s.auto()),
      auto_by_person=lambda s: s.go(s.born("common/a", "term"), auto=s.auto()),
      lane_with_import=lambda s: s.go(world(s).ties("uses", "common/spec", "common/term", by="import"),
                                      as_import=True, auto=s.auto(True)),
      auto_retires=lambda s: s.go(s.row("retire", s.make("common/a").item_key, AGENT, base_version=1, brand="COMMON",
                                        layer="common", item_type="product_line"), auto=s.auto()))


@expect("ok")
def creates_with_detail(side: Side) -> Any:
    side.born("common/a", "term")  # 같은 키의 다른 제안 — '기준 판 바뀜'이 적힌다
    return side.go(side.born("common/a", "term"), detail={"seconds": 4}, action="edit_apply")


@expect("ok")
def creates_auto(side: Side) -> Any:
    return side.go(side.born("common/a", "term", by=AGENT), auto=side.auto(), actor=None, action="edit_apply")


@expect("ok")
def creates_document(side: Side) -> Any:
    made = side.row("create", "lahom/fact", brand="LAHOM", layer="common", item_type="fact",
                    fields=values("사실", payload={"doc_id": "sp_fact", **DOC}))
    return side.go(made)


@expect("ok")
def imports(side: Side) -> Any:
    side.make("common/door")
    made = side.born("common/a", "build_rule", "link_to:applies_to:common/door", by="import")
    return side.go(made, as_import=True, action="edit_apply")


def _next_version(op: str, field: str, value: str) -> Callable[[Side], Any]:
    """이미 있는 항목의 다음 판."""
    return lambda s: s.go(s.row(op, s.make("common/a", "term").item_key, brand="COMMON", layer="common",
                                item_type="term", base_version=1, fields={field: value}))


tales("ok", "", updates=_next_version("update", "text", "합성 새 글"), retires=_next_version("retire", "status", "retired"))


@expect("ok")
def deletes_with_links(side: Side) -> Any:
    world(side).tie("uses", "common/spec", "common/term")
    side.ties("uses", "common/spec", "common/term", op="link_remove", base_version=1)
    return side.go(side.row("delete", "common/term", brand="COMMON", layer="common", item_type="term", base_version=1))


@expect("ok")
def merges(side: Side) -> Any:
    for key, name in (("lahom/keep", "합성 높이"), ("lahom/old", "합성 옛 높이")):
        side.make(key, "spec", brand="LAHOM", name=name, text=f"{name} 글")
    side.make("common/door")
    side.tie("applies_to", "lahom/old", "common/door")
    made = side.merge_plan.propose_merge(db_session, keep="lahom/keep", retire=["lahom/old"], text="합성 높이 글 하나",
                                         reason=REASON, now=NOW)
    return side.go(made.id)


@expect("ok")
def bundles(side: Side) -> Any:
    side.make("option/4-1", "option", payload={"category": "합성 묶음", "option_kind": "part"})
    with side.external.catalog_source(lambda: CATALOG):
        side.tie("value_from", "option/4-1", "calc:option/4:1")
    made = side.bundle_plan.propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    return side.go(made.id)


# ── 연결 반영 ─────────────────────────────────────────────────────────────
@expect("ok")
def adds_link(side: Side) -> Any:
    world(side).ties("uses", "common/spec", "common/term")
    return side.go(side.ties("uses", "common/spec", "common/term"))


@expect("ok")
def adds_link_import(side: Side) -> Any:
    """첫 판이 이때 생기고, 판에 적는 이름은 정한 길이에서 잘린다."""
    start, end = (side.make(f"common/{letter * 110}", kind).item_key for letter, kind in (("s", "spec"), ("t", "term")))
    db_session.query(BrainRelease).delete()
    made = side.ties("uses", start, end, by="import", fields={"confidence": "evidenced"})
    return side.go(made, as_import=True)


@expect("ok")
def adds_group_auto(side: Side) -> Any:
    side.make("option/group-4", "option")
    side.make("option/4-1", "option")
    return side.go(side.ties("broader", "option/4-1", "option/group-4", by=AGENT, action="born_link"), auto=side.auto())


@expect("ok")
def keeps_link(side: Side) -> Any:
    """'최대 하나'인 종류의 새 판 — 자기 자신은 세지 않는다."""
    world(side).tie("value_from", "common/spec", "calc:product/1")
    return side.go(side.ties("value_from", "common/spec", "calc:product/1", base_version=1, action="link_keep"))


@expect("ok")
def removes_link(side: Side) -> Any:
    world(side).tie("uses", "common/spec", "common/term")
    return side.go(side.ties("uses", "common/spec", "common/term", op="link_remove", base_version=1))


@expect("ok")
def removes_odd_pair(side: Side) -> Any:
    """허용 짝 밖의 옛 연결도 뺄 수 있다."""
    world(side)
    db_session.add(BrainLink(kind="uses", from_key="common/door", to_key="common/term", version=1, recorded_at=NOW,
                             confidence="confirmed", created_by="import"))
    return side.go(side.ties("uses", "common/door", "common/term", op="link_remove", base_version=1))


def _decision(side: Side, **vals: Any) -> Side:
    side.make("lahom/decided", "owner_decision", brand="LAHOM", visibility="admin", evidence_kind="decision",
              evidence_ref="D901", payload={"decision_no": "D901", "decided_on": "2026-11-01"}, **vals)
    side.make("common/term", "term")
    return side


@expect("ok")
def supersedes(side: Side) -> Any:
    _decision(side, valid_from="2026-11-01").row("update", "common/term", item_type="term")
    return side.go(side.ties("supersedes", "lahom/decided", "common/term"))


@expect("ok")
def supersedes_ended(side: Side) -> Any:
    _decision(side).make("common/gone", "term", valid_to="2026-10-01")
    return side.go(side.ties("supersedes", "lahom/decided", "common/gone"))


def _link_story(kind: str, start: str, end: str, how: str = "", **columns: Any) -> Callable[[Side], Any]:
    """연결 하나를 반영한다. ``how`` 는 길(auto · lane) 또는 반영하는 사람."""
    def story(side: Side) -> Any:
        change = world(side).ties(kind, start, end, by=AGENT if how == "auto" else None, **columns)
        if how in ("auto", "lane"):
            return side.go(change, auto=side.auto(how == "lane"), actor=None)
        return side.go(change, actor=getattr(side, how or "admin"))
    return story


tales("BrainPermissionError", "정한 잇기 종류만",
      held_kind=_link_story("requires", "common/rule", "common/door", "auto"),
      held_before_missing=_link_story("requires", "common/rule", "common/none", "auto"))
tales("BrainPermissionError", "옵션을 묶음에",
      held_types=lambda s: s.go((s.make("option/4-1", "term"), s.make("option/group-4", "term", visibility="admin"),
                                 s.ties("broader", "option/4-1", "option/group-4", by=AGENT, action="born_link"))[2],
                                auto=s.auto()))
tales("BrainPermissionError", "모두가 보는 지식끼리만",
      auto_hidden_end=_link_story("uses", "common/spec", "common/hidden", "auto"),
      auto_hidden_start=_link_story("applies_to", "common/secret", "common/door", "auto"))
tales("BrainPermissionError", "기준 답에 잇지 않는다",
      auto_template=_link_story("uses", "common/say", "common/term", "auto"),
      lane_price=_link_story("uses", "common/price", "common/term", "lane"))
tales("ok", "",
      auto_price=_link_story("uses", "common/price", "common/term", "auto"),
      adds_link_auto=_link_story("uses", "common/spec", "common/term", "auto"),
      adds_link_lane=_link_story("uses", "common/spec", "common/term", "lane"))
tales("BrainTargetError", "허용하지 않는 링크 짝이거나",
      no_start=_link_story("uses", "common/none", "common/term"),
      no_end=_link_story("uses", "common/spec", "common/none"),
      bad_pair=_link_story("uses", "common/spec", "common/door"),
      no_end_to_remove=_link_story("uses", "common/spec", "common/none", op="link_remove"),
      no_end_before_permission=_link_story("uses", "common/spec", "common/none", "staff"))
tales("BrainPermissionError", "",
      staff_links=_link_story("uses", "common/spec", "common/term", "staff"),
      off_links=_link_story("uses", "common/spec", "common/term", "off"),
      boss_sees_not=_link_story("uses", "common/say", "common/hidden", "boss"),
      staff_before_missing_ref=_link_story("value_from", "common/spec", "calc:product/99", "staff"))
tales("BrainExternalRefError", "", missing_ref=_link_story("value_from", "common/spec", "calc:product/99"),
      missing_ref_before_version=_link_story("value_from", "common/spec", "calc:product/99", base_version=3))
tales("BrainConflictError", "",
      stale_link=_link_story("uses", "common/spec", "common/term", base_version=3),
      nothing_to_remove=_link_story("uses", "common/spec", "common/term", op="link_remove", base_version=1),
      version_before_shape=_link_story("uses", "common/spec", "common/term", base_version=3, fields={"payload": "글"}))
tales("BrainShapeError", "payload", link_shape=_link_story("uses", "common/spec", "common/term",
                                                           fields={"payload": "글"}))


@expect("BrainConflictError")
def already_linked(side: Side) -> Any:
    world(side).tie("uses", "common/spec", "common/term")
    return side.go(side.ties("uses", "common/spec", "common/term"))


@expect("BrainLinkLimitError")
def one_too_many(side: Side) -> Any:
    world(side).tie("value_from", "common/spec", "calc:product/1")
    return side.go(side.ties("value_from", "common/spec", "calc:product/7", base_version=5))


@expect("BrainLinkRuleError")
def opposed(side: Side) -> Any:
    world(side).tie("requires", "common/rule", "common/door")
    return side.go(side.ties("excludes", "common/rule", "common/door", base_version=5))


@expect("BrainLinkRuleError")
def cycle(side: Side) -> Any:
    world(side).tie("broader", "common/door", "common/slide")
    return side.go(side.ties("broader", "common/slide", "common/door"))


# ── 딸린 연결 ─────────────────────────────────────────────────────────────
TO_DOOR = "link_to:applies_to:common/door"


def _born_story(item_type: str, *lines: str, how: str = "", past: str = "", **columns: Any) -> Callable[[Side], Any]:
    """딸린 줄을 실은 만들기를 반영한다. ``past`` 는 그 첫 줄과 같은 연결의 앞선 제안 상태."""
    def story(side: Side) -> Any:
        world(side)
        if past:
            kind, end = lines[0].split(":", 1)[1].removesuffix("@ai").split(":", 1)
            side.ties(kind, "common/new", end, status=past)
        made = side.born("common/new", item_type, *lines, by=AGENT if how == "auto" else None, **columns)
        if how == "auto":
            return side.go(made, auto=side.auto(), actor=None)
        return side.go(made, actor=getattr(side, how or "admin"))
    return story


for _title, _story in {
    "born_links": _born_story("build_rule", TO_DOOR, "link_to:applies_to:common/slide@ai"),
    "born_waits": _born_story("spec", "link_to:uses:common/later"),
    "born_ai_waits": _born_story("build_rule", "link_to:applies_to:common/later@ai"),
    "born_bad_pair": _born_story("spec", "link_to:uses:common/door"),
    "born_card_left": _born_story("situation", "link_to:uses:common/hidden", how="boss", layer="cs"),
    "born_ai_dropped": _born_story("situation", "link_to:uses:common/hidden@ai", how="boss", layer="cs"),
    "born_auto": _born_story("spec", "link_to:uses:common/term", how="auto"),
    "born_auto_card": _born_story("spec", "link_to:uses:common/hidden", how="auto"),
    "born_auto_held": _born_story("spec", "link_to:requires:common/door", "link_to:broader:common/spec", how="auto"),
    "born_auto_open": _born_story("spec", "link_to:uses:common/term", how="auto", past="open"),
    "born_auto_rejected": _born_story("spec", "link_to:uses:common/term", how="auto", past="rejected"),
    "born_open": _born_story("spec", "link_to:uses:common/term", past="open"),
    "born_rejected": _born_story("spec", "link_to:uses:common/term", past="rejected"),
    "born_ai_rejected": _born_story("spec", "link_to:uses:common/term@ai", past="rejected"),
}.items():
    STORIES[_title] = (_story, "ok", "")
tales("BrainTargetError", "지금 없습니다", must_is_gone=_born_story("build_rule", "link_to:applies_to:common/none"))
tales("BrainTargetError", "허용하지 않는", must_bad_pair=_born_story("build_rule", "link_to:applies_to:common/term"))


@expect("BrainTargetError", "먼저 승인해")
def must_is_open(side: Side) -> Any:
    side.born("common/later", "product_line")
    return side.go(side.born("common/new", "build_rule", "link_to:applies_to:common/later"))


@expect("ok")
def born_exists(side: Side) -> Any:
    world(side)
    db_session.add(BrainLink(kind="uses", from_key="common/new", to_key="common/term", version=1, recorded_at=NOW,
                             confidence="confirmed", created_by="import"))
    return side.go(side.born("common/new", "spec", "link_to:uses:common/term"))


def _late_story(past: str, how: str = "") -> Callable[[Side], Any]:
    """먼저 만든 항목이 기다리던 끝이 뒤늦게 생긴다."""
    def story(side: Side) -> Any:
        side.go(side.born("common/early", "spec", "link_to:uses:common/new"))()
        if past:
            side.ties("uses", "common/early", "common/new", status=past)
        made = side.born("common/new", "term", by=AGENT if how else None)
        return side.go(made, auto=side.auto() if how else None)
    return story


for _past in ("", "open", "rejected"):
    STORIES[f"late_{_past or 'new'}"] = (_late_story(_past), "ok", "")
STORIES["late_auto"] = (_late_story("", "auto"), "ok", "")


@pytest.mark.parametrize("name", STORIES)
def test_applying_leaves_the_same_rows(app, name):
    story, kind, said = STORIES[name]
    answered, answer = tell(story)[0]
    assert answered == kind, answer
    assert said in (answer[0] if answered != "ok" else "")


def test_born_lines_are_counted_as_expected(app):
    """딸린 연결 이야기가 저마다 다른 셈으로 끝났는지 — 갈래를 정말 지났는지 본다."""
    counted = {}
    for name, (story, kind, _said) in STORIES.items():
        if kind == "ok" and name.startswith(("born_", "late_")):
            detail = tell(story)[1]["security_logs"][-1]["detail"]
            counted[name] = {k: v for k, v in detail.items() if k.startswith("born")}
    assert counted == {
        "born_links": {"born": 2}, "born_waits": {"born_wait": 1}, "born_ai_waits": {"born_wait": 1},
        "born_bad_pair": {"born_drop": 1}, "born_card_left": {"born_card": 1}, "born_ai_dropped": {"born_drop": 1},
        "born_auto": {"born": 1}, "born_auto_card": {"born_card": 1}, "born_auto_held": {"born_drop": 1, "born_card": 1},
        "born_auto_open": {"born_skip": 1}, "born_auto_rejected": {"born_drop": 1}, "born_open": {"born": 1},
        "born_rejected": {"born": 1}, "born_ai_rejected": {"born_drop": 1}, "born_exists": {"born_has": 1},
        "late_new": {"born": 1}, "late_open": {"born_skip": 1}, "late_rejected": {"born_skip": 1},
        "late_auto": {"born_card": 1}}


@pytest.mark.parametrize("error", ["BrainConflictError", "BrainPermissionError", "RuntimeError"])
@pytest.mark.parametrize("line", ["link_to:uses:common/term", "link_to:uses:common/term@ai", TO_DOOR, f"{TO_DOOR}@ai"])
def test_a_stopped_born_link_ends_the_same(app, error, line):
    """연결 반영이 다른 까닭으로 멈출 때 — 꼭 있어야 하는 줄은 오류, 권한은 카드, 그 밖은 버림, 모르는 오류는 그대로."""
    def story(side: Side) -> Any:
        world(side).make("common/new", "build_rule" if TO_DOOR in line else "spec")

        def stop(*_args: Any, **_kwargs: Any) -> Any:
            raise {"RuntimeError": RuntimeError}.get(error) or getattr(side.errors, error)(3)
        host = types.SimpleNamespace(apply_change=stop, AutoLearn=side.apply.AutoLearn)
        owner = side.born("common/new", "build_rule" if TO_DOOR in line else "spec", line, status="applied")
        return lambda: side.born_apply.run_born(db_session, db_session.get(BrainChange, owner), side.admin, now=NOW,
                                                actor_id=side.admin.id, as_import=False, auto=None, host=host)
    (answered, answer), _left = tell(story)
    if error == "RuntimeError" or line == TO_DOOR:
        assert answered == error
    else:
        assert answer["cards" if error == "BrainPermissionError" and "@ai" not in line else "dropped"] == 1
