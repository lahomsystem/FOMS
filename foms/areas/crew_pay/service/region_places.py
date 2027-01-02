"""주소와 지역 이름에서 시 · 도, 시 · 군 · 구를 읽는다.

주문의 주소는 '경북 구미시 …' 대신 '구미시 …' · '구미 …' · '경상북도 구미시 …' 로도 적는다. 어떻게 적든 같은 곳으로 읽는다.
이름이 같은 곳이 여럿이면(북구 · 고성군) 모두 돌려주어, 부르는 쪽이 '가릴 수 없다'는 것을 알게 한다.
"""
from __future__ import annotations

import re
from typing import Iterable, NamedTuple, Optional

__all__ = ["Spot", "read_spot"]

#: ``("경북",)`` · ``("경북", "구미시")`` · ``("경북", "포항시", "남구")`` 처럼 큰 곳부터 적는다.
Place = tuple[str, ...]

_DISTRICTS = {
    "서울": "종로구 중구 용산구 성동구 광진구 동대문구 중랑구 성북구 강북구 도봉구 노원구 은평구 서대문구 마포구 양천구 강서구 구로구 "
            "금천구 영등포구 동작구 관악구 서초구 강남구 송파구 강동구",
    "부산": "중구 서구 동구 영도구 부산진구 동래구 남구 북구 해운대구 사하구 금정구 강서구 연제구 수영구 사상구 기장군",
    "대구": "중구 동구 서구 남구 북구 수성구 달서구 달성군 군위군",
    "인천": "중구 동구 서구 미추홀구 연수구 남동구 부평구 계양구 제물포구 영종구 서해구 검단구 강화군 옹진군",
    "광주": "동구 서구 남구 북구 광산구",
    "대전": "동구 중구 서구 유성구 대덕구",
    "울산": "중구 남구 동구 북구 울주군",
    "세종": "",
    "경기": "수원시 성남시 고양시 용인시 부천시 안산시 안양시 남양주시 화성시 평택시 의정부시 시흥시 파주시 광명시 김포시 군포시 광주시 "
            "이천시 양주시 오산시 구리시 안성시 포천시 의왕시 하남시 여주시 동두천시 과천시 양평군 가평군 연천군",
    "강원": "춘천시 원주시 강릉시 동해시 태백시 속초시 삼척시 홍천군 횡성군 영월군 평창군 정선군 철원군 화천군 양구군 인제군 고성군 양양군",
    "충북": "청주시 충주시 제천시 보은군 옥천군 영동군 증평군 진천군 괴산군 음성군 단양군",
    "충남": "천안시 공주시 보령시 아산시 서산시 논산시 계룡시 당진시 금산군 부여군 서천군 청양군 홍성군 예산군 태안군",
    "전북": "전주시 군산시 익산시 정읍시 남원시 김제시 완주군 진안군 무주군 장수군 임실군 순창군 고창군 부안군",
    "전남": "목포시 여수시 순천시 나주시 광양시 담양군 곡성군 구례군 고흥군 보성군 화순군 장흥군 강진군 해남군 영암군 무안군 함평군 "
            "영광군 장성군 완도군 진도군 신안군",
    "경북": "포항시 경주시 김천시 안동시 구미시 영주시 영천시 상주시 문경시 경산시 군위군 의성군 청송군 영양군 영덕군 청도군 고령군 성주군 "
            "칠곡군 예천군 봉화군 울진군 울릉군",
    "경남": "창원시 진주시 통영시 사천시 김해시 밀양시 거제시 양산시 의령군 함안군 창녕군 고성군 남해군 하동군 산청군 함양군 거창군 합천군",
    "제주": "제주시 서귀포시",
}
_BOROUGHS = {
    ("경기", "수원시"): "장안구 권선구 팔달구 영통구", ("경기", "성남시"): "수정구 중원구 분당구",
    ("경기", "안양시"): "만안구 동안구", ("경기", "안산시"): "상록구 단원구",
    ("경기", "고양시"): "덕양구 일산동구 일산서구", ("경기", "용인시"): "처인구 기흥구 수지구",
    ("경기", "부천시"): "원미구 소사구 오정구", ("경기", "화성시"): "만세구 효행구 병점구 동탄구",
    ("충북", "청주시"): "상당구 서원구 흥덕구 청원구", ("충남", "천안시"): "동남구 서북구",
    ("전북", "전주시"): "완산구 덕진구", ("경북", "포항시"): "남구 북구",
    ("경남", "창원시"): "의창구 성산구 마산합포구 마산회원구 진해구",
}
#: 시 이름 없이 흔히 쓰는 동네 이름.
_TOWNS: dict[str, list[Place]] = {
    "분당": [("경기", "성남시", "분당구")], "판교": [("경기", "성남시", "분당구")],
    "일산": [("경기", "고양시", "일산동구"), ("경기", "고양시", "일산서구")],
    "동탄": [("경기", "화성시", "동탄구")], "병점": [("경기", "화성시", "병점구")], "영통": [("경기", "수원시", "영통구")],
    "수지": [("경기", "용인시", "수지구")], "기흥": [("경기", "용인시", "기흥구")], "평촌": [("경기", "안양시", "동안구")],
    "산본": [("경기", "군포시")], "광교": [("경기", "수원시"), ("경기", "용인시")],
    "위례": [("서울", "송파구"), ("경기", "성남시"), ("경기", "하남시")],
    "마산": [("경남", "창원시", "마산합포구"), ("경남", "창원시", "마산회원구")],
    "마산시": [("경남", "창원시", "마산합포구"), ("경남", "창원시", "마산회원구")],
    "진해": [("경남", "창원시", "진해구")], "진해시": [("경남", "창원시", "진해구")],
    "진구": [("부산", "부산진구")],
}
#: 아파트나 가게 이름으로도 흔한 이름. 도 없이 적혀 있으면 바로 뒤에 동네나 길 이름이 있을 때만 지역으로 본다.
_ALSO_BUILDINGS = frozenset({"신안", "영광", "화성", "보성", "강남", "장수", "공주"})
#: 도 없이 적혀 있으면 어디인지 모르는 이름. 대구 북구에도 칠곡이라는 동네가 있다.
_TWO_PLACES = frozenset({"칠곡"})

#: 2026년 7월에 광주와 전남이 합쳐져 새 이름으로 적은 주소도 있다.
_PROVINCES: dict[str, tuple[str, ...]] = {
    **{name: (name,) for name in _DISTRICTS},
    **{f"{name}시": (name,) for name in ("서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종")},
    **{f"{name}광역시": (name,) for name in ("부산", "대구", "인천", "광주", "대전", "울산")},
    "서울특별시": ("서울",), "세종특별자치시": ("세종",), "경기도": ("경기",),
    "강원도": ("강원",), "강원특별자치도": ("강원",), "제주도": ("제주",), "제주특별자치도": ("제주",),
    "충청북도": ("충북",), "충청남도": ("충남",), "충청도": ("충북", "충남"),
    "전라북도": ("전북",), "전북특별자치도": ("전북",), "전라남도": ("전남",), "전라도": ("전북", "전남"),
    "경상북도": ("경북",), "경상남도": ("경남",), "경상도": ("경북", "경남"),
    "전남광주통합특별시": ("광주", "전남"), "전남광주특별시": ("광주", "전남"), "광주특별시": ("광주", "전남"),
}
_LONGEST_NAME = max(map(len, _PROVINCES))
_MARKS = re.compile(r"[()\[\]{}<>,./:;·]+")
_LEADING = re.compile(r"우|대한민국|주소|현장|\d[\d-]*")
_TOWN = re.compile(r"[가-힣]{2,}\d*(?:읍|면|동)")
_TOWN_OR_ROAD = re.compile(r"[가-힣]{2,}[\d가-힣]*(?:읍|면|동|리|가|로|길|구)")


class Spot(NamedTuple):
    """글 하나에서 읽은 곳. ``places`` 가 여럿이면 그 가운데 어디인지 모른다."""

    places: tuple[Place, ...]
    rest: str        # 시 · 군 · 구 뒤에 남은 글(공백 없음)
    towns: tuple[str, ...]   # 남은 글에 있는 읍 · 면 · 동 이름


def _full_names() -> dict[str, list[Place]]:
    found: dict[str, list[Place]] = {}
    for province, names in _DISTRICTS.items():
        for name in names.split():
            found.setdefault(name, []).append((province, name))
    for city, names in _BOROUGHS.items():
        for name in names.split():
            found.setdefault(name, []).append((*city, name))
    return found


def _short_names() -> dict[str, list[Place]]:
    """끝의 시 · 군 · 구를 뗀 이름('구미' · '수성')과 동네 이름. 한 글자만 남는 이름(북구)은 뺀다."""
    found: dict[str, list[Place]] = dict(_TOWNS)
    for province, names in _DISTRICTS.items():
        for name in names.split():
            if len(name) > 2:
                found[name[:-1]] = [*found.get(name[:-1], ()), (province, name)]
    return found


_FULL = _full_names()
_SHORT = _short_names()


class _Text:
    """띄어쓰기를 뺀 글과, 낱말이 끝나는 자리."""

    def __init__(self, words: list[str]) -> None:
        self.words = words
        self.text = "".join(words)
        self.ends = {sum(map(len, words[:n])) for n in range(len(words) + 1)}

    def names_at(self, start: int) -> Iterable[tuple[str, int]]:
        """``start`` 에서 시작하는 글 조각과 끝 자리. 긴 것부터."""
        for end in range(min(len(self.text), start + _LONGEST_NAME), start + 1, -1):
            yield self.text[start:end], end

    def spot(self, places: Iterable[Place], end: int) -> Spot:
        return Spot(tuple(dict.fromkeys(places)), self.text[end:], tuple(w for w in self.words_from(end) if _TOWN.fullmatch(w)))

    def stops_at(self, end: int) -> bool:
        """이름이 ``end`` 에서 끝나는지. 낱말이 끝나거나, '구미옥계동' 처럼 동네 이름이 바로 붙어 있으면 그렇다."""
        word_end = min((at for at in self.ends if at >= end), default=end)
        return word_end == end or bool(_TOWN.fullmatch(self.text[end:word_end]))

    def words_from(self, start: int) -> list[str]:
        """``start`` 뒤로 끝나는 낱말들."""
        return [word for word, at in zip(self.words, sorted(self.ends)) if at + len(word) > start]


def _borough(text: _Text, start: int, city: Place) -> tuple[Place, int]:
    """시 이름 뒤의 구('수원시 영통구' · '수원 영통')까지 읽는다. 없으면 시까지만."""
    names = _BOROUGHS.get(city, "").split()
    for word, end in text.names_at(start):
        for name in names:
            if word == name or (len(name) > 2 and word == name[:-1] and end in text.ends):
                return (*city, name), end
    return city, start


def _district(text: _Text, start: int, provinces: Optional[tuple[str, ...]]) -> Optional[tuple[list[Place], int]]:
    """``start`` 의 시 · 군 · 구. ``provinces`` 를 알면 그 안에서만 찾는다."""
    for word, end in text.names_at(start):
        stops = text.stops_at(end)
        places = _FULL.get(word, []) if stops or provinces or len(word) > 2 else []
        if not places and (stops or _opens_borough(text, end, word)) and (provinces or _means_place(text, end, word)):
            places = _SHORT.get(word, [])
        places = [place for place in places if provinces is None or place[0] in provinces]
        if len(places) == 1 and len(places[0]) == 2:
            place, end = _borough(text, end, places[0])
            return [place], end
        if places:
            return places, end
    return None


def _means_place(text: _Text, end: int, word: str) -> bool:
    """도 없이 줄여 적은 이름을 지역으로 봐도 되는지."""
    if word not in _ALSO_BUILDINGS:
        return word not in _TWO_PLACES
    following = text.words_from(end)[:1]
    return bool(following) and (following[0] in _SHORT or bool(_TOWN_OR_ROAD.fullmatch(following[0])))


def _opens_borough(text: _Text, end: int, word: str) -> bool:
    """'수원영통구' 처럼 줄인 시 이름에 구 이름이 바로 붙어 있는지."""
    return any(_borough(text, end, place)[1] > end for place in _SHORT.get(word, ()) if len(place) == 2)


def _read_at(text: _Text, start: int) -> Optional[Spot]:
    for word, end in text.names_at(start):
        provinces = _PROVINCES.get(word)
        if provinces is None:
            continue
        found = _district(text, end, provinces)
        if found:
            return text.spot(_with_moved(found[0]), found[1])
        if text.stops_at(end) or len(word) > 3:
            places: list[Place] = [(province,) for province in provinces]
            if word in ("광주", "광주시"):   # 광주광역시인지 경기 광주시인지 모른다
                places.append(("경기", "광주시"))
            return text.spot(places, end)
    found = _district(text, start, None)
    return text.spot(_with_moved(found[0]), found[1]) if found else None


def _with_moved(places: list[Place]) -> list[Place]:
    """군위군은 2023년에 경북에서 대구로 옮겼다. 경북으로 적은 것은 옛 주소일 수 있어 둘 다 돌려준다."""
    return [*places, ("대구", "군위군")] if ("경북", "군위군") in places else places


def _written_out(text: _Text) -> Optional[Spot]:
    """둘째 낱말부터 보아, 시 · 군 · 구까지 온전히 적힌 첫 곳."""
    for word, start in list(zip(text.words, sorted(text.ends)))[1:]:
        if word in _PROVINCES or (len(word) > 2 and word in _FULL):
            found = _read_at(text, start)
            if found and all(len(place) > 1 for place in found.places):
                return found
    return None


def read_spot(value: object) -> Optional[Spot]:
    """주소나 지역 이름 → 읽은 곳. 시 · 도도 시 · 군 · 구도 못 읽으면 None.

    앞에서 못 읽었거나 줄인 이름만 읽었으면('화성 파크 수성구 …') 뒤쪽 낱말도 본다. 길 이름이나 건물 이름을 지역으로 잘못 읽지 않게
    뒤에서는 시 · 군 · 구까지 온전히 적힌 것만 쓴다.
    """
    words = _MARKS.sub(" ", str(value or "")).split()
    while words and _LEADING.fullmatch(words[0]):
        words = words[1:]
    if not words:
        return None
    text = _Text(words)
    first = _read_at(text, 0)
    if first is None:
        return _written_out(text)
    if words[0] not in _SHORT or words[0] in _PROVINCES:
        return first
    later = _written_out(text)
    known = later is None or any(a[:len(b)] == b or b[:len(a)] == a for a in first.places for b in later.places)
    return first if known else later
