"""주소에서 시 · 도와 시 · 군 · 구를 읽어 가까운 곳끼리 묶을 차례를 정한다."""

from collections import Counter
from typing import Any

from foms.areas.measure.schemas.visit_time import parse_measurement_time_minutes


def normalize_address_for_sort(address):
    if not address or not str(address).strip():
        return ""
    addr = str(address).strip()
    replacements = {
        "서울특별시": "서울", "서울시": "서울",
        "경기도": "경기",
        "인천광역시": "인천", "인천시": "인천",
        "부산광역시": "부산", "부산시": "부산",
        "대구광역시": "대구", "대구시": "대구",
        "대전광역시": "대전", "대전시": "대전",
        "광주광역시": "광주", "광주시": "광주",
        "울산광역시": "울산", "울산시": "울산",
        "제주특별자치도": "제주", "제주시": "제주",
        "세종특별자치시": "세종", "세종시": "세종",
        "강원특별자치도": "강원", "강원도": "강원",
        "충청북도": "충북", "충청남도": "충남",
        "전라북도": "전북", "전라남도": "전남",
        "경상북도": "경북", "경상남도": "경남"
    }
    parts = addr.split(' ', 2)
    if parts and parts[0] in replacements:
        parts[0] = replacements[parts[0]]
    return " ".join(parts)


#: 시·군·구 토큰 판정용 접미사("수원시", "양평군", "권선구").
MEASUREMENT_SIGUNGU_SUFFIXES = ('시', '군', '구')

#: 주소 첫 토큰이 시/도인지 판정하는 집합(normalize_address_for_sort 정규화 후 값).
MEASUREMENT_SIDO_NAMES = frozenset({
    '서울', '경기', '인천', '부산', '대구', '대전', '광주', '울산',
    '제주', '세종', '강원', '충북', '충남', '전북', '전남', '경북', '경남',
})

#: 목록에서 시/도 묶음을 보여줄 순서(수도권 업무 비중 순 → 나머지는 가나다).
MEASUREMENT_SIDO_ORDER = ('서울', '경기', '인천')

#: 시/도가 생략된 주소("강동구 …", "안양시 …")의 시/도 복원표(수도권 한정).
#: 중구·동구·서구·남구·북구처럼 여러 시/도에 같은 이름이 있는 자치구는 넣지 않는다
#: (오병합 방지 — 그런 건은 같은 날짜 형제 건에서만 시/도를 물려받는다).
MEASUREMENT_SIGUNGU_TO_SIDO = {
    **dict.fromkeys((
        '강남구', '강동구', '강북구', '강서구', '관악구', '광진구', '구로구', '금천구',
        '노원구', '도봉구', '동대문구', '동작구', '마포구', '서대문구', '서초구',
        '성동구', '성북구', '송파구', '양천구', '영등포구', '용산구', '은평구',
        '종로구', '중랑구',
    ), '서울'),
    **dict.fromkeys((
        '수원시', '성남시', '고양시', '용인시', '부천시', '안산시', '안양시', '남양주시',
        '화성시', '평택시', '의정부시', '시흥시', '파주시', '광명시', '김포시', '군포시',
        '광주시', '이천시', '양주시', '오산시', '구리시', '안성시', '포천시', '의왕시',
        '하남시', '여주시', '동두천시', '과천시', '양평군', '가평군', '연천군',
    ), '경기'),
    **dict.fromkeys(('미추홀구', '연수구', '남동구', '부평구', '계양구', '검단구', '강화군', '옹진군'), '인천'),
}


def _short_names() -> dict[str, str]:
    """접미사를 뗀 이름마다 온 이름을 짝짓는다. 같은 이름이 둘이면 어느 쪽인지 몰라 뺀다."""
    shorts = Counter(full[:-1] for full in MEASUREMENT_SIGUNGU_TO_SIDO)
    return {
        full[:-1]: full
        for full in MEASUREMENT_SIGUNGU_TO_SIDO
        if shorts[full[:-1]] == 1
        and full[:-1] not in MEASUREMENT_SIDO_NAMES
        and full[:-1] not in MEASUREMENT_SIGUNGU_TO_SIDO
    }


#: 접미사 없이 쓰는 관행 표기("서초 3차 …", "수원 영통 …") 복원용 별칭.
MEASUREMENT_SIGUNGU_ALIASES = _short_names()


def measurement_region_key(address: Any) -> tuple[str, str]:
    """
    실측 건을 묶을 지역 키(시/도, 시·군·구).

    실무 주소는 시/도를 자주 생략한다("수원시 권선구 …" vs "경기 수원시 …").
    첫 토큰이 시/도면 둘째 토큰을, 아니면 첫 토큰을 시·군·구 후보로 본다.
    시·군·구로 볼 수 없으면 ('', '') — 호출부에서 '지역 미상'으로 묶는다.

    :param address: 주소 원문(정규화 전)
    :return: (시/도, 시·군·구)
    """
    normalized = normalize_address_for_sort(address)
    if not normalized:
        return ('', '')
    tokens = [t for t in normalized.split(' ') if t]
    if not tokens:
        return ('', '')
    if tokens[0] in MEASUREMENT_SIDO_NAMES:
        sido = tokens[0]
        candidate = tokens[1] if len(tokens) > 1 else ''
        # 세종처럼 시·군·구가 없는 시/도는 시/도 자체가 묶음이다.
        return (sido, _measurement_sigungu_token(candidate))
    sigungu = _measurement_sigungu_token(tokens[0])
    # 시/도 생략형 — 시/도는 복원표·형제 건에서 채운다(annotate 단계).
    return ('', sigungu)


def _measurement_sigungu_token(token: str) -> str:
    """
    토큰이 시·군·구면 정규 이름으로, 아니면 빈 문자열.

    :param token: 주소 토큰("수원시", "서초", "한일타운아파트")
    :return: 시·군·구 이름 또는 ''
    """
    if not token:
        return ''
    if token.endswith(MEASUREMENT_SIGUNGU_SUFFIXES):
        return token
    return MEASUREMENT_SIGUNGU_ALIASES.get(token, '')


def annotate_measurement_case_groups(cases: list[dict]) -> None:
    """
    지역 묶음(region_label)과 권역(scope_label)을 확정해 각 건에 심는다.

    ① 시/도 생략형("수원시 …")은 같은 날짜에 시/도가 붙은 같은 시·군·구
       ("경기 수원시 …")가 있으면 그 시/도를 물려받아 한 묶음이 된다.
       후보 시/도가 둘 이상이면(중구 등 동명 시군구) 합치지 않는다.
    ② 수도권인지 지방인지는 주문의 `is_regional` 로 정한다. 한 지역 안에서 값이 섞이면
       묶음이 쪼개지지 않도록 **전부 지방일 때만** 지방으로 본다.

    :param cases: panel_dates[].cases (제자리 변경)
    :return: None
    """
    keys = [measurement_region_key(case.get('address')) for case in cases]

    sido_by_sigungu: dict[str, set[str]] = {}
    for sido, sigungu in keys:
        if sigungu and sido:
            sido_by_sigungu.setdefault(sigungu, set()).add(sido)

    resolved: list[tuple[str, str]] = []
    for sido, sigungu in keys:
        if not sido and sigungu:
            sido = MEASUREMENT_SIGUNGU_TO_SIDO.get(sigungu, '')
        if not sido and sigungu:
            candidates = sido_by_sigungu.get(sigungu, set())
            if len(candidates) == 1:
                sido = next(iter(candidates))
        resolved.append((sido, sigungu))

    region_regional: dict[tuple[str, str], bool] = {}
    for case, key in zip(cases, resolved):
        current = region_regional.get(key)
        is_regional = bool(case.get('is_regional'))
        region_regional[key] = is_regional if current is None else (current and is_regional)

    for case, key in zip(cases, resolved):
        sido, sigungu = key
        case['region_sido'] = sido
        case['region_sigungu'] = sigungu
        case['region_label'] = (sido + ' ' + sigungu).strip() or '지역 미상'
        case['scope_label'] = '지방' if region_regional.get(key) else '수도권'


def measurement_sido_rank(sido: str) -> int:
    """
    시/도 정렬 순위(서울·경기·인천 먼저, 나머지는 이름 가나다, 미상은 맨 뒤).

    :param sido: 시/도 이름('' 가능)
    :return: 정렬용 정수
    """
    if not sido:
        return len(MEASUREMENT_SIDO_ORDER) + 1
    if sido in MEASUREMENT_SIDO_ORDER:
        return MEASUREMENT_SIDO_ORDER.index(sido)
    return len(MEASUREMENT_SIDO_ORDER)


def measurement_case_sort_key(case: dict) -> tuple:
    """
    패널·모달 실측 목록 정렬 키: 수도권 먼저 → 지역 묶음 → 방문시각 이른 순.

    시각은 직원이 자유롭게 적은 글("오전", "2시30분", "오후 3시이후")이라 글자끼리 견주면
    시간순이 되지 않는다. `parse_measurement_time_minutes`로 분 단위 숫자로 바꿔 견준다.
    시각을 읽을 수 없으면 그 지역의 맨 뒤에 둔다.
    지역을 알 수 없는 건('지역 미상')은 수도권 · 지방 안에서 맨 뒤로 보낸다.

    :param case: panel_dates[].cases 항목(annotate_measurement_case_groups 선행 필요)
    :return: 정렬 튜플
    """
    minutes = parse_measurement_time_minutes(case.get('time'))
    sigungu = str(case.get('region_sigungu') or '')
    return (
        1 if case.get('scope_label') == '지방' else 0,
        0 if sigungu else 1,
        # 같은 시/도끼리 먼저 모으고(서울·경기·인천 순), 그 안에서 시·군·구 가나다.
        measurement_sido_rank(str(case.get('region_sido') or '')),
        str(case.get('region_sido') or ''),
        sigungu,
        1 if minutes is None else 0,
        minutes if minutes is not None else 0,
        normalize_address_for_sort(case.get('address')),
        str(case.get('customer_name') or ''),
    )
