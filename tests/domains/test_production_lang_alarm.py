"""생산 현장 알람 영어 보기 — 받는 사람 언어로 짓는 알람(설계서 docs/specs/2026-12-03-production-english-floor-alarm_SPEC.md §4 · §5, 사장님 답
257 · 270 · 271 "승인 — 추천대로 만들기").

- 알람은 받는 사람마다 알림 줄이 하나라 만드는 순간 그 줄 주인의 언어로 짓는다 — 한 번의 쓰기가 영어 계정 · 한글 계정에 닿으면 두 줄이
  각자 언어(주는 사람 언어와 무관). 영어 보기 스위치가 꺼져 있으면 칸이 'en' 이어도 한글(지금과 같은 글 · 같은 쿼리 수).
- 한글 알람은 표를 보지 않고 지금 글과 글자까지 같다(지금 현장 알람 시험이 고침 없이 지킨다).
- 60초 합치기는 영어 줄의 꼬리("— 3 drawings") · 번호("Drawing 1 · 2 · 4")도 읽는다. 합쳐지는 사이에 언어가 바뀌면 새 줄.
- 글 안의 사람 글(손님 · 직원 이름 · 보류 사유 · 공장 이름)은 표 낱말("완료" · "취소")과 같아도 영어 알람 안에서 한글 그대로.
- 화면: 전체 화면 알람 · 띠의 [확인] · 소리 안내는 생산 현장 알람 + 영어 계정일 때만 영어, 다른 긴급 알림은 그대로(대조군).
되돌리면 실패: 받는 사람 대신 주는 사람 언어 · 스위치 꺼짐에 영어 · 영어 줄이 안 합쳐짐 · 사람 글이 영어로 바뀜 · 다른 긴급 창 글이 영어.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import json
import re

import pytest

from db import db_session
from foms.services.production import floor_alarm
from foms.services.production import floor_alarm_text as T
from foms.services.production import lang
from models import User
from tests.domains.test_floor_alarm_js import FLOOR, FLOOR_DRIVER, _floor
from tests.support.production_floor_alarm_seed import (
    NOW, alarm_order, alarms, capture, count_queries, gave, give, press, switch_on,
)
from tests.support.production_part_claim_seed import make_user

HANGUL = re.compile(r"[가-힣]+")


def _en(user) -> None:
    row = db_session.get(User, user.id)
    row.production_lang = "en"
    db_session.commit()


@pytest.fixture
def crew(app):
    return {"lead": make_user("박반장", lead=True), "kim": make_user("김재단", part="cut"), "oh": make_user("오재단", part="cut")}


def test_one_write_reaches_each_recipient_in_their_own_language(crew, monkeypatch):
    """영어 반장이 준 일 — 받은 영어 계정은 영어, 원래 담당 한글 계정은 한글(주는 사람 언어와 무관)."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _en(crew["lead"])
    _en(crew["oh"])
    give(alarm_order(3), 1, "cut", by=crew["lead"], src=crew["kim"], to=crew["oh"])
    (new,), (stop,) = alarms(crew["oh"].id), alarms(crew["kim"].id)
    assert (new.title, new.message) == ("박반장 changed the Cutting owner to you",
                                        "Install 11/30 · 정하늘 · Drawing 2\nTap OK to open that drawing.")
    assert (stop.title, stop.message) == ("박반장이 재단 담당을 오재단으로 변경했어요", "11/30 시공 · 정하늘 · 도면 2번 · 하던 작업은 멈춰 주세요.")
    # 거꾸로 — 원래 담당이 영어면 그 줄이 영어(받은 한글 계정은 한글)
    _en(crew["kim"])
    db_session.get(User, crew["oh"].id).production_lang = None
    db_session.commit()
    give(alarm_order(3), 1, "cut", by=crew["lead"], src=crew["kim"], to=crew["oh"])
    assert alarms(crew["kim"].id)[-1].title == "박반장 changed the Cutting owner to 오재단"
    assert alarms(crew["kim"].id)[-1].message == "Install 11/30 · 정하늘 · Drawing 2 · Please stop your work on it."
    assert alarms(crew["oh"].id)[-1].title == "박반장이 재단 담당을 당신으로 변경했어요"


def test_switch_off_keeps_korean_and_the_same_query_count(crew, monkeypatch):
    """영어 보기 꺼짐 — 칸이 'en' 이어도 한글. 켜도 쿼리 수는 같다(받는 사람 문을 볼 때 이미 읽은 사용자 행의 칸만 본다 — 0 더)."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    _en(crew["oh"])

    def handover():
        order = alarm_order()
        floor_alarm.note_mark(db_session, crew["lead"], press(order, 0, "cut", "takeover"),
                              gave(order, 0, "cut", by=crew["lead"], src=crew["kim"], to=crew["oh"]))
        db_session.commit()
        _none, queries = count_queries(lambda: floor_alarm.flush(db_session))
        return [q for q in queries if q.lstrip().upper().startswith("SELECT")]

    off = handover()
    assert alarms(crew["oh"].id)[-1].title == "박반장이 재단 담당을 당신으로 변경했어요"
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    on = handover()
    assert alarms(crew["oh"].id)[-1].title == "박반장 changed the Cutting owner to you"
    assert len(off) == len(on) == 3, (off, on)


def test_english_rows_merge_within_60_seconds_and_a_language_change_makes_a_new_row(crew, monkeypatch):
    clock = switch_on(monkeypatch)
    capture(monkeypatch)
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _en(crew["oh"])
    _en(crew["kim"])
    order = alarm_order(4)
    for step, j in enumerate((0, 1, 3)):
        clock["now"] = NOW + datetime.timedelta(seconds=20 * step)
        give(order, j, "cut", by=crew["lead"], src=crew["kim"], to=crew["oh"])
    (new,), (stop,) = alarms(crew["oh"].id), alarms(crew["kim"].id)
    assert new.title == "박반장 changed the Cutting owner to you — 3 drawings"
    assert new.message == "Install 11/30 · 정하늘 · Drawing 1 · 2 · 4"
    assert stop.title == "박반장 changed the Cutting owner to 오재단 — 3 drawings"
    assert stop.message == "Install 11/30 · 정하늘 · Drawing 1 · 2 · 4 · Please stop your work on it."
    # 합쳐지는 사이(60초 안)에 받는 사람이 한글로 바꾸면 앞 영어 줄에 합치지 않고 새 한글 줄
    db_session.get(User, crew["oh"].id).production_lang = None
    db_session.commit()
    clock["now"] = NOW + datetime.timedelta(seconds=50)
    give(order, 2, "cut", by=crew["lead"], src=None, to=crew["oh"])
    assert [n.title for n in alarms(crew["oh"].id)] == ["박반장 changed the Cutting owner to you — 3 drawings",
                                                       "박반장이 재단 담당을 당신으로 변경했어요"]
    # 한글 줄은 지금과 같다(대조군 — test_production_floor_alarm 의 합치기 시험이 글자까지 지킨다)
    assert T.merge_head("박반장이 재단 담당을 당신으로 변경했어요 — 도면 3장") == "박반장이 재단 담당을 당신으로 변경했어요"
    assert T.numbers_in("11/30 시공 · 정하늘 · 도면 1번 · 2번 · 4번") == (1, 2, 4)
    assert T.numbers_in("Install 11/30 · 정하늘 · Drawing 1 · 2 · 4\nTap OK") == (1, 2, 4)


def test_human_words_stay_korean_inside_english_alarms(crew, monkeypatch):
    """손님 '완료' · 직원 '취소' · 보류 사유 '취소' — 영어 알람 글 안에서 한글 그대로(표 낱말과 같아도)."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    named = make_user("취소", lead=True)
    _en(crew["oh"])
    order = alarm_order(2, customer="완료")
    give(order, 0, "cut", by=named, src=None, to=crew["oh"])
    (new,) = alarms(crew["oh"].id)
    assert new.title == "취소 changed the Cutting owner to you" and new.message.startswith("Install 11/30 · 완료 · Drawing 1\n")
    title, body = T.stop_hold(T.Scene(customer="완료", when="11/30 시공", actor="취소"), reason="보류", lang=lang.EN)
    assert (title, body) == ("Stop — this order is on hold", "Install 11/30 · 완료\n취소 put it on hold. Reason: 보류")


SCENE = T.Scene(customer="정하늘", when="11/30 시공", numbers=(2,), actor="박반장", part="cut")
#: 글 함수 열여덟(설계서 §2-1) — 한글 기본값과 영어. 영어 글에 남는 한글은 사람 글(손님 · 직원 · 사유 · 공장 이름)뿐이다.
CASES = {
    "given": lambda g: T.given(SCENE, **g), "taken": lambda g: T.taken(SCENE, to_name="오재단", self_take=False, **g),
    "taken_self": lambda g: T.taken(SCENE, to_name="", self_take=True, **g),
    "stop_drawing": lambda g: T.stop_drawing(SCENE, **g), "stop_drawing_other": lambda g: T.stop_drawing(SCENE, drawing_team=False, **g),
    "stop_revising": lambda g: T.stop_revising(SCENE, **g), "stop_revising_asked": lambda g: T.stop_revising(SCENE, drawing_team=False, **g),
    "stop_hold": lambda g: T.stop_hold(SCENE, reason="자재 기다림", **g), "stop_cancelled": lambda g: T.stop_cancelled(SCENE, **g),
    "stop_cancelled_item": lambda g: T.stop_cancelled(SCENE, item=True, **g), "stop_factory": lambda g: T.stop_factory(SCENE, factory=2, **g),
    "start_cancelled": lambda g: T.start_cancelled(SCENE, **g), "done_cancelled": lambda g: T.done_cancelled(SCENE, **g),
    "notice_drawing": lambda g: T.notice_drawing(SCENE, **g), "hold_released": lambda g: T.hold_released(SCENE, **g),
    "date_changed": lambda g: T.date_changed(SCENE, detail="12/2 → 11/30", left_parts=("assemble", "inspect"), **g),
    "defect": lambda g: T.defect(SCENE, label="파손", **g), "rework": lambda g: T.rework(SCENE, sheets=2, **g),
    "rework_steps": lambda g: T.rework(SCENE, steps=("assemble", "inspect"), **g),
    "fix_rejected": lambda g: T.fix_rejected(SCENE, reason="그대로 맞아요", **g), "fix_applied": lambda g: T.fix_applied(SCENE, **g),
    "unblocked": lambda g: T.unblocked(SCENE, **g), "due_today": lambda g: T.due_today(["정하늘", "윤봄"], **g),
    "given_many": lambda g: T.given(T.Scene(customer="정하늘", when="11/30 상차", numbers=(1, 2, 4), actor="", part="edge"), **g),
}
PEOPLE = {"정하늘", "박반장", "오재단", "자재", "기다림", "그대로", "맞아요", "윤봄", "공장"}


@pytest.mark.parametrize("name", sorted(CASES))
def test_every_alarm_text_has_an_english_sentence(name):
    korean, default, english = CASES[name]({"lang": lang.KO}), CASES[name]({}), CASES[name]({"lang": lang.EN})
    assert korean == default  # 한글 = 지금 함수(표를 보지 않는다)
    left = {w for part in english for w in HANGUL.findall(part)} - PEOPLE
    assert left == set(), (name, english)
    assert english != korean


def test_alarm_screen_words_change_only_for_floor_alarms_on_english_screens():
    """공용 긴급 창 — 생산 현장 알람 + 영어 표가 켜졌을 때만 [확인] · 소리 단추 · 보낸 사람 글을 바꾸고, 다른 긴급 알림이 뒤에 뜨면
    한 번만 만드는 단추 글을 되돌린다. 띠는 [OK] · 알람 글은 표지 칸. 영어 표가 없으면(한글 계정) 아무것도 안 바꾼다."""
    words = json.dumps(lang.script_words("en"), ensure_ascii=False)
    r = _floor(r"""
const W = %s;
window.FomsProdLang = { on: () => !!window.__en, text: (s) => W[s] || (/^보낸 사람: (.+)$/.test(s) ? 'From: ' + s.slice(7) : s) };
const ov = makeEl({id: 'foms-urgent-alert', attrs: {'data-ntype': 'PRODUCTION_FLOOR_STOP_HOLD'}});
const part = (t) => { const e = makeEl({text: t}), a = {};  // 가짜 칸 — 속성 지우기까지
  e.getAttribute = (n) => (n in a ? a[n] : null); e.setAttribute = (n, v) => { a[n] = String(v); }; e.removeAttribute = (n) => { delete a[n]; }; return e; };
const P = {btn: part('확인'), sound: part('사이렌 소리 켜기·시험'), count: part(''), sender: part('보낸 사람: 박반장'), error: part(''), 'sound-status': part('사이렌 재생 중')};
Object.keys(P).forEach(k => { ov._sel['.foms-urgent-alert__' + k] = P[k]; });
const view = () => Object.keys(P).map(k => P[k].textContent);
window.__en = true; loadSources(); await flush();
emit('foms:urgent-shown', {notification_type: 'PRODUCTION_FLOOR_STOP_HOLD'});
const floorEn = view();
ov.setAttribute('data-ntype', 'NAVER_ORDER_CANCELLED'); P.sender.textContent = '보낸 사람: 네이버';
emit('foms:urgent-shown', {notification_type: 'NAVER_ORDER_CANCELLED'});
const otherEn = view();
window.__en = false; ov.setAttribute('data-ntype', 'PRODUCTION_FLOOR_STOP_HOLD'); P.sender.textContent = '보낸 사람: 박반장';
emit('foms:urgent-shown', {notification_type: 'PRODUCTION_FLOOR_STOP_HOLD'});
out({floorEn, otherEn, floorKo: view()});
""" % words, pre="")
    assert r["floorEn"] == ["OK", "Siren on · test", "", "From: 박반장", "", "Siren playing"]
    assert r["otherEn"] == ["확인", "사이렌 소리 켜기·시험", "", "보낸 사람: 네이버", "", "Siren playing"]  # 다른 긴급 알림 = 단추 글 되돌림
    assert r["floorKo"] == ["확인", "사이렌 소리 켜기·시험", "", "보낸 사람: 박반장", "", "Siren playing"]  # 한글 계정 = 그대로
    for key in ("확인", "사이렌 소리 켜기·시험", "긴급 {n}건 중 1", "보낸 사람: {name}", "사이렌 재생 중", "기기에서 소리가 들리는지 확인해 주세요."):
        assert key in json.loads(words), key  # 화면 스크립트가 같은 표를 쓴다(영어 계정 생산 화면에 실린 표)


def test_band_ok_button_reads_ok_and_alarm_text_is_marked_on_english_screens():
    r = _floor(r"""
window.FomsProdLang = { on: () => true, text: (s) => s === '확인' ? 'OK' : s };
loadSources(); await flush();
window.FOMSFloorAlarm.handle(Object.assign(N(31, 5, '박엣지 reported a defect — Damage', '정하늘 · Install 11/30'), {floor_notice: true}));
const b = band();
out({ok: b.okBtn.textContent, mark: b.goBtn.getAttribute('translate'), text: b.goBtn.textContent});
""")
    assert r == {**r, "ok": "OK", "mark": "no", "text": "박엣지 reported a defect — Damage · 정하늘 · Install 11/30"}
    ko = _floor(r"""
loadSources(); await flush();
window.FOMSFloorAlarm.handle(Object.assign(N(31, 5), {floor_notice: true}));
out({ok: band().okBtn.textContent, mark: band().goBtn.getAttribute('translate')});
""")
    assert (ko["ok"], ko["mark"]) == ("확인", None)  # 대조군: 영어 표가 없으면 지금 그대로


def test_alarm_script_stays_inside_its_file_rule():
    from pathlib import Path

    src = (Path(__file__).resolve().parents[2] / FLOOR).read_text(encoding="utf-8")
    assert len(src.splitlines()) <= 250 and "overlayWords" in src and FLOOR_DRIVER  # 파일 규칙(test_floor_alarm_js) 안에서


def test_english_factory_move_alarm_names_the_factory_like_the_screen():
    """공장 옮김 알람의 공장 이름은 영어 생산 화면과 같은 글(사장님 답 274 — "Factory 2"로 맞추기). 한글 알람은 그대로."""
    from foms.services.production import floor_alarm_text as text

    scene = text.Scene(customer="정하늘", when="11/30 시공", numbers=(2,), actor="박반장", part="cut")
    title, body = text.stop_factory(scene, factory=2, lang="en")
    assert title == "Stop — moved to Factory 2" and body.endswith("This drawing is made at Factory 2.")
    assert text.stop_factory(scene, factory=2)[0] == "멈추세요 — 2공장으로 옮겨졌어요"
