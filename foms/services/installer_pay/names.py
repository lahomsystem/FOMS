"""설치 시공비 — 붙여 쓴 시공자 이름 나누기(설계서 §5.10 '붙여 쓴 이름 나누기', 12-09 사장님 답 "자동으로 나누기").

시공자 칸 이름 하나가 명단(출고 설정 시공자 · AS 기사 · 별도 시공 상자)에 없으면, 명단 이름으로 앞에서부터 가장 긴 이름부터
맞춰 자른다. 사이의 쉼표 · 띄어쓰기 · 괄호는 건너뛴다. 이름 바로 뒤 숫자(괄호 안이든 아니든, 쉼표로 이은 것도)는 그 주문의
품목 번호(1부터, 취소 품목을 뺀 화면 차례)이고 숫자 한 글자가 품목 하나다 — '장동준(12)' = 1 · 2번, '고동일145' = 1 · 4 · 5번.

- 숫자가 붙은 이름은 그 품목에만 든다. 숫자가 없는 이름은 같은 칸의 다른 이름과 그 품목을 똑같이 나눈다(모든 품목에 든다).
- 다 자르고 남는 글자가 있거나 품목 번호가 품목 수보다 크면(0 도 같다) 그 칸이 닿는 품목은 '이름을 나누지 못함'이다.
  맞춰 낸 이름은 그대로 쓴다.
- 명단 이름이 하나도 맞지 않는 칸은 나누지 않고 글 그대로 한 사람으로 둔다 — 셈 쪽에서 '설정에 없는 이름'으로 뜬다.

시공비 계산 안에서만 쓴다. 출고 화면 · 주문 자료는 건드리지 않는다. 순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

__all__ = ["ItemNames", "NamePart", "SplitResult", "aliases_from_settings", "names_for_item", "norm_name", "split_name"]

#: 이름 사이에서 건너뛰는 글자 — 쉼표 · 띄어쓰기 · 괄호만(설계서 글자 그대로). 다른 글자는 남는 글자로 본다.
_SKIP = frozenset(" \t\r\n,()，（）")


def norm_name(name: Any) -> str:
    """이름 견줄 열쇠 — 앞뒤 공백 빼고 소문자(출고 화면 시공자 견주기 ``item_workers.norm_name`` 과 같은 규칙)."""
    return str(name or "").strip().lower()


def aliases_from_settings(pay: Any) -> dict[str, str]:
    """시공비 설정 기사님 줄의 옛 이름 → 지금 이름 ``{옛 이름: 지금 이름}``.

    달 계산(명단 ``Roster.aliases``)과 줄 입력 저장(저장 전에 지금 이름으로 바꾸기)이 같이 쓴다 — 둘이 다르게 묶으면
    옛 이름으로 저장한 입력이 다른 사람으로 서거나 같은 자리에 두 번 저장된다.
    """
    aliases: dict[str, str] = {}
    workers = pay.get("workers") if isinstance(pay, Mapping) else None
    for w in workers if isinstance(workers, list) else []:
        if not isinstance(w, Mapping) or not str(w.get("name") or "").strip():
            continue
        for alias in w.get("aliases") or []:
            if str(alias or "").strip():
                aliases[str(alias).strip()] = str(w["name"]).strip()
    return aliases


def _lower_same_len(text: str) -> str:
    """글자 수가 바뀌지 않게 한 글자씩 소문자로(자른 자리를 원래 글에 그대로 대려고)."""
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


@dataclass(frozen=True)
class NamePart:
    """나눈 이름 하나. ``items`` 가 비면 같은 칸의 모든 품목에 든다."""

    name: str
    items: tuple[int, ...] = ()


@dataclass(frozen=True)
class SplitResult:
    """칸 이름 하나를 나눈 결과."""

    source: str                   # 원래 칸 글자
    parts: tuple[NamePart, ...]
    split: bool                   # 명단 이름으로 잘라 냈는가('이름 나눔' 표시)
    leftover: str = ""            # 다 자르고 남은 글자(있으면 '이름을 나누지 못함')

    @property
    def ok(self) -> bool:
        return not self.leftover


@dataclass(frozen=True)
class ItemNames:
    """품목 하나에 드는 이름."""

    names: tuple[str, ...]
    split: bool = False           # 나눈 이름이 들었다
    failed: bool = False          # 나누지 못한 칸이 이 품목에 닿는다
    sources: tuple[str, ...] = ()  # 나눈 칸의 원래 글자(줄을 누르면 보여 줄 것)


def _roster_index(roster: Iterable[Any]) -> tuple[dict[str, str], list[str]]:
    shown: dict[str, str] = {}
    for name in roster or ():
        key = norm_name(name)
        if key and key not in shown:
            shown[key] = str(name).strip()
    return shown, sorted(shown, key=len, reverse=True)


def split_name(text: Any, roster: Iterable[Any]) -> SplitResult:
    """칸 이름 하나를 명단 이름으로 나눈다.

    Args:
        text: 시공자 칸의 이름 하나(예 ``"장동준(12)김우일(3)이교득(45)"``).
        roster: 명단 이름(출고 설정 시공자 · AS 기사 · 별도 시공 상자 · 옛 이름).

    Returns:
        :class:`SplitResult`. 명단에 그대로 있는 이름이나 하나도 맞지 않는 이름은 나누지 않고 한 사람으로 둔다.
    """
    raw = str(text or "").strip()
    if not raw:
        return SplitResult(source="", parts=(), split=False)
    shown, longest_first = _roster_index(roster)
    key = _lower_same_len(raw)
    if norm_name(raw) in shown:
        return SplitResult(source=raw, parts=(NamePart(shown[norm_name(raw)]),), split=False)
    parts: list[NamePart] = []
    leftover: list[str] = []
    i = 0
    while i < len(key):
        if key[i] in _SKIP:
            i += 1
            continue
        match = next((n for n in longest_first if key.startswith(n, i)), None)
        if match is None:
            leftover.append(raw[i])
            i += 1
            continue
        i += len(match)
        numbers: set[int] = set()
        while i < len(key) and ("0" <= key[i] <= "9" or key[i] in _SKIP):
            if "0" <= key[i] <= "9":
                numbers.add(int(key[i]))
            i += 1
        parts.append(NamePart(shown[match], tuple(sorted(numbers))))
    if not parts:
        return SplitResult(source=raw, parts=(NamePart(raw),), split=False)
    return SplitResult(source=raw, parts=tuple(parts), split=True, leftover="".join(leftover))


def names_for_item(cell: Iterable[Any], position: int, item_count: int, roster: Iterable[Any]) -> ItemNames:
    """한 품목에 드는 이름 — 칸의 이름마다 나눈 뒤 이 품목 번호에 맞는 것만 고른다.

    Args:
        cell: 그 품목의 시공자 이름 목록(품목별 시공자 칸, 없으면 주문 시공자 칸).
        position: 이 품목 번호(1부터, 취소 품목을 뺀 화면 차례).
        item_count: 주문의 살아 있는 품목 수.
        roster: 명단 이름.

    Returns:
        :class:`ItemNames` — 이름은 처음 나온 차례, 견줄 열쇠가 같은 이름은 한 번만.
    """
    roster = list(roster or ())
    names: list[str] = []
    seen: set[str] = set()
    split = failed = False
    sources: list[str] = []
    for text in cell or ():
        result = split_name(text, roster)
        if result.split:
            split = True
            sources.append(result.source)
            if not result.ok:
                failed = True
            if any(n < 1 or n > item_count for part in result.parts for n in part.items):
                failed = True
        for part in result.parts:
            if part.items and position not in part.items:
                continue
            key = norm_name(part.name)
            if key and key not in seen:
                seen.add(key)
                names.append(part.name)
    return ItemNames(names=tuple(names), split=split, failed=failed, sources=tuple(sources))
