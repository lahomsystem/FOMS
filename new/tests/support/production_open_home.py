"""생산 첫 화면을 연다 — 주소 · 기기 쿠키 · 로그인을 아는 곳은 여기 하나다.

    html = open_home(client, worker(), tab="parts")             # 작업자가 태블릿에서 보는 도면 카드
    html = open_home(client, lead(), tab="date", day="none")    # 반장이 보는 '시공일 없음' 장
    html = open_home(client, lead(), tab="date", device=PC)     # 사무실 PC

사람과 기기마다 열리는 탭이 다르다(``cohort`` 를 켰을 때). ``date`` · ``changes`` · ``all`` 은 누구나 열고, 나머지는 아래와 같다.
열 수 없는 탭을 부르면 실패하지 않고 날짜 탭(``date``)이 나오니 주의한다. 탭을 안 고르고 열어도 날짜 탭이다.

- 작업자(공정을 맡은 계정): 태블릿은 ``parts``(내 공정 카드) · ``mine``. PC 와 폰은 더 없다(폰은 날짜 탭에 도면 카드가 나온다).
- 반장 · 관리자 · 보기만 하는 생산팀: 태블릿은 ``parts`` · ``steps`` · ``crew``, 폰은 ``parts`` · ``steps``, PC 는 ``steps``.
- ``defects``(불량)는 그 기능을 켰을 때만 열린다.

``cohort`` 를 켜지 않으면 어느 기기에서도 ``parts`` · ``mine`` · ``crew`` 가 열리지 않는다.
"""
from __future__ import annotations

import datetime
from typing import Any
from urllib.parse import urlencode

import pytest

from tests.support.frame_paths import with_old_tags as frame_old_tags
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_part_claim_seed import HOME, Person, login

__all__ = ["HOME", "PC", "PHONE", "TABLET", "cohort", "get_home", "open_home"]

PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}


@pytest.fixture
def cohort(monkeypatch):
    """모든 계정에 태블릿 · 폰 화면을 켠다. 이것이 없으면 도면 카드가 그려지지 않는다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def get_home(client, who: Person | None, *, tab: str | None = "parts", part: str | None = None,
             day: str | datetime.date | None = None, step: str | None = None, view: str | None = None,
             order: Any = None, factory: int | None = None, device: dict[str, str] | None = TABLET, shell: bool = False):
    """첫 화면을 열고 응답을 그대로 돌려준다(막히는지 · 머리글이 맞는지 볼 때). 인자는 :func:`open_home` 과 같다."""
    if who is not None:
        login(client, who)
    set_cookies(client, device or {})
    if shell and view is None:
        view = "fragment"
    asked = {"tab": tab, "part": part, "day": day.isoformat() if isinstance(day, datetime.date) else day, "step": step,
             "view": view, "order": getattr(order, "id", order), "factory": factory}
    query = urlencode({name: value for name, value in asked.items() if value not in (None, "")})
    return client.get(f"{HOME}?{query}" if query else HOME, headers={"X-FOMS-ERP-SHELL": "1"} if shell else {})


def open_home(client, who: Person | None, *, tab: str | None = "parts", part: str | None = None,
              day: str | datetime.date | None = None, step: str | None = None, view: str | None = None,
              order: Any = None, factory: int | None = None, device: dict[str, str] | None = TABLET,
              shell: bool = False) -> str:
    """이 사람으로 첫 화면을 열고 화면 글(HTML)을 돌려준다. 열리지 않으면 주소와 상태를 알려 주며 실패한다.

    Args:
        client: Flask 시험 클라이언트.
        who: 로그인할 사람. ``None`` 이면 지금 로그인을 그대로 둔다.
        tab: 열 탭(위 설명 참고). ``None`` 이면 탭을 고르지 않고 연다.
        part: 볼 공정. 안 고르면 작업자는 자기 공정, 반장은 첫 공정이 나온다.
        day: 볼 날(날짜 · ``"2026-01-02"`` 꼴 글자 · 시공일 없는 장은 ``"none"``). 안 고르면 처음 여는 날.
        step: 공정 탭 오른쪽 판에서 볼 공정(``view="panel"`` 과 함께).
        view: 화면 일부만 받을 때 — ``"day"``(그날 장) · ``"panel"``(판 하나) · ``"counts"``(탭 숫자, JSON 글자).
        order: 짚어서 열 주문(주문 값이나 번호). 그 주문의 날이 열리고 테두리가 붙는다.
        factory: 볼 공장 번호.
        device: 기기 쿠키(``TABLET`` · ``PC`` · ``PHONE``). ``None`` 이면 쿠키를 모두 지운다.
        shell: 메뉴에서 넘어올 때처럼 화면 조각만 받을지. 시험은 대부분 처음부터 다 받으므로 기본은 끔이다.
    """
    response = get_home(client, who, tab=tab, part=part, day=day, step=step, view=view, order=order, factory=factory,
                        device=device, shell=shell)
    where = f"주소 {response.request.full_path} · 상태 {response.status_code}"
    assert response.status_code == 200, f"생산 첫 화면이 열리지 않았습니다. {where}"
    return with_old_tags(frame_old_tags(response.get_data(as_text=True)))
