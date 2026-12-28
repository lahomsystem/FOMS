"""작업실 목록의 상태 배지: 어느 칸에 드는지 · 무슨 글로 보일지 · 얼마나 급한지."""

from typing import Any, Mapping

from foms.services.erp_display import _drawing_status_label


def drawing_next_action_tone(drawing_status: str, has_assignee: bool) -> str:
    """다음 액션 턴 주체 톤(목록 셀 강조용).

    Args:
        drawing_status: 도면 상태 코드.
        has_assignee: 도면 담당자 지정 여부.

    Returns:
        ``'assign'``(담당 미지정) / ``'mine'``(도면팀 차례) / ``'other'``(상대 차례).
    """
    if not has_assignee:
        return 'assign'
    return 'mine' if (drawing_status or 'PENDING').upper() in ('PENDING', 'RETURNED') else 'other'


_WORKBENCH_BUCKET_LABELS = {'WAITING': '대기중', 'IN_PROGRESS': '작업중'}


def drawing_wizard_has_saved_work(sd: Mapping[str, Any]) -> bool:
    """도면 마법사에 저장된 작업이 있는가(담당 지정 없이 그리기만 시작한 주문 판별).

    Args:
        sd: 주문 structured_data.

    Returns:
        ``drawing_wizard.pending``(전달 대기 시트)이 비어 있지 않거나, ``drawing_wizard.sheets``
        중 객체(``objects``)가 하나라도 있는 시트가 있으면 ``True``. 빈 캔버스만 저장된 경우는
        작업으로 보지 않는다.
    """
    wizard = sd.get('drawing_wizard') if isinstance(sd, Mapping) else None
    if not isinstance(wizard, Mapping):
        return False
    if wizard.get('pending'):
        return True
    sheets = wizard.get('sheets')
    if not isinstance(sheets, list):
        return False
    return any(isinstance(sheet, Mapping) and sheet.get('objects') for sheet in sheets)


def workbench_bucket(row: Mapping[str, Any]) -> str:
    """작업실 행의 파이프라인 칸 — 타일 숫자·상태 필터·행 상태 라벨이 함께 쓰는 단일 판정.

    - ``RETURNED``(수정요청) / ``TRANSFERRED``(확정대기) / ``CONFIRMED``(누적 완료)는 그대로.
    - ``PENDING``·옛 자료의 ``IN_PROGRESS`` 는 도면 담당 지정 **또는** 마법사 저장 작업이 있으면
      ``IN_PROGRESS``(작업중), 둘 다 없으면 ``WAITING``(대기중).
    - 그 밖의 모르는 상태값은 ``WAITING`` — 열린 큐 네 칸의 합이 항상 '전체'와 같게 한다.

    Args:
        row: ``drawing_status``·``no_assignee``·``has_saved_work`` 를 가진 행 dict.

    Returns:
        ``WAITING`` / ``IN_PROGRESS`` / ``RETURNED`` / ``TRANSFERRED`` / ``CONFIRMED`` 중 하나.
    """
    status = str(row.get('drawing_status') or '').strip().upper()
    if status in ('RETURNED', 'TRANSFERRED', 'CONFIRMED'):
        return status
    if status in ('PENDING', 'IN_PROGRESS') and (
        not row.get('no_assignee') or row.get('has_saved_work')
    ):
        return 'IN_PROGRESS'
    return 'WAITING'


def drawing_row_status_label(bucket: str, drawing_status: str) -> str:
    """목록 행 상태 라벨: 파이프라인 칸(``workbench_bucket``)과 같은 말을 한다.

    ``_drawing_status_label`` 은 상세 화면과 퀘스트도 쓰므로 그대로 두고,
    작업실 목록 줄에서만 다르게 적는다.

    Args:
        bucket: ``workbench_bucket`` 결과.
        drawing_status: 도면 상태 코드(열린 두 칸 밖의 라벨 폴백용).

    Returns:
        표시용 상태 라벨.
    """
    if bucket in _WORKBENCH_BUCKET_LABELS:
        return _WORKBENCH_BUCKET_LABELS[bucket]
    return _drawing_status_label(drawing_status)


def drawing_row_sla_level(construction_days: Any, drawing_status: str) -> str:
    """작업실 목록의 지연 표시: 시공일이 가까운데 아직 전달하지 않았는지 본다.

    단계에 들어온 지 48시간 기준(``_erp_alerts.drawing_overdue``)은 도면 지연 신호로
    쓸모가 없어 목록 줄에서만 시공일 기준으로 바꾼다(다른 화면의 알림은 그대로).

    Args:
        construction_days: 시공일까지 영업일수(경과 시 음수, 미정이면 None).
        drawing_status: 도면 상태 코드.

    Returns:
        ``'지연'`` / ``'임박'`` / ``'정상'``.
    """
    if construction_days is None:
        return '정상'
    # 옛 자료의 'IN_PROGRESS' 도 아직 전달하지 않은 것이라 함께 본다.
    if (drawing_status or '').upper() not in ('PENDING', 'RETURNED', 'IN_PROGRESS'):
        return '정상'
    if construction_days < 0:
        return '지연'
    if construction_days <= 3:
        return '임박'
    return '정상'


def construction_badge_level(construction_days: Any) -> str:
    """시공일 뱃지 색상 레벨(임박도 3단 + 무일정).

    지연 표시(``drawing_row_sla_level``)와 달리 도면 상태를 보지 않는 일정만의 표시다
    (전달 완료분도 시공일이 코앞이면 시각적으로 구분돼야 한다).

    Args:
        construction_days: 시공일까지 영업일수(경과 시 음수, 미정이면 None).

    Returns:
        ``'none'``(미정) / ``'danger'``(D-2 이내·경과) / ``'warn'``(D-4 이내) / ``'info'``.
    """
    if construction_days is None:
        return 'none'
    if construction_days <= 2:
        return 'danger'
    if construction_days <= 4:
        return 'warn'
    return 'info'
