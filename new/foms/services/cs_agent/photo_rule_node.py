"""사진 신호 규칙을 회사 지식 노드 하나로 — 읽는 쪽 · 올리는 쪽(설계서 2026-12-07-link-cases-held-photos-design 1절 '손님 사진 설명').

상담 AI 지시문 13번(:data:`.brain_photos.PHOTO_RULE` — '사진 칸에 ㄱ자로 보임 이 있으면 ㄱ자 지식을 따른다' 같은 사진 신호 규칙)을
회사 지식 노드(종류 ``image_read_rule`` — 이미 있는 종류, 새 종류 · 새 연결 종류 없음) 한 장으로 옮긴다. 제품과는 기존 ``applies_to`` 로 잇는다.

- **읽기**(:func:`load_photo_rule` · :func:`with_photo_rule`): 키 :data:`NODE_KEY` 의 지금 판 · 반영 · 보기 범위 '모두' · 유효 기간 안 ·
  그 브랜드와 공통 · [내부] 표시 없음일 때만 그 글을 규칙으로 쓴다. 그 노드가 없으면 ``photo_rule`` 은 비고 지시문은 코드 글 그대로
  (바이트까지 같다). 읽기가 실패해도 코드 글로 간다(초안은 계속).
- **올리기**(:func:`plan` · :func:`file_proposals`): 코드에 박힌 글을 노드 글로 옮기는 '만들기' 제안 한 장. 제안만 만들고 반영하지
  않는다(사장님이 승인 화면에서 누른다). 제품과 잇는 ``applies_to`` 제안은 노드가 반영된 **뒤** 같은 스크립트를 다시 돌릴 때 만든다
  (링크 제안은 지금 판이 있는 노드에서만 시작할 수 있다).
"""

from __future__ import annotations

import dataclasses
import datetime
import logging
from typing import Any, Iterable, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.constants import (
    BRAND_COMMON, CHANGE_OPEN, EVIDENCE_IMPORT, LAYER_CS, OP_LINK_ADD, SCOPE_ALL, STATUS_ACTIVE,
)
from foms.services.brain.errors import BrainGateError, BrainRejectedError, BrainShapeError, BrainTargetError
from foms.services.brain.proposals import Proposer, propose_create, propose_link
from foms.services.brain.store import current_link, current_object, in_force, is_current, kst_day, started
from foms.services.cs_agent.brain_photos import PHOTO_RULE, PHOTO_RULE_NUMBER
from foms.services.cs_agent.knowledge_doc import INTERNAL_MARK, ApprovedKnowledge
from foms.services.cs_agent.state import KST
from foms.services.datetime_kst import now_utc_naive

logger = logging.getLogger(__name__)

__all__ = ["NODE_KEY", "NODE_TYPE", "RULE_TEXT", "file_proposals", "load_photo_rule", "plan", "with_photo_rule"]

NODE_KEY = "image_read_rule/photo-signal-rule"
NODE_TYPE = "image_read_rule"
NODE_NAME = "사진 신호 규칙"
#: 노드 글 = 지금 박힌 지시문 13번에서 번호 머리표만 뺀 글(바이트 그대로).
RULE_TEXT = PHOTO_RULE[len(PHOTO_RULE_NUMBER):]
REASON = "상담 AI 지시문에 박혀 있던 사진 신호 규칙을 회사 지식으로 옮김(사장님 승인 12-07 '사진 규칙을 지식으로 올리기')"
EVIDENCE_REF = "photo_rule:brain_photos.PHOTO_RULE"


def load_photo_rule(session: Any, brand: str, *, today: Optional[datetime.date] = None) -> Optional[str]:
    """승인 · 반영된 규칙 노드 글(한 줄로 정리) — 없거나 [내부] 표시가 있거나 비었으면 ``None``. 브랜드 노드가 공통보다 먼저다."""
    day = today or datetime.datetime.now(KST).date()
    rows = session.execute(
        select(BrainObject.brand, BrainObject.text)
        .where(BrainObject.item_key == NODE_KEY, BrainObject.item_type == NODE_TYPE, is_current(BrainObject),
               BrainObject.status == STATUS_ACTIVE, BrainObject.visibility == SCOPE_ALL,
               BrainObject.brand.in_((brand, BRAND_COMMON)), in_force(BrainObject, day), started(BrainObject, day))).all()
    for _brand, text in sorted(rows, key=lambda row: row[0] == BRAND_COMMON):
        body = " ".join(str(text or "").split())
        if body and INTERNAL_MARK not in body:
            return body
    return None


def with_photo_rule(session: Any, knowledge: ApprovedKnowledge) -> ApprovedKnowledge:
    """승인 지식에 규칙 노드 글을 붙인다. 노드가 없으면 같은 객체를 그대로 돌려준다. 읽기가 실패하면 그대로(코드 글로 간다)."""
    try:
        rule = load_photo_rule(session, knowledge.brand)
    except Exception as exc:  # failopen: intentional: 규칙 노드는 덤이다 — 못 읽으면 코드에 박힌 글로 초안을 쓴다
        session.rollback()
        logger.warning("[CS 지식] 사진 신호 규칙 노드를 못 읽어 코드 글로 쓴다 err=%s", type(exc).__name__)
        return knowledge
    return knowledge if rule is None else dataclasses.replace(knowledge, photo_rule=rule)


def _open_change(session: Any, key: str, *, link_to: Optional[str] = None) -> bool:
    """그 키(링크면 그 끝까지)의 열린 제안이 있나."""
    stmt = select(BrainChange.id).where(BrainChange.status == CHANGE_OPEN, BrainChange.item_key == key)
    if link_to is not None:
        stmt = stmt.where(BrainChange.link_to == link_to)
    return session.execute(stmt.limit(1)).first() is not None


def plan(session: Any, product_keys: Iterable[str] = ()) -> dict[str, Any]:
    """지금 상태에서 할 일(읽기만 — 쓰기 0). 글은 싣지 않는다."""
    node = current_object(session, NODE_KEY)
    out: dict[str, Any] = {"node_key": NODE_KEY, "node_type": NODE_TYPE, "node_exists": node is not None,
                           "node_open_proposal": _open_change(session, NODE_KEY),
                           "text_chars": len(RULE_TEXT)}
    out["would_file_node"] = not out["node_exists"] and not out["node_open_proposal"]
    links = []
    for key in dict.fromkeys(product_keys):
        target = current_object(session, key)
        if node is None:
            state = "wait_node_approval"
        elif target is None or target.item_type not in ("product_line", "option"):
            state = "target_missing"
        elif _open_change(session, NODE_KEY, link_to=key):
            state = "open_proposal"
        elif current_link_exists(session, key):
            state = "existing"
        else:
            state = "would_file"
        links.append({"to": key, "state": state})
    out["links"] = links
    return out


def current_link_exists(session: Any, to_key: str) -> bool:
    """규칙 노드 → 그 키 ``applies_to`` 연결의 지금 판이 있나."""
    return current_link(session, "applies_to", NODE_KEY, to_key) is not None


def file_proposals(session: Any, *, actor_id: int, product_keys: Iterable[str] = (),
                   now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """제안을 만든다(flush 만 — 커밋은 부르는 쪽). 반영하지 않는다. 결과에는 키 · 상태만 싣는다."""
    now = now or now_utc_naive()
    proposer = Proposer.user(actor_id)
    state = plan(session, product_keys)
    out: dict[str, Any] = {"node": "skipped", "links": []}
    if state["would_file_node"]:
        # 노드가 아직 없어 막히던 제품 연결을 만들기 제안에 딸린 줄로 싣는다 — 노드가 반영될 때 같이 들어간다(없는 제품은 걸러진다)
        born = [("out", "applies_to", item["to"]) for item in state["links"]]
        values = {"name": NODE_NAME, "text": RULE_TEXT, "status": STATUS_ACTIVE, "visibility": SCOPE_ALL,
                  "checked_at": kst_day(now).isoformat(), "evidence_kind": EVIDENCE_IMPORT, "evidence_ref": EVIDENCE_REF}
        try:
            propose_create(session, key=NODE_KEY, brand=BRAND_COMMON, layer=LAYER_CS, item_type=NODE_TYPE, values=values,
                           reason=REASON, proposer=proposer, evidence=[EVIDENCE_REF], now=now, links=born)
            out["node"] = "filed"
        except BrainGateError as exc:
            out["node"] = "blocked"
            out["codes"] = sorted(set(exc.failed))
        except BrainShapeError as exc:
            out["node"] = "blocked"
            out["codes"] = ["shape"]
            out["problems"] = list(exc.problems)[:3]
        except BrainRejectedError:
            out["node"] = "skipped_rejected_before"
        except BrainTargetError:
            out["node"] = "skipped_existing"
    for item in state["links"]:
        result = item["state"]
        if result == "would_file":
            try:
                propose_link(session, op=OP_LINK_ADD, kind="applies_to", from_key=NODE_KEY, to_key=item["to"],
                             reason=REASON, proposer=proposer, evidence=[EVIDENCE_REF], now=now)
                result = "filed"
            except (BrainGateError, BrainShapeError, BrainTargetError, BrainRejectedError):
                result = "blocked"
        out["links"].append({"to": item["to"], "result": result})
    return out
