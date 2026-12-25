"""lang_reply.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import json
from typing import Any

from foms.areas.production_base.service.lang import EN
from foms.areas.production_base.service.lang_reply import reply_body
from foms.areas.production_marks.queries.lang_reply import reply_lang


def localize_response(response: Any) -> Any:
    """응답 뒤 고리 — 영어 계정의 JSON 답 글만 바꾼다(그 밖은 그대로 돌려준다)."""
    if response.mimetype != "application/json" or reply_lang() != EN:
        return response
    body = response.get_json(silent=True)
    if reply_body(body, EN):
        response.set_data(json.dumps(body, ensure_ascii=False))
    return response


def register(*blueprints: Any) -> None:
    """Blueprint 마다 응답 뒤 고리를 단다(그 Blueprint 의 라우트 응답에만 걸린다)."""
    for bp in blueprints:
        bp.after_request(localize_response)
