"""지금 요청이 어느 회사 것인지와 그 회사의 설정.

회사 이름처럼 회사마다 다른 글자는 이 파일의 표에만 둔다.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass

__all__ = ["Company", "company_id", "current_company"]


@dataclass(frozen=True)
class Company:
    """회사 하나의 설정.

    Attributes:
        id: 회사 번호.
        brand_keyword: 발주사 이름에 들어 있으면 이 회사 브랜드의 매출로 세는 낱말.
        brand_label: 매출 비중에서 이 회사 브랜드 칸에 보이는 이름.
        other_label: 매출 비중에서 나머지 매출 칸에 보이는 이름.
    """

    id: int
    brand_keyword: str
    brand_label: str
    other_label: str


_COMPANIES = {
    1: Company(id=1, brand_keyword="라홈", brand_label="라홈", other_label="일반"),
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
