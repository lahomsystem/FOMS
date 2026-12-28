"""ERP 화면 주소와 탭 이름, 셸이 화면 조각을 받을 때 주고받는 약속."""

from __future__ import annotations

#: 읽어 둔 목록 조각을 잠깐 다시 쓰는 캐시를 남겨 둔다.
MICRO_CACHE_READ_SLICES_RETAINED: bool = True

#: 둘째 줄 메뉴의 아홉 화면.
ERP_PRIMARY_NAV_PATHS: tuple[str, ...] = (
    "/erp/dashboard",
    "/erp/measurement",
    "/erp/drawing-workbench",
    "/erp/production/home",
    "/erp/shipment",
    "/erp/as",
    "/erp/construction/dashboard",
    "/erp/completion",
    "/erp/history/",
)

#: 셸이 본문 조각만 받아 갈아 끼울 수 있는 화면.
ERP_FRAGMENT_READY_PATHS: tuple[str, ...] = (
    "/erp/dashboard",
    "/erp/measurement",
    "/erp/drawing-workbench",
    "/erp/production/home",
    "/erp/shipment",
    "/erp/as",
    "/erp/construction/dashboard",
    "/erp/completion",
    "/erp/history/",
)
ERP_CANONICAL_TAB_PATHS: tuple[str, ...] = ERP_FRAGMENT_READY_PATHS

#: 셸 캐시 열쇠와 통계에 쓰는 탭 이름.
ERP_TAB_IDS: tuple[str, ...] = (
    "dashboard",
    "measurement",
    "drawing_workbench",
    "production",
    "shipment",
    "as",
    "construction",
    "completion",
    "history",
)

ERP_PATH_TO_TAB_ID: dict[str, str] = {
    "/erp/dashboard": "dashboard",
    "/erp/measurement": "measurement",
    "/erp/drawing-workbench": "drawing_workbench",
    "/erp/production/home": "production",
    "/erp/shipment": "shipment",
    "/erp/as": "as",
    "/erp/construction/dashboard": "construction",
    "/erp/completion": "completion",
    "/erp/history/": "history",
}

# 셸이 이 머리글을 붙여 받으면 서버는 본문만 돌려준다.
ERP_SHELL_REQUEST_HEADER: str = "X-FOMS-ERP-SHELL"
ERP_SHELL_REQUEST_HEADER_ACTIVE: str = "1"

# 중간 캐시가 갈라 담도록 머리글과 함께 주소에도 적는다.
ERP_VIEW_QUERY_PARAM: str = "view"

# 셸만 쓰는 조각 표시. ``view`` 는 화면이 자기 인자로도 써서, 셸이 덮어 쓰면 링크가 고른 화면이 사라진다.
# 이 이름이 있으면 이것을 따르고, 없으면 옛 주소를 위해 ``view`` 를 읽는다.
ERP_SHELL_FRAGMENT_QUERY_PARAM: str = "foms_shell"

# ``view`` 가 없거나 모르는 값이면 온전한 화면을 준다(바로 들어옴 · 새로 고침).
VIEW_FRAGMENT: str = "fragment"
VIEW_CRITICAL: str = "critical"
VIEW_HEAVY: str = "heavy"
ERP_VIEW_MODES_KNOWN: frozenset[str] = frozenset({VIEW_FRAGMENT, VIEW_CRITICAL, VIEW_HEAVY})

# 조각으로 답했다는 표시. 셸이 이 머리글을 본다.
ERP_FRAGMENT_RESPONSE_HEADER: str = "X-FOMS-ERP-FRAGMENT"
ERP_FRAGMENT_RESPONSE_ACTIVE: str = "1"

# 어느 조각으로 답했는지(fragment | critical | heavy).
ERP_FRAGMENT_VIEW_TIER_HEADER: str = "X-FOMS-ERP-FRAGMENT-TIER"
