"""구역마다 다른 것을 적는 표. 구역 하나가 `tools/qa/profiles/<구역>.py` 한 파일이고, 그 파일 하나만 더하면 아래 도구가 모두 돈다.

    compare_area.py <구역> <폴더>        옛 코드와 새 코드를 GitHub 에서 견준다: API · 화면 모양 · 눌러 본 결과
    area_tests.py <구역>                 구역 시험을 옛 코드로 한 번, 새 코드로 한 번 돌린다
    side_by_side.py <구역> <그림 폴더>   옛 화면과 새 화면을 나란히 붙인 그림
    switch_moment.py <구역>              구역 스위치를 바꾸는 순간 열려 있던 탭이 괜찮은지
    stage_same.py <구역>                 스테이징에서 스위치만 바꿔 가며 견주기

구역 이름은 `foms/areas/` 의 폴더 이름이다. 새 구역의 파일은 이만큼이면 된다. 아직 안 만든 견주기는 비워 둔다:

    PROFILE = AreaProfile(
        page="/erp/shipment", root=".erp-shipment", fixture="shipment", tests="shipment.txt",
        api=(ApiRun("read", "shipment_read.txt"), ApiRun("write", "shipment_write.txt")),
        screens=(ScreenRun("main", "shipment_screens.txt"),),
        behave=(BehaveRun("all", "shipment"),))

화면이 여럿이면 `page` 에는 첫 화면을 적고, 장면과 누를 것(`shots` · `presses` · `stage_steps`)에서 `go("/admin/security-logs")` 로
옮겨 다닌다. `root` 에는 모든 화면의 뿌리를 쉼표로 적는다(`".security-logs, .login-history"`).
새 화면이 스크립트를 싣지 않으면 `new_mark` 에 새 화면의 HTML 에만 있는 글을 적는다(`"dist/operations.css"` 처럼). 첫 화면이 옛 화면과
글자까지 같으면 None 을 적는다.

파일을 구역마다 나눈 까닭: 창 여럿이 저마다 다른 구역을 더해도 같은 줄에서 부딪히지 않는다.
"""
from __future__ import annotations

import datetime
import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.qa.before_after import Client
from tools.qa.page_steps import Step
from tools.qa.page_text import Screen

HERE = Path(__file__).resolve().parent
#: 준비물이 심는 자료의 '오늘'. 두 서버와 브라우저의 시계를 여기에 멈춘다.
DAY = "2026-12-16T14:00:00+09:00"
#: 해가 바뀐 바로 뒤. 달과 해를 넘기는 셈이 여기서 드러난다.
NEW_YEAR = "2027-01-01T00:30:00+09:00"
SIZES = ("pc", "tablet", "phone")
#: 스테이징에 주소를 물어 (상태, 본문)을 받는 함수.
Get = Callable[[str], tuple[int, str]]


@dataclass(frozen=True)
class ApiRun:
    """주소 목록 하나를 옛 코드와 새 코드에 보내 답을 견준다(`before_after.py`).

    Attributes:
        name: 결과에 적을 이름(영문 소문자 · 숫자 · -).
        urls: `tools/qa/urls/` 의 파일.
        clock: 시계를 멈출 시각.
        pg: 견본을 PostgreSQL 에 심는다. 아니면 SQLite.
        phone: 휴대폰으로 부른다.
        env: 준비물에 줄 환경변수(`이름=값`).
    """

    name: str
    urls: str
    clock: str = DAY
    pg: bool = False
    phone: bool = False
    env: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScreenRun:
    """장면 목록 하나를 크기마다 열어 규칙 · 모양 · 글을 견준다(`same_styles.py`).

    Attributes:
        name: 결과에 적을 이름(영문 소문자 · 숫자 · -).
        urls: `tools/qa/urls/` 의 파일.
        sizes: 열어 볼 화면 크기.
        clock: 시계를 멈출 시각.
        env: 준비물에 줄 환경변수(`이름=값`).
        without: 새 화면에서 일부러 뺀 부분의 선택자. 양쪽 화면에서 지우고 나머지를 견준다.
    """

    name: str
    urls: str
    sizes: tuple[str, ...] = SIZES
    clock: str = DAY
    env: tuple[str, ...] = ()
    without: tuple[str, ...] = ()


@dataclass(frozen=True)
class BehaveRun:
    """눌러 보는 묶음을 돌려 화면에 남은 것과 보낸 것을 견준다(`same_actions.py`).

    Attributes:
        name: 결과에 적을 이름(영문 소문자 · 숫자 · -).
        script: `tools/qa/behave/` 의 파일(확장자 없이).
        only: 돌릴 묶음(* 는 아무 글). 비우면 그 파일의 모두.
        clock: 시계를 멈출 시각.
        env: 준비물에 줄 환경변수(`이름=값`).
    """

    name: str
    script: str
    only: tuple[str, ...] = ()
    clock: str = DAY
    env: tuple[str, ...] = ()


@dataclass(frozen=True)
class Shot:
    """나란히 찍을 장면 하나. 앞 장면에서 `steps` 를 이어서 한 뒤에 찍는다.

    Attributes:
        key: 그림 파일 이름에 쓸 낱말.
        title: 그림 위에 적을 말.
        steps: 이 장면까지 할 일.
        optional: 누를 것이 없는 계정이면 건너뛴다.
    """

    key: str
    title: str
    steps: tuple[Step, ...] = ()
    optional: bool = False


FIRST = Shot("first", "처음")


@dataclass(frozen=True)
class AreaProfile:
    """한 구역을 견주는 데 드는 것 모두.

    Attributes:
        page: 화면 주소. 화면이 여럿이면 첫 화면.
        root: 화면의 뿌리(선택자). 화면이 여럿이면 쉼표로 모두 적는다.
        fixture: 준비물 이름(`tools/qa/fixtures/`).
        tests: 구역 시험 목록(`tools/qa/test_lists/` 의 파일).
        new_mark: 새 화면의 HTML 에만 있는 글. 스위치가 정말 바뀌었는지 `page` 에서 이 글로 안다. 비우면 `dist/<구역>.js`,
            None 이면 스위치 화면에 적힌 값만 본다.
        windows: 뿌리 밖에 뜨는 창(선택자).
        unseen: 화면에 드러나지 않아 견주지 않을 속성과 style 의 이름.
        away: 화면을 떠났다 돌아올 때 잠깐 다녀올 주소. 이 준비물에서 열리는 화면이어야 한다.
        left_behind: 옛 화면이 떠난 뒤에도 문서에 남겨 두던 것(선택자). 새 화면은 치우므로, 떠난 뒤를 견줄 때만 양쪽에서 뺀다.
        api, screens, behave: `compare_area.py` 가 견줄 것.
        shots, phone_shots: 나란히 찍을 장면(PC · 태블릿, 휴대폰).
        presses, phone_presses: 스위치를 바꾼 뒤 눌러 볼 것(PC · 태블릿, 휴대폰).
        without_text: 새 화면에서 일부러 빼거나 바꾼 글(정규식). 새벽에 글로만 견줄 때, 통째로 맞는 줄을 양쪽에서 지운다.
        stage_page: `page` 에 준비물의 번호가 들어 있으면, 스테이징에 있는 번호로 첫 화면의 주소를 만든다. 비우면 `page` 를 연다.
        stage_addresses: 스테이징의 진짜 자료를 보고 물어볼 주소를 고른다. 비우면 `api` 목록의 읽기 주소를 쓴다.
        stage_steps: 스테이징에서 그 크기에 누를 것을 고른다. 비우면 `presses` 를 쓴다.
        stage_enter: 관리자가 볼 수 없는 화면이면, 로그인한 연결을 받아 볼 수 있는 계정으로 대신 들어간다.
    """

    page: str
    root: str
    fixture: str
    tests: str
    new_mark: str | None = ""
    windows: str = ".modal.show, dialog[open]"
    unseen: tuple[str, ...] = ()
    away: str = "/erp/dashboard"
    left_behind: tuple[str, ...] = ()
    api: tuple[ApiRun, ...] = ()
    screens: tuple[ScreenRun, ...] = ()
    behave: tuple[BehaveRun, ...] = ()
    shots: tuple[Shot, ...] = (FIRST,)
    phone_shots: tuple[Shot, ...] = (FIRST,)
    presses: tuple[Step, ...] = ()
    phone_presses: tuple[Step, ...] = ()
    without_text: tuple[str, ...] = ()
    stage_page: Callable[[Get], str] | None = None
    stage_addresses: Callable[[Get], list[str]] | None = None
    stage_steps: Callable[[Get, str], list[Step]] | None = None
    stage_enter: Callable[[Client], None] | None = None

    def shots_for(self, size: str) -> tuple[Shot, ...]:
        return self.phone_shots if size == "phone" else self.shots

    def presses_for(self, size: str) -> tuple[Step, ...]:
        return self.phone_presses if size == "phone" else self.presses

    def screen(self) -> Screen:
        """뿌리와 열린 창을 모양까지 옮겨 적는 꼴. 모양은 계산된 값으로 견주므로, 모양을 내려고 붙인 속성은 적지 않는다."""
        return Screen(whole=(self.root, self.windows), unseen=("class", "style", "hidden", *self.unseen), styled=True)


def recent_months(count: int) -> list[str]:
    """이번 달까지 이어지는 `count` 달(`2026-12` 꼴). 진짜 자료를 달마다 묻는 표가 쓴다."""
    today = datetime.date.today()
    last = today.year * 12 + today.month
    return [f"{number // 12}-{number % 12 + 1:02}" for number in range(last - count, last)]


def area_names() -> list[str]:
    """표에 있는 구역."""
    return sorted(path.stem for path in (HERE / "profiles").glob("*.py"))


def profile_of(area: str) -> AreaProfile:
    """그 구역의 칸. 없으면 LookupError."""
    if area not in area_names():
        raise LookupError(f"tools/qa/profiles/ 에 {area} 구역이 없습니다. 있는 것: {', '.join(area_names())}")
    return importlib.import_module(f"tools.qa.profiles.{area}").PROFILE
