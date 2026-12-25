"""도면 카드와 공정 칸을 누르지 못하게 막는 까닭(보류 · 도면 고치는 중 · 검수 순서 · 카드와 손 체크 겹침)을 정한다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_DONE,
    PART_INSPECT,
    PRODUCTION_PART_LABELS,
    basic_word,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_CHECK,
    ACTION_DONE,
    ACTION_JOIN,
    ACTION_RELEASE,
    ACTION_REMOVE,
    ACTION_TAKE,
    ACTION_TAKEOVER,
    ACTION_UNDO,
    subject_particle,
)
from foms.areas.production_base.service.part_progress import (
    INSPECT_PREREQ_PARTS,
    inspect_left,
    marks_by_part,
    part_progress,
    parts_in_use,
    per_sheet_only,
    step_per_sheet_message,
)
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.confirm_drawing_gate import drawing_revision_in_progress
from foms.services.orders.drawing_fix import blocked, entry_blocked

HOLD_ACTIVE = "HOLD_ACTIVE"
DRAWING_REVISING = "DRAWING_REVISING"
STEP_SET_BY_HAND = "STEP_SET_BY_HAND"
INSPECT_NOT_READY = "INSPECT_NOT_READY"
INSPECT_DONE_FIRST = "INSPECT_DONE_FIRST"
PART_USES_CARDS = "PART_USES_CARDS"
STEP_SET_BY_CARDS = "STEP_SET_BY_CARDS"
STEP_PER_SHEET = "STEP_PER_SHEET"

#: 보류를 못 푸는 직원에게 보이는 글. 카드 말풍선 · 서버 거절 글 · 작업 시트 안내(``tablet-domain-sheets.js`` 의 ``holdLeadOnly``)가
#: 같은 글을 쓴다(:func:`hold_message`).
HOLD_MESSAGE = "보류 중인 주문이에요. 반장에게 풀어 달라고 해 주세요."

#: 보류를 풀 수 있는 반장 · 관리자에게 보이는 글. 단추 이름은 작업 시트 단추(``sheet.html``)와 같아야 한다.
HOLD_LEAD_MESSAGE = "보류 중인 주문이에요. 작업 시트에서 [보류 해제]를 눌러 주세요."
REVISING_MESSAGE = "도면 수정 중이라 지금은 못 눌러요. 새 도면이 오면 다시 돼요."

#: 카드를 쓴 공정의 칸을 손으로 켜려 할 때(숫자는 남은 도면 수).
PART_USES_CARDS_MESSAGE = "도면 {left}장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요."
STEP_SET_BY_CARDS_MESSAGE = "도면을 모두 완료해서 작업 완료된 공정이에요. 취소하려면 그 파트 도면에서 [{label} 완료 취소]를 눌러 주세요."

#: 도면이 없는 주문의 카드('도면 없음')에 쓰는 같은 거절 글.
ORDER_CARD_LEFT_MESSAGE = "'도면 없음'이 미완료예요. 완료하면 자동으로 작업 완료 처리돼요."
ORDER_CARD_DONE_MESSAGE = "도면 없음 장을 완료해서 작업 완료된 공정이에요. 취소하려면 그 파트 도면 없음 장에서 [{label} 완료 취소]를 눌러 주세요."

#: 보류 · 도면 고치는 중에도 되는 누름. 한 일을 물리는 것은 막지 않는다.
ALLOWED_WHILE_BLOCKED: tuple[str, ...] = (ACTION_RELEASE, ACTION_UNDO, ACTION_REMOVE)

#: 앞 공정이 끝나야 할 수 있는 검수 누름. 시작 취소와 완료 취소는 언제나 된다.
INSPECT_READY_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_DONE, ACTION_TAKEOVER, ACTION_JOIN, ACTION_CHECK)


@dataclass(frozen=True)
class Gate:
    """막는 까닭 하나. 응답 상태 · 코드 · 글과 함께 실을 자료를 가진다."""

    status: int
    code: str
    message: str
    extra: dict[str, Any] = field(default_factory=dict)

    def body(self) -> dict[str, Any]:
        """생산 API 공통 꼴의 응답 본문 ``{success: False, data: {code, …extra}, error: 글}``."""
        return {"success": False, "data": {"code": self.code, **self.extra}, "error": self.message}


class GateRefusal(Exception):
    """주문을 잠근 채 막을 때 던지는 예외. 부르는 쪽이 되돌리고 :meth:`Gate.body` 로 답한다."""

    def __init__(self, gate: Gate) -> None:
        super().__init__(gate.message)
        self.gate = gate


def _hold_active(sd: Any) -> bool:
    production = sd.get("production") if isinstance(sd, dict) else None
    hold = production.get("hold") if isinstance(production, dict) else None
    return bool(isinstance(hold, dict) and hold.get("active"))


def hold_message(lead: bool) -> str:
    """보류 안내 글. ``lead`` 는 보는 사람이 보류를 풀 수 있는지다.

    부르는 쪽이 [보류 해제] API 와 같은 함수(``part_access.can_revert_completed``)로 정해 넘겨야 글과 실제 권한이 어긋나지 않는다.
    """
    return HOLD_LEAD_MESSAGE if lead else HOLD_MESSAGE


def revising_gate(numbers: list[int], **extra: Any) -> Gate:
    """고치는 중인 도면을 눌렀을 때의 거절. ``numbers`` 에 막힌 도면 번호를 싣는다."""
    return Gate(409, DRAWING_REVISING, REVISING_MESSAGE, {**extra, "numbers": numbers})


def order_gate(sd: Any, action: str, entry: Optional[dict[str, Any]] = None, *, lead: bool = False) -> Optional[Gate]:
    """보류나 도면 고치는 중이면 카드 누름을 막는다. 시작 취소와 완료 취소는 된다.

    도면 고치는 중은 주문 전체이거나 고치는 그 도면(``entry``)만이다. 그 도면만 막혔으면 다른 도면은 계속 작업한다. ``entry`` 가 None
    이면 주문 전체 막힘만 본다. ``lead`` 는 보류 글만 가른다.

    Returns:
        막히면 :class:`Gate`, 아니면 None.
    """
    if action in ALLOWED_WHILE_BLOCKED:
        return None
    if _hold_active(sd):
        return Gate(409, HOLD_ACTIVE, hold_message(lead))
    if drawing_revision_in_progress(sd):
        return Gate(409, DRAWING_REVISING, REVISING_MESSAGE)
    if entry is not None and entry_blocked(blocked(sd), entry):
        keys = [e["key"] for e in resolve_final_drawing_files(sd if isinstance(sd, dict) else {})]
        return revising_gate([keys.index(entry["key"]) + 1] if entry.get("key") in keys else [])
    return None


def _step(sd: Any, part: str) -> dict[str, Any]:
    production = sd.get("production") if isinstance(sd, dict) else None
    steps = production.get("steps") if isinstance(production, dict) else None
    if not isinstance(steps, list):
        return {}
    return next((s for s in steps if isinstance(s, dict) and s.get("key") == part), {})


def hand_step_gate(sd: Any, marks: Iterable[Any], part: str) -> Optional[Gate]:
    """카드를 한 장도 안 쓴 공정의 칸이 손으로 체크돼 있으면 그 공정의 카드 누름을 막는다. 두 군데서 따로 완료되는 것을 막는다.

    Returns:
        막히면 :class:`Gate`(``checked_by`` 를 싣는다), 아니면 None.
    """
    step = _step(sd, part)
    if not step.get("done") or part in parts_in_use(sd, marks):
        return None
    name = str(step.get("by_name") or "").strip()
    label = PRODUCTION_PART_LABELS[part]
    if name:
        message = f"{subject_particle(name)} 작업 시트에서 {label} 칸을 작업 완료 처리했어요. 다시 해야 하면 {name}에게 말해 주세요."
    else:
        message = f"작업 시트에서 {label} 칸이 작업 완료 처리돼 있어요. 다시 해야 하면 처리한 사람에게 말해 주세요."
    return Gate(409, STEP_SET_BY_HAND, message, {"part": part, "checked_by": name or None})


def _not_ready_message(left: list[dict[str, Any]], people: Optional[dict[str, list[str]]] = None) -> str:
    """검수를 막는 글. 남은 공정마다 "재단((이름) 외 1명 작업 중)" · "조립(담당 미정)" 처럼 적는다.

    ``people`` 은 공정별 작업하는 사람 이름이고, 없으면 칸에 적힌 이름을 쓴다.
    """
    def who(item: dict[str, Any]) -> str:
        return mc.name_sentence((people or {}).get(item["part"]) or [item["holder"] or ""])

    parts = " · ".join(f"{item['label']}({who(item)} 작업 중)" if item["holder"] else f"{item['label']}(담당 미정)"
                       for item in left)
    last = left[-1]["label"]
    particle = subject_particle(last)[len(last):]  # 토씨는 괄호 앞 공정 이름에 맞춘다
    return f"아직 검수할 수 없어요. {parts}{particle} 미완료예요. 완료되면 검수할 수 있어요."


def _done_first_message(inspector: str, part: str, basic: bool) -> str:
    what = f"{basic_word(part)}을" if basic else f"{PRODUCTION_PART_LABELS[part]} 완료를"  # 받침에 맞춘 토씨
    if not inspector:
        return f"이 장은 검수가 완료됐어요. {what} 취소하려면 먼저 검수 완료를 취소해 주세요."
    return (f"{subject_particle(inspector)} 이 장 검수를 완료했어요. {what} 취소하려면 "
            f"{inspector}에게 검수 완료부터 취소해 달라고 해 주세요.")


def _join_after_inspect_message(inspector: str) -> str:
    """검수까지 끝난 기본 도면에 [재단 같이 작업]을 눌렀을 때의 글. 재단이 다시 미완료가 되므로 검수 완료부터 취소해야 한다."""
    if not inspector:
        return "이 장은 검수가 완료됐어요. 같이 작업하려면 먼저 검수 완료를 취소해 주세요."
    return (f"{subject_particle(inspector)} 이 장 검수를 완료했어요. 같이 작업하려면 "
            f"{inspector}에게 검수 완료부터 취소해 달라고 해 주세요.")


def inspect_gate(sd: Any, marks: Iterable[Any], key: str, part: str, action: str, *,
                 seen_basic: bool = False) -> Optional[Gate]:
    """도면마다 검수 순서를 지키게 한다. 관리자나 대신 누른 사람도 똑같이 막힌다.

    * 검수를 시작하거나 완료하려면 그 도면의 재단 · 조립이 모두 완료여야 한다(``INSPECT_NOT_READY`` 와 ``left``). 같이
      작업하는 줄은 모두 완료해야 완료다.
    * 재단 · 조립의 완료나 기본을 취소하려면 검수에서 완료를 누른 사람이 한 명도 없어야 한다(``INSPECT_DONE_FIRST``). 검수를
      시작만 했으면 된다. 사람 목록이 없는 검수 완료도 막는다.

    ``marks`` 에는 네 공정의 표시 줄이 모두 있어야 한다. ``seen_basic`` 은 기본인 도면에서 눌렀는지다. 되돌리기면 글만 달라지고, 같이
    작업이면 재단이 다시 미완료가 되므로 되돌리기처럼 막는다.

    Returns:
        막히면 :class:`Gate`, 아니면 None.
    """
    marks = list(marks)
    if part == PART_INSPECT and action in INSPECT_READY_ACTIONS:
        left = inspect_left(sd, marks, key)
        if left:
            rows = marks_by_part(marks)
            people = {item["part"]: mc.names(mc.crew_of(rows.get(item["part"], {}).get(key))) for item in left}
            return Gate(409, INSPECT_NOT_READY, _not_ready_message(left, people),
                        {"left": [{"part": item["part"], "holder": item["holder"]} for item in left]})
        return None
    joining = seen_basic and action == ACTION_JOIN
    if part in INSPECT_PREREQ_PARTS and (action == ACTION_UNDO or joining):
        row = marks_by_part(marks).get(PART_INSPECT, {}).get(key)
        crew = mc.crew_of(row)
        if row is not None and (str(getattr(row, "state", "")) == MARK_STATE_DONE or any(mc.is_done(m) for m in crew)):
            done = mc.done_names(crew) or [str(getattr(row, "done_by_name", None) or "").strip()]
            inspector = mc.name_line(done)  # 여러 명이면 이름을 모두 잇는다
            who = mc.name_sentence(done)
            return Gate(409, INSPECT_DONE_FIRST,
                        _join_after_inspect_message(who) if joining else _done_first_message(who, part, seen_basic),
                        {"inspected_by": inspector or None})
    return None


def step_cell_gate(sd: Any, marks: Iterable[Any], part: str, done: bool, *, lead: bool = False) -> Optional[Gate]:
    """공정 칸을 손으로 켜고 끄는 것을 막을지 본다. 카드를 쓴 공정은 카드가 기준이다.

    * 켤 때 보류나 주문 전체 도면 고치는 중이면 :func:`order_gate` 와 같은 차례 · 같은 글로 막는다. 끄기는 된다.
    * 켤 때 카드를 쓴 공정에 미완료 도면이 있으면 409 ``PART_USES_CARDS`` 와 ``left``.
    * 켤 때 확정 도면이 한 장이라도 있으면 409 ``STEP_PER_SHEET``. 도면마다 완료해야 하기 때문이다. 카드 완료를 공정 칸에 맞추는
      ``part_steps_sync`` 는 이 문을 지나지 않는다.
    * 끌 때 카드로 모두 완료한 공정이면 409 ``STEP_SET_BY_CARDS``. 카드에서 완료를 취소해야 한다.
    * 도면이 없는 주문의 카드('도면 없음')도 코드는 같고 글만 다르다.

    Returns:
        막히면 :class:`Gate`, 아니면 None.
    """
    if done and _hold_active(sd):
        return Gate(409, HOLD_ACTIVE, hold_message(lead), {"part": part})
    if done and drawing_revision_in_progress(sd):
        return Gate(409, DRAWING_REVISING, REVISING_MESSAGE, {"part": part})
    marks = list(marks)
    progress = part_progress(sd, marks, part)
    cards = bool(progress["uses_cards"] and progress["total_n"])
    left = len(progress["left_keys"])
    order_card = cards and not per_sheet_only(sd)  # 확정 도면이 없는데 카드가 있으면 '도면 없음' 카드다
    if done and cards and left:
        message = ORDER_CARD_LEFT_MESSAGE if order_card else PART_USES_CARDS_MESSAGE.format(left=left)
        return Gate(409, PART_USES_CARDS, message, {"part": part, "left": left, "total": progress["total_n"]})
    if done and per_sheet_only(sd):
        return Gate(409, STEP_PER_SHEET, step_per_sheet_message(), {"part": part, "left": left, "total": progress["total_n"]})
    if not done and cards and not left:
        text = ORDER_CARD_DONE_MESSAGE if order_card else STEP_SET_BY_CARDS_MESSAGE
        return Gate(409, STEP_SET_BY_CARDS, text.format(label=PRODUCTION_PART_LABELS[part]), {"part": part})
    return None
