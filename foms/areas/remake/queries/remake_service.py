"""remake_service.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import copy
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from models import Order, OrderConstructionAttempt


def _close_visit(sess: Session, order: Order, sd: Dict[str, Any], *, rest_installed: bool) -> Optional[int]:
    """지금 방문 줄을 닫는다(나머지 설치함 = VISITED, 전부 못 함 = REWORKED). 재방문이 새 사진을 받게 live 증빙을 비운다."""
    attempt = (sess.query(OrderConstructionAttempt)
               .filter(OrderConstructionAttempt.order_id == order.id,
                       OrderConstructionAttempt.is_current.is_(True))
               .first())
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    evidence = construction.get("evidence") if isinstance(construction.get("evidence"), dict) else {}
    attempt_id = None
    if attempt is not None:
        snap = copy.deepcopy(evidence)
        snap.setdefault("before", [])
        snap.setdefault("after", [])
        attempt.evidence = snap
        attempt.status = "VISITED" if rest_installed else "REWORKED"
        attempt.is_current = False
        if not rest_installed:
            attempt.fail_reason = "REMAKE"
            attempt.fail_detail = "재시공 접수"
        attempt_id = attempt.id
    construction["evidence"] = {"before": [], "after": []}
    sd["construction"] = construction
    return attempt_id


def _reopen_visit(sess: Session, order: Order, sd: Dict[str, Any], cycle: Dict[str, Any]) -> Optional[str]:
    """접수 때 닫은 방문 줄을 되살린다(:func:`_close_visit` 의 거꾸로). 지금 방문 줄이 따로 있으면 그대로 둔다."""
    reg = next((t for t in cycle.get("transitions") or []
                if isinstance(t, dict) and t.get("command") == "REMAKE_REGISTER"), None)
    attempt_id = ((reg or {}).get("payload") or {}).get("attempt_id")
    if not attempt_id:
        return None
    current = (sess.query(OrderConstructionAttempt)
               .filter(OrderConstructionAttempt.order_id == order.id,
                       OrderConstructionAttempt.is_current.is_(True))
               .first())
    attempt = sess.get(OrderConstructionAttempt, attempt_id)
    if current is not None or attempt is None or attempt.order_id != order.id:
        return None
    attempt.status = "IN_PROGRESS"
    attempt.is_current = True
    attempt.fail_reason = None
    attempt.fail_detail = None
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    construction["evidence"] = copy.deepcopy(attempt.evidence) if isinstance(attempt.evidence, dict) else {
        "before": [], "after": []}
    sd["construction"] = construction
    return str(attempt.id)
