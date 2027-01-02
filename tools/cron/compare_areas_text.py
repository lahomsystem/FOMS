"""받은 답을 견줄 꼴로 바꾸고, 로그에 적어도 되는 모양만 남긴다. 손님 이름 · 전화 · 금액이 로그에 남지 않게 하는 곳이다."""
from __future__ import annotations

import json
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

AREAS = Path(__file__).resolve().parents[2] / "foms" / "areas"

#: 화면에 보이지 않는 것.
_UNSEEN = {"script", "style", "template", "noscript", "head"}
#: 이 태그는 글줄을 끊지 않는다. 나머지는 모두 줄을 나눈다.
_INLINE = {"a", "abbr", "b", "bdi", "code", "em", "i", "label", "mark", "small", "span", "strong", "sub", "sup", "time", "u"}
#: 값을 그대로 적어도 되는 칸. 고르는 말과 날짜뿐이라 손님을 알 수 없다.
_OPEN_KEYS = {"period", "month", "date", "status", "stage", "tab", "view", "mode", "range", "mine"}
_OPEN_VALUE = re.compile(r"[a-z_]{0,16}|\d{4}-\d\d(-\d\d)?")
_JSON_KEY = re.compile(r'\s*"([a-z_]+)": ')


class _Seen(HTMLParser):
    """눈에 보이는 글과 입력 칸에 든 값을 줄로 모은다."""

    def __init__(self) -> None:
        super().__init__()
        self.pieces: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.hidden += tag in _UNSEEN
        if tag not in _INLINE:
            self.pieces.append("\n")
        given = dict(attrs)
        if tag == "input" and given.get("type") != "hidden":
            self.pieces.append(f"[{given.get('value') or given.get('placeholder') or ''}]")

    def handle_endtag(self, tag: str) -> None:
        self.hidden = max(0, self.hidden - (tag in _UNSEEN))
        if tag not in _INLINE:
            self.pieces.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.pieces.append(re.sub(r"\s+", " ", data))


def seen_text(html: str) -> str:
    """화면의 눈에 보이는 글. 빈 줄은 뺀다."""
    reader = _Seen()
    reader.feed(html)
    reader.close()
    lines = (re.sub(r" +", " ", line).strip() for line in "".join(reader.pieces).split("\n"))
    return "\n".join(filter(None, lines))


def left_after(body: str, without: tuple[str, ...]) -> str:
    """일부러 바꾼 글과 부를 때마다 달라지는 칸(`without` 의 정규식과 통째로 맞는 줄)을 지운 나머지. JSON 은 칸마다 한 줄로 편다."""
    if not without:
        return body
    known = re.compile("|".join(f"(?:{one})" for one in without))
    return "\n".join(line for line in _lines(body) if not known.fullmatch(line))


def masked(path: str) -> str:
    """주소의 모양. 번호와, 고르는 말 · 날짜가 아닌 값을 가린다."""
    parts = urlsplit(path)
    asked = [f"{key}={value if key in _OPEN_KEYS and _OPEN_VALUE.fullmatch(value) else '…'}"
             for key, value in parse_qsl(parts.query, keep_blank_values=True)]
    place = re.sub(r"\d+", "0", re.sub(r"(?:%[0-9A-Fa-f]{2}|[^\x00-\x7f])+", "…", parts.path))
    return place + ("?" + "&".join(asked) if asked else "")


def _lines(body: str) -> list[str]:
    """JSON 이면 칸마다 한 줄, 아니면 있는 줄 그대로."""
    try:
        return json.dumps(json.loads(body), ensure_ascii=False, indent=1).splitlines()
    except ValueError:
        return body.splitlines()


def changed_lines(old: str, new: str) -> list[str]:
    """한쪽에만 있는 줄. 줄 차례만 바뀌었으면 비어 있다."""
    was, now = Counter(_lines(old)), Counter(_lines(new))
    return [f"-{line}" for line in (was - now).elements()] + [f"+{line}" for line in (now - was).elements()]


def words_of(area: str) -> set[str]:
    """구역의 코드에 적힌 영문 낱말. 자료에서 온 말과 코드에서 온 말을 가르는 데 쓴다."""
    return {word for path in (AREAS / area).rglob("*.py") for word in re.findall(r"[a-z_]+", path.read_text(encoding="utf-8"))}


def shape(line: str, known: set[str]) -> str:
    """`changed_lines` 가 준 줄의 모양. 코드에 적힌 칸 이름만 남기고 글과 숫자를 가린다."""
    sign, text = line[0], line[1:]
    found = _JSON_KEY.match(text)
    name = f'"{found[1]}": ' if found and found[1] in known else ""
    rest = text[found.end():] if found and name else text.strip()
    hidden = re.sub(r"[^\W\d_]+", lambda word: "a" if word[0].isascii() else "가", re.sub(r"\d+(?:[,.]\d+)*", "0", rest))
    return f"{sign} {name}{hidden}"[:120]
