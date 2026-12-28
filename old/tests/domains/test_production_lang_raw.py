"""생산 화면 영어 보기 — 사람이 적은 글은 표 낱말과 글자가 같아도 한글 그대로(설계서 docs/specs/2026-12-03-production-english_SPEC.md §2-2, 답 254).

글 조각을 통째로 맞추는 틀(서버 lang.tr_html · 스크립트 FomsProdLang.tree)이라 손님 이름 · 품목 · 색 · 담당 이름 · 보류 사유가 '취소' · '완료' ·
'기본' · '보류' 한 낱말이면 영어로 바뀔 수 있었다. 고침 = 사람 글 칸에 표준 표지 translate="no"(영어 화면에만 — 틀 전역 no_tr() · 거르개
|no_tr · 스크립트 FomsProdLang.raw)를 달고 두 틀이 그 안을 건너뛴다. 문장 속 이름 자리({name} · {who} · {item} · {reason} …)도 값을 안 바꾼다.
- 한글 화면: 표지 없음(빈 글) — 마크업 그대로(test_production_lang_board 의 바이트 같음 시험이 같이 지킨다).
- 대조군: 같은 낱말이 우리 글 자리(상태 · 탭 · 단계)에서는 영어.
되돌리면 실패: 표지를 빼거나(raw_attr 빈 글) · 서버나 스크립트가 표지 안을 바꾸거나 · 이름 자리 값을 표로 바꾸면. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest
from markupsafe import Markup, escape

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang
from foms.services.production.lang import raw_attr, raw_text, tr_html, tr_text
from foms.services.production.part_constants import PRODUCTION_PART_DEFS
from models import Order, ProductionRun
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_lang_date import HOME, _day, _get, _section, _set_lang
from tests.support.production_part_claim_seed import Seed, login, make_user, mark

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "tests/support/production_lang_raw_checks.js"
HANGUL = re.compile(r"[가-힣]+")
#: 표 낱말과 글자가 같은 사람 글(기타 · 파손 = 불량 사유 낱말 — 다른 화면 표에 들어오면 같이 지켜진다).
WORDS = ("취소", "완료", "기본", "보류", "기타", "파손")


class _Split(HTMLParser):
    """그린 HTML → 표지(translate="no") 안 글 · 밖 글(보이는 글 — script · style 빼고)."""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool]] = []
        self.inside: list[str] = []
        self.outside: list[str] = []

    def _raw(self) -> bool:
        return any(r for _t, r in self.stack)

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append((tag, dict(attrs).get("translate") == "no" or tag in ("script", "style")))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if any(t in ("script", "style") for t, _r in self.stack):
            return
        (self.inside if self._raw() else self.outside).append(data)


def _split(html: str) -> tuple[str, str]:
    p = _Split()
    p.feed(_section(html))
    return " ".join(p.inside), " ".join(p.outside)


# --------------------------------------------------------------------------- #
# 서버 — 표지 안 건너뛰기 · 표지 함수 · 이름 자리
# --------------------------------------------------------------------------- #
def test_tr_html_skips_marked_elements_and_their_children():
    html = Markup('<p><b translate="no">취소</b> <span>취소</span><span translate="no"><span>기본</span> 완료</span><i>완료</i>'
                  '<img translate="no" alt="">보류<span translate="no" aria-label="보류">x</span><em aria-label="보류">y</em></p>')
    out = tr_html(html, "en")
    assert '<b translate="no">취소</b>' in out and '<span translate="no"><span>기본</span> 완료</span>' in out  # 표지 안(안의 요소까지) 그대로
    assert "<span>Cancelled</span>" in out and "<i>Done</i>" in out  # 대조군: 표지 밖 같은 낱말은 영어
    assert '<img translate="no" alt="">On hold' in out  # 빈 요소(img)의 표지는 뒤 글에 번지지 않는다
    assert 'translate="no" aria-label="보류"' in out and '<em aria-label="On hold">' in out  # 표지 요소의 읽기 글 칸도 그대로


def test_marker_helpers_are_empty_in_korean_and_same_text():
    assert raw_attr("ko") == "" and raw_attr("en", on=False) == "" and raw_attr("en") == ' translate="no"'
    for value in ("취소", "<b>&", None, ""):
        assert raw_text(value, "ko") == escape(value)  # 한글 = {{ value }} 와 같은 글(마크업 그대로)
    assert raw_text("이시영 · 김재단 외 2", "en") == '<span translate="no">이시영 · 김재단 +2</span>'  # 이름 줄 꼬리만 우리 글
    assert raw_text("<b>", "en") == '<span translate="no">&lt;b&gt;</span>' and raw_text("", "en") == ""


@pytest.mark.parametrize("word", WORDS)
def test_name_slots_keep_table_words(word):
    assert tr_text(f"{word} 작업 중", "en") == f"{word} · In progress"
    assert tr_text(f"담당을 {word}에서 박조립로 바꿀까요?", "en") == f"Change owner from {word} to 박조립?"
    assert tr_text(f"보류 · {word}", "en") == f"On hold · {word}"  # 보류 사유
    if word != "기본":  # '기본 취소'는 우리 단추 글과 글자까지 같다 — 카드 품목 취소 표가 '기본' 품목일 때만 못 가른다(보고의 '못 단 자리')
        assert tr_text(f"{word} 취소", "en") == f"{word} cancelled"  # 품목 취소 표(품목 이름)
    assert tr_text(f"{word}에게 줬어요", "en") == f"Gave it to {word}"


def test_placeholders_and_status_words_still_change():
    assert tr_text("지금: 다른 사람 작업 중", "en") == "Now: Someone else · In progress"  # 이름 대신 넣는 우리 글은 영어
    assert tr_text("그사이 그 사람의 시작이 취소됐어요.", "en") == "That person's start was cancelled just now."
    assert [tr_text(w, "en") for w in ("취소", "완료", "기본", "보류")] == ["Cancelled", "Done", "Standard", "On hold"]  # 대조군: 우리 글 자리


# --------------------------------------------------------------------------- #
# 스크립트 — 같은 표지 · 같은 이름 자리
# --------------------------------------------------------------------------- #
def _node(words: str | None) -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(CHECK)], input=json.dumps({"words": words}, ensure_ascii=False), capture_output=True, text=True,
                          encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_script_skips_marked_elements_on_first_pass_and_while_watching():
    out = _node(json.dumps(lang.script_words("en"), ensure_ascii=False))
    assert out["first"] == {"name": "취소", "mid": " Cancelled ", "state": "Done", "item": "기본", "tail": " On hold ", "item_aria": "보류"}
    # 뒤에 고친 글: 표지 칸 안(글 바꿈 · 새 마디)은 그대로, 보통 칸은 영어
    assert out["observed"]["name"] == "보류" and out["observed"]["added"] == "완료" and out["observed"]["state"] == "On hold"
    assert out["raw_attr"] == "no" and out["name"] == "이시영 · 김재단 +2"
    assert out["text"] == ["취소 · In progress", "Now: Someone else · In progress", "On hold · 취소", "Change owner from 기본 to 완료?", "Cancelled"]
    assert out["text"] == [tr_text(s, "en") for s in ("취소 작업 중", "지금: 다른 사람 작업 중", "보류 · 취소", "담당을 기본에서 완료로 바꿀까요?", "취소")]


def test_script_marker_is_nothing_in_korean():
    out = _node(None)
    assert out["raw_attr"] is None and out["name"] == "이시영 · 김재단 외 2"  # 한글 화면 = 표지 안 닮 · 이름 줄 그대로
    assert out["first"]["mid"] == " 취소 " and out["text"][0] == "취소 작업 중"


# --------------------------------------------------------------------------- #
# 화면 — 사람 글이 표 낱말인 주문을 영어 화면에 그린다
# --------------------------------------------------------------------------- #
def _order(name: str, product: str, color: str, manager: str, *, hold: str = "") -> Seed:
    keys = tuple(f"rw/{name}/{j}.png" for j in range(2))
    steps = [{"key": k, "label": lb, "done": False} for k, lb in PRODUCTION_PART_DEFS]
    sd = {"schedule": {"construction": {"date": _day(1)}}, "items": [{"product_name": product, "spec_width": "2400", "color": color}],
          "workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": name}, "manager": {"name": manager}},
          "production": {"steps": steps, **({"hold": {"active": True, "reason": hold}} if hold else {})},
          "drawing_current_files": [{"key": k, "filename": k.rsplit("/", 1)[1], "sheet_id": f"rw-{name}-{j}"} for j, k in enumerate(keys)]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시", product=product,
                  status="PRODUCTION", manager_name=manager, is_erp_order=True, erp_stage_code="PRODUCTION", erp_construction_date=_day(1),
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return Seed(order.id, keys)


@pytest.fixture
def human_words(client, cohort):  # noqa: F811
    lead = make_user("박반장", lead=True)
    asm = make_user("기타", part="assemble")  # 직원 이름도 표 낱말
    plain = _order("취소", "기본", "보류", "완료")
    held = _order("완료", "취소", "기본", "보류", hold="파손")
    login(client, asm)
    assert mark(client, plain, 0, "assemble", "take", "none").status_code == 200  # '작업 중' 사람 묶음 · '내 공정'에 직원 이름 · 손님 이름
    return lead, asm, plain, held


def test_english_pages_keep_human_words_korean(client, human_words, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, asm, _plain, _held = human_words
    _set_lang(lead.id, "en")
    _set_lang(asm.id, "en")
    pages = {"board": (asm, f"{HOME}?tab=parts&day={_day(1)}"), "mine": (asm, f"{HOME}?tab=mine"),
             "date": (lead, f"{HOME}?day={_day(1)}"), "crew": (lead, f"{HOME}?tab=crew"), "lead_board": (lead, f"{HOME}?tab=parts&part=assemble&day={_day(1)}")}
    seen = {}
    for key, (who, url) in pages.items():
        html = _get(client, who, url=url)
        inside, outside = _split(html)
        seen[key] = (html, inside, outside)
        # 표지 밖에 한글 없음 — 사람 글은 모두 표지 안. 문장 자리로 든 사람 글만 밖에 남는다: 보류 사유 '파손'("On hold · 파손") ·
        # 직원 이름 '기타'("기타 · In progress") — 문장은 영어, 자리 값은 그대로(아래에서 따로 본다)
        assert set(HANGUL.findall(outside)) - {"한", "파손", "기타"} == set(), key
        assert ({"취소"} if key in ("mine", "crew") else {"취소", "완료"}) <= set(HANGUL.findall(inside)), key  # 손님 이름은 표지 안에 한글로
    board = seen["board"][0]
    assert '<b translate="no">취소</b>' in board and '<b translate="no">완료</b>' in board
    items = [board[m.end():].split(chr(10), 1)[0] for m in re.finditer('class="fph-dr__pr pp-item">', board)]
    assert items and any(it.endswith('<span translate="no">기본</span></span>') for it in items)  # 품목 이름 '기본'(줄은 그대로 · 값만 표지)
    assert any('<span translate="no">보류</span> · ' in it for it in items)  # 색 '보류'
    assert "On hold · 파손" in board  # 보류 사유는 문장 속 자리 — 문장은 영어, 사유는 그대로
    assert '<span translate="no">기타</span>' in seen["crew"][0]  # 직원 이름(사람 묶음 머리)
    assert "기타 · In progress" in seen["crew"][0]  # 문장 속 이름 자리 — '기타'가 표 낱말이 돼도 자리 값은 안 바뀐다(HUMAN_SLOTS)
    assert '<span class="foms-prod-home__me" translate="no">기타</span>' in board  # 위 줄 계정 이름
    assert '<span translate="no">취소</span>' in seen["mine"][0]  # 손님 이름(주문 묶음 머리)
    date = seen["date"][0]
    assert '<b translate="no">취소</b>' in date and '<span class="fph-dr__pr" translate="no">' in date
    # 대조군: 같은 낱말이 우리 글 자리에서는 영어(탭 · 단계 · 공정 칸)
    assert ">Done <" in board or ">Done<" in board or "Done <small" in board
    assert "On hold" in date and ">Start Assembly<" in board
