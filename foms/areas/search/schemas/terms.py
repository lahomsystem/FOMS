"""검색어를 낱말로 나누고 초성 · 네 자리 숫자인지 가린다."""

from __future__ import annotations

from foms.services.erp_display import _normalize_for_search

_CHOSUNG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"


def _compact(text: str | None) -> str:
    """견줄 때 쓰도록 빈칸을 없앤다."""
    normalized = _normalize_for_search(text)
    return "".join(normalized.split()).lower()


def _search_tokens(query: str | None) -> list[str]:
    """
    검색어를 빈칸에서 나눈 낱말. "부평구 인천" 으로 쳐도 "인천 부평구" 를 찾게 낱말마다 따로 찾는다.
    """
    normalized = _normalize_for_search(query)
    return [tok for tok in normalized.split() if tok]


def _is_four_digit_query(query: str) -> bool:
    """숫자 4자리 한 낱말인지."""
    q = (query or "").strip()
    return len(q) == 4 and q.isdigit()


def _to_chosung(text: str) -> str:
    """한글 낱자마다 첫소리만 뽑아 잇는다."""
    out: list[str] = []
    for char in text:
        if "가" <= char <= "힣":
            index = (ord(char) - ord("가")) // 588
            out.append(_CHOSUNG[index])
        elif char in _CHOSUNG:
            out.append(char)
        else:
            out.append(char.lower())
    return "".join(out)


def is_chosung_query(query: str) -> bool:
    """찾는 말이 첫소리로만 되어 있는가(예: ㄱㅁㅇ)."""
    compact = _compact(query)
    return bool(compact) and all(ch in _CHOSUNG for ch in compact)
