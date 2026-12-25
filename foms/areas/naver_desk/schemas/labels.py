"""워크벤치의 탭 · 거르는 값 · 상태 이름."""

from __future__ import annotations

from foms.areas.naver.service.axes import RELATION_LABELS

#: 한 페이지에 보여줄 수집 이력 행 수(관리자 cold path 라 페이지네이션으로 충분).
PAGE_SIZE = 50

#: 트리아지 큐가 한 번에 읽는 링크 수. 한 집이 상품주문 여러 건으로 오므로 묶음 PAGE_SIZE
#: 개를 채우려면 링크는 그보다 많이 필요하다(실측 평균 3건/집).
#: 250(=PAGE_SIZE*5)에서 **1500** 으로 올렸다(2026-08-24). 스테이징이 큐 링크 229건이라
#: 곧 닿는데, 닿으면 "일부 집이 안 보입니다" 띠가 **상시 발동**한다 — 늘 켜진 경고는 아무도
#: 안 읽고 정작 진짜로 잘릴 때 못 알아챈다. 올릴 수 있게 된 근거는 nav 뱃지가 판정에
#: 필요한 경로만 읽도록 바뀐 것이다(:func:`_snapshot_projection` — 스펙 2026-08-24).
#: **상한을 올려도 오늘 비용은 늘지 않는다** — 비용은 상한이 아니라 실제 행수에 비례한다.
QUEUE_LINK_FETCH_LIMIT = 1500

#: 처리 탭 목록의 집 상한. 캡은 **병합 뒤 한 곳에서만** 건다 — 원천별로 걸면 큐가 50에서
#: 잘려 "잘렸다" 띠가 켜지는데 화면에는 발주확인 전 집이 더해져 58줄이 보이는, 사람이
#: 읽을 수 없는 상태가 된다(2026-08-24 스테이징 실화면). 50은 실제 운영 물량(58집)보다
#: 작아서 상시 발동했다 — 상한은 "평소에는 안 닿는 안전장치"여야 한다.
#: 링크 상한만 올리면 **이 캡이 대신 상시 발동한다**(링크 1500 ÷ 평균 3.2건/집 ≈ 470집).
#: 그래서 200 → 500 으로 함께 올린다(2026-08-24).
WORK_GROUP_LIMIT = 500

#: 상태 필터 닫힌집합. 임의 문자열이 그대로 쿼리에 들어가지 않게 한다.
VALID_STATUSES = ("COLLECTED", "LINKED", "PENDING_REVIEW", "FAILED")

#: 이력 탭 찾기 낱말의 최대 길이. 사람이 치는 칸이라 짧다 — 상한을 두는 이유는 길이가
#: 아니라 **의도치 않은 긴 문자열이 ILIKE 패턴으로 들어가는 것**을 막기 위해서다.
HISTORY_FIND_MAX = 50

#: 발주확인이 끝난 것으로 보는 컬럼 값(mapping.CONFIRMED_PLACE_STATUSES 와 같은 집합).
#: 이 값이 아니면 전부 "아직"이다 — NULL(모름)도 아직으로 본다(놓치는 쪽보다 낫다).
CONFIRMED_PLACE_VALUES = ("OK",)

#: 이력 탭 FOMS 축 낱말(계약 §2.4). 칩과 행 배지가 이 dict **한 벌**을 함께 쓴다 —
#: 두 벌로 적으면 한 화면이 같은 축을 두 낱말로 부른다.
HISTORY_FOMS_LABELS = {
    "collected": "받아옴",
    "linked": "주문 만듦",
    "closed": "주문 접음",
    "review": "확인 필요",
    "failed": "받기 실패",
}

#: 이력 탭 상태 칩 정의 — ``(질의값, FOMS 축 키, 꼬리)``. 순서가 곧 화면 순서다.
#: 라벨을 여기 손으로 적지 않는 이유: 칩 라벨이 **배지 낱말에서 파생**돼야
#: "칩과 행이 같은 낱말을 쓴다"를 계약 테스트가 검증할 수 있다(2026-08-30 CEO 지적 3).
#: 손으로 두 벌 적으면 칩만 '받아옴 · 주문 전', 배지만 '받아옴' 으로 조용히 갈린다.
_HISTORY_STATUS_CHIP_SPECS = (
    ("COLLECTED", "collected", " · 주문 전"),
    ("LINKED", "linked", ""),
    ("PENDING_REVIEW", "review", ""),
    ("FAILED", "failed", ""),
)

#: 이력 탭 상태 칩(화면 순서). ``(질의값, 화면 낱말)`` 쌍.
#: **모든 라벨은 대응하는 배지 낱말로 시작한다** — 꼬리는 붙일 수 있어도 앞머리는 못 바꾼다.
HISTORY_STATUS_CHIPS = tuple(
    (query, HISTORY_FOMS_LABELS[state] + tail)
    for query, state, tail in _HISTORY_STATUS_CHIP_SPECS
)

#: 관계 축 낱말. 이력 집의 ``relation`` 은 **항상 세 값 중 하나**다(신규는 ``NEW``) —
#: 처리 탭 집(:func:`_group_queue`)이 신규를 빈 문자열로 주는 것과 규약이 다르다.
#: 화면이 `신규 결제` 배지를 찍어야 하기 때문이다. 두 규약을 서로 옮기지 마라.
#: 목록 정본은 :data:`mapping.RELATION_LABELS` 다(서비스 계층도 같은 낱말을 쓴다).
HISTORY_RELATION_LABELS = RELATION_LABELS

#: 불가역 작업의 한글 라벨. 실패 띠와 폴링 응답이 **같은 표**를 쓴다 — 두 벌이면
#: 같은 실패가 화면 자리마다 다른 이름으로 불린다.
#:
#: **미등재 action 은 조용히 "발주확인"으로 읽힌다**(:func:`_fulfillment_state` 의 폴백).
#: T8-S3 의 ``return-reject`` 가 그 구멍에 빠져 있었고, T9 에서 승인 2종과 함께 등재했다.
#: 폴백 자체를 빈 문자열로 바꾸는 것은 화면 문구 회귀 범위가 넓어 별건으로 남긴다.
FULFILLMENT_ACTION_LABELS = {"confirm": "발주확인", "dispatch": "발송처리", "cancel": "취소",
                             "return": "반품 접수", "return-reject": "반품 거부",
                             "cancel-approve": "취소 승인", "return-approve": "반품 승인"}

#: 통합 화면의 탭 — 두 URL 왕복을 없앤 자리(설계 결정 1). v3 에서 ``place``·``claim`` 은
#: 탭이 아니라 **같은 목록의 필터 칩**으로 내려왔다(한 집 처리하려고 탭을 오가던 통증).
#: 대조 탭(``gap``, GAP-01)은 2026-09-29 사용자 결정으로 완전 삭제했다 — 옛 주소
#: ``?tab=gap`` 은 모르는 값 규칙(:func:`_active_tab`)으로 처리 탭에 떨어진다.
WORKBENCH_TABS = ("work", "all")

#: 처리 탭의 필터 칩. 술어 SSOT 는 :func:`_group_matches_filter` 하나뿐이다.
WORKBENCH_FILTERS = ("all", "place", "rel", "claim")

#: 없어진 탭 → 필터 이름. 옛 주소·북마크가 가리키던 목록을 그대로 보여준다.
LEGACY_TAB_FILTERS = {"place": "place", "claim": "claim"}

#: 전체 이력 탭을 **팀 자격**으로 여는 팀(사용자 결정 2026-09-07). 회계팀은 정산 대조,
#: 영업팀은 자기 주문의 수집 이력을 확인하려고 연다. ADMIN 은 팀과 무관하게 통과한다.
#: 팀 코드는 ``foms/web/auth/routes.py`` ``TEAMS`` SSOT 와 같은 값이다.
#: CS 팀은 2026-11-11 사용자 결정으로 더했다 — 이력 탭의 "지금 수집" 을 CS 팀이 쓰게 하려면
#: 탭부터 보여야 한다(:func:`_can_run_now`).
HISTORY_VIEW_TEAMS = ("ACCOUNTING", "SALES", "CS")

#: 팀 자격으로 통과할 수 있는 role. VIEWER 는 라우트 자체가 막고, 여기서도 하드 deny 다.
_HISTORY_TEAM_CAPABLE_ROLES = ("MANAGER", "STAFF")
