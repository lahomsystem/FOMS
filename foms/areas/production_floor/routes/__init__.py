"""생산 현장(첫 화면 · 작업 시트 · 작은 그림 · 알람 · 언어)의 주소를 한곳에 모은다."""

from foms.areas.production_floor.routes import alarms, home, lang, part_thumb, sheet

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    **home.NEW_VIEWS,
    **sheet.NEW_VIEWS,
    **part_thumb.NEW_VIEWS,
    **alarms.NEW_VIEWS,
    **lang.NEW_VIEWS,
}
