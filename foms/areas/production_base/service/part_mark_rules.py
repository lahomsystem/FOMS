"""도면 표시의 낱말 · 상태 바뀜 표 · 안내 글과 표시 줄에 쓸 값 계산을 모아 둔다. DB 는 읽지 않는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_BASIC,
    MARK_STATE_DONE,
    MARK_STATE_NEED,
    MARK_STATE_NONE,
    PART_CUT,
    basic_word,
)
from foms.services.datetime_kst import format_datetime_kst, parse_datetime_utc

ACTION_TAKE = "take"
ACTION_BASIC = "basic"
ACTION_DONE = "done"
ACTION_UNDO = "undo"
ACTION_RELEASE = "release"
ACTION_TAKEOVER = "takeover"
ACTION_JOIN = "join"
ACTION_REMOVE = "remove"
ACTION_CHECK = "check"

MARK_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_BASIC, ACTION_DONE, ACTION_UNDO, ACTION_RELEASE, ACTION_TAKEOVER,
                                 ACTION_JOIN, ACTION_REMOVE, ACTION_CHECK)

#: 경합일 때 새 글(:data:`NEW_STALE_MESSAGE`)을 쓰는 누름.
NEW_ACTIONS: tuple[str, ...] = (ACTION_RELEASE, ACTION_TAKEOVER, ACTION_REMOVE)

#: 화면이 본 상태(``seen``). 표에 적는 상태를 작은 글자로 쓴 것이고, 줄이 없으면 ``none``.
SEEN_VALUES: tuple[str, ...] = ("none", "need", "basic", "done")

#: 결정의 종류.
DECISION_APPLY = "apply"
DECISION_SAME = "same"
DECISION_CONFLICT = "conflict"
DECISION_INVALID = "invalid"

#: 남의 몫을 바꿀 권한이 없어 거절한다(403). 까닭은 :attr:`MarkDecision.code` 에 있다.
DECISION_FORBIDDEN = "forbidden"

#: 그 밖의 거절(409 · 400). 까닭은 :attr:`MarkDecision.code` 에 있다.
DECISION_REFUSE = "refuse"
STALE_MESSAGE = "그사이 다른 사람이 바꿨어요. [다시 받기]를 눌러 주세요."

#: 시작 취소 · 담당 바꾸기의 경합 글.
NEW_STALE_MESSAGE = "그사이 담당이 바뀌었어요. [다시 받기]를 눌러 주세요."
RELEASED_MESSAGE = "그사이 시작이 취소됐어요. 지금은 담당 미정이에요."
RELEASE_NOT_HOLDER_MESSAGE = "내가 시작한 도면만 시작을 취소할 수 있어요. 직접 하려면 [담당 바꾸기]를 눌러 주세요."
JOIN_DONE_MESSAGE = "이미 완료된 도면이에요. 다시 해야 하면 완료한 사람이 [{label} 완료 취소]를 먼저 눌러 주세요."
RELEASE_AFTER_DONE_MESSAGE = "[{label} 완료]를 누른 도면은 시작을 취소할 수 없어요. 먼저 [{label} 완료 취소]를 눌러 주세요."
REMOVE_FORBIDDEN_MESSAGE = "다른 사람의 시작을 취소하는 것은 반장이나 관리자만 할 수 있어요."
TARGET_REQUIRED_SWAP = "누구와 바꿀지 골라 주세요."
TARGET_REQUIRED_REMOVE = "누구의 시작을 취소할지 골라 주세요."
TARGET_DONE_MESSAGE = "완료를 누른 사람은 바꿀 수 없어요."
#: 거절 코드. 화면이 이 낱말로 갈라 본다.
JOIN_DONE = "JOIN_DONE"
RELEASE_AFTER_DONE = "RELEASE_AFTER_DONE"
UNDO_NOT_MINE = "UNDO_NOT_MINE"
REMOVE_FORBIDDEN = "REMOVE_FORBIDDEN"
RELEASE_NOT_HOLDER = "RELEASE_NOT_HOLDER"
TARGET_REQUIRED = "TARGET_REQUIRED"
TARGET_DONE = "TARGET_DONE"
TARGET_GONE = "TARGET_GONE"
#: 담당 바꾸기에서 받는 사람을 고를 때의 거절 코드.
GIVE_FORBIDDEN = "GIVE_FORBIDDEN"
RECEIVER_NOT_ALLOWED = "RECEIVER_NOT_ALLOWED"
RECEIVER_ALREADY_IN = "RECEIVER_ALREADY_IN"
GIVE_FORBIDDEN_MESSAGE = "다른 사람에게 주는 것은 반장이나 관리자만 할 수 있어요."

#: 표 ``production_part_marks`` 에 쓰는 칸(``id`` 제외). 표마다 한 번에 INSERT · UPDATE 할 때 쓴다.
MARK_COLUMNS: tuple[str, ...] = (
    "order_id", "drawing_key", "sheet_id", "part", "state",
    "picked_by_user_id", "picked_by_name", "picked_at",
    "done_by_user_id", "done_by_name", "done_at",
    "updated_by_user_id", "updated_at",
    "handed_from_name", "handed_at",
    "holders",
    "basic_by_user_id", "basic_by_name", "basic_at",
)

#: 요청에 ``seen_by`` 가 없었다는 표지. None 은 '담당 없음으로 봤다'는 뜻이라 따로 둔다.
SEEN_BY_UNSET: Any = object()


def basic_of(row: Any) -> Optional[dict[str, Any]]:
    """그 줄에서 '기본'(조립은 '조립 없음')을 누른 사람 ``{uid, name, at}``. 기본이 아니면 None.

    ``BASIC`` 줄은 끝낸 사람 칸을 읽는다. 옛 줄에는 기본 칸이 비어 있기 때문이다. 작업 중 · 완료 줄은 기본 칸을 읽는다.
    """
    state = str(getattr(row, "state", None) or MARK_STATE_NONE)
    if state == MARK_STATE_BASIC:
        return {"uid": row.done_by_user_id, "name": row.done_by_name, "at": getattr(row, "done_at", None)}
    if state in (MARK_STATE_NEED, MARK_STATE_DONE) and getattr(row, "basic_at", None) is not None:
        return {"uid": row.basic_by_user_id, "name": row.basic_by_name, "at": row.basic_at}
    return None


@dataclass(frozen=True)
class MarkSnapshot:
    """표시 줄 하나의 지금 모습. 한 명만 적는 칸들은 사람 목록의 요약이다."""

    state: str = MARK_STATE_NONE
    picked_by_user_id: Optional[int] = None
    picked_by_name: Optional[str] = None
    done_by_user_id: Optional[int] = None
    done_by_name: Optional[str] = None
    updated_by_user_id: Optional[int] = None
    picked_at: Optional[datetime.datetime] = None
    handed_from_name: Optional[str] = None
    handed_at: Optional[datetime.datetime] = None
    #: 작업하는 사람 목록(``mark_crew.crew_of`` 가 꼴을 맞춘 것).
    crew: tuple[dict[str, Any], ...] = field(default=(), compare=False, hash=False)
    #: 그 줄의 공정(줄이 없으면 None). 글의 낱말과, 기본과 작업이 같이 있을 수 있는지(재단만)를 가른다.
    part: Optional[str] = field(default=None, compare=False, hash=False)
    #: '기본'을 누른 사람(:func:`basic_of`). 작업 중 · 완료 줄에도 남는다.
    basic: Optional[dict[str, Any]] = field(default=None, compare=False, hash=False)

    @classmethod
    def from_row(cls, row: Any) -> "MarkSnapshot":
        """``ProductionPartMark`` 줄이나 같은 모양을 모습으로 바꾼다. None 이면 빈 모습(NONE)이고, 없는 칸이 있어도 된다."""
        if row is None:
            return cls()
        if isinstance(row, MarkSnapshot):
            return row
        return cls(
            state=str(row.state or MARK_STATE_NONE), picked_by_user_id=row.picked_by_user_id,
            picked_by_name=row.picked_by_name, done_by_user_id=row.done_by_user_id,
            done_by_name=row.done_by_name, updated_by_user_id=row.updated_by_user_id,
            picked_at=getattr(row, "picked_at", None), handed_from_name=getattr(row, "handed_from_name", None),
            handed_at=getattr(row, "handed_at", None), crew=tuple(mc.crew_of(row)), part=getattr(row, "part", None),
            basic=basic_of(row),
        )

    @property
    def seen_key(self) -> str:
        """화면이 쓰는 상태 글자(none · need · basic · done)."""
        return self.state.lower() if self.state in (MARK_STATE_NEED, MARK_STATE_BASIC, MARK_STATE_DONE) else "none"


@dataclass(frozen=True)
class MarkDecision:
    """누름 하나의 결정. ``target`` 은 새 상태, ``crew`` 는 새 사람 목록, ``override`` 는 남의 몫을 바꾸는지다.

    ``action`` 은 시작과 같이 작업을 바꿔 준 뒤의 실제 누름이다. ``joined_late`` · ``notice`` 는 늦은 시작이 같이 작업으로 바뀐 것,
    ``proxied`` 는 PC [완료 처리]가 대신 완료가 된 것을 알린다. ``target_*`` 는 바꾸기 · 시작 취소 대상, ``to_*`` 는 담당 바꾸기에서
    받는 사람, ``code`` · ``status`` 는 거절 코드와 응답 상태다.
    """

    kind: str
    target: Optional[str] = None
    override: bool = False
    message: str = ""
    action: str = ""
    crew: Optional[tuple[dict[str, Any], ...]] = field(default=None, compare=False, hash=False)
    code: str = ""
    status: int = 0
    joined_late: bool = False
    notice: str = ""
    proxied: bool = False
    target_uid: Optional[int] = None
    target_name: str = ""
    to_uid: Optional[int] = None
    to_name: str = ""


def action_target(action: str, seen: str) -> Optional[str]:
    """누름과 화면이 본 상태로 화면이 기대하는 새 상태를 준다. 표에 없는 짝이면 None(잘못된 요청)이다.

    짝이 맞는지와 이미 된 결과인지 볼 때만 쓴다. 여러 명이면 실제 새 상태는 사람 목록이 정한다.
    """
    table = {
        (ACTION_TAKE, "none"): MARK_STATE_NEED,
        (ACTION_BASIC, "none"): MARK_STATE_BASIC,
        (ACTION_BASIC, "need"): MARK_STATE_NEED,  # 재단만. 남이 작업 중인 도면에 기본
        (ACTION_DONE, "need"): MARK_STATE_DONE,
        (ACTION_UNDO, "done"): MARK_STATE_NEED,
        (ACTION_UNDO, "need"): MARK_STATE_NEED,
        (ACTION_UNDO, "basic"): MARK_STATE_NONE,
        (ACTION_RELEASE, "need"): MARK_STATE_NONE,
        (ACTION_TAKEOVER, "need"): MARK_STATE_NEED,
        (ACTION_TAKEOVER, "none"): MARK_STATE_NEED,  # 미정인 도면을 고른 사람에게 준다
        (ACTION_JOIN, "need"): MARK_STATE_NEED,
        (ACTION_JOIN, "basic"): MARK_STATE_NEED,  # 재단만. 기본인 도면에 같이 작업
        (ACTION_REMOVE, "need"): MARK_STATE_NEED,
        (ACTION_CHECK, "none"): MARK_STATE_DONE,
        (ACTION_CHECK, "need"): MARK_STATE_DONE,
    }
    return table.get((action, seen))


def basic_beside_work(snapshot: MarkSnapshot) -> bool:
    """'기본'과 작업이 한 도면에 같이 있을 수 있는지. 재단만 된다. 조립의 '조립 없음'은 조립할 것이 없다는 뜻이다."""
    return snapshot.part == PART_CUT


def _subject(name: str) -> str:
    """이름 뒤에 붙일 이/가. 한글이 아니면 '이'."""
    last = name[-1]
    if "가" <= last <= "힣":
        return "이" if (ord(last) - ord("가")) % 28 else "가"
    return "이"


def subject_particle(name: str) -> str:
    """이름에 이/가를 붙인다. 빈 이름은 빈 글이다."""
    name = (name or "").strip()
    return f"{name}{_subject(name)}" if name else ""


def toward_particle(name: str) -> str:
    """이름에 으로/로를 붙인다. ㄹ 받침은 '로', 한글이 아니면 '으로'."""
    last = name[-1]
    if "가" <= last <= "힣":
        final = (ord(last) - ord("가")) % 28
        return f"{name}로" if final in (0, 8) else f"{name}으로"
    return f"{name}으로"


def topic_particle(name: str) -> str:
    """이름에 은/는을 붙인다. 한글이 아니면 '은', 빈 이름은 "그 사람은"."""
    name = (name or "").strip() or "그 사람"
    last = name[-1]
    return f"{name}는" if "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 == 0 else f"{name}은"


def receiver_not_allowed_message(name: str) -> str:
    """받는 사람이 그사이 꺼졌거나 그 공정 · 공장 사람이 아닐 때의 글(409 ``RECEIVER_NOT_ALLOWED``)."""
    return f"{topic_particle(name)} 지금 이 도면을 받을 수 없어요. [다시 받기]를 눌러 주세요."


def receiver_already_in_message(name: str) -> str:
    """받는 사람이 그사이 같은 도면에 들어왔을 때의 글(409 ``RECEIVER_ALREADY_IN``)."""
    return f"{topic_particle(name)} 이미 이 도면을 작업 중이에요."


def crew_line(snapshot: MarkSnapshot) -> str:
    """글에 넣을 작업하는 사람 이름. 둘까지 적고 나머지는 "외 n명". 목록이 비면 줄에 적힌 한 명이다."""
    return mc.name_sentence(mc.names(snapshot.crew) or [snapshot.picked_by_name or ""])


def done_line(snapshot: MarkSnapshot) -> str:
    """글에 넣을 완료한 사람 이름. 목록이 비면 줄에 적힌 한 명이다."""
    return mc.name_sentence(mc.done_names(snapshot.crew) or [snapshot.done_by_name or ""])


def took_first_message(line: str) -> str:
    """"(이름)이 먼저 시작했어요." 글."""
    return f"{subject_particle(line)} 먼저 시작했어요." if line else "다른 사람이 먼저 시작했어요."


def basic_first_message(snapshot: MarkSnapshot) -> str:
    """이미 기본인 도면에 남이 또 [기본]을 눌렀을 때의 글."""
    name = str((snapshot.basic or {}).get("name") or "").strip()
    return f"{subject_particle(name) or '다른 사람이'} 먼저 {basic_word(snapshot.part)}으로 했어요"


def conflict_message(snapshot: MarkSnapshot, action: str = "") -> str:
    """경합(409) 글. 지금 작업하거나 완료한 사람 이름을 넣고, 이름을 모르면 두루 쓰는 글이다.

    [되돌리기]의 경합은 늘 :data:`STALE_MESSAGE` 를 쓴다. 이름을 넣으면 누른 본인이 들어가거나 '시작했다'는 말이 맞지 않는다.
    """
    if action == ACTION_UNDO and snapshot.state in (MARK_STATE_NEED, MARK_STATE_DONE):
        return STALE_MESSAGE
    if snapshot.state == MARK_STATE_NEED:
        return took_first_message(crew_line(snapshot))
    if snapshot.state == MARK_STATE_DONE:
        name, verb = done_line(snapshot), "먼저 완료했어요"
    elif snapshot.state == MARK_STATE_BASIC:
        return basic_first_message(snapshot)
    else:
        return STALE_MESSAGE
    return f"{subject_particle(name)} {verb}" if name else f"다른 사람이 {verb}"


def new_action_conflict_message(snapshot: MarkSnapshot) -> str:
    """시작 취소 · 담당 바꾸기의 경합 글."""
    if snapshot.state == MARK_STATE_NONE:
        return RELEASED_MESSAGE
    if snapshot.state == MARK_STATE_DONE and done_line(snapshot):
        return f"그사이 {subject_particle(done_line(snapshot))} 완료했어요. 더 할 일은 없어요."
    name = (snapshot.done_by_name or "").strip()
    if snapshot.state == MARK_STATE_BASIC and name:
        return f"그사이 {subject_particle(name)} {basic_word(snapshot.part)}으로 했어요. 더 할 일은 없어요."
    return NEW_STALE_MESSAGE


def holder_changed_message(snapshot: MarkSnapshot) -> str:
    """화면이 본 담당과 지금 담당이 다를 때의 글."""
    name = (snapshot.picked_by_name or "").strip()
    if not name:
        return NEW_STALE_MESSAGE
    return f"그사이 {toward_particle(name)} 담당이 바뀌었어요. 이 장은 이제 {subject_particle(name)} 해요."


def undo_not_mine_message(line: str) -> str:
    """파트 계정이 남의 완료를 되돌리려 할 때의 글(403 ``UNDO_NOT_MINE``)."""
    if not line:
        return "내가 완료한 것만 되돌릴 수 있어요."
    return f"내가 완료한 것만 되돌릴 수 있어요. {subject_particle(line)} 완료한 것은 {line}에게 말해 주세요."


def target_gone_message(name: str) -> str:
    """고른 사람이 그사이 빠졌을 때의 글(409 ``TARGET_GONE``)."""
    who = (name or "").strip() or "그 사람"
    return f"그사이 {who}의 시작이 취소됐어요. [다시 받기]를 눌러 주세요."


def default_crew(row: Any, action: str, target: str, *, actor_id: Optional[int], actor_name: Optional[str],
                 now: datetime.datetime) -> list[dict[str, Any]]:
    """판정 없이 쓰는 곳(여러 장 한꺼번에 기본)의 새 사람 목록. 완료는 남은 사람 몫을 모두 완료하고, 기본은 비우고, 그 밖은 그대로 둔다."""
    crew = mc.crew_of(row)
    if target == MARK_STATE_DONE and action in (ACTION_DONE, ACTION_CHECK):
        return mc.finish_rest(crew, by_uid=actor_id, by_name=actor_name, now=now)
    if target in (MARK_STATE_BASIC, MARK_STATE_NONE):
        return []
    return crew


def _write_summary(view: Any, crew: list[dict[str, Any]], target: str, actor_id: int, actor_name: Optional[str],
                   now: datetime.datetime) -> None:
    """한 명만 적는 칸들을 사람 목록에서 다시 계산한다. 목록이 비면 NONE 은 비우고 BASIC · DONE 은 누른 사람을 끝낸 사람으로 적는다."""
    summary = mc.summarize(crew)
    if summary is not None:
        for name, value in summary.items():
            setattr(view, name, value)
        return
    if target == MARK_STATE_NONE:
        view.picked_by_user_id, view.picked_by_name, view.picked_at = None, None, None
    if target in (MARK_STATE_BASIC, MARK_STATE_DONE):
        view.done_by_user_id, view.done_by_name, view.done_at = actor_id, actor_name, now
    else:
        view.done_by_user_id, view.done_by_name, view.done_at = None, None, None
    view.state = target


def _write_basic(view: Any, row: Any, action: str, actor_id: int, actor_name: Optional[str], now: datetime.datetime) -> None:
    """'기본'을 누른 사람 칸을 적는다. [기본]이면 누른 사람, 미정이 되면 비우고, 그 밖은 있던 사람 그대로다.

    작업하는 사람이 모두 빠져 ``BASIC`` 으로 돌아온 줄의 끝낸 사람은 마지막에 누른 사람이 아니라 기본을 누른 사람이다.
    """
    basic = {"uid": actor_id, "name": actor_name, "at": now} if action == ACTION_BASIC else basic_of(row)
    if view.state == MARK_STATE_NONE or basic is None:
        view.basic_by_user_id, view.basic_by_name, view.basic_at = None, None, None
        return
    view.basic_by_user_id, view.basic_by_name, view.basic_at = basic["uid"], basic["name"], basic["at"] or now
    if view.state == MARK_STATE_BASIC:
        view.done_by_user_id, view.done_by_name, view.done_at = basic["uid"], basic["name"], view.basic_at


def next_mark_values(row: Any, *, order_id: int, drawing_key: str, part: str, sheet_id: Optional[str], target: str,
                     actor_id: int, actor_name: Optional[str], now: datetime.datetime, action: str = "",
                     decision: Optional[MarkDecision] = None) -> dict[str, Any]:
    """표시 줄 하나에 쓸 칸 값을 모두 계산한다. 줄은 건드리지 않는다. 쓰기는 부르는 쪽이 표마다 한 번에 한다.

    담당이 바뀐 기록은 담당 바꾸기 때 적고, 작업 시작 · 시작 취소 · 미정이 될 때 비운다. 그 밖에는 그대로 둔다.

    Args:
        row: 지금 줄(없으면 None, 새 줄이 된다).
        order_id · drawing_key · part: 어느 주문의 어느 도면 · 공정인지.
        sheet_id: 지금 확정 도면의 시트 id. 도면이 바뀐 뒤 옛 줄과 짝을 지으려고 적어 둔다.
        target: 새 상태.
        actor_id · actor_name: 누른 사람(이름은 지금 이름을 적어 둔다).
        now: 쓰는 시각(UTC naive).
        action: 실제로 쓰는 누름.
        decision: :func:`decide_mark` 의 결정. 없으면 :func:`default_crew` 로 목록을 만든다.

    Returns:
        :data:`MARK_COLUMNS` 의 칸 이름과 값.
    """
    view = SimpleNamespace(**{column: getattr(row, column, None) if row is not None else None for column in MARK_COLUMNS})
    view.order_id, view.drawing_key, view.part, view.sheet_id = order_id, drawing_key, part, sheet_id
    if decision is not None and decision.crew is not None:
        crew = [dict(m) for m in decision.crew]
    else:
        crew = default_crew(row, action, target, actor_id=actor_id, actor_name=actor_name, now=now)
    _write_summary(view, crew, target, actor_id, actor_name, now)
    _write_basic(view, row, action, actor_id, actor_name, now)
    if action == ACTION_TAKEOVER:
        handed = decision.target_name if decision is not None and decision.target_name else getattr(row, "picked_by_name", None)
        view.handed_from_name, view.handed_at = handed, now
    elif action in (ACTION_TAKE, ACTION_RELEASE, ACTION_REMOVE) or view.state == MARK_STATE_NONE:
        view.handed_from_name, view.handed_at = None, None
    view.holders = crew
    view.updated_by_user_id = actor_id
    view.updated_at = now
    return {column: getattr(view, column) for column in MARK_COLUMNS}


def _utc_iso(value: Optional[datetime.datetime]) -> Optional[str]:
    """DB 시각(UTC naive)을 시간대가 붙은 ISO 글로 바꾼다. 한국 시각으로는 화면이 바꾼다."""
    aware = parse_datetime_utc(value) if value is not None else None
    return aware.isoformat() if aware is not None else None


def holder_rows(crew: Any) -> list[dict[str, Any]]:
    """응답에 싣는 사람 목록(시작한 차례). ``once`` 는 시작과 완료를 한 요청에서 적었는지다."""
    out = []
    for item in crew:
        at = item.get("at")
        out.append({"user_id": item.get("uid"), "name": item.get("name"), "done": mc.is_done(item), "picked_at": at,
                    "picked_day": format_datetime_kst(at, "%Y-%m-%d") if at else None, "done_at": item.get("done_at"),
                    "done_name": item.get("done_name") or None, "once": mc.done_in_one_press(item)})
    return out


def mark_payload(row: Any) -> dict[str, Any]:
    """응답과 경합 자료에 싣는 표시 하나. 화면이 이것으로 그 카드만 고친다.

    ``row`` 는 표시 줄 · 같은 모양 · :class:`MarkSnapshot` · None 이 될 수 있다. ``holders`` 는 :func:`holder_rows`,
    ``holder_n`` ·
    ``done_n`` 은 사람 수와 완료한 사람 수다. 한 명만 적는 칸(``picked_by_*`` · ``done_by_*``)은 처음 시작한 사람과 가장 늦게 완료한 사람이다.
    """
    snap = MarkSnapshot.from_row(row)
    holders = holder_rows(snap.crew)
    return {
        "state": snap.seen_key,
        "picked_by_name": snap.picked_by_name,
        "done_by_name": snap.done_by_name,
        "picked_by_user_id": snap.picked_by_user_id,
        "done_by_user_id": snap.done_by_user_id,
        "picked_at": _utc_iso(snap.picked_at),
        "picked_day": format_datetime_kst(snap.picked_at, "%Y-%m-%d") if snap.picked_at is not None else None,
        "handed_from_name": snap.handed_from_name,
        "handed_at": _utc_iso(snap.handed_at),
        "basic_by_name": (snap.basic or {}).get("name"),
        "basic_by_user_id": (snap.basic or {}).get("uid"),
        "holders": holders,
        "holder_n": len(holders),
        "done_n": sum(1 for h in holders if h["done"]),
    }
