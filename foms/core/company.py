"""지금 요청이 어느 회사 것인지와 그 회사의 설정.

회사 이름처럼 회사마다 다른 글자는 이 파일의 표에만 둔다.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass

__all__ = ["Brand", "Company", "company_id", "current_company"]


@dataclass(frozen=True)
class Brand:
    """회사가 파는 브랜드 하나.

    Attributes:
        code: DB 열쇠 · 설정에 쓰는 브랜드 이름. 열쇠에는 소문자로 넣는다.
        label: 화면과 글에 보이는 이름.
        channel_id: 채널톡 채널 번호.
        open_hours: 채널톡 상담을 여는 시각과 닫는 시각(한국 시각, 시 단위). 쉬는 날은 담지 않는다.
        logo: 로고 그림 파일. ``static`` 폴더에서 센 길이라 ``url_for('static', filename=…)`` 에 그대로 넣는다.
    """

    code: str
    label: str
    channel_id: str
    open_hours: tuple[int, int]
    logo: str


@dataclass(frozen=True)
class Company:
    """회사 하나의 설정.

    Attributes:
        id: 회사 번호.
        brand_keyword: 발주사 이름에 들어 있으면 이 회사 브랜드의 매출로 세는 낱말.
        brand_label: 매출 비중에서 이 회사 브랜드 칸에 보이는 이름.
        other_label: 매출 비중에서 나머지 매출 칸에 보이는 이름.
        series_rules: 제품 시리즈 표. (시리즈 코드, 화면 이름, 제품명에서 찾을 낱말들) 이며
            위에서부터 보아 처음 맞는 줄이 이기므로 차례가 곧 규칙이다.
        sliding_model_names: 제품명이 이 이름으로 시작하고 바로 숫자가 붙으면 슬라이딩으로 본다.
            소문자로, 빈칸 없이 적는다. 제품명을 그렇게 다듬어 견준다.
        name: 회사 이름.
        english_name: 회사의 영문 이름.
        cs_team_label: 상담팀(CS)이 화면에 보이는 이름.
        brands: 회사의 브랜드들. 적은 차례대로 화면과 일에 나온다.
        ai_brand: AI 가 상담에 답하는 브랜드. ``brands`` 에 든 것 하나이고, 없으면 None.
        default_orderer: 발주사를 적지 않은 주문의 발주사. 발주사가 이 이름과 똑같은지 볼 때 쓴다.
            들어 있는지만 볼 때는 ``brand_keyword`` 를 쓴다.
        factory2_label: 주문의 ``factory2`` 표시를 화면에 보이는 이름.
        cs_team_short: 안내 글에 쓰는 상담팀의 짧은 이름.
    """

    id: int
    brand_keyword: str
    brand_label: str
    other_label: str
    series_rules: tuple[tuple[str, str, tuple[str, ...]], ...]
    sliding_model_names: tuple[str, ...]
    name: str = ""
    english_name: str = ""
    cs_team_label: str = "CS"
    brands: tuple[Brand, ...] = ()
    ai_brand: Brand | None = None
    default_orderer: str = ""
    factory2_label: str = ""
    cs_team_short: str = "CS"


_FIRST_SERIES_RULES = (
    ("LORA", "로라", ("로라",)),
    ("BOTTEGA", "보테가", ("보테가",)),
    ("LUNA", "루나", ("루나",)),
    ("HABAN", "하반", ("하반",)),
    ("MONTA", "몬타", ("몬타",)),
    ("IRIS", "이리스", ("이리스",)),
    ("MONET", "모네", ("모네",)),
    ("LIRA", "리라·린다", ("리라", "린다")),
    ("HAUD", "하우드", ("하우드",)),
    ("MOCHA", "모카", ("모카",)),
    ("JENA", "제나", ("제나",)),
    ("MAGAZINE", "매거진", ("매거진",)),
    ("SWANY", "스와니", ("스와니",)),
    ("VANILLA", "바닐라", ("바닐라",)),
    ("ARA", "아라", ("아라",)),
    ("PRIMO", "프리모", ("프리모",)),
    ("CONVERTIBLE", "컨버터블", ("컨버터블",)),
    ("LUMI", "루미", ("루미",)),
    ("WINDOW", "윈도우 맞춤", ("윈도우",)),
    ("ROUND", "라운드", ("라운드",)),
    ("LED", "LED", ("LED",)),
)

_LAHOM = Brand(code="LAHOM", label="라홈", channel_id="201824", open_hours=(8, 17), logo="images/lahom-logo.png")
_HAUD = Brand(code="HAUD", label="하우드", channel_id="109717", open_hours=(8, 18), logo="images/haud-logo.png")

_COMPANIES = {
    1: Company(
        id=1,
        name="하우드",
        english_name="HAUD",
        cs_team_label="CS(라홈팀/하우드팀)",
        brand_keyword="라홈",
        brand_label="라홈",
        other_label="일반",
        series_rules=_FIRST_SERIES_RULES,
        sliding_model_names=("스와니", "루나", "모카"),
        brands=(_LAHOM, _HAUD),
        ai_brand=_LAHOM,
        default_orderer="라홈",
        factory2_label="라홈시스템",
        cs_team_short="라홈팀(CS)",
    ),
}

#: 지금 회사 번호. 겹쳐 도는 요청끼리는 섞이지 않는다.
#: 값을 넣은 쪽이 일을 마칠 때 `reset` 으로 돌려놓아야 한다. 웹 서버는 한 연결의 요청을
#: 이어서 처리하므로, 돌려놓지 않으면 다음 요청이 앞 요청의 회사로 돈다.
#: 새로 띄운 스레드 · 그린렛과 대기열 일은 이 값을 물려받지 않고 1번으로 시작한다.
company_id: ContextVar[int] = ContextVar("company_id", default=1)


def current_company() -> Company:
    """지금 회사의 설정을 돌려준다.

    Raises:
        LookupError: 표에 없는 회사 번호일 때. 다른 회사 자료를 보여 주지 않으려고 멈춘다.
    """
    number = company_id.get()
    if number not in _COMPANIES:
        raise LookupError(f"등록되지 않은 회사 번호입니다: {number}")
    return _COMPANIES[number]
