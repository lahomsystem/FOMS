"""생산 화면 영어 보기 — 표 · 글 바꾸기 함수 · 빠진 글 · 낱말 한결같음(설계서 docs/specs/2026-12-03-production-english_SPEC.md §3 · §4-1 · §6).

- 빠진 글: 화면 틀 ``T('…')`` · 파이썬 ``t('…', lang)`` · 화면 스크립트 ``T('…')`` 로 감싼 글은 모두 영어 표에 있다(틀 · 파이썬 = WORDS,
  스크립트 = SCRIPT). 채워 넣는 자리 이름(``{n}``)은 한글 열쇠와 영어 값이 같다(수 갈림이면 두 글 모두).
- 값으로 들어오는 글(공정 이름 · 요일 · 단계 큰 글 · 막힌 까닭 · 바뀐 것 머리 · 날 종류)도 표에 있다 — 틀이 ``T(r.home_stage)`` 처럼 부른다.
- 낱말 한결같음: 설계서 §3 뼈대 낱말(``common.CORE``)이 열쇠에 낱말째로 들면 영어 값에 그 영어가 든다. 같은 열쇠를 두 파일에 다르게 적지 않는다.
- t(): 한글 = 받은 글 그대로(자리만 채움) · 표에 없으면 그대로 · 수 갈림 · 문장 가운데 낱말(inner).
되돌리면 실패: 감싼 글을 표에서 빼거나 자리 이름을 틀리게 적거나 '도면'을 다른 영어로 옮기면.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from flask import Flask, g

from foms.areas.production_base.service import lang as new_lang, lang_en as new_lang_en, lang_reply as new_lang_reply
from foms.services.production import lang, lang_reply
from foms.services.production.drawing_arrival import BLOCKER_LABELS, NO_DATE_WAIT_HEAD
from foms.services.production.item_cancel_tag import ITEM_CANCEL_LABEL
from foms.services.production.lang_date import STAGE_TAILS, rel_words, stage_words
from foms.services.production.lang_en import PARTS, SCRIPT, WORDS
from foms.services.production.lang_en.common import CORE, CORE_ACTIONS, CORE_SHORT, CORE_STRIP, CORE_TAB
from foms.services.production.part_constants import PRODUCTION_PART_LABELS
from foms.services.production.pre_measure import PRE_MEASURE_LABEL
from foms.services.production.ship_dates import SHIP_BUILD, SHIP_LOAD, SHIP_WISH
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from foms.services.production_change_alerts import DRAWING_FIX_LINE_LABELS
from foms.services.production.change_tag import REVISION_REQUEST_LABEL
from foms.services.production_home_read_model import _day_count, production_home_stage
from tests.support import production_words_complete as complete_words, production_words_factory as factory_words
from tests.support.production_roles import FIRST_WORK, label

ROOT = Path(__file__).resolve().parents[2]
TPL_CALL = re.compile(r"""\bT\(\s*(['"])((?:\\.|(?!\1).)*)\1""")
#: ``t('…', lang)`` · 현장 알람 글의 ``_say('…', lang)``(토씨 자리 든 열쇠 — floor_alarm_text) 둘 다 모은다.
PY_CALL = re.compile(r"""(?<![\w.])(?:t|_say)\(\s*(['"])((?:\\.|(?!\1).)*)\1\s*,""")
#: 표 · 함수 모듈은 설명 글에 예시 호출이 있어 뺀다.
PY_SKIP = ("foms/services/production/lang.py", "foms/services/production/lang_en/")
JS_FILES = [*sorted((ROOT / "static/js/production").glob("*.js")), ROOT / "static/js/foms/foms-floor-alarm.js"]
HANGUL = re.compile(r"[가-힣]")


def _slots(text: str) -> set[str]:
    return set(lang.SLOT_RE.findall(text))


def _values(entry) -> list[str]:
    return list(entry) if isinstance(entry, tuple) else [entry]


def _calls(paths, pattern) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in paths:
        for m in pattern.finditer(path.read_text(encoding="utf-8")):
            found.setdefault(m.group(2), path.relative_to(ROOT).as_posix())
    return found


FILTER_BLOCK = re.compile(r"\{% filter tr %\}(.*?)\{% endfilter %\}", re.S)
QUOTED = re.compile(r"""(['"])((?:\.|(?!\1).)*)\1""")


def _template_keys() -> dict[str, str]:
    """T('…') 글 + 거르개 ``{% filter tr %}…{% endfilter %}`` 안 따옴표 글(원문 식을 그대로 둬야 하는 자리)."""
    paths = sorted((ROOT / "templates").rglob("*.html"))
    keys = _calls(paths, TPL_CALL)
    for path in paths:
        for block in FILTER_BLOCK.findall(path.read_text(encoding="utf-8")):
            for m in QUOTED.finditer(block):
                if HANGUL.search(m.group(2)):
                    keys.setdefault(m.group(2), path.relative_to(ROOT).as_posix())
    return keys


def _python_keys() -> dict[str, str]:
    paths = [p for p in sorted((ROOT / "foms").rglob("*.py"))
             if not any(p.relative_to(ROOT).as_posix().startswith(skip) for skip in PY_SKIP)]
    return _calls(paths, PY_CALL)


def _script_keys() -> dict[str, str]:
    keys = _calls(JS_FILES, TPL_CALL)
    days = (ROOT / "static/js/production/foms-production-home-days.js").read_text(encoding="utf-8")
    for name in ("OFFLINE_TEXT", "SERVER_TEXT"):  # 날 장 실패 글은 상수로 두고 띄울 때 T(errText) — 상수 글도 표에 있어야 한다
        keys.setdefault(re.search(rf"var {name} = '([^']+)';", days).group(1), "foms-production-home-days.js")
    return keys


# --------------------------------------------------------------------------- #
# 빠진 글 · 자리 이름
# --------------------------------------------------------------------------- #
def test_wrapped_template_and_python_words_are_all_in_the_table():
    keys = {**_template_keys(), **_python_keys()}
    assert len(keys) > 100 and {"내 공정", "작업 중"} <= set(keys)  # 대조군: 모은 글이 비면 시험이 아무것도 안 본다(거르개 글 포함)
    missing = {key: where for key, where in keys.items() if key not in WORDS}
    assert missing == {}


def test_wrapped_script_words_are_all_in_the_script_table():
    keys = _script_keys()
    assert {"방금 받음", "{n}분 전에 받음", "그날을 받지 못했어요. 잠시 뒤 다시 눌러 주세요."} <= set(keys)
    assert {key: where for key, where in keys.items() if key not in SCRIPT} == {}


@pytest.mark.parametrize("table_name", ["WORDS", "SCRIPT"])
def test_slot_names_match_between_korean_key_and_english_values(table_name):
    table = WORDS if table_name == "WORDS" else SCRIPT
    bad = {key: value for key, value in table.items() if any(_slots(v) != _slots(key) for v in _values(value))}
    assert bad == {}
    plural = {key: value for key, value in table.items() if isinstance(value, tuple)}
    assert all(len(v) == 2 and "n" in _slots(k) for k, v in plural.items())  # 수 갈림은 늘 자리 n 으로 고른다
    assert plural or table_name == "SCRIPT"  # 대조군: 날짜 화면 표에는 수 갈림이 있다('도면 {n}장')


def test_value_words_reaching_templates_are_in_the_table():
    """틀이 값으로 부르는 글(T(r.home_stage) · T(s.label) · T(r.dw_blocker.label) …)도 표에 있다."""
    stages = {production_home_stage(raw, run, [{"label": label(FIRST_WORK), "done": False}], hold)[0]
              for raw in ("DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION") for run in (True, False) for hold in (True, False)}
    stages |= {production_home_stage("PRODUCTION", True, [{"label": "x", "done": True}], False)[0]}
    assert PRODUCTION_FINISHED_STAGE in stages and f"{label(FIRST_WORK)} 작업 중" in stages
    values = {
        *"월화수목금토일", *PRODUCTION_PART_LABELS.values(), *BLOCKER_LABELS.values(), PRE_MEASURE_LABEL,
        SHIP_BUILD, SHIP_LOAD, SHIP_WISH, "취소", "발주", "영업", "함", "지남", "반장", NO_DATE_WAIT_HEAD["text"],
        *DRAWING_FIX_LINE_LABELS.values(), REVISION_REQUEST_LABEL, ITEM_CANCEL_LABEL, "시공일 변경", factory_words.FACTORY_CHANGED, "도면 재전달",
        f"{factory_words.DRAWING_CHANGED}(바로 반영)", *("{part}" + tail for tail in STAGE_TAILS),
    }
    assert {v for v in values if v not in WORDS} == set()
    assert {s for s in stages if HANGUL.search(stage_words(s))} == set()  # 단계 큰 글은 모두 영어로(공정 이름 + 꼬리 포함)


def test_relative_day_words_become_english_for_every_day_count():
    """지방 상차 표의 남은 날 말(_day_count 가 만든 꼴 — '오늘' · '내일' · 'D-n' · 'n일 지남')은 어느 날이든 영어로 바뀐다."""
    import datetime
    today = datetime.date(2026, 12, 3)
    words = {_day_count(today + datetime.timedelta(days=d), today) for d in range(-40, 41)}
    assert {"오늘", "내일", "D-3", "3일 지남"} <= words
    assert {w: rel_words(w) for w in words if HANGUL.search(rel_words(w))} == {}
    assert rel_words("1일 지남") == "1 day ago" and rel_words("3일 지남") == "3 days ago" and rel_words("D-3") == "D-3"


# --------------------------------------------------------------------------- #
# 낱말 한결같음 · 겹친 열쇠
# --------------------------------------------------------------------------- #
def _core_hits(key: str) -> list[str]:
    """열쇠 낱말(띄어쓰기로 나눔)에 든 뼈대 낱말 — 긴 것(두 낱말) 먼저, 쓴 낱말은 다시 안 센다."""
    tokens = key.split()
    used = [False] * len(tokens)
    hits = []
    for word in sorted(CORE, key=lambda w: -len(w.split())):
        size = len(word.split())
        for i in range(len(tokens) - size + 1):
            if tokens[i:i + size] == word.split() and not any(used[i:i + size]):
                hits.append(word)
                used[i:i + size] = [True] * size
    return hits


def test_core_words_always_get_the_same_english():
    bad = {}
    for table in (WORDS, SCRIPT):
        for key, entry in table.items():
            for word in _core_hits(key):
                want = (CORE[word].lower(), CORE_ACTIONS.get(word, CORE[word]).lower())  # 단추 · 물음의 '취소' = 하는 일 꼴 'Cancel'
                if key.startswith(lang.CARD_SCOPE):  # 도면 카드 좁은 줄 — 줄인 공정 이름(사장님 답 262)
                    want += (CORE_SHORT.get(word, CORE[word]).lower(),)
                if key.startswith(lang.STRIP_SCOPE):  # 왼쪽 날짜 띠 칸 — 'Dwg'(사장님 답 264)
                    want += (CORE_STRIP.get(word, CORE[word]).lower(),)
                if key.startswith(lang.TAB_SCOPE):  # 탭 여섯 위 줄 — 'Working'(사장님 답 265)
                    want += (CORE_TAB.get(word, CORE[word]).lower(),)
                if not all(any(w in v.lower() for w in want) for v in _values(entry)):
                    bad[key] = (word, CORE[word], entry)
    assert bad == {}
    assert _core_hits("시작 전 보류") == ["보류"] and _core_hits(f"{complete_words.COMPLETE} 전") == [complete_words.COMPLETE]  # 대조군: 두 낱말 뼈대가 먼저
    assert WORDS["도면 {n}장"] == ("{n} drawing", "{n} drawings") and WORDS["보류"] == CORE["보류"]


def test_no_key_is_written_twice_with_different_english():
    seen: dict[str, tuple[str, object]] = {}
    clash = []
    for name, module in PARTS.items():
        for table in ("WORDS", "SCRIPT"):
            for key, value in getattr(module, table, {}).items():
                where = (table, key)
                if where in seen and seen[where][1] != value:
                    clash.append((key, seen[where][0], name))
                seen.setdefault(where, (name, value))
    assert clash == []
    assert {"common", "date"} <= set(PARTS)


def test_english_values_have_no_hangul():
    assert {k: v for k, v in {**WORDS, **SCRIPT}.items() if any(HANGUL.search(x) for x in _values(v))} == {}


# --------------------------------------------------------------------------- #
# t() · inner() · 스위치 · 계정 언어
# --------------------------------------------------------------------------- #
def test_t_korean_is_the_same_text_with_slots_filled():
    assert lang.t("작업 중") == "작업 중" and lang.t("도면 {n}장", "ko", n=3) == "도면 3장"
    assert lang.t("표에 없는 글 {n}", "en", n=2) == "표에 없는 글 2"  # 표에 없으면 받은 글 그대로(빈칸 · 열쇠 이름 없음)
    assert lang.t("{name} 취소", "ko", name="{n}장") == "{n}장 취소"  # 사람이 적은 값 안의 중괄호는 다시 채우지 않는다


def test_t_english_and_plural():
    assert lang.t("작업 중", "en") == "In progress"
    assert lang.t("도면 {n}장", "en", n=1) == "1 drawing" and lang.t("도면 {n}장", "en", n=3) == "3 drawings"
    assert lang.t("{n}일 지남", "en", n=1) == "1 day ago" and lang.t("{n}일 지남", "en", n=2) == "2 days ago"
    assert lang.t("{level} — {when}, 아직 {where}", "en", level="Late", when="install tomorrow", where="on hold before start") \
        == "Late — install tomorrow, on hold before start"  # 시안 글 그대로


def test_inner_lowers_only_english_first_letter():
    assert lang.inner("Tomorrow", "en") == "tomorrow" and lang.inner("Install", "en") == "install"
    assert lang.inner("D-3", "en") == "D-3" and lang.inner("내일", "ko") == "내일" and lang.inner("Tomorrow", "ko") == "Tomorrow"


@pytest.mark.parametrize("value", [None, "", "off", "false", "0"])
def test_switch_is_off_by_default_and_for_off_words(monkeypatch, value):
    monkeypatch.delenv(lang.SWITCH_ENV, raising=False)
    if value is not None:
        monkeypatch.setenv(lang.SWITCH_ENV, value)
    assert lang.SWITCH_ENV == "FOMS_PRODUCTION_LANG" and lang.enabled() is False


def test_user_lang_needs_switch_and_en_column(monkeypatch):
    from types import SimpleNamespace as NS
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    assert [lang.user_lang(NS(production_lang=v)) for v in ("en", None, "ko", "EN", "fr")] == ["en", "ko", "ko", "ko", "ko"]
    assert lang.user_lang(None) == "ko"
    monkeypatch.setenv(lang.SWITCH_ENV, "off")
    assert lang.user_lang(NS(production_lang="en")) == "ko"  # 꺼짐 = 칸이 영어여도 한글
    assert [lang.normalize_lang(v) for v in ("ko", " EN ", "fr", None)] == ["ko", "en", None, None]
    assert (lang.column_value("en"), lang.column_value("ko")) == ("en", None)


def test_switch_is_read_in_one_place_only():
    literals = (f'"{lang.SWITCH_ENV}"', f"'{lang.SWITCH_ENV}'")
    hits = [p for p in (ROOT / "foms").rglob("*.py") if any(lit in p.read_text(encoding="utf-8") for lit in literals)]
    assert sorted(p.relative_to(ROOT).as_posix() for p in hits) == [
        "foms/areas/production_base/service/lang.py", "foms/services/production/lang.py"]  # 새 코드와 옛 코드에 한 번씩


def test_script_words_only_for_english():
    assert lang.script_words("ko") is None
    words = lang.script_words("en")
    # 위 줄 한 줄(12-03 실측 — 'Just updated' 가 1280 위 줄을 두 줄로 꺾었다) · 스크립트가 그린 조각도 같은 표로 바꾸게 틀 표(WORDS)까지 싣는다
    assert words["방금 받음"] == "Updated" and set(words) == set(SCRIPT) | set(WORDS)
    assert words["{n}장"] == ["{n} drawing", "{n} drawings"]  # 수 갈림은 JSON 목록


_SLOT_SAMPLES = {"part": "재단", "wd": "월", "word": "시공", "state": "제작 대기", "rel": "내일", "k": "제작 대기"}


def _korean_lines() -> list[str]:
    """영어 표의 열쇠마다 자리를 채운 글. 숫자 1과 3을 넣어 수 갈림도 지나고, 표에 없는 글 · 이름 · 두 문장도 섞는다."""
    lines = [lang.SLOT_RE.sub(lambda m: _SLOT_SAMPLES.get(m[1], n), key) for key in {**WORDS, **SCRIPT} for n in ("1", "3", "가짜이름")]
    return lines + ["", " ", "표에 없는 글", "[재단 완료]를 눌러 주세요. 표에 없는 글.", "재단 1장 · 조립 3장", "도면 1 · 2 바뀜", "도면 1/3",
                    "abc", "  제작 대기  ", "가짜이름 외 2명"]


def test_new_tables_hold_the_same_words_in_the_same_order():
    assert list(new_lang_en.WORDS.items()) == list(WORDS.items()) and list(new_lang_en.SCRIPT.items()) == list(SCRIPT.items())
    assert [(p.pattern, *rest) for p, *rest in new_lang._PATTERNS] == [(p.pattern, *rest) for p, *rest in lang._patterns()]


def test_new_lang_changes_every_line_the_same():
    """새 코드는 표의 모든 글을 옛 코드와 똑같이 바꾼다. 두 번째에는 기억해 둔 답을 쓰는데, 그것도 같다."""
    scopes, changed = ("", lang.CARD_SCOPE, lang.STRIP_SCOPE, lang.TAB_SCOPE), 0
    for line in _korean_lines() * 2:
        page = f'<b title="{line}">{line}</b><i translate="no">{line}</i><br>{line}'
        for scope in scopes:
            old = lang.tr_text(line, "en", scope)
            assert new_lang.tr_text(line, "en", scope) == old, (line, scope)
            assert new_lang.tr_html(page, "en", scope) == lang.tr_html(page, "en", scope), (line, scope)
            changed += old != line
        block = {"text": line, "why": line, "code": "가짜"}
        for code in ("en", "ko"):
            assert new_lang_reply.reply_text(line, code) == lang_reply.reply_text(line, code), line
            assert new_lang_reply.localize_block(dict(block), code) == lang_reply.localize_block(dict(block), code), line
        assert new_lang_reply.detail_words(line) == lang_reply.detail_words(line), line
    assert changed > 1000  # 바뀌지 않는 글만 견준 것이 아니다


def test_new_bound_lang_is_the_same():
    for code in (None, "ko", "en"):
        answers = []
        for bind, bound in ((lang.bind_lang, lang.bound_lang), (lambda c: new_lang.bind_lang(g, c), lambda: new_lang.bound_lang(g))):
            with Flask(__name__).test_request_context("/"):
                answers.append((bind(code) if code else None, bound()))
        assert answers[0] == answers[1], code
