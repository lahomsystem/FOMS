"""주문 상태의 이름과 묶음."""

# Order status constants (Blueprint V3 기준: A→B→C→D→E→F→G→H)
STATUS = {
    # 메인 프로세스 단계
    'RECEIVED': '접수',           # A. 주문접수
    'MEASURE': '실측',            # C. 실측 (영업 방문 또는 고객 셀프)
    'DRAWING': '도면',            # D. 도면 작성
    'CONFIRM': '고객컨펌',        # E. 고객 컨펌
    'PRODUCTION': '생산',         # F. 생산
    'CONSTRUCTION': '시공',       # G. 시공
    'CS': 'CS',                   # H. CS 접수 및 처리 (신규)
    'COMPLETED': '완료',          # 최종 완료

    # AS 서브프로세스
    'AS': 'AS처리',              # CS 단계에서 AS 필요 시

    # 레거시 호환 (기존 시스템)
    'MEASURED': '실측완료',
    'REGIONAL_MEASURED': '지방실측',
    'SCHEDULED': '설치예정',
    'SHIPPED_PENDING': '상차예정',
    'AS_RECEIVED': 'AS접수',
    'AS_COMPLETED': 'AS완료',
    'ON_HOLD': '보류',
    'DELETED': '삭제됨'
}

# 자가실측 · 지방 대시보드에서 고를 수 있는 상태. 접수부터 CS 까지의 단계는 주문서에서만 바꾸므로 여기에 없다.
LOGISTICS_BOARD_STATUS = {
    'MEASURED': '실측완료',
    'REGIONAL_MEASURED': '지방실측',
    'SCHEDULED': '설치예정',
    'SHIPPED_PENDING': '상차예정',
    'COMPLETED': '완료',
    'AS_RECEIVED': 'AS접수',
    'AS_COMPLETED': 'AS완료',
    'AS': 'AS처리',
    'ON_HOLD': '보류',
    'DELETED': '삭제됨',
}
LOGISTICS_BOARD_CODES = frozenset(LOGISTICS_BOARD_STATUS)

# 자가실측 대시보드에서 고를 수 있는 상태. 완료는 완료 단추로만 한다.
SELF_BOARD_STATUS = {
    'MEASURED': '실측완료',
    'SCHEDULED': '설치예정',
    'ON_HOLD': '보류',
}

# 수도권 대시보드에서 고를 수 있는 상태. 단계는 주문서에서만 바꾸므로 중간 상태만 있다.
METRO_BOARD_STATUS = {
    'MEASURED': '실측완료',
    'SCHEDULED': '설치예정',
    'SHIPPED_PENDING': '상차예정',
    'ON_HOLD': '보류',
}

# 출고 중간 상태. order.status 만 바꾸고 workflow.stage 는 그대로 둔다.
LOGISTICS_STATUS_PRESERVE_WORKFLOW_STAGE = frozenset(
    {
        'MEASURED',
        'REGIONAL_MEASURED',
        'SCHEDULED',
        'SHIPPED_PENDING',
        'ON_HOLD',
    }
)

# AS 상태. order.status 만 바꾸고 workflow.stage 는 그대로 둔다. AS 가 끝나도 단계는 되돌아가지 않으므로, 단계까지
# AS 로 덮으면 그 주문이 도면 · 생산 · 시공 목록에서 영영 빠진다. LOGISTICS_STATUS_PRESERVE_WORKFLOW_STAGE 는 다른
# 데서도 쓰므로 거기에 더하지 않고 따로 둔다.
AS_OVERLAY_PRESERVE_WORKFLOW_STAGE = frozenset({'AS_RECEIVED', 'AS_COMPLETED', 'AS'})

# 상태를 바꾸는 길 셋(한 건 · 여러 건 · 칸 하나 고치기)에서 단계를 그대로 두는 상태 전부: 출고 넷 · 보류 · AS 셋.
# 단계 칸에 쓰면 생산 · 도면 작업실 · 단계 칩에서 주문이 빠진다. 삭제됨(DELETED)은 휴지통에서 다룬다.
STATUS_WRITE_PRESERVE_WORKFLOW_STAGE = LOGISTICS_STATUS_PRESERVE_WORKFLOW_STAGE | AS_OVERLAY_PRESERVE_WORKFLOW_STAGE


def is_logistics_board_status(code: object) -> bool:
    """물류 보드 상태 코드 여부."""
    return str(code or '').strip() in LOGISTICS_BOARD_CODES


def should_sync_workflow_stage_on_status(code: object) -> bool:
    """field_update status 변경 시 workflow.stage 동기화 여부(주문 목록 상태 쓰기 길과 같은 집합)."""
    text = str(code or '').strip()
    if not text:
        return False
    return text not in STATUS_WRITE_PRESERVE_WORKFLOW_STAGE


# 수납장 상태 매핑
CABINET_STATUS = {
    'RECEIVED': '접수',
    'IN_PRODUCTION': '제작중',
    'SHIPPED': '발송'
}

# 일괄 작업용 상태 목록 (삭제 제외)
BULK_ACTION_STATUS = {k: v for k, v in STATUS.items() if k != 'DELETED'}
