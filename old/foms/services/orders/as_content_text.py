"""지금 AS 건의 내용 글(평문) — 최신 메모 → 접수 내용 → 옛 ``shipment.as_content`` 순.

출고 화면(``shipment_dashboard_display``)은 메모부터(current_as_content_text), 생산 줄(``production.as_row``)은 접수 내용만(as_reception_text), 생산 첫 화면 AS 줄(``revisit_rows``) · 작업 시트(``as_sheet``)는 접수 → 메모(as_factory_text)를 쓴다. 공장 화면 셋은 모두 돈 글을 뺀다(without_money).
가벼운 모듈만 가져온다 — 생산 읽기 모델이 함수 안 불러오기 없이 가져올 수 있게(2026-12-07 출고 표시 모듈에서 옮김).
"""
from __future__ import annotations

import re
from typing import Any

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.orders.as_cycle_service import LEGACY_BRIDGE_ORIGIN, current_cycle
from foms.services.orders.as_log import current_reception_entry, latest_client_log_text

#: 사무실 돈 글 — 공장 화면 사유에는 안 보인다(사장님 2026-12-22 시안 ① "입금 · 금액 글이 공장에 보이지 않게").
_MONEY_RE = re.compile(r"\d\s*(?:만\s*)?원(?!판|목|형|단|래|상|위치)|\d\s*만(?![가-힣])|\d\s*천\s*원|₩|입금|결제|결재|계좌|환불|비용|금액|송금|이체|잔금|계약금|선금|현금|추가금|출장비|유상\s*청구")
#: '원'도 돈 말도 없는 숫자('950,820')는 치수일 때가 있어(운영 #5507 · #3884) 돈으로 보지 않는다.
#: 돈 글 옆에 붙는 말 — 돈 글과 나란할 때만 함께 뺀다(혼자면 남긴다).
_MONEY_SIDE_RE = re.compile(r"(?:유상|무상|유료|총|추가|별도|AS|A/S|카드로?|청구|안내|확인|완료|예정|결제|받음|받기로?|받고|받을|함|하기로|했음|긁음|후|[\d,]+)[.,!]*", re.I)
#: 고장 · 할 일 말 — 돈 글을 떼고 남은 글에 이 말이 있어야 사유로 남긴다(손님 이름 · 계좌번호 조각이 새지 않게).
_WORK_RE = re.compile(r"문짝|도어|서랍|레일|경첩|힌지|손잡이|선반|다리|상판|싱크|수전|후드|몰딩|걸레받이|판넬|패널|필름|엣지|거울|유리|쇼바|댐퍼|옷봉|옷걸이|행거|마감|조명|콘센트|타공"
                      r"|교체|교환|수리|수정|보수|보강|제작|재시공|설치|추가\s*시공|조정|조절|처짐|처지|파손|깨짐|깨진|찍힘|스크래치|기스|벌어|들뜸|들뜬|휨|휘어|누수|소음|불량|오염|변색|간격|단차|누락|안\s*닫|안\s*열|안\s*맞|고장|흔들|떨어"
                      r"|실리콘|구멍|메우|뒤판|뒷판|옆판|코너장|상부장|하부장|키큰장|신발장|붙박이|화장대|뜯어|뜯김|뜯긴|갈라|터짐|터진|부러|부서|빠짐|빠진|이탈|벗겨|까짐|긁힘|삐걱|곰팡|수평|철거|나사|피스|브라켓|자석")
_PIECE_RE = re.compile(r",\s+|\s*(?:(?<!\d)/|/(?!\d)|·)\s*|(?<!\d)\.\s+")  # 숫자 사이 '/'(12/18)는 날짜라, 숫자 뒤 '.'(2. )은 차례 번호라 나누지 않는다
_PAREN_RE = re.compile(r"\(([^()]*)\)")
#: 날짜 글 — 이것만 남은 글은 사유가 아니다(사장님 2026-12-22 "날짜만 남으면 안 보이기"). '800*2000' 같은 치수는 날짜가 아니라 남긴다.
_DATE_RE = re.compile(r"(?<!\d)(?:(?:\d{4}|\d{2})[./-]\s*)?\d{1,2}[./-]\s*\d{1,2}(?!\d)|(?:\d{1,2}\s*월\s*)?\d{1,2}\s*일(?![가-힣])|[월화수목금토일]요일|\(\s*[월화수목금토일]\s*\)")


def current_as_content_text(sd: dict[str, Any]) -> str:
    """주문 JSON에서 현재 AS 건의 최신 메모 또는 접수 내용을 일반 텍스트로 반환한다."""
    cycle = current_cycle(sd) or {}
    cycle_id = cycle.get("cycle_id")
    # 레거시 전환은 진행 중인 건을 이어 가므로 전환 전에 쓴 메모도 포함한다.
    cycle_ids = (cycle_id, None) if cycle.get("origin") == LEGACY_BRIDGE_ORIGIN else (cycle_id,)
    memo = latest_client_log_text(sd, log_type="memo", cycle_ids=cycle_ids)
    memo_text = as_content_html_to_text(memo, already_sanitized=True)
    if memo_text:
        return memo_text

    return as_reception_text(sd)


def _strip_money(piece: str) -> str:
    """돈 글이 든 토막에서 돈 말(과 그 옆말)만 떼고 남은 고장 · 할 일 글. 남은 글에 그런 말이 없으면 빈 글."""
    piece = re.sub(r"(\d\s*만)\s*(\d+\s*천)\s*원", lambda m: re.sub(r"\s", "", m.group(0)), piece)  # '5만 5천 원' → '5만5천원'
    piece = re.sub(r"(\d)\s*만\s*원", r"\1만원", re.sub(r"(\d)\s+원(?!판|목|형|단|래|상|위치)", r"\1원", piece))
    kept: list[str] = []
    run: list[str] = []  # 돈 말 · 옆말이 이어진 덩어리 — 돈 말이 하나라도 있으면 통째로 뺀다
    for word in [*piece.split(), ""]:
        if word and (_MONEY_RE.search(word) or _MONEY_SIDE_RE.fullmatch(word)):
            run.append(word)
            continue
        if any(_MONEY_RE.search(w) for w in run):
            run = [head for w in run if (head := w.split("비용")[0]) != w and _WORK_RE.search(head)]  # '교체비용' → '교체'
        kept += run + ([word] if word else [])
        run = []
    left = " ".join(kept)
    return left if _WORK_RE.search(left) and not re.search(r"\d{6,}|\d{2,}-\d{2,}-\d+", left) else ""


def _strip_pieces(text: str) -> str:
    """토막마다 돈 글을 뗀 글(토막 사이는 쉼표)."""
    pieces = (_strip_money(p) if _MONEY_RE.search(p) else p.strip() for p in _PIECE_RE.split(text))
    return ", ".join(p for p in pieces if p)


def _strip_paren(match: re.Match[str]) -> str:
    """괄호 하나 — 돈 글이 있으면 안에서 돈 글만 떼고, 남는 글이 없으면 괄호째 뺀다."""
    if not _MONEY_RE.search(match.group(1)):
        return match.group(0)
    inner = _strip_pieces(match.group(1))
    return f"({inner})" if inner else ""


def without_money(text: str) -> str:
    """공장 화면에 보일 글 — 돈 글만 빼고 고장 · 할 일 글은 남긴다. 돈 글이 없는 줄은 그대로 둔다."""
    lines = []
    for line in text.splitlines():
        if _MONEY_RE.search(line):
            line = _PAREN_RE.sub(_strip_paren, line)
        if _MONEY_RE.search(line):  # 괄호 밖에도 돈 글이 있을 때만 토막을 나눈다
            line = _strip_pieces(line)
        if line.strip():
            lines.append(line.strip())
    return "\n".join(lines)


def _date_only(text: str) -> bool:
    """날짜 말고는 아무 글도 없는가(빈 글도 참)."""
    return not re.sub(r"[\s.,:;()\[\]~·/-]", "", _DATE_RE.sub("", text))


def as_factory_text(sd: dict[str, Any]) -> str:
    """공장 화면 AS 사유 — 돈 글을 뺀 접수 내용, 비었으면 이 AS 건 메모를 새것부터 보아 돈 글을 뺀 뒤 남는 첫 글(날짜만 남으면 건너뛴다). 없으면 빈 글."""
    reception = without_money(as_reception_text(sd))
    if not _date_only(reception):
        return reception
    cycle = current_cycle(sd) or {}
    cycle_ids = (cycle.get("cycle_id"), None) if cycle.get("origin") == LEGACY_BRIDGE_ORIGIN else (cycle.get("cycle_id"),)
    entries = (sd.get("shipment") or {}).get("as_log")
    memos = [(str(e.get("ts") or ""), i, e) for i, e in enumerate(entries if isinstance(entries, list) else [])
             if isinstance(e, dict) and e.get("type") == "memo" and e.get("deleted") is not True and e.get("legacy") is not True
             and e.get("cycle_id") in cycle_ids]
    for _ts, _i, entry in sorted(memos, key=lambda m: m[:2], reverse=True):
        text = without_money(as_content_html_to_text(entry.get("text"), already_sanitized=True))
        if not _date_only(text):
            return text
    return ""


def as_reception_text(sd: dict[str, Any]) -> str:
    """지금 AS 건의 접수 내용(= AS 사유)만 — 메모는 빼고 접수 → 옛 ``shipment.as_content`` 순.

    메모에는 입금 · 금액 같은 사무실 글이 섞여서, 생산 날짜 장의 'AS' 묶음 사유 칸은 이것을 쓴다(2026-12-21).
    """
    reception = current_reception_entry(sd) or {}
    reception_text = as_content_html_to_text(reception.get("text"), already_sanitized=True)
    if reception_text:
        return reception_text
    return as_content_html_to_text((sd.get("shipment") or {}).get("as_content"))
