"""도면 작업판의 규칙."""

from typing import Any, Mapping

from foms.areas.drawing_workbench.service.list_status import _workbench_bucket
from foms.areas.drawing_workbench.service.production import production_sort_key

# 파이프라인 bar 의 열린 큐 네 칸. '전체' = 이 네 칸의 합(누적 완료는 따로 뗀 칸).
WORKBENCH_OPEN_BUCKETS = ('WAITING', 'IN_PROGRESS', 'RETURNED', 'TRANSFERRED')

# 휴대폰 칩 '최종 도면 기다림'(?status=HANDOVER_WAIT) — 고객컨펌 뒤 도면팀이 최종 도면을 올리는 중인 줄.
# 판정은 줄의 handover_badge('waiting') 하나라 PC 판 배지와 같다(화면 == 서버).
HANDOVER_WAIT_STATUS = 'HANDOVER_WAIT'


def _workbench_row_in_queue(
    as_open: bool,
    as_search_hit: bool,
    is_confirmed: bool,
    include_confirmed: bool,
    is_drawing_stage: bool,
    is_active_revision: bool,
    is_post_drawing_receipt: bool,
    is_handover: bool = False,
) -> bool:
    """주문이 도면 작업실 기본 큐에 드는지 가른다.

    ``is_handover`` = 생산 넘김 배지가 붙는 주문(고객컨펌 + 도면 확정 + 협력사 아님). 도면팀이 최종 도면을 올리고
    생산으로 넘길 일이 남았으므로 컨펌 포함이 아니어도 기본 큐에 둔다(배지와 같은 판정 함수 ``handover_badge_fields``).
    """
    # 수령확정 주문은 도면 단계에 남아 있어도(전달·수령확정은 stage 를 안 바꾼다) 기본 목록에서
    # 뺀다 — '전체' 타일(열린 큐 합)과 '전체' 목록 건수가 같은 모집단을 보게 한다.
    # 컨펌 포함(토글·완료 칸·검색)일 때만 단계와 무관하게 넣는다.
    # '생산 중' 칸 모집단 주문은 기본 큐 밖이어도 줄을 만든다(in_queue=False — 다른 칸 숫자 · 목록에는 안 셈).
    in_queue = True
    if as_open or as_search_hit:
        pass
    elif is_confirmed:
        if not include_confirmed and not is_handover:
            in_queue = False
    elif not (is_drawing_stage or is_active_revision or is_post_drawing_receipt):
        in_queue = False
    return in_queue


def _workbench_stats(rows: list[dict[str, Any]], _seed_blob: Mapping[str, Any], production_count: int) -> dict[str, int]:
    """프로세스 맵 칸별 숫자를 센다."""
    # 프로세스 맵 카운트는 목록 필터와 무관하게 전체 큐 기준(파이프라인 bar SSOT).
    # '전체' = 열린 큐 네 칸(대기중·작업중·수정요청·확정대기)의 합. 칸은 _workbench_bucket
    # 하나로 가르므로 네 칸 합이 늘 '전체'와 같다. 수령확정(CONFIRMED) 행은 컨펌 포함 모드
    # (토글·완료 칸·검색)에서만 rows 에 들어오므로 '전체'·보조 칸(지연·미확인·D-3·전달 대기)
    # 에서 빼야 모드에 따라 숫자가 흔들리지 않는다.
    stats = {'total': 0, 'WAITING': 0, 'IN_PROGRESS': 0, 'RETURNED': 0, 'TRANSFERRED': 0, 'CONFIRMED': 0, 'overdue': 0, 'unread': 0, 'd3': 0, 'pending_transfer': 0, HANDOVER_WAIT_STATUS: 0}
    for r in rows:
        if not r.get('in_queue', True):
            continue  # '생산 중' 칸만의 줄은 기본 큐 칸 숫자에 안 센다
        bucket = r.get('bucket') or _workbench_bucket(r)
        is_open = bucket in WORKBENCH_OPEN_BUCKETS
        if not is_open and not r.get('handover_badge'):
            continue
        # 생산 넘김 배지 줄(확정 · 고객컨펌)은 기본 목록에 들므로 '전체'에도 센다(타일과 목록 건수가 같은 모집단).
        stats['total'] += 1
        if r.get('handover_badge') == 'waiting':
            stats[HANDOVER_WAIT_STATUS] += 1
        if is_open:
            stats[bucket] += 1
        if r.get('is_overdue'):
            stats['overdue'] += 1
        if r.get('unread_count', 0) > 0:
            stats['unread'] += 1
        # 태블릿 KPI 타일 SSOT(전체 큐 기준, 목록 필터와 무관): D-3 이내 / 전달 대기(마법사 저장분).
        if r.get('construction_d3'):
            stats['d3'] += 1
        if int(r.get('pending_count') or 0) > 0:
            stats['pending_transfer'] += 1

    # '누적 완료' 칸은 열린 큐와 따로 뗀 칸이다. 단계와 무관한 전체 컨펌 수를 캐시된 SQL
    # 카운트로 읽는다(목록과 같은 최상위 우선 판정). 컨펌 포함 모드에서도 같은 값을 써서
    # 토글·검색에 따라 숫자가 바뀌지 않게 한다(구 캐시 블롭이면 0 폴백).
    stats['CONFIRMED'] = int(_seed_blob.get('confirmed_count') or 0)
    # '생산 중' 칸 숫자 = 그 사람 범위(내 것만 · 협력사 거르개)의 모집단 수 — 캐시 밖 SQL 카운트(목록 필터와 무관).
    stats['PRODUCTION'] = production_count
    return stats


def _filter_workbench_rows(
    rows: list[dict[str, Any]],
    *,
    focus_order_id: int | None,
    mine_only: bool,
    unread_only: bool,
    due_today_only: bool,
    overdue_only: bool,
    dday3_only: bool,
    pending_only: bool,
    assignee_filter: str,
    q: str,
    production_tab: bool,
    status_filter: str,
) -> list[dict[str, Any]]:
    """목록 필터(내 것 · 미확인 · 시공 임박 · 담당 · 검색어 · 칸)를 적용한다."""
    if focus_order_id:
        # 검색 카드 딥링크: 단건만 착지시키고 목록 필터·페이지는 적용하지 않는다.
        rows = [r for r in rows if r.get('id') == focus_order_id]
        if mine_only:
            rows = [r for r in rows if r.get('include_for_mine')]
    else:
        if mine_only:
            rows = [r for r in rows if r.get('include_for_mine')]
        if unread_only:
            rows = [r for r in rows if r.get('unread_count', 0) > 0]
        if due_today_only:
            rows = [r for r in rows if r.get('due_today')]
        if overdue_only:
            rows = [r for r in rows if r.get('is_overdue')]
        if dday3_only:
            rows = [r for r in rows if r.get('construction_d3')]
        if pending_only:
            rows = [r for r in rows if int(r.get('pending_count') or 0) > 0]
        if assignee_filter:
            rows = [r for r in rows if assignee_filter in (r.get('assignee_text') or '').lower()]
        if q:
            rows = [r for r in rows if q in (r.get('search_hay') or '')]

        if production_tab:
            rows = [r for r in rows if r.get('in_production_tab')]
        elif status_filter == HANDOVER_WAIT_STATUS:
            rows = [r for r in rows if r.get('in_queue', True) and r.get('handover_badge') == 'waiting']
        elif status_filter:
            def _match_status(row: dict[str, Any]) -> bool:
                """타일 숫자와 같은 판정(_workbench_bucket)으로 거른다 — 칸을 누르면 그 숫자만큼 나온다."""
                return (row.get('bucket') or _workbench_bucket(row)) == status_filter
            rows = [r for r in rows if _match_status(r)]
    return rows


def _sort_workbench_rows(rows: list[dict[str, Any]], sort_by: str, production_tab: bool) -> None:
    """목록 줄을 제자리에서 정렬한다(기본 정렬 · ?sort= · 내 차례 핀 · 생산 중 칸 정렬)."""
    rows.sort(key=lambda r: (
        0 if r.get('post_drawing_receipt') else 1,
        0 if r.get('order_change_pending') else 1,
        0 if r.get('my_todo') else 1,
        0 if r.get('is_overdue') else 1,
        -int(r.get('id') or 0),
    ))

    if sort_by:
        # sort_by 는 아래 my_todo 핀 게이트의 판정 소스라 원본 유지 — 접두사 제거본은 sort_key.
        reverse = sort_by.startswith('-')
        sort_key = sort_by[1:] if reverse else sort_by
        if sort_key == 'sla':
            # 표시 뱃지(sla_level)와 같은 축으로 정렬하고, 동급은 시공일 임박순으로 가른다.
            sla_rank = {'지연': 0, '임박': 1, '정상': 2}
            rows.sort(key=lambda r: (sla_rank.get(r.get('sla_level'), 9), r.get('construction_days') if r.get('construction_days') is not None else 9999, -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'status':
            # PENDING 은 표시상 대기중/작업중으로 갈리지만 drawing_status 원본은 PENDING —
            # 맵에 없으면 99로 밀려 정렬이 무의미해지므로 IN_PROGRESS 와 동급으로 둔다.
            status_order = {'RETURNED': 1, 'TRANSFERRED': 2, 'IN_PROGRESS': 3, 'PENDING': 3, 'WAITING': 4, 'CONFIRMED': 5}
            rows.sort(key=lambda r: (status_order.get(r.get('drawing_status'), 99), -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'updated_at':
            rows.sort(key=lambda r: r.get('latest_event_at') or '', reverse=not reverse)
        elif sort_key == 'unread':
            rows.sort(key=lambda r: (-int(r.get('unread_count') or 0), -int(r.get('id') or 0)), reverse=reverse)
        elif sort_key == 'id':
            rows.sort(key=lambda r: int(r.get('id') or 0), reverse=reverse)
        elif sort_key == 'schedule':
            # 시공일 임박순: 시공 D-day 오름차순(임박·지연 먼저), 미정은 맨 뒤.
            rows.sort(
                key=lambda r: (0, r['construction_days']) if r.get('construction_days') is not None else (1, 0),
                reverse=reverse,
            )

    # 모바일 기본 목록(무한스크롤) 전용 핀: '내 차례'를 앞으로(안정 정렬로 그룹 보존).
    # 생산 전 확정 대기 주문은 그보다 앞이다(주문 5625 — 운영에서 4쪽·8쪽 뒤에 묻혔다).
    # 명시 정렬(?sort=)이 있으면 사용자가 고른 순서를 덮지 않도록 생략한다.
    if not sort_by:
        rows.sort(key=lambda r: (
            0 if r.get('post_drawing_receipt') else 1,
            0 if r.get('my_todo') else 1,
        ))
    if production_tab and not sort_by:
        # ① 열린 요청(요청 시각 오래된 것 먼저) ② 고치는 도면이 있는 주문 ③ 나머지 시공일 빠른 순(없음은 맨 뒤) — sort= 가 이긴다.
        rows.sort(key=production_sort_key)
