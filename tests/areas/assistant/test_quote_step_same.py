"""견적 넣기 한 번의 답 · 부른 차례 · 센 수 · 기록이 옛것과 새것에서 같은지 견준다."""

from __future__ import annotations

import dataclasses
import datetime
import logging
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

from db import db_session
from foms.services.wdcalculator import pricing
from models import SystemSetting
from tests.areas.assistant.old_and_new import NEW, OLD, plain
from tests.support.cs_quote_support import LAHOM, NOW, PRODUCTS, QUOTE_TEXT, catalog

VANITY = "라홈 화장대 옵션"
NO_PAIR = "라홈 루미 도장 친환경 무광 붙박이장 30cm"
KNOWN = "라홈 로라 붙박이장 안방 여닫이 푸쉬타입 30cm"
OTHERS = [p for p in PRODUCTS if pricing.product_brand(p) == pricing.BRAND_HAUD]


class Scene:
    """한쪽 모듈로 견적 넣기를 한 번 돌리고, 일어난 일을 차례대로 적는다."""

    def __init__(self, side, monkeypatch, **case):
        self.side, self.case, self.events = side, case, []
        self.summary = SimpleNamespace(brain_calls=3, quotes={"ok": 4})
        monkeypatch.setattr(side.step, "read_settings", self._settings)
        monkeypatch.setattr(side.step, "quote_limits", self._limits)
        for name in ("build_rules", "store_choice", "evaluate", "with_guide"):
            monkeypatch.setattr(side.step, name, self._noted(name, getattr(side.step, name)))

    def _noted(self, name, real):
        def call(*args, **kwargs):
            self.events.append(name)
            return real(*args, **kwargs)
        return call

    def _settings(self, _session, **kwargs):
        self.events.append(("settings", kwargs))
        return {"quote_calc_enabled": self.case.get("on", True)}

    def _limits(self, _session):
        self.events.append("limits")
        return self.side.limits.QuoteLimits(slide_min_mm=self.case.get("slide_min", 2400))

    def check(self):
        """멈춤 확인."""
        self.events.append(("stop", self.summary.brain_calls))
        if self.case.get("stopped"):
            raise RuntimeError("멈춤")

    def catalog(self):
        """계산기 설정 읽기."""
        self.events.append("catalog")
        if isinstance(self.case.get("book"), Exception):
            raise self.case["book"]
        return self.case.get("book") or catalog()

    def quoter(self, request, book, *, session, now):
        """견적 뽑기."""
        self.events.append(("quoter", request.messages, len(book.products), session, now, self.summary.brain_calls))
        if self.case.get("quoter_error"):
            raise ValueError("뽑기 실패")
        space = dict(space="안방", product_ids=(), width_mm=2400, width_max_mm=0, height_mm=0, door="unknown",
                     handle="unknown", options=())
        fields = dict(quote_request=True, brand="LAHOM", spaces=(self.space(space),), cost_usd=Decimal("0.002"),
                      input_tokens=300, output_tokens=40, latency_ms=900)
        return self.side.ask.QuoteAsk(**{**fields, **self.case.get("ask", {})})

    def space(self, fields):
        """이 장면의 공간 하나."""
        return self.side.ask.QuoteSpace(**{**fields, **self.case.get("space", {})})

    def price_check(self, session, _book, *, now):
        """계산기 값 확인 날."""
        self.events.append(("price_check", session, now))
        return self.side.check.PriceCheck(checked_at=NOW - datetime.timedelta(days=self.case.get("days", 1)))

    def drawing(self, ask):
        """그림에서 읽은 크기. 0 이면 읽지 못한 것이다."""
        self.events.append(("drawing", plain(ask)))
        width = self.case["drawing"]
        spaces = tuple(dataclasses.replace(space, width_mm=width) for space in ask.spaces)
        usage = SimpleNamespace(input_tokens=5, output_tokens=6, cost_usd=Decimal("0.01"), latency_ms=7)
        return SimpleNamespace(ask=dataclasses.replace(ask, spaces=spaces) if width else None, lines=("그림 줄",),
                               note="그림 참고", fallback_note="그림으로 못 냄", usage=usage if width != 2700 else None)

    def run(self, caplog):
        """돌리고 남은 것을 모두 돌려준다."""
        side, case = self.side, self.case
        rule = case.get("rule")
        items = [side.knowledge_doc.KnowledgeItem(item_id="rule-1", kind="build_rule", status="approved", text=rule)]
        knowledge = side.knowledge_doc.ApprovedKnowledge(brand="LAHOM", version=1, items=tuple(items if rule else ()))
        texts = case.get("texts", [QUOTE_TEXT])
        messages = [*((side.prompt.ROLE_STORE, name) for name in case.get("store", ())),
                    *(("user", text) for text in case.get("messages", texts))]
        request = side.prompt.DraftRequest(brand="LAHOM", chat_id="uc-1", medium="native", purpose="draft", daytime=True,
                                           messages=messages, customer_names=(), staff_names=(), knowledge=knowledge)
        caplog.clear()
        try:
            answer = plain(side.step.prepare(
                session="세션", knowledge=knowledge, request=request, texts=texts, now=NOW, stop=self,
                summary=self.summary, quoter=self.quoter, catalog_reader=self.catalog, price_check=self.price_check,
                drawing=self.drawing if "drawing" in case else None))
        except Exception as exc:  # noqa: BLE001 — 낸 오류까지 견준다
            answer = type(exc).__name__, str(exc)
        logs = [(record.name, record.levelname, record.getMessage()) for record in caplog.records]
        return {"answer": answer, "events": self.events, "summary": vars(self.summary), "logs": logs}


NO_WIDTH = {"space": {"width_mm": 0}, "ask": {"size_in_attachment": True}}
#: 장면 이름 → (장면, 나와야 하는 결과 상태나 오류 이름. 견적을 넣지 않으면 None)
CASES = {
    "끔": ({"on": False}, None),
    "견적 말 없음": ({"texts": ["안녕하세요"]}, None),
    "계산기를 못 읽음": ({"book": OperationalError("q", {}, Exception("x"))}, None),
    "계산기 파일을 못 읽음": ({"book": OSError("x")}, None),
    "계산기의 다른 오류": ({"book": ValueError("x")}, "ValueError"),
    "회사 제품 없음": ({"book": catalog(products=OTHERS)}, None),
    "멈춤": ({"stopped": True}, "RuntimeError"),
    "뽑기 실패": ({"quoter_error": True}, "ValueError"),
    "견적 문의 아님": ({"ask": {"quote_request": False}}, "not_quote"),
    "견적 아님과 못 읽은 규칙": ({"ask": {"quote_request": False}, "rule": "검사: 틀린줄"}, "not_quote"),
    "못 읽은 규칙": ({"rule": "검사: 틀린줄"}, "human"),
    "못 읽은 규칙과 짝 없는 상품": ({"rule": "검사: 틀린줄", "store": [NO_PAIR]}, "human"),
    "지키는 규칙": ({"rule": "검사: max_width=5000"}, "ok"),
    "어기는 규칙": ({"rule": "검사: max_width=1000"}, "human"),
    "기본 제품": ({}, "ok"),
    "최소 길이 설정": ({"slide_min": 3300, "space": {"product_ids": (7,), "door": "sliding"}}, "ok"),
    "확인 날 지남": ({"days": 40}, "needs_check"),
    "없는 제품": ({"space": {"product_ids": (404404,)}}, "human"),
    "계산기에 없는 가구": ({"space": {"furniture": "other", "item_name": "식탁"}}, "human"),
    "가로를 물음": ({"space": {"width_mm": 0}}, "ask"),
    "짝 없는 상품": ({"store": [NO_PAIR]}, "human"),
    "짝 없는 상품인데 제품을 말함": ({"store": [NO_PAIR], "space": {"product_ids": (2,)}}, "ok"),
    "짝 있는 상품": ({"store": [KNOWN]}, "ok"),
    "짝 있는 상품이지만 견적 아님": ({"store": [KNOWN], "ask": {"quote_request": False}}, "not_quote"),
    "표에 없는 상품": ({"store": ["모르는 상품"]}, "ok"),
    "화장대 옵션": ({"store": [VANITY]}, "ok"),
    "화장대 옵션과 없는 제품": ({"store": [VANITY], "space": {"product_ids": (404404,)}}, "human"),
    "첨부 없는데 첨부라 함": (NO_WIDTH, "ask"),
    "첨부": ({**NO_WIDTH, "file": True}, "size_in_drawing"),
    "그림을 못 읽음": ({**NO_WIDTH, "file": True, "drawing": 0}, "size_in_drawing"),
    "그림으로 계산": ({**NO_WIDTH, "file": True, "drawing": 2400}, "ok"),
    "그림으로 계산했지만 확인 날 지남": ({**NO_WIDTH, "file": True, "drawing": 2400, "days": 40}, "needs_check"),
    "그림 크기가 규칙을 어김": ({**NO_WIDTH, "file": True, "drawing": 2400, "rule": "검사: max_width=1000"}, "size_in_drawing"),
    "그림은 있지만 AI 를 부르지 않음": ({**NO_WIDTH, "file": True, "drawing": 2700}, "ok"),
    "그림이 필요 없음": ({"drawing": 2400}, "ok"),
}


@pytest.mark.parametrize("name", CASES)
def test_one_step_is_the_same(name, monkeypatch, caplog):
    case, expected = CASES[name]
    case = dict(case)
    if case.pop("file", False):
        case["messages"] = [QUOTE_TEXT, NEW.step.FILE_NOTE]
    caplog.set_level(logging.INFO, logger="foms.services.cs_agent.drafting")
    old, new = (Scene(side, monkeypatch, **case).run(caplog) for side in (OLD, NEW))
    assert old == new
    answer = new["answer"]
    got = answer if answer is None else answer[1]["status"] if answer[0] == "QuoteStep" else answer[0]
    assert got == expected


def test_the_usual_functions_are_used_when_none_are_given(app, monkeypatch):
    """계산기 · 견적 뽑기 · 확인 날 읽는 함수를 주지 않으면 늘 쓰는 것을 부르고, DB 에 계산기 값 지문을 적는다."""
    kept = []
    for side in (OLD, NEW):
        db_session.query(SystemSetting).filter_by(setting_key=side.check.KEY).delete()
        scene = Scene(side, monkeypatch, space={"product_ids": (LAHOM[0]["id"],)})
        monkeypatch.setattr(side.step, "read_catalog", scene.catalog)
        monkeypatch.setattr(side.step, "extract_quote", scene.quoter)
        knowledge = side.knowledge_doc.ApprovedKnowledge(brand="LAHOM", version=1, items=())
        request = side.prompt.DraftRequest(brand="LAHOM", chat_id="uc-1", medium=None, purpose="draft", daytime=True,
                                           messages=[("user", QUOTE_TEXT)], customer_names=(), staff_names=(),
                                           knowledge=knowledge)
        step = side.step.prepare(session=db_session, knowledge=knowledge, request=request, texts=[QUOTE_TEXT], now=NOW,
                                 stop=scene, summary=scene.summary)
        row = db_session.get(SystemSetting, side.check.KEY)
        kept.append((plain(step), len(scene.events), row.setting_value, row.version, row.description))
        db_session.rollback()
    assert kept[0] == kept[1] and kept[0][0][1]["status"] == "needs_check"
