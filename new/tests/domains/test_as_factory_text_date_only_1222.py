"""생산 첫 화면 AS 사유 — 돈 글을 뺀 뒤 날짜만 남으면 사유로 보이지 않는다(#6640 '12/18', 사장님 2026-12-22 "날짜만 남으면 안 보이기")."""
from __future__ import annotations

import pytest

from foms.services.orders.as_content_text import as_factory_text


def _sd(*memos: str, reception: str = "") -> dict:
    log = [{"type": "memo", "text": m, "ts": f"2026-12-1{i}T10:00:00"} for i, m in enumerate(memos)]
    return {"shipment": {"as_log": log, "as_content": reception}}


@pytest.mark.parametrize("memo", [
    "12/18<br>50,000원 입금", "12/18, 입금 완료", "12/18 / 입금 완료", "2026-12-18, 5만원", "12월 18일, 비용 5만원", "12/18(금), 결제함",
])
def test_date_only_leftover_is_not_a_reason(memo):
    assert as_factory_text(_sd(memo)) == ""


def test_date_only_newest_memo_falls_back_to_older_real_memo():
    assert as_factory_text(_sd("문짝 교체", "12/18, 입금 완료")) == "문짝 교체"


@pytest.mark.parametrize("memo,want", [
    ("12/18 문짝 교체, 5만원 입금", "12/18 문짝 교체"),   # 날짜가 붙은 진짜 사유는 그대로, 날짜가 '12, 18'로 깨지지 않는다
    ("800*2000, 입금 완료", "800*2000"),                    # 치수는 날짜가 아니다
    ("12/18<br>경첩 2개", "12/18\n경첩 2개"),
])
def test_real_reason_stays(memo, want):
    assert as_factory_text(_sd(memo)) == want


def test_date_only_reception_uses_memo():
    assert as_factory_text(_sd("서랍 레일 교체", reception="12/18")) == "서랍 레일 교체"


@pytest.mark.parametrize("text,want", [
    # 돈 글만 떼고 고장 · 할 일 글은 남긴다(접수 · 메모 같은 규칙) — 토막째 버리면 진짜 사유까지 사라졌다
    ("문짝 처짐 유상 5만원", "문짝 처짐"),
    ("문짝 처짐(유상 50,000원)", "문짝 처짐"),
    ("문짝 처짐, 유상 AS비용 50,000원 입금 완료", "문짝 처짐"),
    ("유상 5만원 결제 후 방문, 레일 교체", "레일 교체"),
    ("문짝 2개 교체비용 무상", "문짝 2개 교체"),
    ("선반1개 추가(유상2만원/입금완료)", "선반1개 추가"),
    ("2. 이동선반 추가 (화이트/유상5만원)", "2. 이동선반 추가 (화이트)"),
    ("오픈장 사이즈 사진참조(ep마감 요청 재마감비용 20만원)", "오픈장 사이즈 사진참조(ep마감 요청 재마감)"),
    ("코너장 뒤판 뜯어짐 유상 5만원", "코너장 뒤판 뜯어짐"), ("실리콘 작업 유상 5만원", "실리콘 작업"), ("벽 구멍 메우기 출장비 3만원", "벽 구멍 메우기"),
    # '원' 없이 '만'으로 끝나거나 '천'이 붙은 금액(운영 #6214 · #6408)
    ("우측 서랍 교체 (유상5만)", "우측 서랍 교체"), ("싱크대 도어 교체 2ea (5만)", "싱크대 도어 교체 2ea"),
    ("레일 교체 5만5천원", "레일 교체"), ("레일 교체 5만 5천 원", "레일 교체"), ("레일 교체 5천원", "레일 교체"),
    # '원' 없는 숫자는 치수라 남긴다(운영 #5507 · #3884)
    ("- 목찬넬 950,820", "- 목찬넬 950,820"), ("거울도어 와이드 495,179 기준으로 재제작", "거울도어 와이드 495,179 기준으로 재제작"),
    # 돈 글만 있으면 남는 것이 없다
    ("잔금 50,000 받기", ""), ("₩50,000 유상", ""), ("유상 청구 예정", ""), ("출장비 안내함", ""), ("추가결재 6만원", ""),
    ("은행 352-1234-5678 계좌 가상이름 입금", ""),   # 계좌번호 · 이름 조각이 새지 않는다
    # 돈 글이 아닌 것은 한 글자도 안 바뀐다(음성 대조군)
    ("서랍 2 원상복구", "서랍 2 원상복구"), ("무상 문짝 교체", "무상 문짝 교체"), ("선반 2 원판으로 교체. 확인 완료", "선반 2 원판으로 교체. 확인 완료"),
])
def test_money_words_go_but_reason_stays(text, want):
    assert as_factory_text(_sd(text)) == want
    assert as_factory_text(_sd(reception=text)) == want
