"""새 CSS 가 선택자마다 옛 CSS 와 같은 선언을 주는지 본다. 겹치는 선언을 묶어도 화면이 달라지지 않아야 한다."""

import re
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
OLD = ROOT / "static/css/contexts/drawing"
NEW = ROOT / "frontend/drawing_wizard/css"
Rules = dict[tuple[str, str], dict[str, str]]


def _joined(path: Path) -> str:
    """`@import` 를 그 자리에 펼친 글."""
    return re.sub(r"@import '\./(.+?)';", lambda found: _joined(path.parent / found[1]), path.read_text(encoding="utf-8"))


def _split(text: str, mark: str = ",") -> list[str]:
    """괄호 밖의 쉼표로만 가른다."""
    return [" ".join(part.split()) for part in re.split(mark + r"(?![^(]*\))", text) if part.strip()]


def _read(text: str, media: str, rules: Rules) -> None:
    at = 0
    while (start := text.find("{", at)) >= 0:
        head, depth, end = text[at:start].split(";")[-1].strip(), 1, start + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        body = text[start + 1:end - 1]
        if head.startswith("@media"):
            for one in _split(head.removeprefix("@media")):
                _read(body, one, rules)
        else:
            for selector in _split(head):
                for line in _split(body, ";"):
                    name, _, value = line.partition(":")
                    rules[media, selector].pop(name.strip(), None)
                    rules[media, selector][name.strip()] = value.strip()
        at = end


def _rules(path: Path) -> Rules:
    text = re.sub(r"/\*.*?\*/", "", _joined(path), flags=re.S)
    named = dict(re.findall(r"(--dws-thumb-[a-z]+): (.+?);", text))
    text = re.sub(r"--dws-thumb-[a-z]+: .+?;", "", text)
    rules: Rules = defaultdict(dict)
    _read(re.sub(r"var\((--dws-thumb-[a-z]+)\)", lambda found: named[found[1]], text), "", rules)
    return rules


@pytest.mark.parametrize("name", ["wizard.css", "wizard-v2.css", "wizard-as.css"])
def test_every_selector_gets_the_same_declarations(name: str) -> None:
    old, new = _rules(OLD / name), _rules(NEW / name)
    assert old.keys() == new.keys()
    assert {key: (old[key], new[key]) for key in old if old[key] != new[key]} == {}
