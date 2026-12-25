"""screen_flags.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from foms.areas.production_base.service import floor_alarm, materials, pen_record
from foms.areas.production_base.service.defect_board import extra_on as defect_extra_on
from foms.areas.production_base.service.lang import enabled as lang_on


def production_template_flags() -> dict[str, bool]:
    """생산 화면 스위치 템플릿 플래그(쿼리 0 — 환경 변수만 읽는다).

    Returns:
        ``{"flag_floor_alarm": bool, "flag_pen_record": bool, "flag_defect_extra": bool, "flag_production_lang": bool,
        "flag_production_materials": bool}``.
    """
    return {"flag_floor_alarm": floor_alarm.enabled(), "flag_pen_record": pen_record.enabled(), "flag_defect_extra": defect_extra_on(),
            "flag_production_lang": lang_on(), "flag_production_materials": materials.enabled()}
