"""옛 부품 표시 · 펜 · 도면 요청 주소에 새 함수를 단다. 어느 쪽이 답할지는 구역 스위치가 정한다."""

from foms.areas.production_marks.routes import (
    drawing_notes,
    drawing_request,
    inspect_photos,
    part_history,
    part_marks,
    part_marks_read,
    part_sheet,
    pen_log,
    pen_rec,
)

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    **drawing_notes.NEW_VIEWS,
    **drawing_request.NEW_VIEWS,
    **inspect_photos.NEW_VIEWS,
    **part_history.NEW_VIEWS,
    **part_marks.NEW_VIEWS,
    **part_marks_read.NEW_VIEWS,
    **part_sheet.NEW_VIEWS,
    **pen_log.NEW_VIEWS,
    **pen_rec.NEW_VIEWS,
}
