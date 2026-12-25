"""워크벤치의 탭 · 거르는 값 · 상태 이름."""

from __future__ import annotations

from foms.areas.naver.service.axes import RELATION_LABELS

#: 전체 내역 한 쪽에 보여 줄 집 수.
PAGE_SIZE = 50

#: 처리 목록을 만들 때 한 번에 읽는 연결 줄의 상한. 한 집이 상품주문 여러 건으로 오니 집 상한보다 넉넉해야 한다.
#: 평소에는 닿지 않아야 한다. 늘 닿으면 "일부 집이 안 보입니다" 띠가 항상 떠서 정말 잘렸을 때 알아채지 못한다.
QUEUE_LINK_FETCH_LIMIT = 1500

#: 처리 목록에 보여 줄 집의 상한. 여러 곳에서 모은 집을 합친 뒤에 한 번만 자른다. 따로 자르면 잘렸다는 띠와
#: 화면에 보이는 줄 수가 어긋난다. 연결 줄 상한을 바꾸면 이 값도 함께 살핀다.
WORK_GROUP_LIMIT = 500

#: 거를 수 있는 수집 상태. 여기 없는 값은 조회에 쓰지 않는다.
VALID_STATUSES = ("COLLECTED", "LINKED", "PENDING_REVIEW", "FAILED")

#: 전체 내역에서 찾는 말의 최대 길이. 긴 글이 그대로 ILIKE 조건에 들어가지 않게 한다.
HISTORY_FIND_MAX = 50

#: 발주확인이 끝난 것으로 보는 값(``CONFIRMED_PLACE_STATUSES`` 와 같다). 빈 값(NULL)을 비롯한 나머지는 모두 '아직'이다.
CONFIRMED_PLACE_VALUES = ("OK",)

#: 전체 내역에서 우리 쪽 상태를 부르는 말. 거르는 단추와 줄의 배지가 함께 쓴다.
HISTORY_FOMS_LABELS = {
    "collected": "받아옴",
    "linked": "주문 만듦",
    "closed": "주문 접음",
    "review": "확인 필요",
    "failed": "받기 실패",
}

#: 상태로 거르는 단추. ``(질의값, 상태 이름, 뒤에 붙일 말)`` 이고 적은 순서대로 보인다.
#: 단추 이름은 배지 말에서 만든다. 따로 적으면 같은 상태를 단추와 배지가 다르게 부를 수 있다.
_HISTORY_STATUS_CHIP_SPECS = (
    ("COLLECTED", "collected", " · 주문 전"),
    ("LINKED", "linked", ""),
    ("PENDING_REVIEW", "review", ""),
    ("FAILED", "failed", ""),
)

#: 상태로 거르는 단추의 ``(질의값, 화면에 보일 말)``. 모두 배지 말로 시작한다.
HISTORY_STATUS_CHIPS = tuple(
    (query, HISTORY_FOMS_LABELS[state] + tail)
    for query, state, tail in _HISTORY_STATUS_CHIP_SPECS
)

#: 결제 관계를 부르는 말. 전체 내역의 집은 새 결제도 ``NEW`` 로 적는다. 처리 목록의 집은 새 결제를 빈 글자로 두니
#: 두 쪽을 섞지 않는다.
HISTORY_RELATION_LABELS = RELATION_LABELS

#: 되돌릴 수 없는 처리를 부르는 말. 실패 띠와 진행 답이 함께 쓴다.
#: 여기 없는 처리는 :func:`_fulfillment_state` 가 "발주확인"으로 읽으니, 처리를 더하면 여기에도 적는다.
FULFILLMENT_ACTION_LABELS = {"confirm": "발주확인", "dispatch": "발송처리", "cancel": "취소",
                             "return": "반품 접수", "return-reject": "반품 거부",
                             "cancel-approve": "취소 승인", "return-approve": "반품 승인"}

#: 워크벤치의 탭. 모르는 이름이 오면 :func:`_active_tab` 이 처리 탭으로 보낸다.
WORKBENCH_TABS = ("work", "all")

#: 처리 탭에서 거르는 단추. 어느 집이 걸리는지는 :func:`_group_matches_filter` 가 정한다.
WORKBENCH_FILTERS = ("all", "place", "rel", "claim")

#: 없어진 탭 이름과 그 자리를 대신하는 단추. 옛 주소나 즐겨찾기로 와도 보던 목록이 나온다.
LEGACY_TAB_FILTERS = {"place": "place", "claim": "claim"}

#: 전체 내역 탭을 볼 수 있는 팀. 관리자는 팀과 상관없이 본다. 팀 코드는 ``foms.core.auth`` 의 ``TEAMS`` 와 같다.
#: CS 팀은 이 탭의 "지금 수집"을 쓰기 때문에 들어 있다(:func:`can_run_ingest_now`).
HISTORY_VIEW_TEAMS = ("ACCOUNTING", "SALES", "CS")

#: 팀으로 전체 내역을 열 수 있는 역할. 보기만 하는 역할(VIEWER)은 어느 팀이든 열지 못한다.
_HISTORY_TEAM_CAPABLE_ROLES = ("MANAGER", "STAFF")
