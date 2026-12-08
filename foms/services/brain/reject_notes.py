"""사장님이 적은 거절 · 고르기 까닭 한 줄(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 1단계 5 · 4단계 1 · 5절).

- **남기는 곳**: 닫힌 제안 줄의 ``brain_changes.gates`` 안 칸 하나 ``decision`` = ``{"pick", "note"?, "to"?, "when"?}``(새 DB 칸
  없음 — 5절 '다른 곳이 아닌 까닭'). 쓰는 곳은 거절(:func:`.decide.reject_decision`) · 고르기(:mod:`.link_pick`), 빼는 곳은 방금 정한 것
  되돌리기(:func:`.decide.reopen_decision`). 관문 이름 표(:data:`.display.GATE_LABELS`)에 없는 이름이라 카드 관문 줄 · 옮기기
  ``fail`` 검사 · 고쳐 넣기 합치기는 이 칸을 모른 척한다.
- **한 줄 꼴**(:func:`clean_line`): 앞뒤 빈칸을 뺀 2 ~ :data:`MAX_LINE` 자 · 줄바꿈 없음 · 가림 · 한자 관문(:func:`.gates.text_gates`
  의 ``mask`` · ``hanja``). 빈 글은 '없음'이다 — 서버는 비워도 받는다(옛 화면 · 9절 질문 3).
- **밤 배우기 재료**(:func:`notes_about` · :func:`note_lines`): 시작 · 끝 · 항목 키가 주어진 키 안인 까닭 줄, 새 것부터
  :data:`MAX_NOTES` 줄. 글은 저장할 때 관문을 지난 것만 있고, 줄을 만들 때 개인정보 꼴을 한 번 더 본다.
"""

from __future__ import annotations

import copy
from typing import Any, Optional, Sequence

from sqlalchemy import or_, select
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainChange
from foms.services.brain.constants import LINK_OPS
from foms.services.brain.errors import BrainGateError, BrainShapeError
from foms.services.brain.gates import FAIL, text_gates
from foms.services.cs_agent.masking import leak_counts

__all__ = ["DECISION", "MAX_LINE", "MAX_NOTES", "MIN_LINE", "UNSURE", "clean_line", "decision_of", "drop_decision",
           "drop_unsure", "is_unsure", "keep_decision", "note_lines", "notes_about"]

DECISION = "decision"
#: [모르겠음](:mod:`.unsure`) — 열린 제안에 남기는 결정 표시 ``{"pick": "unsure"}``.
UNSURE = "unsure"
MIN_LINE, MAX_LINE, MAX_NOTES = 2, 80, 10


def clean_line(value: Any, field: str = "note") -> Optional[str]:
    """사람이 적은 한 줄 → 저장할 글(빈 글 · 없음은 ``None``). 꼴이 틀리면 :class:`BrainShapeError`, 가림 · 한자에 걸리면
    :class:`BrainGateError`."""
    if value is None:
        return None
    if not isinstance(value, str) or "\n" in value or "\r" in value:
        raise BrainShapeError([f"{field}: 줄바꿈 없는 한 줄 글이어야 한다"])
    line = " ".join(value.split())
    if not line:
        return None
    if not MIN_LINE <= len(line) <= MAX_LINE:
        raise BrainShapeError([f"{field}: {MIN_LINE} ~ {MAX_LINE}자 한 줄이어야 한다"])
    gates = text_gates([line], "")
    failed = [name for name in ("mask", "hanja") if gates[name] == FAIL]
    if failed:
        raise BrainGateError(failed)
    return line


def decision_of(gates: Any) -> dict[str, Any]:
    """제안 줄 ``gates`` → 남긴 결정(없으면 빈 dict)."""
    found = gates.get(DECISION) if isinstance(gates, dict) else None
    return dict(found) if isinstance(found, dict) else {}


def keep_decision(change: BrainChange, *, pick: str, note: Optional[str] = None, to: Optional[str] = None,
                  when: Optional[str] = None) -> None:
    """닫힌 제안 줄에 결정을 남긴다(deepcopy → 고침 → 다시 넣기 → ``flag_modified``). flush 는 부르는 쪽."""
    gates = copy.deepcopy(change.gates or {})
    gates[DECISION] = {"pick": pick, **{k: v for k, v in (("note", note), ("to", to), ("when", when)) if v}}
    change.gates = gates
    flag_modified(change, "gates")


def drop_decision(change: BrainChange) -> None:
    """다시 연 제안에서 남긴 결정을 뺀다(없으면 그대로). flush 는 부르는 쪽."""
    if DECISION not in (change.gates or {}):
        return
    gates = copy.deepcopy(change.gates)
    gates.pop(DECISION, None)
    change.gates = gates
    flag_modified(change, "gates")


def is_unsure(gates: Any) -> bool:
    """제안 줄 ``gates`` 에 [모르겠음] 표시(:data:`UNSURE`)가 있나."""
    return decision_of(gates).get("pick") == UNSURE


def drop_unsure(change: BrainChange) -> None:
    """[모르겠음] 표시만 뺀다 — 넣거나 거절한 카드에 남지 않게(다른 결정 · 까닭은 그대로). flush 는 부르는 쪽."""
    if is_unsure(change.gates):
        drop_decision(change)


def notes_about(session: Any, keys: Sequence[str], *, links: Optional[bool] = None) -> list[dict[str, Any]]:
    """까닭 글이 있는 닫힌 결정 가운데 시작 · 끝 · 항목 키가 ``keys`` 안인 것 — 새 것부터 :data:`MAX_NOTES` 줄
    ``{"op", "kind", "from", "to", "key", "note", "pick"}``. ``links`` 가 참이면 연결만, 거짓이면 항목 고침만."""
    wanted = sorted({k for k in keys if isinstance(k, str) and k})
    if not wanted:
        return []
    note = BrainChange.gates[(DECISION, "note")].as_string()
    query = select(BrainChange.op, BrainChange.link_kind, BrainChange.link_from, BrainChange.link_to, BrainChange.item_key,
                   BrainChange.gates).where(
        note.is_not(None), or_(BrainChange.item_key.in_(wanted), BrainChange.link_from.in_(wanted),
                               BrainChange.link_to.in_(wanted)))
    if links is not None:
        query = query.where(BrainChange.op.in_(LINK_OPS) if links else BrainChange.op.notin_(LINK_OPS))
    rows = session.execute(query.order_by(BrainChange.decided_at.desc(), BrainChange.id.desc()).limit(MAX_NOTES)).all()
    out = []
    for op, kind, start, end, key, gates in rows:
        said = decision_of(gates)
        if isinstance(said.get("note"), str) and said["note"].strip():
            out.append({"op": op, "kind": kind, "from": start, "to": end, "key": key, "note": said["note"],
                        "pick": said.get("pick")})
    return out


def note_lines(notes: Sequence[dict[str, Any]]) -> list[str]:
    """까닭 → 판정자 줄 — 연결은 ``- [시작] → [끝] (종류) 까닭: …``, 고침은 ``- [키] 고침 거절 까닭: …``. 개인정보 꼴이 있으면 뺀다."""
    out = []
    for row in notes:
        if row["op"] in LINK_OPS:
            line = f"- [{row['from']}] → [{row['to']}] ({row['kind']}) 까닭: {row['note']}"
        else:
            line = f"- [{row['key']}] 고침 거절 까닭: {row['note']}"
        if not any(leak_counts(line).values()):
            out.append(line)
    return out
