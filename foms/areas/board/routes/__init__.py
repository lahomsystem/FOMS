"""현황판 구역의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from foms.areas.board.routes import calendar_colors, page, phone_home, sheet

NEW_VIEWS = {**page.NEW_VIEWS, **sheet.NEW_VIEWS, **phone_home.NEW_VIEWS, **calendar_colors.NEW_VIEWS}
