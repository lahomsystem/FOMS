"""지금 단계에 무엇이 걸려 있는지 한 문장으로 적는다."""

from __future__ import annotations

import datetime

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import Confirm
from foms.areas.my_tasks.service.ages import age_of
from foms.areas.my_tasks.service.days import last_day, next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.road import now_step
from foms.areas.my_tasks.service.stages import in_production, is_built, is_measuring
from foms.areas.my_tasks.service.waiting import drawing_start
from foms.services.production_home_read_model import (
    production_home_stage,
    production_home_steps,
)

__all__ = ["note_of"]

#: 생산 화면의 큰 글자마다 적을 글. 여기 없는 것은 공정 하나를 하고 있는 것이다.
_MAKING_NOTES = {
    "제작 대기": "공장에서 [제작 시작]을 아직 안 눌렀습니다.",
    "보류": "생산을 보류한 주문입니다.",
    "검수 완료": "공장에서 다 만들었습니다.",
}

_WEEKDAYS = "월화수목금토일"


def note_of(got: Gathered, one: MineOrder, due: str, asked: Confirm | None) -> str:
    """지금 단계에 적을 글. 어디까지 왔는지 모르면 빈 글이다.

    Args:
        due: 시공일. 아직 없으면 빈 글이다.
        asked: 고객 컨펌을 기다리는 주문이면 할 일의 그 줄.
    """
    step = now_step(one)
    if step == "measure":
        return _measuring(got, one)
    if step == "drawing":
        return _drawing(got, one)
    if step == "confirm":
        return _confirming(asked) if asked else "도면이 와서 고객컨펌을 기다립니다."
    if step == "production":
        return _making(got, one)
    if step is None and not is_built(one):
        return ""
    return _building(got, due, again=step is None)


def _measuring(got: Gathered, one: MineOrder) -> str:
    if one.self_measured:
        return "자가실측을 마쳤습니다. [실측 완료]를 아직 안 눌렀습니다."
    days, today = got.days[one.id].measurement, got.today.isoformat()
    coming = next_day(days, today)
    if coming:
        return "오늘 실측하는 날입니다." if coming == today else f"{_day_word(coming)}에 실측합니다."
    if not days:
        return "CS팀이 아직 실측일을 잡지 않았습니다."
    went = f"실측일은 {_day_word(last_day(days, today))}이었습니다."
    left = "[실측 완료]를 아직 안 눌렀습니다." if is_measuring(one) else "주문이 아직 접수 단계입니다."
    return f"{went} {left}"


def _drawing(got: Gathered, one: MineOrder) -> str:
    days = age_of(drawing_start(one, got.orders[one.id]), got.now).days
    if days is None:
        return "도면팀이 그리고 있습니다."
    return f"도면팀이 {days}일째 그리고 있습니다." if days else "도면팀이 오늘부터 그리고 있습니다."


def _confirming(asked: Confirm) -> str:
    days, state = asked["days"], asked["state"]
    if state == "unsure":
        return "보냈는지 확인되지 않았습니다. 고객에게 먼저 확인해 주세요."
    if state == "append":
        return "추가로 온 도면을 고객에게 아직 안 보냈습니다."
    if state == "sent":
        return f"고객에게 보낸 지 {days}일 됐습니다." if days else "오늘 고객에게 보냈습니다."
    if state == "link":
        return f"고객에게 줄 링크를 만든 지 {days}일 됐습니다." if days else "오늘 고객에게 줄 링크를 만들었습니다."
    if days is None:
        return "고객에게 아직 안 보냈습니다."
    came = f"도면이 온 지 {days}일 됐고" if days else "오늘 도면이 왔고"
    return f"{came}, 고객에게 아직 안 보냈습니다."


def _making(got: Gathered, one: MineOrder) -> str:
    """공장이 어디까지 했는지. 생산 화면의 큰 글자와 같은 판정을 쓴다."""
    if not in_production(one):
        return "고객컨펌이 끝났고, 생산으로 넘어가기를 기다립니다."
    doc = got.orders[one.id].structured_data
    hold = (doc.get("production") or {}).get("hold")
    held = isinstance(hold, dict) and bool(hold.get("active"))
    steps = production_home_steps(doc, mark_now=one.making)
    word, _, _ = production_home_stage(one.stage, one.making, steps, held)
    return _MAKING_NOTES.get(word, "공장에서 만드는 중입니다.")


def _building(got: Gathered, due: str, *, again: bool) -> str:
    """시공만 남은 주문. `again` 은 시공이 끝난 뒤 다시 가는 것이다."""
    if not due:
        return "시공일을 잡아야 합니다."
    if due == got.today.isoformat():
        return "오늘 다시 시공하러 갑니다." if again else "오늘 시공합니다."
    return "다시 시공하러 가는 날이 남았습니다." if again else "시공만 남았습니다."


def _day_word(iso: str) -> str:
    """'12/23(수)'."""
    day = datetime.date.fromisoformat(iso)
    return f"{day.month}/{day.day}({_WEEKDAYS[day.weekday()]})"
