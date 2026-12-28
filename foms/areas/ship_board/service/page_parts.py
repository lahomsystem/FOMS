"""출고 일정판의 작은 판단(날짜 묶음 · 쉬는 사람 이름)."""

import datetime

from foms.services.feature_flags import (
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_mobile_width_surfaces,
)


def ship_phone_v2_on(current_user, *, pc_table_only: bool) -> bool:
    """폰 출고 새 화면(하루 출고표)을 그릴 요청인가.

    모바일 셸 · 폰 폭 표면일 때만. 폰 [저장]이 표만 받는 요청(``pc_table_only``, 주소의 ``ship_pc_table=1``)은 새 화면을 그리지 않는다
    (그림 · 검색 결과가 PC 표와 같게).
    """
    if pc_table_only:
        return False
    uid = getattr(current_user, 'id', None) if current_user else None
    return (is_mobile_v2_shell(resolve_shell_variant_cached(uid)) and wants_mobile_width_surfaces())


def panel_off_names(worker_settings: list, panel_dates: list) -> dict:
    """왼쪽 '날짜별 시공' 줄에 붙일 받은 휴무 이름 ``{날짜: [이름, ...]}``."""
    wanted = {str(item.get('date')) for item in panel_dates or [] if isinstance(item, dict)}
    out: dict = {}
    for worker in worker_settings or []:
        for day in worker.get('off_dates') or []:
            if str(day) in wanted and worker.get('name'):
                out.setdefault(str(day), []).append(worker['name'])
    return out


def date_span(start: str, end: str) -> list[str]:
    """'YYYY-MM-DD' 두 날짜 사이(양 끝 포함) 날짜 목록. 형식이 틀리면 빈 목록."""
    try:
        d0 = datetime.date.fromisoformat(start)
        d1 = datetime.date.fromisoformat(end)
    except (TypeError, ValueError):
        return []
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]


def elsewhere_text(entries: list | None) -> str:
    """묶음 머리 "1건은 ○○ 묶음에" — 하루치 출고표 묶음의 ``elsewhere`` 자료를 글로."""
    parts = []
    for e in entries or []:
        where = e.get('name') or ('별도 시공' if e.get('separate') else '시공자 없음')
        parts.append(f"{e.get('count', 0)}건은 {where} 묶음에")
    return ' · '.join(parts)
