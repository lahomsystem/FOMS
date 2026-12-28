"""정산 "제품별 매출" 탭의 분류 규칙 — 제품명마다 어느 제품군 · 시리즈로 가는지.

제품명은 규칙을 보려고 지은 이름이다. 답은 글자로 적어 둔다.
"""
from __future__ import annotations

import unicodedata

import pytest

from db import db_session
from tests.support.settlement_paths import aggregate_products, family, series

#: 화면에 보이는 제품군 (코드, 화면 이름). 이 차례대로 보인다.
FAMILY_LABELS = [
    ("NOMOLD_SWING", "무몰딩 여닫이"), ("MOLD_SWING", "몰딩 여닫이"),
    ("SWING", "여닫이 붙박이장(기본)"), ("SLIDING", "슬라이딩 붙박이장"),
    ("KITCHEN", "부엌가구"), ("REFRIG", "냉장고장"), ("REFRIG_REFORM", "냉장고장 리폼"),
    ("TV_WALL", "TV월플렉스"), ("HOMECAFE", "홈카페·홈바장"), ("SHOE", "신발장·현관장"),
    ("HANGER", "시스템행거"), ("STORAGE", "수납장·책장·기타 맞춤장"), ("DOOR", "도어·공틀"),
    ("EXTRA", "철거·부대비용"), ("PLACEHOLDER", "미입력"), ("OTHER", "기타"),
]
#: 화면에 보이는 시리즈 (코드, 화면 이름). 기본이 맨 끝이다.
SERIES_LABELS = [
    ("LORA", "로라"), ("BOTTEGA", "보테가"), ("LUNA", "루나"), ("HABAN", "하반"),
    ("MONTA", "몬타"), ("IRIS", "이리스"), ("MONET", "모네"), ("LIRA", "리라·린다"),
    ("HAUD", "하우드"), ("MOCHA", "모카"), ("JENA", "제나"), ("MAGAZINE", "매거진"),
    ("SWANY", "스와니"), ("VANILLA", "바닐라"), ("ARA", "아라"), ("PRIMO", "프리모"),
    ("CONVERTIBLE", "컨버터블"), ("LUMI", "루미"), ("WINDOW", "윈도우 맞춤"),
    ("ROUND", "라운드"), ("LED", "LED"), ("BASIC", "기본"),
]

#: 다른 낱말 없이 혼자 적어도 수납장으로 보는 낱말.
_STORAGE_NAMES = (
    "파우더", "화장대", "책장", "미드웨이", "시스템", "베란다장", "팬트리", "펜트리", "틈새장",
    "장식장", "서랍", "상부장", "하부장", "책상", "사선장", "하프장", "복도장", "다용도",
    "유리도어장", "벤치", "체스트",
)
#: 옷장 이름 뒤에 붙어 있어도 부대비용으로 보는 낱말.
_FEE_NAMES = (
    "배송", "운반", "양중", "출장", "설치비", "폐기", "추가금", "할인", "권역", "운임",
    "도로비", "공임", "부자재", "이전설치", "이전시공", "해체시공", "재시공", "보양",
)

RULE_CASES = [
    # 품목 대신 적어 둔 글
    ("", "PLACEHOLDER", "BASIC"),
    (None, "PLACEHOLDER", "BASIC"),
    ("발주방 등록 전", "PLACEHOLDER", "BASIC"),
    ("붙박이장(발주방 등록 전)", "PLACEHOLDER", "BASIC"),
    ("외 3", "PLACEHOLDER", "BASIC"),
    ("외 3건", "PLACEHOLDER", "BASIC"),
    ("외부 붙박이장", "SWING", "BASIC"),
    # 부대비용은 제품보다 먼저
    ("철거비", "EXTRA", "BASIC"),
    ("붙박이장 철거", "EXTRA", "BASIC"),
    ("물건(철거)장", "EXTRA", "BASIC"),
    ("붙박이장(철거) 120cm", "SWING", "BASIC"),  # 맨 끝 괄호 메모는 제품군을 바꾸지 않는다
    *[(f"붙박이장 {word}", "EXTRA", "BASIC") for word in _FEE_NAMES],
    # 냉장고장
    ("냉장고장", "REFRIG", "BASIC"),
    ("냉장고장(리폼)", "REFRIG_REFORM", "BASIC"),
    ("붙박이장(냉장고)", "SWING", "BASIC"),
    # 고유한 낱말 — 위에 적힌 제품군이 이긴다
    ("붙박이장 주방", "KITCHEN", "BASIC"),
    ("붙박이장 상하부장", "KITCHEN", "BASIC"),
    ("붙박이장 아일랜드", "KITCHEN", "BASIC"),
    ("붙박이장 싱크", "KITCHEN", "BASIC"),
    ("부엌 신발장", "KITCHEN", "BASIC"),
    ("붙박이장 신발장", "SHOE", "BASIC"),
    ("현관 홈카페", "SHOE", "BASIC"),
    ("붙박이장(현관)", "SWING", "BASIC"),
    ("붙박이장 홈카페", "HOMECAFE", "BASIC"),
    ("홈바 월플렉스", "HOMECAFE", "BASIC"),
    ("붙박이장 월플렉스", "TV_WALL", "BASIC"),
    ("TV월 플렉스", "TV_WALL", "BASIC"),
    ("TV월 행거", "TV_WALL", "BASIC"),
    ("붙박이장 행거", "HANGER", "BASIC"),
    # 도어 · 공틀
    ("공틀", "DOOR", "BASIC"),
    ("도어 교체", "DOOR", "BASIC"),
    ("도어 붙박이장", "DOOR", "BASIC"),
    ("투도어 붙박이장 교체", "DOOR", "BASIC"),
    ("투도어 붙박이장 설치", "DOOR", "BASIC"),
    ("투도어+ 붙박이장", "DOOR", "BASIC"),
    ("투도어2장 붙박이장", "DOOR", "BASIC"),
    ("붙박이장 도어 3.5m", "DOOR", "BASIC"),  # 치수를 빼고 보면 '도어'로 끝난다
    ("붙박이장 도어 300mm", "DOOR", "BASIC"),
    ("붙박이장 교체", "SWING", "BASIC"),
    ("장3mmx", "SWING", "BASIC"),  # 치수 뒤에 영문자가 이어지면 치수가 아니다
    # 수납장은 옷장 낱말이 없을 때만
    ("수납장", "STORAGE", "BASIC"),
    ("led 선반장", "STORAGE", "LED"),
    *[(word, "STORAGE", "BASIC") for word in _STORAGE_NAMES],
    ("시스템 붙박이장", "SWING", "BASIC"),
    ("여닫이 수납", "SWING", "BASIC"),
    ("적층장 수납", "SWING", "BASIC"),
    ("침대 수납", "SWING", "BASIC"),
    ("자녀방 수납", "SWING", "BASIC"),
    ("드레스룸 수납", "SWING", "BASIC"),
    ("옷장 수납", "SWING", "BASIC"),
    ("벽박이 수납", "SWING", "BASIC"),
    ("수납 슬라이딩", "SLIDING", "BASIC"),
    ("수납 미닫이", "STORAGE", "BASIC"),
    # 슬라이딩 · 몰딩
    ("보테가 슬라이딩", "SLIDING", "BOTTEGA"),
    ("슬라이드 붙박이장", "SLIDING", "BASIC"),
    ("몰딩 미닫이 붙박이장", "SLIDING", "BASIC"),
    ("모카 1000 슬라이딩", "SLIDING", "MOCHA"),
    ("몰딩 여닫이 120cm", "MOLD_SWING", "BASIC"),
    ("로라 무몰딩 여닫이", "NOMOLD_SWING", "LORA"),
    ("아라 무몰딩 붙박이장", "NOMOLD_SWING", "ARA"),
    ("투도어 무몰딩 붙박이장", "NOMOLD_SWING", "BASIC"),
    (unicodedata.normalize("NFD", "로라 무몰딩"), "NOMOLD_SWING", "LORA"),  # 자모가 나뉜 글자
    # 남은 이름
    ("스와니1200", "SLIDING", "SWANY"),
    ("스와니1200 추가", "EXTRA", "SWANY"),
    ("물건 루나900", "OTHER", "LUNA"),  # 모델명이 맨 앞이 아니면 슬라이딩이 아니다
    ("루나 LED", "OTHER", "LUNA"),  # 시리즈 표에서 위에 적힌 것이 이긴다
    ("린다 장", "SWING", "LIRA"),
    ("로 라 장", "SWING", "BASIC"),  # 시리즈는 빈칸을 지우지 않고 찾는다
    ("물건장(메모)", "SWING", "BASIC"),
    ("물건장 외", "SWING", "BASIC"),
    ("물건장가", "OTHER", "BASIC"),
    ("물건(붙박이)", "OTHER", "BASIC"),
    ("알수없는물건", "OTHER", "BASIC"),
]


@pytest.mark.parametrize("name,expected_family,expected_series", RULE_CASES)
def test_family_and_series_rules(name, expected_family, expected_series):
    """제품명 하나의 제품군 코드와 시리즈 코드."""
    assert (family(name), series(name)) == (expected_family, expected_series)


def test_family_and_series_labels_keep_their_words_and_order(app):
    """답에 실리는 제품군 · 시리즈의 코드, 화면 이름, 차례."""
    with app.app_context():
        data = aggregate_products(db_session, date_from="2026-09-01", date_to="2026-09-30")
    assert [(row["code"], row["label"]) for row in data["families"]] == FAMILY_LABELS
    assert [(row["code"], row["label"]) for row in data["series"]] == SERIES_LABELS
    assert list(data["top_names"]) == [code for code, _ in FAMILY_LABELS]
