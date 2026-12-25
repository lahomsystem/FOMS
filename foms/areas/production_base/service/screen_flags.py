"""생산 화면 틀이 읽는 기능 스위치를 한 사전에 모은다."""

from __future__ import annotations

from foms.areas.production_base.service import floor_alarm, materials, pen_record
from foms.areas.production_base.service.defect_board import extra_on as defect_extra_on
from foms.areas.production_base.service.lang import enabled as lang_on


def production_template_flags() -> dict[str, bool]:
    """현장 알람 · 펜 기록 · 불량 알리기 · 언어 · 자재 입력을 켰는지. 환경 변수만 보고 쿼리하지 않는다."""
    return {"flag_floor_alarm": floor_alarm.enabled(), "flag_pen_record": pen_record.enabled(), "flag_defect_extra": defect_extra_on(),
            "flag_production_lang": lang_on(), "flag_production_materials": materials.enabled()}
