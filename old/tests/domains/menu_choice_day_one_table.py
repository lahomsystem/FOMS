"""팀별 · 사람별 보이는 메뉴 고르기 — 켜기 전 기준표(``DAY_ONE``)와 켜는 날 달라지는 것(``EXPECTED_DIFFS``).

``test_menu_choice_day_one.py`` 가 쓰는 데이터만 따로 둔 파일이다(파일 크기 래칫 500줄). 설계서
docs/specs/2026-12-20-team-menu-choice_SPEC.md 4-1 · 4-2.
"""
from __future__ import annotations

from typing import Iterator

# ---------------------------------------------------------------------------
# 못 박은 표 — 2026-12-20 지금 코드에서 잰 값(이 단위는 앱 코드를 고치지 않았다)
# ---------------------------------------------------------------------------
# 표에 쓰는 낱개 집합. 표를 읽기 쉽게 이름을 붙였을 뿐, 값은 위 ``compute_user_menu_ids`` 가 지금 코드에서 낸 그대로다.
# 비어 있음(PC 위 메뉴가 주문 탭을 넣지 않는 사람)
NONE: frozenset[str] = frozenset()
# 아홉 줄 모두
NINE: frozenset[str] = frozenset({
    "dashboard",
    "measurement",
    "drawing_workbench",
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
})
# 아홉 줄 + 협력사 명세서
NINE_PS: frozenset[str] = frozenset({
    "dashboard",
    "measurement",
    "drawing_workbench",
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
    "partner_statements",
})
# 열한 줄 모두
NINE_SET_PS: frozenset[str] = frozenset({
    "dashboard",
    "measurement",
    "drawing_workbench",
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
    "settlement",
    "partner_statements",
})
# 폰 아래 탭 — 기본 갈래(CS · 출고 · 회계 · 팀 없음)
TAB_BASIC: frozenset[str] = frozenset({"dashboard", "measurement", "shipment", "construction"})
# 폰 아래 탭 — 영업 · 도면
TAB_SALES_DRAWING: frozenset[str] = frozenset({"dashboard", "measurement", "drawing_workbench", "shipment"})
# 폰 아래 탭 — 생산팀(차례는 생산 먼저, 여기는 집합만)
TAB_PRODUCTION: frozenset[str] = frozenset({"dashboard", "production", "shipment", "construction"})
# 태블릿 · 나눠 보기 — 생산팀(관리자 역할 아님)
RAIL_PRODUCTION: frozenset[str] = frozenset({
    "drawing_workbench",
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
})
# 시공팀 폰 · PC 위 메뉴
CONS3: frozenset[str] = frozenset({"shipment", "construction", "completion"})
# 시공팀 폰 · PC 위 메뉴 + AS
CONS3_AS: frozenset[str] = frozenset({"shipment", "as", "construction", "completion"})
# 시공팀 관리자 역할 폰
CONS3_SET_PS: frozenset[str] = frozenset({
    "shipment",
    "construction",
    "completion",
    "settlement",
    "partner_statements",
})
# 시공팀 관리자 역할 폰 + AS
CONS3_AS_SET_PS: frozenset[str] = frozenset({
    "shipment",
    "as",
    "construction",
    "completion",
    "settlement",
    "partner_statements",
})
# 시공팀 태블릿 · 나눠 보기(AS 없음, 이력 있음)
CONS_RAIL: frozenset[str] = frozenset({"shipment", "construction", "completion", "history"})
# 시공팀 PC 둘째 줄(생산 · 이력 있음)
PC_CONS: frozenset[str] = frozenset({"production", "shipment", "construction", "completion", "history"})
# 시공팀 PC 둘째 줄 + AS
PC_CONS_AS: frozenset[str] = frozenset({
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
})
# 시공팀 관리자 역할 PC 둘째 줄
PC_CONS_SET_PS: frozenset[str] = frozenset({
    "production",
    "shipment",
    "construction",
    "completion",
    "history",
    "settlement",
    "partner_statements",
})
# 시공팀 관리자 역할 PC 둘째 줄 + AS
PC_CONS_AS_SET_PS: frozenset[str] = frozenset({
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
    "settlement",
    "partner_statements",
})

#: 열쇠 ``(팀, 역할, 시공팀의 AS 탭 보임)`` → 자리별 id 집합. 시공팀이 아니면 AS 탭 보임은 늘 거짓 하나뿐이다.
DAY_ONE: dict[tuple[str | None, str, bool], dict[str, frozenset[str]]] = {
    ('CS', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('CS', "MANAGER", False): {
        "mobile_drawer": NINE_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('CS', "STAFF", False): {
        "mobile_drawer": NINE_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('CS', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SALES', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SALES', "MANAGER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SALES', "STAFF", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SALES', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('DRAWING', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('DRAWING', "MANAGER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('DRAWING', "STAFF", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('DRAWING', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_SALES_DRAWING,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('PRODUCTION', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_PRODUCTION,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('PRODUCTION', "MANAGER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_PRODUCTION,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": RAIL_PRODUCTION,
        "split_side": RAIL_PRODUCTION,
    },
    ('PRODUCTION', "STAFF", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_PRODUCTION,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": RAIL_PRODUCTION,
        "split_side": RAIL_PRODUCTION,
    },
    ('PRODUCTION', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_PRODUCTION,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": RAIL_PRODUCTION,
        "split_side": RAIL_PRODUCTION,
    },
    ('CONSTRUCTION', "ADMIN", False): {
        "mobile_drawer": CONS3_SET_PS,
        "mobile_primary": CONS3,
        "pc_sub_nav": PC_CONS_SET_PS,
        "pc_top_menu": CONS3,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "ADMIN", True): {
        "mobile_drawer": CONS3_AS_SET_PS,
        "mobile_primary": CONS3_AS,
        "pc_sub_nav": PC_CONS_AS_SET_PS,
        "pc_top_menu": CONS3_AS,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "MANAGER", False): {
        "mobile_drawer": CONS3,
        "mobile_primary": CONS3,
        "pc_sub_nav": PC_CONS,
        "pc_top_menu": CONS3,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "MANAGER", True): {
        "mobile_drawer": CONS3_AS,
        "mobile_primary": CONS3_AS,
        "pc_sub_nav": PC_CONS_AS,
        "pc_top_menu": CONS3_AS,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "STAFF", False): {
        "mobile_drawer": CONS3,
        "mobile_primary": CONS3,
        "pc_sub_nav": PC_CONS,
        "pc_top_menu": CONS3,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "STAFF", True): {
        "mobile_drawer": CONS3_AS,
        "mobile_primary": CONS3_AS,
        "pc_sub_nav": PC_CONS_AS,
        "pc_top_menu": CONS3_AS,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "VIEWER", False): {
        "mobile_drawer": CONS3,
        "mobile_primary": CONS3,
        "pc_sub_nav": PC_CONS,
        "pc_top_menu": CONS3,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('CONSTRUCTION', "VIEWER", True): {
        "mobile_drawer": CONS3_AS,
        "mobile_primary": CONS3_AS,
        "pc_sub_nav": PC_CONS_AS,
        "pc_top_menu": CONS3_AS,
        "tablet_rail": CONS_RAIL,
        "split_side": CONS_RAIL,
    },
    ('SHIPMENT', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SHIPMENT', "MANAGER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SHIPMENT', "STAFF", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('SHIPMENT', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('ACCOUNTING', "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('ACCOUNTING', "MANAGER", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('ACCOUNTING', "STAFF", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    ('ACCOUNTING', "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    (None, "ADMIN", False): {
        "mobile_drawer": NINE_SET_PS,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE_SET_PS,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    (None, "MANAGER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    (None, "STAFF", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
    (None, "VIEWER", False): {
        "mobile_drawer": NINE,
        "mobile_primary": TAB_BASIC,
        "pc_sub_nav": NINE,
        "pc_top_menu": NONE,
        "tablet_rail": NINE,
        "split_side": NINE,
    },
}

_Diff = dict[tuple[str | None, str, bool], dict[str, tuple[frozenset[str], frozenset[str]]]]
_NO_IDS: frozenset[str] = frozenset()


def _diff_of(keys: Iterator[tuple[str | None, str, bool]] | list[tuple[str | None, str, bool]],
             slots: tuple[str, ...], *, add: frozenset[str] = _NO_IDS, remove: frozenset[str] = _NO_IDS) -> _Diff:
    """열쇠들 × 자리들에 같은 ``(더함, 뺌)`` 을 적는다(뺌은 그 자리에 실제로 있는 줄만, 더함은 없는 줄만)."""
    out: _Diff = {}
    for key in keys:
        per_slot = {}
        for slot in slots:
            now = DAY_ONE[key][slot]
            added, removed = add - now, remove & now
            if added or removed:
                per_slot[slot] = (added, removed)
        if per_slot:
            out[key] = per_slot
    return out


def _keys(team: str | None = None, *, role: str | None = None, sees_as: bool | None = None,
          any_team: bool = False) -> list[tuple[str | None, str, bool]]:
    return [k for k in DAY_ONE if (any_team or k[0] == team) and (role is None or k[1] == role)
            and (sees_as is None or k[2] == sees_as)]


def _merge(*parts: _Diff) -> _Diff:
    """같은 열쇠 · 같은 자리에 겹치는 차이는 더함 · 뺌을 합친다."""
    out: _Diff = {}
    for part in parts:
        for key, per_slot in part.items():
            for slot, (added, removed) in per_slot.items():
                a0, r0 = out.setdefault(key, {}).get(slot, (_NO_IDS, _NO_IDS))
                out[key][slot] = (a0 | added, r0 | removed)
    return out


def _settlement_in_tablet() -> _Diff:
    """마: 정산 · 협력사 명세서가 PC 둘째 줄에 보이는 사람(시공팀 빼고)은 태블릿 · 나눠 보기 왼쪽 줄에도 보인다."""
    out: _Diff = {}
    for key, slots in DAY_ONE.items():
        if key[0] == "CONSTRUCTION":
            continue
        extra = slots["pc_sub_nav"] & {"settlement", "partner_statements"}
        if extra:
            out.update(_diff_of([key], ("tablet_rail", "split_side"), add=frozenset(extra)))
    return out


#: 켜는 날 달라지는 것을 이름 붙여 적는 칸(설계서 4-2 의 가 · 나 · 다 · 라 · 마 · 바 · 사).
#: 꼴: ``{차이 이름: {열쇠: {자리: (더해지는 id, 빠지는 id)}}}``. 여기 없는 자리는 켜는 날 그대로다.
EXPECTED_DIFFS: dict[str, _Diff] = {
    "가 생산팀 폰 · PC: 대시보드 · 실측 · 이력이 사라짐(여섯 칸으로 맞춤)": _merge(
        _diff_of(_keys("PRODUCTION"), ("mobile_drawer", "pc_sub_nav"), remove=frozenset({"dashboard", "measurement", "history"})),
        _diff_of(_keys("PRODUCTION"), ("mobile_primary",), remove=frozenset({"dashboard"})),
    ),
    "나 시공팀 PC 둘째 줄: 생산이 사라짐": _diff_of(_keys("CONSTRUCTION"), ("pc_sub_nav",), remove=frozenset({"production"})),
    "다 시공팀 PC · 태블릿 · 나눠 보기: 이력이 사라짐": _diff_of(
        _keys("CONSTRUCTION"), ("pc_sub_nav", "tablet_rail", "split_side"), remove=frozenset({"history"})),
    "라 시공팀 태블릿 · 나눠 보기: AS 가 생김(조건 맞는 사람만)": _diff_of(
        _keys("CONSTRUCTION", sees_as=True), ("tablet_rail", "split_side"), add=frozenset({"as"})),
    "마 태블릿 · 나눠 보기 왼쪽 줄에 정산 · 협력사 명세서가 생김(권한 있는 사람만)": _settlement_in_tablet(),
    "바 생산팀 관리자 태블릿 · 나눠 보기: 아홉 줄이 여섯 줄로": _diff_of(
        _keys("PRODUCTION", role="ADMIN"), ("tablet_rail", "split_side"), remove=frozenset({"dashboard", "measurement", "history"})),
    "사 시공팀 관리자 폰 · PC: 정산 · 협력사 명세서가 사라짐": _diff_of(
        _keys("CONSTRUCTION", role="ADMIN"), ("mobile_drawer", "pc_sub_nav"), remove=frozenset({"settlement", "partner_statements"})),
}


def expected_after_diffs(
    base: dict[tuple[str | None, str, bool], dict[str, frozenset[str]]] | None = None,
    diffs: dict[str, _Diff] | None = None,
) -> dict[tuple[str | None, str, bool], dict[str, frozenset[str]]]:
    """``DAY_ONE`` 에 ``EXPECTED_DIFFS`` 를 적용한 기대표(나중 단위의 "새 결과 == 이 표" 비교용)."""
    table = {key: dict(slots) for key, slots in (DAY_ONE if base is None else base).items()}
    for per_user in (EXPECTED_DIFFS if diffs is None else diffs).values():
        for key, per_slot in per_user.items():
            for slot, (added, removed) in per_slot.items():
                table[key][slot] = (table[key][slot] | added) - removed
    return table
