"""실측 현황의 옛 주소마다 새로 부를 함수."""

from foms.areas.measure.routes import api, page, visit

NEW_VIEWS = {**api.NEW_VIEWS, **page.NEW_VIEWS, **visit.NEW_VIEWS}
