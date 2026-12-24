"""생산 화면 스위치의 템플릿 플래그 — ``inject_foms_flags`` 가 한 줄로 펼쳐 싣는다.

``foms/services/context_processors.py`` 는 500줄 래칫에 닿아 있어 스위치가 늘 때마다 줄을 더할 수 없다. 생산 화면 스위치의
템플릿 플래그는 여기 한 곳에 모은다. 값은 각 모듈의 ``enabled()`` 를 그대로 옮긴다(스위치를 읽는 곳은 그 모듈 하나).

* ``flag_floor_alarm`` — 생산 현장 알람(:func:`foms.services.production.floor_alarm.enabled`). 거짓이면 알람 조각은 아무것도 안 그린다.
* ``flag_pen_record`` — 생산 도면 펜 기록(:func:`foms.services.production.pen_record.enabled`, 설계서 2026-11-28 §9-5 약속 6).
  거짓이면 펜 기록의 새 마크업이 0 이다.
* ``flag_defect_extra`` — 생산 불량 알리기 창(:func:`foms.services.production.defect_board.extra_on`, 설계서 2026-12-01 불량 모아 보기
  §2-2 · §11 약속 6). 거짓이면 [불량 알리기]는 지금 사유 칩 두 번이고 창 조각 · CSS · JS 가 0 이다.
* ``flag_production_lang`` — 생산 화면 영어 보기(:func:`foms.services.production.lang.enabled`, 설계서 2026-12-03 §4-6). 거짓이면 관리자
  계정 화면의 '생산 화면 언어' 고르기가 없다(생산 화면 [한 | EN] 단추는 라우트가 묶은 ``prod_lang_toggle()`` 이 따로 본다).
* ``flag_production_materials`` — 도면별 자재 입력(:func:`foms.services.production.materials.enabled`, 설계서 2026-12-17 §9). 거짓이면
  자재 칸 · 입력 창 · 자재 목록 단추가 0 이고 API 는 404 다.
"""

from __future__ import annotations

from foms.services.production import floor_alarm, materials, pen_record
from foms.services.production.lang import enabled as lang_on
from foms.services.production.defect_board import extra_on as defect_extra_on


def production_template_flags() -> dict[str, bool]:
    """생산 화면 스위치 템플릿 플래그(쿼리 0 — 환경 변수만 읽는다).

    Returns:
        ``{"flag_floor_alarm": bool, "flag_pen_record": bool, "flag_defect_extra": bool, "flag_production_lang": bool,
        "flag_production_materials": bool}``.
    """
    return {"flag_floor_alarm": floor_alarm.enabled(), "flag_pen_record": pen_record.enabled(), "flag_defect_extra": defect_extra_on(),
            "flag_production_lang": lang_on(), "flag_production_materials": materials.enabled()}


__all__ = ["production_template_flags"]
