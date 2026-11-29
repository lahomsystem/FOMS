"""회사 지식 연결 수명 — 읽기만(설계 글 ``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 3절 · 4절 단계 1 · 2 · 3 · 5).

연결은 지식의 판이 아니라 **키**에 붙는다(종류 · 시작 키 · 끝 키). 그래서 이은 뒤 끝 지식 글이 바뀌어도 연결은 조용히 산다. 판
번호를 연결에 적지 않고(마이그레이션 없음 — 3.2 · 3.3) 쌓인 판 이력에서 센다.

- :func:`end_then` — 이을 때 판 = 그 키의 판 줄 가운데 기록 시각이 그 연결 **지금 판** 기록 시각보다 늦지 않은 마지막 줄. 같은
  반영에서 함께 쓴 줄(기록 시각이 같다)은 '뒤에 바뀜'이 아니다 — 엄격히 '보다 뒤'만 센다. 그대로 두기가 새 연결 판을 쓰면 기준이
  그날로 옮겨 간다.
- :func:`recheck_rows` — 다시 볼 연결 줄 전체(3.6 까닭 넷 · 하루 상한 전). 보는 사람이 양 끝을 볼 수 있는 것만, 하우드 지식이 한쪽
  끝인 연결은 뺀다(D317 — 하우드는 읽기만). 품질 수(:func:`.quality.link_measures`)와 화면이 같은 함수를 쓴다.
  **띄우지 않는 것**: 확인 날 · 확신 · 보기 범위 · 다른 이름 · 실음 칸만 바뀐 판, 바깥 자리 끝의 끝 쪽, 제품 · 옵션을 가리키는
  '적용' · 공정 단계를 가리키는 '공정 단계'의 끝 쪽 글(:data:`.constants.TO_TEXT_SKIP` — 12절 Q2), AI 가 바로 넣은 연결인데 새 글에도
  끝 이름이 글자 그대로 있고 그 이름이 하나를 가리킬 때(넣을 때 근거가 아직 서 있다 — 7.2 조건 1 · 2).
- :func:`recheck_links_view` · :func:`with_links` — 사장님(ADMIN) 화면 재료: 차례(3.7 — 은퇴 → 돈 · 조합 종류 → 글이 많이 바뀐
  차례, 같은 시작 지식은 붙여서) · 하루 상한(:data:`.constants.LINK_RECHECK_PER_DAY` − 오늘 정한 수) · 줄 글(사장님 말).
- :func:`touching` · :func:`delete_lines` — 지우기가 함께 닫을 연결 수 · 그 가운데 사람이 이은 수(지우기 카드 한 줄 · 감사 줄 ·
  지우기 막기 — 단계 5).

정하기(그대로 두기 · 닫기)는 :mod:`.link_life_act`. 이 모듈은 반영 동작(:mod:`.apply`)을 불러오지 않는다(반영 동작이
:func:`touching` 을 쓴다). 글 · 이름은 화면 줄에만 싣고 로그에는 싣지 않는다.
"""

from __future__ import annotations

import bisect
import datetime
import difflib
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import func, or_, select

from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.constants import (
    CHANGE_APPLIED, CHANGE_OPEN, IDENTITY_TYPES, LINK_CLOSE_ACTION, LINK_KEEP_ACTION, LINK_OPS, LINK_RECHECK_PER_DAY,
    OP_DELETE, STATUS_ACTIVE, STATUS_RETIRED, TO_TEXT_SKIP, external_type,
)
from foms.services.brain.display import LINK_DISPLAY
from foms.services.brain.inbox_bins import ref_label
from foms.services.brain.labels import mention_labels, norm, pref_of
from foms.services.brain.scope import Viewer, can_see
from foms.services.brain.store import in_force, is_current, not_group

FROM_RETIRED, TO_RETIRED, FROM_TEXT, TO_TEXT = "from_retired", "to_retired", "from_text", "to_text"
RETIRED_REASONS: frozenset[str] = frozenset({FROM_RETIRED, TO_RETIRED})
TEXT_REASONS: frozenset[str] = frozenset({FROM_TEXT, TO_TEXT})
#: 돈 · 조합 종류(3.7 줄 차례 ②) — 값 출처 · 사본 자리 · 수량 표 · 꼭 같이 · 같이 못 함 · 대체.
MONEY_KINDS: frozenset[str] = frozenset({"value_from", "copy_in", "quantity_from", "requires", "excludes", "supersedes"})
#: AI 가 바로 넣은 연결을 만든 제안의 닫은 액션 — :data:`.apply.AUTO_ACTION` · :data:`.learned.SEEN`(그 모듈을 부르면 돌려 부르기가
#: 된다 — 시험이 맞춘다).
AUTO_DECIDED: frozenset[str] = frozenset({"auto_learn", "auto_learn_seen"})
#: 읽기만 하는 브랜드(D317 '하우드는 멈추고 라홈만' — 합치기 카드와 같은 규칙).
HAUD_BRAND = "HAUD"
SNIPPET = 120
_KST = datetime.timedelta(hours=9)
DONE_KEEP = "연결을 유지했습니다. 내용이 또 바뀌면 다시 확인 목록에 올립니다."
DONE_CLOSE = "연결을 해제했습니다. AI가 이 연결을 다시 만들지 않습니다."
DELETE_LINE = "승인하면 이 지식에 걸린 연결 {links}건도 함께 해제됩니다. 그중 사람이 승인한 연결은 {human}건입니다."


# ── 이을 때 판 ───────────────────────────────────────────────────────────
def end_then(versions: Sequence[Any], at: datetime.datetime) -> Optional[Any]:
    """이을 때 판 — ``versions``(한 키의 판 줄, 기록 시각 · 판 차례로 정렬) 가운데 기록 시각이 ``at`` 보다 늦지 않은 마지막 줄.

    같은 순간(같은 반영)에 쓴 줄은 '그 뒤'가 아니라 '그때'다. 그 앞 판이 없으면 ``None``."""
    index = bisect.bisect_right([row.recorded_at for row in versions], at)
    return versions[index - 1] if index else None


def _ended(row: Any, today: datetime.date) -> bool:
    """은퇴했거나 유효 기간이 끝났나."""
    return row.status == STATUS_RETIRED or (row.valid_to is not None and row.valid_to < today)


def _changed(then: Any, now: Any) -> bool:
    """이름 · 글(띄어쓰기 뺀 꼴)이 다른가 — 확인 날 · 확신 · 범위 · 다른 이름 · 실음 칸만 바뀐 판은 아니다."""
    return norm(then.name) != norm(now.name) or norm(then.text) != norm(now.text)


def _snips(then: Any, now: Any) -> tuple[str, str, int]:
    """(이을 때 글, 지금 글, 바뀐 정도 0 ~ 100) — 글이 같고 이름만 바뀌었으면 이름을 보인다."""
    field = "text" if norm(then.text) != norm(now.text) else "name"
    old, new = str(getattr(then, field) or ""), str(getattr(now, field) or "")
    ratio = difflib.SequenceMatcher(None, norm(old), norm(new)).ratio()
    return old[:SNIPPET], new[:SNIPPET], round(100 * (1 - ratio))


def _current(versions: Optional[Sequence[Any]]) -> Optional[Any]:
    """판 줄 가운데 지금 판(없으면 ``None`` — 지운 키)."""
    return next((row for row in reversed(versions or ()) if row.superseded_at is None), None)


# ── 읽기 ─────────────────────────────────────────────────────────────────
def _load(session: Any, today: datetime.date,
          only: Optional[tuple[str, str, str]]) -> tuple[list[Any], dict[str, list[Any]]]:
    """지금 · 유효 기간 안 연결 줄 + 양 끝 키의 판 줄 모두(키마다 기록 시각 · 판 차례)."""
    query = select(BrainLink.kind, BrainLink.from_key, BrainLink.to_key, BrainLink.version, BrainLink.recorded_at,
                   BrainLink.human_approver_id, BrainLink.change_id).where(is_current(BrainLink), in_force(BrainLink, today))
    if only is not None:
        query = query.where(BrainLink.kind == only[0], BrainLink.from_key == only[1], BrainLink.to_key == only[2])
    links = session.execute(query.order_by(BrainLink.from_key, BrainLink.kind, BrainLink.to_key)).all()
    keys = sorted({key for row in links for key in (row.from_key, row.to_key) if external_type(key) is None})
    history: dict[str, list[Any]] = {}
    if keys:
        for row in session.execute(select(
                BrainObject.item_key, BrainObject.version, BrainObject.name, BrainObject.text, BrainObject.payload,
                BrainObject.status, BrainObject.valid_to, BrainObject.brand, BrainObject.visibility, BrainObject.item_type,
                BrainObject.recorded_at, BrainObject.superseded_at).where(BrainObject.item_key.in_(keys))
                .order_by(BrainObject.item_key, BrainObject.recorded_at, BrainObject.version)):
            history.setdefault(row.item_key, []).append(row)
    return links, history


def _auto_changes(session: Any, links: Iterable[Any]) -> set[int]:
    """사람 승인자가 없는 연결 판 가운데 AI 가 바로 넣은 것(그 판을 만든 제안의 닫은 액션)."""
    ids = sorted({row.change_id for row in links if row.human_approver_id is None and row.change_id is not None})
    return set(session.scalars(select(BrainChange.id).where(
        BrainChange.id.in_(ids), BrainChange.decided_action.in_(sorted(AUTO_DECIDED))))) if ids else set()


def label_owners(session: Any, today: datetime.date) -> dict[str, set[str]]:
    """이름(띄어쓰기 뺀 꼴) → 그 이름을 가진 살아 있는 정체 지식 키 — 밤 이어 붙이기
    (:func:`foms.services.cs_agent.handoff_learning_link.label_owners`)와 같은 기준(시험이 맞춘다)."""
    owners: dict[str, set[str]] = {}
    for row in session.execute(select(BrainObject.item_key, BrainObject.name, BrainObject.payload).where(
            is_current(BrainObject), BrainObject.status == STATUS_ACTIVE, BrainObject.item_type.in_(IDENTITY_TYPES),
            in_force(BrainObject, today), not_group(BrainObject))).all():
        for label in mention_labels(row):
            owners.setdefault(label, set()).add(row.item_key)
    return owners


def _still_named(source: Any, target: Any, owners: dict[str, set[str]]) -> bool:
    """시작 글에 끝 이름이 글자 그대로 있고 그 이름이 끝 하나만 가리키나(AI 가 바로 넣을 때의 근거 — 7.2 조건 1 · 2)."""
    plain = norm(source.text)
    return target is not None and any(owners.get(label) == {target.item_key} and label in plain
                                      for label in mention_labels(target))


def _reasons(link: Any, src: Any, dst: Optional[Any], history: dict[str, list[Any]], today: datetime.date) -> list[str]:
    """그 연결을 다시 볼 까닭(3.6 — 차례: 시작 은퇴 · 끝 은퇴 · 시작 글 · 끝 글)."""
    out = [FROM_RETIRED] if _ended(src, today) else []
    if dst is not None and _ended(dst, today):
        out.append(TO_RETIRED)
    then = end_then(history[link.from_key], link.recorded_at)
    if then is not None and _changed(then, src):
        out.append(FROM_TEXT)
    if dst is not None and (link.kind, dst.item_type) not in TO_TEXT_SKIP:
        then = end_then(history[link.to_key], link.recorded_at)
        if then is not None and _changed(then, dst):
            out.append(TO_TEXT)
    return out


def _row(link: Any, src: Any, dst: Optional[Any], reasons: list[str], history: dict[str, list[Any]]) -> dict[str, Any]:
    """다시 볼 줄 하나(화면 재료 — 줄 글은 사장님 말, 글은 각 :data:`SNIPPET` 자)."""
    from_name = pref_of(src.name, src.payload)
    to_name = pref_of(dst.name, dst.payload) if dst is not None else ref_label(link.to_key)
    side = next((r for r in reasons if r in TEXT_REASONS), None)
    retired = bool(set(reasons) & RETIRED_REASONS)
    then, now, change = "", "", 100 if retired else 0
    if side is not None and not retired:
        key, row = (link.from_key, src) if side == FROM_TEXT else (link.to_key, dst)
        then, now, change = _snips(end_then(history[key], link.recorded_at), row)
    lines = {FROM_RETIRED: f"'{from_name}' 지식은 사용이 끝났습니다. 이 연결도 해제할까요?",
             TO_RETIRED: f"연결된 '{to_name}' 지식은 사용이 끝났습니다.",
             FROM_TEXT: f"연결한 뒤 '{from_name}'의 내용이 바뀌었습니다.", TO_TEXT: f"연결한 뒤 '{to_name}'의 내용이 바뀌었습니다."}
    return {"kind": link.kind, "from": link.from_key, "to": link.to_key, "version": link.version, "reason": reasons[0],
            "reasons": reasons, "from_name": from_name, "to_name": to_name,
            "kind_label": LINK_DISPLAY.get(link.kind, (link.kind,))[0], "line": lines[reasons[0]], "then": then,
            "now": now, "close_only": retired, "human": link.human_approver_id is not None, "open": False,
            "tier": 0 if retired else 1 if link.kind in MONEY_KINDS else 2, "change": change}


def _countable(viewer: Viewer, src: Any, dst: Optional[Any]) -> bool:
    """양 끝을 볼 수 있고(바깥 자리 끝은 늘) 하우드 지식이 한쪽 끝이 아닌 연결만(6절 6)."""
    ends = [row for row in (src, dst) if row is not None]
    return all(can_see(viewer, row.visibility) and row.brand != HAUD_BRAND for row in ends)


def recheck_rows(session: Any, viewer: Viewer, *, today: datetime.date,
                 only: Optional[tuple[str, str, str]] = None) -> list[dict[str, Any]]:
    """다시 볼 연결 줄 전체(모듈 설명 — 차례 · 하루 상한 전). ``only`` = (종류, 시작, 끝)이면 그 연결 하나만 본다(정하기가 다시 본다).
    읽기만 한다."""
    links, history = _load(session, today, only)
    auto, owners, rows = _auto_changes(session, links), None, []
    for link in links:
        src, dst = _current(history.get(link.from_key)), _current(history.get(link.to_key))
        if src is None or (dst is None and external_type(link.to_key) is None) or not _countable(viewer, src, dst):
            continue
        reasons = _reasons(link, src, dst, history, today)
        if set(reasons) & TEXT_REASONS and link.change_id in auto:
            owners = owners if owners is not None else label_owners(session, today)
            if _still_named(src, dst, owners):
                reasons = [r for r in reasons if r not in TEXT_REASONS]
        if reasons:
            rows.append(_row(link, src, dst, reasons, history))
    return rows


def ordered(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """줄 차례(3.7) — 은퇴 → 돈 · 조합 종류 → 그 밖(글이 많이 바뀐 차례), 같은 시작 지식 줄은 그 지식의 가장 앞 줄 자리에 붙여서."""
    rows = list(rows)
    best: dict[str, tuple] = {}
    for row in rows:
        mine = (row["tier"], -row["change"], row["kind"], row["to"])
        best[row["from"]] = min(best.get(row["from"], mine), mine)
    return sorted(rows, key=lambda r: (best[r["from"]], r["from"], r["tier"], -r["change"], r["kind"], r["to"]))


def decided_today(session: Any, today: datetime.date) -> int:
    """오늘(한국 날) 사장님이 정한 연결 줄 수 — 그대로 두기 · 닫기로 닫힌 제안."""
    start = datetime.datetime.combine(today, datetime.time()) - _KST
    return int(session.execute(select(func.count()).select_from(BrainChange).where(
        BrainChange.status == CHANGE_APPLIED, BrainChange.decided_action.in_((LINK_KEEP_ACTION, LINK_CLOSE_ACTION)),
        BrainChange.decided_at >= start, BrainChange.decided_at < start + datetime.timedelta(days=1))).scalar_one())


def open_links(session: Any, idents: Iterable[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    """그 연결(종류 · 시작 · 끝)에 열린 제안이 있는 것."""
    wanted = set(idents)
    froms = sorted({start for _kind, start, _end in wanted})
    if not froms:
        return set()
    rows = session.execute(select(BrainChange.link_kind, BrainChange.link_from, BrainChange.link_to).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.op.in_(LINK_OPS), BrainChange.link_from.in_(froms))).all()
    return {tuple(row) for row in rows} & wanted


def recheck_links_view(session: Any, viewer: Viewer, *, today: datetime.date) -> Optional[dict[str, Any]]:
    """사장님 화면 재료 — ``{"rows", "total", "today", "decided", "cap"}``(ADMIN 아니면 ``None`` — 줄도 수도 없다)."""
    if not viewer.is_admin:
        return None
    rows = ordered(recheck_rows(session, viewer, today=today))
    decided = decided_today(session, today)
    shown = rows[:max(0, LINK_RECHECK_PER_DAY - decided)]
    busy = open_links(session, ((r["kind"], r["from"], r["to"]) for r in shown))
    for row in shown:
        row["open"] = (row["kind"], row["from"], row["to"]) in busy
    return {"rows": shown, "total": len(rows), "today": len(shown), "decided": decided, "cap": LINK_RECHECK_PER_DAY}


def with_links(session: Any, viewer: Viewer, data: dict[str, Any], *, today: datetime.date) -> dict[str, Any]:
    """다시 확인 목록(:func:`.recheck.recheck_list`)에 연결 줄 · 수 · 위 한 줄 꼬리를 더한다 — 사장님만(그 밖은 그대로)."""
    view = recheck_links_view(session, viewer, today=today)
    if view is None:
        return data
    rows = view.pop("rows")
    counts = {**data["counts"], "links": view}
    if view["total"]:
        tail = f"다시 확인할 연결 {view['total']}건(오늘 확인할 연결 {view['today']}건)"
        counts["line"] = f"{counts['line']}, {tail}" if counts.get("total") else tail
    return {**data, "links": rows, "counts": counts}


# ── 지우기(단계 5) ───────────────────────────────────────────────────────
def touching(session: Any, key: str, *, viewer: Optional[Viewer] = None) -> dict[str, int]:
    """그 지식에 닿은 지금 연결 수(지우기가 함께 닫는 것 — 유효 기간과 상관없이) · 그 가운데 사람이 이은 수.
    ``viewer`` 를 주면 그 사람이 볼 수 있는 끝(바깥 자리는 늘)만 센다(모아 센 수에도 범위)."""
    rows = session.execute(select(BrainLink.from_key, BrainLink.to_key, BrainLink.human_approver_id).where(
        is_current(BrainLink), or_(BrainLink.from_key == key, BrainLink.to_key == key))).all()
    if viewer is not None and rows:
        far = {(row.from_key, row.to_key): row.to_key if row.from_key == key else row.from_key for row in rows}
        seen = {k for k, vis in session.execute(select(BrainObject.item_key, BrainObject.visibility).where(
            is_current(BrainObject), BrainObject.item_key.in_(sorted(set(far.values()))))) if can_see(viewer, vis)}
        rows = [row for row in rows if far[(row.from_key, row.to_key)] in seen
                or external_type(far[(row.from_key, row.to_key)]) is not None]
    return {"links_closed": len(rows), "human_links_closed": sum(1 for row in rows if row.human_approver_id is not None)}


def delete_lines(session: Any, viewer: Viewer, cards: Iterable[dict[str, Any]]) -> None:
    """승인 대기 지우기 카드의 '승인의 뜻'에 함께 닫힐 연결 수 한 줄을 붙인다(볼 수 있는 끝만 센다 — 닿은 연결이 없으면 그대로)."""
    for card in cards:
        for view in (card["main"], *card["attached"]):
            if view.get("op") != OP_DELETE:
                continue
            count = touching(session, card["key"], viewer=viewer)
            if count["links_closed"]:
                line = DELETE_LINE.format(links=count["links_closed"], human=count["human_links_closed"])
                view["meaning"] = " ".join(part for part in (view.get("meaning"), line) if part)
