"""영어 표 — 생산 자재 통계(설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §7, 시안 탭 ③).

여기 두는 것: 통계 화면 틀 글(materials_stats.html) · 화면 스크립트(foms-production-materials-stats.js)가 쓰는 글 · 제품 갈래 이름
(``product_family.py``). 자재 이름 · 모델 번호 · 고객 이름 · 넣은 사람은 사람이 적은 글이라 옮기지 않는다.
'{n}공장' · '기타' · '모델 번호' · '추가한 자재' · '불러오는 중…' 은 다른 표에 이미 있어 같은 영어로만 쓴다.
"""

from __future__ import annotations

_FAMILIES: dict[str, object] = {
    "슬라이딩": "Sliding", "무몰딩 여닫이": "Hinged, no molding", "몰딩 여닫이": "Hinged with molding",
    "여닫이 · 스윙": "Hinged · Swing", "붙박이장": "Built-in wardrobe", "부엌가구": "Kitchen", "신발장": "Shoe cabinet",
    "냉장고장": "Fridge cabinet", "수납장": "Storage cabinet", "화장대 · 파우더장": "Vanity · Powder cabinet",
    "월플렉스": "Wallflex", "도어 교체": "Door replacement", "그 밖": "Others", "제품 모름": "Unknown product",
}

_BOTH: dict[str, object] = {
    "{n}월": "Month {n}",
    "평소보다 많이 쓴 주문": "Orders that used more than usual",
}

WORDS: dict[str, object] = {
    **_FAMILIES, **_BOTH,
    "자재 통계": "Material stats",
    "누가 쓰나": "Who uses this",
    "본사 생산 관리 · 구매 담당(PC). 공장에서 넣은 장수를 모아": "Office production managers · purchasing (PC). From the counts the factories entered, see",
    "제품별로 한 개 만드는 데 판재가 몇 장 드는지": "how many boards one product takes",
    "모델 번호별로 이번 달 얼마나 썼는지": "how much of each model number was used this month",
    "를 봅니다. 평소보다 많이 쓴 주문은 빨갛게 표시돼서 재단 실수나 도면 오류를 바로 찾아볼 수 있습니다.":
        ". Orders that used more than usual are marked red, so you can quickly find cutting mistakes or drawing errors.",
    "이번 주": "This week",
    "직접 고르기": "Pick dates",
    "전체 공장": "All factories",
    "{n}공장": "Factory {n}",
    "제품별 1개당 판재 장수": "Boards per product",
    "같은 제품 평균의 1.3배 넘음": "Over 1.3× the average for the same product",
    "모델 번호별 사용량": "Usage by model number",
    "주문": "Order", "제품 · 도면": "Product · Drawing", "넣은 장수": "Boards entered", "평균": "Average",
    "차이": "Difference", "넣은 사람": "Entered by", "판재": "Board", "모델 번호": "Model number", "장수": "Count",
    "불러오는 중…": "Loading…",
}

SCRIPT: dict[str, object] = {
    **_FAMILIES, **_BOTH,
    "입력률": "Entry rate",
    "(도면 {total}장 중 {done}장)": "({done} of {total} drawings)",
    "(이 기간에 생산을 마친 주문이 없습니다)": "(No orders finished production in this period)",
    "지난달보다": "vs last month", "지난주보다": "vs last week", "지난 기간보다": "vs previous period",
    "기타": "Other", "건": "", "없음": "None", "{n}건": ("{n} order", "{n} orders"),
    "평균의 1.3배 넘음": "Over 1.3× the average",
    "제품 1개(도면 1장) 기준 평균 · {p}": "Average per product (1 drawing) · {p}",
    "많이 쓴 순 · {p}": "Most used first · {p}",
    "제품": "Product", "만든 개수": "Made", "1m 당 합계": "Total per 1 m", "많이 쓴 주문": "Over-use orders",
    "도면 {n}": "Drawing {n}", "추가한 자재": "Added material",
    "이 기간에 넣은 자재가 없습니다.": "No materials were entered in this period.",
    "평소보다 많이 쓴 주문이 없습니다.": "No orders used more than usual.",
    "불러오지 못했습니다. 다시 눌러 주세요.": "Could not load. Tap again.",
    "불러오는 중…": "Loading…",
}
