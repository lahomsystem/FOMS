"""생산 화면 글 장부(``tests/support/production_words_*.py``)가 앱이 정말로 내보내는 글인지 확인한다.

장부의 이름마다 어디서 나오는 글인지를 여기 표에 하나씩 적는다. 갈래는 셋이다.

1. ``APP``: 앱 상수나 앱 함수가 돌려주는 글과 글자 그대로 같다.
2. ``SCREEN``: 실제로 그린 화면에 그 글이 제자리(앞뒤 표시까지)에 있다.
3. ``SCRIPT``: 브라우저 스크립트에서만 만드는 글이라 그 파일에 그 글이 적혀 있다.

화면 글을 정말로 바꿨다면 장부의 그 줄 하나만 고치면 된다. 장부에 이름을 더하면 이 표에도 한 줄 더한다.
"""
from __future__ import annotations

import copy
import datetime
import inspect
import re
from functools import partial
from pathlib import Path

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import change_tag, floor_alarm_text, mark_crew, part_access, part_mark_gates
from foms.services.production.date_panes import DATE_DONE_STAGE
from foms.services.production.home_day import _day_count
from foms.services.production.home_step_panel import STEP_PANEL_RUN_START
from foms.services.production.part_constants import basic_word
from foms.services.production.part_holders import HOLDER_NONE
from foms.services.production.pc_sheet import START_NOTE
from foms.services.production.ship_dates import PANE_PAST
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE, STEPS_INCOMPLETE_MESSAGE
from foms.services.production.sync_blocks import DONE_WHY
from foms.services.production_home_days import bucket_words
from foms.services.production_home_read_model import NO_SHIP_LABEL, production_home_stage
from models import Order
from tests.support import production_words_complete as complete
from tests.support import production_words_factory as factory
from tests.support import production_words_home as home
from tests.support import production_words_work as work
from tests.support.production_factory_seed import factory_user, mixed_order
from tests.support.production_factory_seed import put_mark as put_factory_mark
from tests.support.production_open_home import PC, cohort, open_home  # noqa: F401  (cohort 는 준비물)
from tests.support.production_open_sheet import open_sheet
from tests.support.production_orders import lead, plain_order, put_mark, worker
from tests.support.production_part_claim_seed import make_user, patch_sd
from tests.support.production_roles import ANY_WORK, FIRST_WORK, LAST_WORK, NEXT_WORK

LEDGERS = {"work": work, "complete": complete, "home": home, "factory": factory}
ROOT = Path(__file__).resolve().parents[2]
ASSEMBLE = "assemble"  # '조립 없음'은 조립 공정에만 있는 낱말이라 공정 열쇠를 바로 적는다.
OTHER, BOSS, REASON = "가짜작업자나", "가짜반장", "자재 기다림"
HELP = "\n화면 글을 정말로 바꾼 것이면 장부의 그 줄 하나만 고치십시오. 바꾼 적이 없으면 화면 글이 잘못 바뀐 것입니다."


def _steps() -> list[dict]:
    """첫 공정만 끝난 공정 칸."""
    return [{"key": FIRST_WORK, "label": work.label(FIRST_WORK), "done": True},
            {"key": NEXT_WORK, "label": work.label(NEXT_WORK), "done": False}]


def _stage(raw: str, *, started: bool = True, held: bool = False, steps=(), index: int = 0) -> str:
    """첫 화면 줄의 단계 글(``index=1`` 이면 그 단계를 쥔 쪽)."""
    return production_home_stage(raw, started, list(steps), held)[index]


def _bucket(word: str, *, days: int = 0, past_hidden: int = 0) -> str:
    """날짜 묶음의 글 한 칸 — ``days=0`` 이면 '지난 출고일' 묶음."""
    today = get_today_kst()
    key = (today + datetime.timedelta(days=days)).isoformat() if days else PANE_PAST
    return bucket_words(key, today, past_hidden=past_hidden)[word]


def _weekday(days: int) -> str:
    """오늘에서 ``days`` 일 뒤의 요일 한 글자."""
    return "월화수목금토일"[(get_today_kst() + datetime.timedelta(days=days)).weekday()]


#: ① 앱 상수 · 앱 함수 — 이름: (본 곳, 장부 글, 앱이 돌려주는 글). 장부 글은 람다로 늦게 읽어야, 이름이 빠졌을 때 표 검사가 먼저 알려 준다.
APP = {
    "work.NOBODY": ("담당 이름 자리의 상수", lambda: work.NOBODY, lambda: HOLDER_NONE),
    "work.REVISING_TAG": ("바뀐 것 표의 상수", lambda: work.REVISING_TAG, lambda: change_tag.REVISION_TAG),
    "work.REVISING_NOTE": ("누름 거절 글", lambda: work.REVISING_NOTE, lambda: part_mark_gates.REVISING_MESSAGE),
    "work.HOLD": ("보류한 주문의 단계 글", lambda: work.HOLD, lambda: _stage("PRODUCTION", held=True)),
    "work.HOLD_NOTE": ("누름 거절 글", lambda: work.HOLD_NOTE, lambda: part_mark_gates.HOLD_MESSAGE),
    "work.LEAD_ONLY": ("권한 거절 글", lambda: work.LEAD_ONLY, lambda: part_access.LEAD_ONLY_STEPS_MESSAGE),
    "work.START_ORDER": ("첫 화면 공정 칸의 앞 공정 줄", lambda: work.START_ORDER, lambda: STEP_PANEL_RUN_START),
    "work.FIRST_SHEET_STARTS": ("PC 창 머리 글", lambda: work.FIRST_SHEET_STARTS, lambda: START_NOTE),
    "work.BASIC": ("기본 낱말", lambda: work.BASIC, lambda: basic_word(FIRST_WORK)),
    "work.NO_ASSEMBLY": ("조립의 기본 낱말", lambda: work.NO_ASSEMBLY, lambda: basic_word(ASSEMBLE)),
    "work.NO_ASSEMBLY_SHORT": ("조립의 짧은 기본 낱말", lambda: work.NO_ASSEMBLY_SHORT,
                               lambda: basic_word(ASSEMBLE, short=True)),
    "complete.COMPLETE": ("날짜 장의 끝난 칸 이름", lambda: complete.COMPLETE, lambda: DATE_DONE_STAGE),
    "complete.STAGE_FINISHED": ("끝난 단계 상수", lambda: complete.STAGE_FINISHED, lambda: PRODUCTION_FINISHED_STAGE),
    "complete.STEPS_INCOMPLETE": ("완료 거절 글", lambda: complete.STEPS_INCOMPLETE, lambda: STEPS_INCOMPLETE_MESSAGE),
    "complete.COMPLETE_LEAD_ONLY": ("권한 거절 글", lambda: complete.COMPLETE_LEAD_ONLY,
                                    lambda: part_access.COMPLETE_LEAD_ONLY_MESSAGE),
    "complete.UNCOMPLETE_LEAD_ONLY": ("권한 거절 글", lambda: complete.UNCOMPLETE_LEAD_ONLY,
                                      lambda: part_access.UNCOMPLETE_LEAD_ONLY_MESSAGE),
    "complete.DONE_ORDER_NOTE": ("끝난 주문의 누름 거절 글", lambda: complete.DONE_ORDER_NOTE, lambda: DONE_WHY),
    "home.TODAY": ("남은 날 함수", lambda: home.TODAY, lambda: _day_count(get_today_kst(), get_today_kst())),
    "home.STAGE_WAITING": ("단계 글", lambda: home.STAGE_WAITING, lambda: _stage("PRODUCTION", started=False)),
    "home.STAGE_DRAWING": ("단계 글", lambda: home.STAGE_DRAWING, lambda: _stage("DRAWING")),
    "home.OWNER_DRAWING": ("단계를 쥔 쪽", lambda: home.OWNER_DRAWING, lambda: _stage("DRAWING", index=1)),
    "home.OWNER_SALES": ("단계를 쥔 쪽", lambda: home.OWNER_SALES, lambda: _stage("CONFIRM", index=1)),
    "home.working_stage": ("단계 글", lambda: home.working_stage(NEXT_WORK),
                           lambda: _stage("PRODUCTION", steps=_steps())),
    "home.NO_SHIP_DAY": ("출고일 칸 상수", lambda: home.NO_SHIP_DAY, lambda: NO_SHIP_LABEL),
    "home.past_ship_days": ("지난 출고일 묶음 이름", lambda: home.past_ship_days(7), lambda: _bucket("title")),
    "home.older_hidden": ("지난 출고일 묶음의 알림", lambda: home.older_hidden(2),
                          lambda: _bucket("note", past_hidden=2)),
    "home.tomorrow_sub": ("내일 날 줄의 작은 글", lambda: home.tomorrow_sub(_weekday(1)),
                          lambda: _bucket("sub", days=1)),
    "home.others": ("이름 줄 함수", lambda: "가 · 나 " + home.others(1), lambda: mark_crew.name_line(["가", "나", "다"])),
    "factory.FACTORY_CHANGED": ("바뀐 것 표", lambda: factory.FACTORY_CHANGED,
                                lambda: change_tag.change_tag([{"kind": "factory"}])),
    "factory.DRAWING_CHANGED": ("바뀐 것 표", lambda: factory.DRAWING_CHANGED,
                                lambda: change_tag.change_tag([{"kind": "drawing"}])),
    "factory.INSTALL_DAY_CHANGED": ("바뀐 것 표", lambda: factory.INSTALL_DAY_CHANGED,
                                    lambda: change_tag.change_tag([{"kind": "construction_date"}])),
    "factory.ALARM_STOP_REVISING": ("작업자 공장 알림 글", lambda: factory.ALARM_STOP_REVISING,
                                    lambda: floor_alarm_text._REVISING[floor_alarm_text.WORKER]),
    "factory.ALARM_STOP_HOLD": ("작업자 공장 알림 글", lambda: factory.ALARM_STOP_HOLD,
                                lambda: floor_alarm_text._HOLD[floor_alarm_text.WORKER]),
}

def _chip(number: int, word: str, tail: str) -> str:
    """화면은 글 속의 'N공장'만 색 표시로 감싼다."""
    name = f"{number}공장"
    return word.replace(name, f'<em class="foms-fac foms-fac--{number}">{name}</em>') + tail


#: ② 그린 화면 — 이름: (화면, 그 화면에서 찾을 글). 짧은 낱말은 앞뒤 표시까지 함께 찾는다.
SCREEN = {
    "work.WORKING": ("반장 날짜 탭", lambda: f"</i>{work.WORKING}</span>"),
    "work.MY_WORK": ("작업자 도면 카드", lambda: f'">{work.MY_WORK}</span>'),
    "work.DONE": ("반장 날짜 탭", lambda: f"</i>{work.DONE}</span>"),
    "work.NOBODY_OWNER": ("반장 날짜 탭", lambda: f"{work.label(FIRST_WORK)} · {work.NOBODY_OWNER}<"),
    "work.UNDO_DONE": ("PC 끝난 주문 시트", lambda: f">{work.UNDO_DONE}</button>"),
    "work.start": ("작업자 도면 카드", lambda: f">{work.start(ANY_WORK)}</button>"),
    "work.start_cancel": ("작업자 도면 카드", lambda: f">{work.start_cancel(ANY_WORK).replace(' 취소', '&nbsp;취소')}<"),
    "work.done": ("작업자 도면 카드", lambda: f">{work.done(ANY_WORK)}</button>"),
    "work.done_by": ("작업자 도면 카드", lambda: f">{work.done_by(ANY_WORK, OTHER)}"),
    "work.old_done": ("작업자 도면 카드", lambda: work.old_done(ANY_WORK, OTHER)),
    "work.join": ("작업자 도면 카드", lambda: f">{work.join(ANY_WORK)}</button>"),
    "work.working_by": ("작업자 도면 카드", lambda: f"<b>{work.working_by(OTHER)}</b>"),
    "work.not_done": ("검수 담당 도면 카드", lambda: f">{work.not_done(NEXT_WORK)}<"),
    "work.hold_for": ("작업자 도면 카드", lambda: f">{work.hold_for(REASON)}<"),
    "complete.COMPLETE_ASK": ("PC 끝난 주문 시트", lambda: f">{complete.COMPLETE_ASK}</b>"),
    "complete.INSTALL_WAIT": ("반장 날짜 탭", lambda: f"<small>{complete.INSTALL_WAIT}</small>"),
    "home.TITLE": ("PC 날짜 탭", lambda: f'__title">{home.TITLE}</h1>'),
    "home.TAB_DATE": ("반장 날짜 탭", lambda: f">{home.TAB_DATE}<"),
    "home.TAB_FIND": ("반장 날짜 탭", lambda: f">{home.TAB_FIND}<"),
    "home.TAB_REMAINING": ("반장 날짜 탭", lambda: f">{home.TAB_REMAINING} <small"),
    "home.STEPS_ARIA": ("반장 날짜 탭", lambda: f'aria-label="{home.STEPS_ARIA}"'),
    "home.DRAWING_CONFIRM_WAIT": ("반장 날짜 탭", lambda: f">{home.DRAWING_CONFIRM_WAIT} 1 <small>"),
    "home.NO_INSTALL_DAY": ("반장 시공일 없는 장", lambda: f">{home.NO_INSTALL_DAY}<"),
    "home.INSTALL": ("반장 날짜 탭", lambda: f"<i>{home.INSTALL}</i>"),
    "home.LATE": ("PC 날짜 탭", lambda: f">{home.LATE}"),
    "home.LATE_TOMORROW_NOT_STARTED": ("PC 날짜 탭", lambda: f">{home.LATE_TOMORROW_NOT_STARTED}<"),
    "home.HERE_NOW": ("PC 날짜 탭", lambda: f" · {home.HERE_NOW}\""),
    "home.TO_MAKE": ("반장 날짜 탭", lambda: f"· {home.TO_MAKE} "),
    "home.SHEET_TO_MAKE": ("섞인 주문 시트", lambda: f'__h">{home.SHEET_TO_MAKE} <small>'),
    "home.COMING_SOON": ("반장 남은 공정 탭", lambda: f">{home.COMING_SOON} <b>"),
    "home.drawings_arrived": ("반장 지난 7일 장", lambda: f'">{home.drawings_arrived(1, 1)}</span>'),
    "home.ALL_ARRIVED": ("PC 날짜 탭", lambda: f" {home.ALL_ARRIVED}</span>"),
    "home.ORDER_CANCELLED": ("반장 날짜 탭", lambda: f'<em class="fph-cx">{home.ORDER_CANCELLED}</em>'),
    "factory.TAB_CHANGES": ("반장 날짜 탭", lambda: f">{factory.TAB_CHANGES} <small"),
    "factory.factory_complete": ("섞인 주문 시트", lambda: _chip(2, factory.factory_complete(2), "</b>")),
    "factory.factory_only_left": ("2공장 시공일 없는 장", lambda: _chip(2, factory.factory_only_left(2), "</span>")),
}

_PARTS_JS = "static/js/production/foms-production-parts-modal.js"
#: ③ 브라우저 스크립트 — 이름: (파일, 그 파일에 적혀 있어야 할 조각). 공정 이름은 스크립트가 붙이므로 뒤 글만 찾는다.
SCRIPT = {
    "work.start_ask": (_PARTS_JS, lambda: f"LABEL + '{work.start_ask(ANY_WORK).removeprefix(work.label(ANY_WORK))}'"),
    "factory.factory_complete_ask": (
        _PARTS_JS, lambda: f"fac.label + ' ' : '') + '{factory.factory_complete_ask(2).removeprefix('2공장 ')}'"),
}


def _public_names() -> set[str]:
    """장부마다 밖에 내놓은 이름(글 상수와 그 장부에서 만든 함수)."""
    return {f"{short}.{name}" for short, module in LEDGERS.items() for name, value in vars(module).items()
            if not name.startswith("_") and (isinstance(value, str)
                                             or (inspect.isfunction(value) and value.__module__ == module.__name__))}


def test_장부의_모든_이름에_어디서_나오는지가_하나씩_적혀_있다() -> None:
    listed = [*APP, *SCREEN, *SCRIPT]
    twice = sorted({name for name in listed if listed.count(name) > 1})
    assert not twice, f"표에 두 번 적은 이름이 있습니다: {twice}"
    missing, extra = sorted(_public_names() - set(listed)), sorted(set(listed) - _public_names())
    assert not missing, f"장부에는 있는데 어디서 나오는 글인지 안 적은 이름이 있습니다: {missing}. 이 파일의 표에 한 줄 더하십시오."
    assert not extra, f"표에는 있는데 장부에 없는 이름이 있습니다: {extra}. 표의 그 줄을 지우거나 장부를 확인하십시오."


def test_앱_상수와_함수가_장부와_같은_글을_말한다() -> None:
    wrong = [f"{name}: 장부에는 {word()!r}, {where}에서 앱은 {said()!r}"
             for name, (where, word, said) in APP.items() if word() != said()]
    assert not wrong, "장부와 앱의 글이 다릅니다.\n" + "\n".join(wrong) + HELP


def test_브라우저_스크립트에_장부의_글이_있다() -> None:
    wrong = [f"{name}: {path} 에서 {piece()!r} 을 못 찾았습니다" for name, (path, piece) in SCRIPT.items()
             if piece() not in (ROOT / path).read_text(encoding="utf-8")]
    assert not wrong, "장부의 글이 스크립트에 없습니다.\n" + "\n".join(wrong) + HELP


def _edit(order_id: int, change) -> None:
    """주문 ``structured_data`` 를 고친다."""
    order = db_session.get(Order, order_id)
    data = copy.deepcopy(order.structured_data)
    change(order, data)
    order.structured_data = data
    flag_modified(order, "structured_data")
    db_session.commit()


def _no_day(order, data) -> None:
    data["schedule"] = {}
    order.erp_construction_date = None


def _stage_to(code: str, order, data) -> None:
    data["workflow"] = {"stage": code}
    order.erp_stage_code = order.status = code


def _new_drawing(order, data) -> None:
    data["drawing_current_files"][0]["key"] += ".v2.png"


def _card_orders(mine, other) -> None:
    """도면 카드에 나올 주문들 — 안 맡은 장 · 남이 하는 장 · 내가 하는 장 · 남이 끝낸 장 · 보류 · 도면이 바뀐 장."""
    cards = plain_order(4)
    put_mark(cards, 0, FIRST_WORK, "DONE", other)
    put_mark(cards, 1, ANY_WORK, "NEED", other)
    put_mark(cards, 2, ANY_WORK, "NEED", mine)
    put_mark(cards, 3, ANY_WORK, "DONE", other)
    patch_sd(plain_order().id, hold={"active": True, "reason": REASON})
    swapped = plain_order()
    sheet = db_session.get(Order, swapped.id).structured_data["drawing_current_files"][0]["sheet_id"]
    put_mark(swapped, 0, ANY_WORK, "DONE", other, sheet_id=sheet)
    _edit(swapped.id, _new_drawing)


def _date_orders() -> tuple:
    """날짜 탭에 나올 주문들. 끝난 주문을 돌려준다."""
    plain_order(day=0)
    plain_order(day=1, started=False)
    plain_order(day=-10)
    _edit(plain_order().id, _no_day)
    plain_order(cancelled=True)
    _edit(plain_order().id, partial(_stage_to, "DRAWING"))
    finished = plain_order()
    _edit(finished.id, partial(_stage_to, "CONSTRUCTION"))
    return finished


def _screens(client) -> dict[str, str]:
    """화면마다 한 번씩만 그린다."""
    mine, other, boss = worker(), worker(name=OTHER), lead(name=BOSS)
    _card_orders(mine, other)
    finished = _date_orders()
    mixed = mixed_order(2, f2=(1,))
    second = factory_user("가짜이공장", factory=2, lead=True)
    for part in (FIRST_WORK, NEXT_WORK, LAST_WORK):
        put_factory_mark(mixed, 1, part, "DONE", second)
    admin = make_user("가짜관리자", role="ADMIN", team=None)
    return {
        "작업자 도면 카드": open_home(client, mine),
        "검수 담당 도면 카드": open_home(client, worker(LAST_WORK)),
        "반장 날짜 탭": open_home(client, boss, tab="date"),
        "반장 남은 공정 탭": open_home(client, boss, tab="steps"),
        "반장 시공일 없는 장": open_home(client, boss, tab="date", day="none"),
        "반장 지난 7일 장": open_home(client, boss, tab="date", day="recent"),
        "PC 날짜 탭": open_home(client, boss, tab="date", device=PC),
        "PC 끝난 주문 시트": open_sheet(client, admin, finished, device=PC, edit=True),
        "섞인 주문 시트": open_sheet(client, admin, mixed),
        "2공장 시공일 없는 장": open_home(client, second, tab="date", day="none"),
    }


def test_그린_화면에_장부의_글이_있다(client, cohort) -> None:  # noqa: F811
    screens = _screens(client)
    wrong = [f"{name}: '{where}' 화면에서 {piece()!r} 을 못 찾았습니다" for name, (where, piece) in SCREEN.items()
             if piece() not in screens[where]]
    assert not wrong, "장부의 글이 화면에 없습니다.\n" + "\n".join(wrong) + HELP


def test_시작_전_주문_시트의_단추도_같은_시작_글이다(client, cohort) -> None:  # noqa: F811
    """``START_ORDER`` 는 두 곳에 나온다. 위 표는 첫 화면의 공정 칸만 보므로 작업 시트의 시작 단추는 여기서 맞춘다."""
    sheet = open_sheet(client, lead(), plain_order(started=False))
    buttons = re.findall(r'data-tablet-sheet-action="production-start"[^>]*>([^<]*)</button>', sheet)
    assert buttons == [work.START_ORDER]
