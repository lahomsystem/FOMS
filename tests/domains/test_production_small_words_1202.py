"""작은 글 맞추기 — 해요체 · '제작' 낱말 · 실제 단추 이름(사장님 2026-12-02 답 212, 글자 그대로 "모두 맞추기 (Recommended)").

선택지 설명: "해요체와 '제작' 낱말로 맞추고, '도면 화면'은 실제 단추 이름으로 바꿉니다."

* 남이 시작한 장의 [시작 취소] 창 제목 "이시영 작업 시작을 취소할까요?" → 단추 글과 같은 말 "이시영 재단 시작을 취소할까요?"
  (``foms-production-parts-modal.js`` — 판에 누를 단추가 없는 계획이라 창 글 계획만 본다).
* 주문 기록 제목 "생산 시작" · "생산 완료" · "생산 보류 변경"(+ 대상 칸 "생산 완료") → "제작 …"(본문은 이미 "제작을 시작했습니다").
* 영업 수정 요청 글 "…전송되었습니다" · "…취소되었습니다" · "수정요청 내용을 고쳤습니다" → 접수 글("접수됐어요")과 같은 해요체.
* 거절 글 "도면이 있는 주문은 도면 화면에서 완료해 주세요." → 실제 단추 이름 "[도면으로 보기]에서"(태블릿 날짜 장 제목 옆 단추).

그대로 둔 것(대조군): 고객 컨펌 기록 본문 "고객 컨펌을 완료해 생산 단계로 넘겼습니다"('생산'은 단계 이름 · 주문 기록 본문은 모두
"…했습니다" 꼴) · 수정 요청 접수 알림 "…접수됐어요" · "생산 지연"(물음에 없던 글) · 내 장 [시작 취소] 창 "재단 시작을 취소할까요?".

되돌리면 실패: 옛 제목 · 옛 낱말 · 옛 말투가 하나라도 남음. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from db import db_session
from foms.services.order_event_display import (
    generate_change_description,
    translate_event_type_to_korean,
    translate_target_to_korean,
)
from foms.services.production.part_progress import STEP_PER_SHEET_MESSAGE
from models import Notification
from tests.domains.test_drawing_revision_edit import _edit, _login, _order, _request, _user, quiet  # noqa: F401  quiet = 준비물
from tests.domains.test_production_multi_holder_board import CUT_ADMIN, _node, _page, _press, cohort  # noqa: F401  cohort = 준비물
from tests.support import production_words_work as work_words
from tests.support.production_home_render import home_pages, seeded  # noqa: F401  틀을 그린 화면(준비물 — cohort 는 위에서 들인 것을 쓴다)
from tests.support.production_part_claim_seed import make_order, make_user
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]


def test_others_start_cancel_title_uses_the_button_words(client, cohort, tmp_path):
    lee, lead = make_user("이시영", part="cut"), make_user("박반장", lead=True)
    order = make_order(2)
    _press(client, lee, order, 0, "take", "none")
    page = tmp_path / "lead.html"
    page.write_text(_page(client, lead, CUT_ADMIN), encoding="utf-8")
    plan = _node(page, {"steps": [{"do": "plan", "key": order.keys[0], "act": "release"}]})["out"][0]["plan"]
    assert plan["title"] == f"이시영 {label('cut')} 시작을 취소할까요?"  # 옛: "이시영 작업 시작을 취소할까요?"
    assert (plan["run"], plan["line"]) == (work_words.start_cancel("cut"), "담당 이시영 → 미정")  # 단추 글과 같은 말 · 줄은 그대로


def test_order_record_titles_say_jejak():
    assert translate_event_type_to_korean("PRODUCTION_STARTED") == "제작 시작"  # 옛: 생산 시작
    assert translate_event_type_to_korean("PRODUCTION_COMPLETED") == "제작 완료"  # 옛: 생산 완료
    assert translate_event_type_to_korean("PRODUCTION_HOLD_TOGGLED") == "제작 보류 변경"  # 옛: 생산 보류 변경
    assert translate_target_to_korean("production.completed") == "제작 완료"  # 옛: 생산 완료
    # 본문은 그대로(이미 '제작') · 단계 이름 '생산'이 든 컨펌 글 · 물음에 없던 글도 그대로(대조군)
    assert generate_change_description("PRODUCTION_STARTED", "", "", "", {}) == "제작을 시작했습니다"
    assert generate_change_description("CUSTOMER_CONFIRMED", "", "", "", {}) == "고객 컨펌을 완료해 생산 단계로 넘겼습니다"
    assert translate_event_type_to_korean("PRODUCTION_DELAYED") == "생산 지연"


def test_revision_request_words_are_haeyo(client, quiet):
    _login(client, _user("sw_a"))
    oid, keys = _order()
    res = client.post(f"/api/orders/{oid}/request-revision", json={"note": "문짝 폭", "target_drawing_keys": [keys[0]]})
    assert res.status_code == 200 and res.get_json()["message"] == "도면 수정 요청이 전송됐어요."  # 옛: …전송되었습니다.
    assert _edit(client, oid, note="손잡이 무광").status_code == 200
    res = client.post(f"/api/orders/{oid}/cancel-revision-request")
    assert res.status_code == 200 and res.get_json()["message"] == "수정 요청이 취소됐어요. (확정 대기 상태로 복귀)"  # 옛: …취소되었습니다.
    db_session.expire_all()
    texts = [n.message for n in db_session.query(Notification).filter(Notification.order_id == oid).order_by(Notification.id)]
    assert f"주문 #{oid} (고침고객) 도면 수정 요청이 접수됐어요." in texts[0]  # 대조군: 접수 글은 이미 해요체
    assert f"주문 #{oid} (고침고객) 수정요청 내용을 고쳤어요. 메모: 손잡이 무광" in texts[1]  # 옛: …고쳤습니다.
    assert texts[2] == f"주문 #{oid} (고침고객) 도면 수정요청이 취소됐어요."  # 옛: …취소되었습니다.


def test_per_sheet_refusal_names_the_real_button(home_pages):
    assert STEP_PER_SHEET_MESSAGE == "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요."  # 옛: "…도면 화면에서 완료해 주세요."
    assert re.search(r'data-foms-home-partslink href="[^"]+">도면으로 보기<svg', home_pages["ko"]["date"])  # 그 이름의 단추가 있다(그린 화면)
