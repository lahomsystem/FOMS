"""도면팀이 [수정 시작]만 누른 장의 카드 빨간 표 — "도면 수정 중"(사장님 2026-12-02 답 194, 글자 그대로 "\"도면 수정 중\"으로 (Recommended)").

새 도면이 오기 전까지는 "도면 수정 중", 새 도면이 오면 "도면 바뀜". 영업 수정 요청만 들어온 장이 이미 "도면 수정 중"인 규칙(UI 평가 G12)과
한 벌이다 — 두 줄이 섞여도 새 도면이 아직이면 "도면 수정 중". 표가 붙는 장(그 장에만 — 답 99)은 그대로.

진짜 API(도면팀 [수정 시작] · 수정본 전달)로 만든 주문을 생산 판 읽기 모델로 본다. 되돌리면 실패: [수정 시작] 뒤 그 장이 '도면 바뀜' ·
새 도면이 온 뒤에도 '도면 수정 중' · 다른 장에 표. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from foms.services.orders.drawing_fix_marks import FIX_STARTED_EVENT
from foms.services.production import change_tag as ct
from foms.services.production.change_tag import REVISION_REQUEST_LABEL, change_tag
from foms.services.production_change_alerts import DRAWING_FIX_LINE_LABELS
from tests.domains.test_production_changed_sheet_tag_1201 import _on_board, _tags
from tests.support import production_words_factory as factory_words, production_words_work as work_words
from tests.support.drawing_fix_transfer_seed import key, login, make_order, quiet, send, team  # noqa: F401  quiet · team = 준비물

REVISING, CHANGED, NONE = work_words.REVISING_TAG, factory_words.DRAWING_CHANGED, (False, "")


def test_fix_start_reads_revising_until_the_new_drawing_comes(client, quiet, team):
    oid = make_order(3, assignees=(team.drawer.id,))
    _on_board(oid)
    login(client, team.drawer)
    started = client.post(f"/api/orders/{oid}/drawing/fix/start", json={"targets": [{"key": key(oid, "s1")}]})
    assert started.status_code == 200, started.get_json()
    assert _tags(oid, "cut") == {1: NONE, 2: (True, REVISING), 3: NONE}  # 옛: 2: (True, '도면 바뀜') — 새 도면이 온 줄 알았다
    assert _tags(oid, "edge") == {1: NONE, 2: (True, REVISING), 3: NONE}  # 어느 파트 판이든 같다
    assert send(client, "drawing", oid, "s1").status_code == 200  # 새 도면이 옴
    assert _tags(oid, "cut") == {1: NONE, 2: (True, CHANGED), 3: NONE}


def test_one_rule_with_the_sales_request():
    fix = {"kind": "drawing", "label": DRAWING_FIX_LINE_LABELS[FIX_STARTED_EVENT]}
    request = {"kind": "drawing", "label": REVISION_REQUEST_LABEL}
    resend = {"kind": "drawing", "label": "도면 재전달"}
    assert getattr(ct, "FIX_STARTED_LABEL", None) == DRAWING_FIX_LINE_LABELS[FIX_STARTED_EVENT] == REVISING  # '바뀐 것' 줄 글과 같은 값
    assert change_tag([fix]) == change_tag([fix, fix]) == REVISING
    assert change_tag([request, fix]) == change_tag([fix, request]) == REVISING  # 영업 요청 → 도면팀 [수정 시작]
    assert change_tag([resend, fix]) == change_tag([resend, request, fix]) == CHANGED  # 대조: 새 도면이 오면 '도면 바뀜'
