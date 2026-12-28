"""생산 화면 꾸밈을 값으로 읽는 도구(`tests/support/production_css.py`)가 맞게 읽는지 본다.

이 도구가 잘못 읽으면 꾸밈 시험이 고장을 못 보고 그냥 통과한다.
"""
from __future__ import annotations

import re

import pytest

from tests.support import production_css as css

SAMPLE = """
/* .gone { color: red; } */
:root { --a: #112233; --b: var(--a); --c: var(--none, #445566); --d: var(--none, calc(1px + 2px)); }
.box, .side > .box:is(.on, .off) { color: var(--b); font-size: calc(15px * var(--foms-fs, 1)); content: "a; } b"; }
.box{ color : #abcdef }
@keyframes blink { from { opacity: 0; } to { opacity: 1; } }
@media (max-width: 900px) { .box { color: #000000; } @supports (gap: 1px) { .deep { gap: 4px; } } }
"""
NARROW = "@media (max-width: 900px)"


@pytest.fixture
def read(monkeypatch):
    """이 글을 꾸밈 파일인 것처럼 읽게 한다."""
    def use(text: str) -> None:
        monkeypatch.setattr(css, "rules", lambda name: css.parse(text))
        css.tokens.cache_clear()
    yield use
    css.tokens.cache_clear()


@pytest.fixture
def sample(read):
    read(SAMPLE)


def test_조건_밖과_안의_값을_가르고_나중_것을_돌려준다(sample):
    assert css.value("x", ".box", "color") == "#abcdef"
    assert css.value("x", ".box", "color", within=NARROW) == "#000000"
    assert css.value("x", ".deep", "gap") is None and css.value("x", ".deep", "gap", within=f"{NARROW} > @supports (gap: 1px)") == "4px"
    assert css.value("x", ".box", "color", within="@media (max-width: 90px)") is None  # 비슷한 조건을 같다고 보지 않는다
    assert css.value("x", ".gone", "color") is None and css.value("x", ".box", "gap") is None


def test_괄호와_따옴표_안의_글에_속지_않는다(sample):
    assert css.value("x", ".side>.box:is(.on, .off)", "content") == '"a; } b"'
    assert [len(css.rules_for("x", ".box")), len(css.mentions("x", "box")), len(css.mentions("x", "bo"))] == [3, 3, 0]


def test_크기와_색을_끝까지_풀어_준다(sample):
    size = css.value("x", ".box", "font-size")
    assert css.px(size) == 15.0 and css.scales(size) and not css.scales("15px")
    assert css.color("x", ".side > .box:is(.on, .off)") == "#112233"
    assert css.tokens("x") == {"--a": "#112233", "--b": "#112233", "--c": "#445566", "--d": "calc(1px + 2px)"}
    assert css.px("3px solid var(--a)") == 3.0 and css.px("auto calc(84px * var(--foms-fs, 1))") == 84.0
    assert [css.px(val) for val in (".5px", "-4px", "2px solid #e5e7eb", "1px solid rgb(0 0 0 / 10%)")] == [0.5, -4.0, 2.0, 1.0]


@pytest.mark.parametrize("val", ["auto", "0", "4px 12px", "4px 1rem", "0 12px", "12px 50%", "calc(2 * 20px)", "max(44px, 2rem)", "var(--a, 4px)", None])
def test_크기_하나로_읽을_수_없으면_실패한다(val):
    with pytest.raises(AssertionError, match="크기 하나로 읽을 수 없는 값"):
        css.px(val)


@pytest.mark.parametrize(("text", "prop", "within"), [
    (".box { border-color: red; } .box { border: 1px solid blue; }", "border-color", ""),
    (".box { border: 1px solid blue; }", "border-color", ""),
    (".box { padding: 0; padding-top: 4px; padding: 0; }", "padding-top", ""),
    (NARROW + " { .box { color: red; } } .box { color: blue; }", "color", NARROW),
    (NARROW + " { .box { color: red; } } @media (pointer: coarse) { .box { color: blue; } }", "color", NARROW),
    (NARROW + " { @supports (gap: 1px) { .box { color: red; } } .box { color: blue; } }", "color", f"{NARROW} > @supports (gap: 1px)"),
])
def test_화면에서_지는_값이면_돌려주지_않고_알린다(read, text, prop, within):
    read(text)
    with pytest.raises(AssertionError, match="에 밀립니다"):
        css.value("x", ".box", prop, within=within)


def test_다른_조건이_앞에_있으면_나중에_적은_쪽을_돌려준다(read):
    read(f"@media (pointer: coarse) {{ .box {{ color: blue; }} }} {NARROW} {{ .box {{ color: red; }} }}")
    assert css.value("x", ".box", "color", within=NARROW) == "red" and css.value("x", ".box", "color") is None


@pytest.mark.parametrize("text", [
    ".box { display: none !important; } .box { display: block; }",
    ".box { display: block; } .box { display: none !important; }",
    f".box {{ display: none !important; }} {NARROW} {{ .box {{ display: block; }} }}",
    f"@media (pointer: coarse) {{ .box {{ display: none !important; }} }} {NARROW} {{ .box {{ display: block; }} }}",
])
def test_important_가_끼면_돌려주지_않고_알린다(read, text):
    read(text)
    with pytest.raises(AssertionError, match="!important"):
        css.value("x", ".box", "display", within=NARROW if NARROW in text else "")


def test_이름만_비슷한_속성은_겹친다고_보지_않는다(read):
    read(".box { border: 1px solid blue; flex: none; overflow: hidden; border-radius: 4px; flex-wrap: wrap; overflow-wrap: anywhere; }"
         f".box {{ color: blue; }} {NARROW} {{ .box {{ color: red; }} }}")
    assert [css.value("x", ".box", prop) for prop in ("border", "flex", "overflow", "color")] == ["1px solid blue", "none", "hidden", "blue"]
    assert css.value("x", ".box", "color", within=NARROW) == "red"
    read(".box { border-color: red; } .box { border: 1px solid blue; }")
    assert css.value("x", ".box", "border-color", "border") == "1px solid blue"  # 둘을 함께 물으면 이긴 쪽을 준다


def test_정해지지_않은_토큰의_색은_실패한다(read):
    read(".box { color: var(--none); }")
    with pytest.raises(AssertionError, match="정해지지 않은 토큰"):
        css.color("x", ".box")
    with pytest.raises(AssertionError, match="서로를 가리킵니다"):
        css.resolve("var(--a)", {"--a": "var(--b)", "--b": "var(--a)"})


@pytest.mark.parametrize("path", sorted(css.CSS_DIR.glob("*.css")), ids=lambda p: p.name)
def test_생산_화면_파일의_규칙을_하나도_빠뜨리지_않는다(path):
    text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r'"[^"\n]*"', '""', text)
    text = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", text)
    assert len(css.rules(path.name)) == len(re.findall(r"(?:^|[{}])\s*[^{}@]+\{", text)) > 0
