"""생산 화면 영어 보기 — 생산 API 안내 · 거절 글을 누른 계정 언어로(설계서 docs/specs/2026-12-03-production-english_SPEC.md §4-3).

- 영어 계정(스위치 켬 · 태블릿 · PC)이 누르면 공정 · 보류 · 불량 · 제작 API 의 ``error`` · ``message`` 가 문장째 영어. 한글 계정 ·
  스위치 꺼짐 요청은 한글 그대로(응답 바이트를 다시 쓰지 않는다).
- 다 만든 문장 꼴 맞추기(reply_text): 자리 값 숫자 · 표 낱말 · ' · ' 목록 조각, 사람이 적은 보류 사유는 그대로.
- 뜻밖에 실패하면 공통 실패 답(``foms.platform.http``)이 나가는데, 생산 주소에서는 그 글도 생산 화면 말투 · 누른 계정 언어다.
되돌리면 실패: 영어 계정 답이 한글 · 한글 계정 답이 영어 · 사유가 영어로. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest
from flask import jsonify

from db import db_session
from foms.services.production import lang
from foms.services.production.lang_reply import reply_text
from models import User
from tests.domains.test_production_flow_read import _order, cohort  # noqa: F401
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_part_claim_seed import login, make_user
from tests.support.production_roles import label


def _set_lang(user, value) -> None:
    row = db_session.get(User, user.id)
    row.production_lang = value
    db_session.commit()


def _post(client, who, url, body, cookies=TABLET):
    login(client, who)
    set_cookies(client, cookies)
    return client.post(url, json=body)


def test_api_refusals_follow_the_pressing_account_language(client, cohort, monkeypatch):  # noqa: F811
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead = make_user("박반장", lead=True)
    drawn = _order("가람", 2)
    url = f"/api/orders/{drawn.id}/production/steps"
    ko = _post(client, lead, url, {"key": "zzz", "done": True})
    assert ko.status_code == 400 and ko.get_json()["error"] == "key 또는 done 값이 올바르지 않아요."
    ko_gate = _post(client, lead, url, {"key": "cut", "done": True}).get_json()
    assert ko_gate["error"] == "도면이 있는 주문은 [도면으로 보기]에서 완료해 주세요."
    _set_lang(lead, "en")
    en = _post(client, lead, url, {"key": "zzz", "done": True})
    assert en.status_code == 400 and en.get_json() == {**ko.get_json(), "error": "The key or done value is not valid."}
    assert _post(client, lead, url, {"key": "cut", "done": True}).get_json()["error"] == \
        "For orders with drawings, mark done in [View drawings]."
    pc = _post(client, lead, url, {"key": "zzz", "done": True}, cookies=PC)
    assert pc.get_json()["error"] == "The key or done value is not valid."  # PC 꼴도 누른 계정 언어(답 257 — PC 조각)
    # 도면 판 파트 API 도 같은 길(한 길 — 응답이 누른 계정 언어, 화면 글 바꾸기는 영어 글을 그대로 둔다)
    board = _post(client, lead, "/api/production/part-marks", {})
    assert board.status_code == 400 and board.get_json()["error"] == "The order number is not valid."
    monkeypatch.setenv(lang.SWITCH_ENV, "off")
    assert _post(client, lead, url, {"key": "zzz", "done": True}).get_json()["error"] == "key 또는 done 값이 올바르지 않아요."
    assert _post(client, lead, "/api/production/part-marks", {}).get_json()["error"] == "주문 번호가 올바르지 않아요."


def _raises(**_):
    raise ValueError("SELECT secret")


def _answers_raw(**_):
    return jsonify({"success": False, "error": "SELECT secret"}), 500


@pytest.mark.parametrize("broken", [_raises, _answers_raw], ids=["그냥 터짐", "잡아서 답함"])
@pytest.mark.parametrize("url", ["/api/orders/1/production/steps", "/api/production/part-marks", "/api/production/materials"])
@pytest.mark.parametrize("value, words", [("ko", "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."), ("en", "Could not save. Tap again in a moment.")])
def test_an_unexpected_failure_speaks_like_the_factory_screens(
        app, client, cohort, monkeypatch, broken, url, value, words):  # noqa: F811
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    monkeypatch.setitem(app.view_functions, app.url_map.bind("localhost").match(url, method="POST")[0], broken)
    lead = make_user("박반장", lead=True)
    _set_lang(lead, value)
    answer = _post(client, lead, url, {})
    assert answer.status_code == 500 and "secret" not in answer.get_data(as_text=True)
    assert (answer.get_json()["error"], answer.get_json()["message"]) == (words, words)


def test_finished_sentences_match_by_shape_and_keep_human_words():
    assert reply_text("보류 중인 주문이에요. (사유: 자재 기다림)", "en") == "This order is on hold. (Reason: 자재 기다림)"
    assert reply_text(f"미완료가 있어요 — {label('cut')} 3장 · {label('edge')} 1장", "en") == "Not finished yet — Cutting 3 drawings · Edging 1 drawing"
    assert reply_text("도면 2장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요.", "en").startswith("Drawings not done: 2.")
    assert reply_text("보류 중인 주문이에요. (사유: 자재 기다림)", "ko") == "보류 중인 주문이에요. (사유: 자재 기다림)"
    assert reply_text("서버가 처음 보는 글", "en") == "서버가 처음 보는 글"  # 맞는 꼴이 없으면 한글 그대로
