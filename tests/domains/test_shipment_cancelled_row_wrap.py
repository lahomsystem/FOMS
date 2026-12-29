"""출고 PC 표의 '취소' 줄: 긴 글은 칸 안에서 줄을 바꿔 끝까지 보인다."""

from __future__ import annotations

import re


def test_글이_든_칸은_모두_줄을_바꾼다(app) -> None:
    words = {"customer": "손님글", "phone": "010-1111-2222", "orderer": "상사글", "address": "주소글", "manager": "담당글"}
    row = {"id": 1, **words, "products": ["제품글", "둘째제품글"], "workers": ["시공글"], "days": ["시공 12/28 (월)"]}
    with app.test_request_context():
        rows = app.jinja_env.get_template("shipment/partials/search_marks.html").module.cancelled_table_rows([row], True)
    for text in ("손님글", "010-1111-2222", "상사글", "주소글", "담당글", "제품글", "둘째제품글", "시공글"):
        assert re.search(rf'class="text-wrap text-break">(<del>)?{re.escape(text)}<', rows), text
