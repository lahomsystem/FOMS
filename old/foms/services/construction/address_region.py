"""주소 → 지역(시 · 군) · 동 뽑기 — AS 담당 기사님 폰 AS 탭 지역별 보기(ASINST-01).

``as_board`` 에서 옮겼다(옛 이름은 ``as_board`` 가 그대로 다시 내보낸다). 운영 주소는 '강동구 …'(서울 구만),
'수원 영통 …'('시' 를 뺀 이름), '일산서구 …'(동네 이름)처럼 적힌 것이 많아 그런 꼴도 지역으로 묶는다.
"""
from __future__ import annotations

import re
from typing import Any

#: 못 뽑은 지역.
REGION_OTHER = "그 밖"

#: 광역시 · 특별시 · 도 첫 토큰 → 짧은 이름(시 · 군을 못 찾을 때 광역시만 쓴다).
_METRO = {
    "서울": "서울", "서울시": "서울", "서울특별시": "서울",
    "부산": "부산", "부산시": "부산", "부산광역시": "부산",
    "대구": "대구", "대구시": "대구", "대구광역시": "대구",
    "인천": "인천", "인천시": "인천", "인천광역시": "인천",
    "대전": "대전", "대전시": "대전", "대전광역시": "대전",
    "울산": "울산", "울산시": "울산", "울산광역시": "울산",
    "세종": "세종", "세종시": "세종", "세종특별자치시": "세종",
}
#: 광주광역시 — 경기 광주시('광주')와 섞이지 않게 이름을 길게 둔다.
REGION_GWANGJU_METRO = "광주광역시"
_PROVINCES = frozenset({
    "경기", "경기도", "강원", "강원도", "강원특별자치도", "충북", "충청북도", "충남", "충청남도",
    "전북", "전라북도", "전북특별자치도", "전남", "전라남도", "경북", "경상북도", "경남", "경상남도",
    "제주", "제주도", "제주특별자치도",
})
#: 시 · 군 토큰. '성남시분당구' 처럼 구 · 읍 · 면이 붙어 쓴 꼴도 본다.
_CITY_RE = re.compile(r"^([가-힣]{1,4}?)(시|군)(?:[가-힣]{1,4}(?:구|읍|면))?$")
#: 앞머리 우편번호 — '[16677] ' · '(16677)' · '16677 ' · '123-456 '.
_POSTCODE_RE = re.compile(r"^\s*[\[(]?\s*\d{3}-?\d{2,3}\s*[\])]?\s*")
#: 법정동 · 행정동(…동 · …읍 · …면 · …리 · 종로1가). 숫자로 시작하는 아파트 동('101동')은 아니다.
_DONG_RE = re.compile(r"^[가-힣][가-힣0-9]*(동|읍|면|리|가)$")
#: '가동' · '나동' 처럼 한 글자 건물 동.
_BUILDING_DONG_HEADS = frozenset("가나다라마바사아자차카타파하")
_PAREN_RE = re.compile(r"\(([^)]*)\)")
_GWANGJU_DISTRICTS = frozenset({"동구", "서구", "남구", "북구", "광산구"})


#: 서울 구 — 첫 낱말이 '강동구' · '강동' 이면 서울(동구 · 서구 · 남구 · 북구 · 중구는 다른 도시와 겹쳐 뺀다).
_SEOUL_GU = frozenset({
    "종로", "용산", "성동", "광진", "동대문", "중랑", "성북", "강북", "도봉", "노원", "은평", "서대문", "마포",
    "양천", "강서", "구로", "금천", "영등포", "동작", "관악", "서초", "강남", "송파", "강동",
})
#: '시' · '군' 을 빼고 쓴 시 · 군 이름(경기 · 인천 근처와 자주 나오는 도시).
_CITY_NAMES = frozenset({
    "수원", "성남", "용인", "고양", "부천", "안산", "안양", "남양주", "화성", "평택", "의정부", "시흥", "파주",
    "김포", "광명", "광주", "군포", "하남", "오산", "이천", "안성", "의왕", "양주", "구리", "포천", "동두천",
    "과천", "여주", "양평", "가평", "연천", "춘천", "원주", "강릉", "청주", "천안", "아산", "전주", "익산",
    "군산", "창원", "김해", "포항", "구미", "경주", "제주", "세종",
})
#: 동네 이름 → 시(주소에 시 이름 없이 동네만 쓴 꼴).
_TOWN_CITY = {
    "일산": "고양", "일산동구": "고양", "일산서구": "고양", "덕양구": "고양", "분당": "성남", "분당구": "성남",
    "판교": "성남", "수정구": "성남", "중원구": "성남", "동탄": "화성", "병점": "화성", "봉담": "화성",
    "영통": "수원", "영통구": "수원", "팔달구": "수원", "장안구": "수원", "권선구": "수원", "광교": "수원",
    "수지": "용인", "수지구": "용인", "기흥": "용인", "기흥구": "용인", "처인구": "용인", "산본": "군포",
    "평촌": "안양", "인덕원": "안양", "만안구": "안양", "동안구": "안양", "다산": "남양주", "별내": "남양주",
    "시화": "시흥", "배곧": "시흥", "검단": "인천", "송도": "인천", "청라": "인천", "부평구": "인천",
    "남동구": "인천", "연수구": "인천", "계양구": "인천", "미추홀구": "인천", "위례": "하남", "미사": "하남",
    "부평": "인천", "운정": "파주", "반포": "서울", "방배": "서울", "청담": "서울", "목동": "서울",
    "신도림": "서울", "천호": "서울", "마곡": "서울", "신내": "서울", "상암": "서울", "잠실": "서울",
}
_LOOSE_NAMES = sorted(_CITY_NAMES | set(_TOWN_CITY), key=len, reverse=True)


def _loose_city(token: str) -> str:
    """'시' 없이 쓴 낱말 하나 → 지역('부천소사' → '부천', '일산서구' → '고양'). 못 찾으면 빈 글."""
    token = token.strip(".·,()")
    if token in _TOWN_CITY:
        return _TOWN_CITY[token]
    if token in _CITY_NAMES:
        return token
    for name in _LOOSE_NAMES:  # 붙여 쓴 꼴('부천소사' · '동탄역') — 긴 이름부터
        if len(name) >= 2 and token.startswith(name):
            return _TOWN_CITY.get(name, name)
    return ""


def _seoul_gu(token: str) -> bool:
    """서울 구 이름인지('강동구' · '강동')."""
    token = token.strip(".·,()")
    return (token[:-1] if token.endswith("구") else token) in _SEOUL_GU


def _address_tokens(address: Any) -> list[str]:
    """주소를 낱말로 — 앞머리 우편번호와 쉼표를 떼어 낸다."""
    text = _POSTCODE_RE.sub("", str(address or ""))
    return text.replace(",", " ").split()


def address_city(address: Any) -> str:
    """주소에서 시 · 군 이름을 뽑는다 — '수원시' → '수원', '양평군' → '양평', 서울 · 광역시는 짧은 이름, 못 뽑으면 '그 밖'.

    광주광역시는 '광주광역시', 경기 광주시는 '광주'로 나눈다.

    Args:
        address: 주소 글(None 허용).

    Returns:
        지역 이름.
    """
    tokens = _address_tokens(address)
    if not tokens:
        return REGION_OTHER
    first = tokens[0]
    second = tokens[1] if len(tokens) > 1 else ""
    if first == "광주광역시" or (first in ("광주", "광주시") and second in _GWANGJU_DISTRICTS):
        return REGION_GWANGJU_METRO
    metro = _METRO.get(first)
    if metro:
        return metro
    rest = tokens[1:] if first in _PROVINCES else tokens
    for token in rest[:2]:
        m = _CITY_RE.match(token)
        if m:
            return m.group(1)
    if rest and _seoul_gu(rest[0]):
        return "서울"
    for token in rest[:2]:
        city = _loose_city(token)
        if city:
            return city
    return REGION_OTHER


def _dong_token(token: str) -> str:
    """낱말이 동 · 읍 · 면 · 리면 그 낱말, 아니면 빈 글."""
    token = token.strip(".·)(")
    if not _DONG_RE.match(token):
        return ""
    if len(token) == 2 and token[0] in _BUILDING_DONG_HEADS and token[1] == "동":
        return ""
    return token


def address_dong(address: Any) -> str:
    """주소에서 동 · 읍 · 면 · 리를 뽑는다(괄호 안 '(영통동)' 을 먼저 본다). 없으면 빈 글."""
    text = _POSTCODE_RE.sub("", str(address or ""))
    for inner in _PAREN_RE.findall(text):
        for token in inner.replace(",", " ").split():
            if _dong_token(token):
                return _dong_token(token)
    for token in _PAREN_RE.sub(" ", text).replace(",", " ").split():
        if _dong_token(token):
            return _dong_token(token)
    return ""
