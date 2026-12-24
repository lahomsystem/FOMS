"""문장으로 채우기 안내(설계서 2026-11-18-brain-sentence-change 5절 표 3판) — 능력 질문(시험지)의 모자란 재료 → 쉬운 말 한 줄.

온톨로지 시험지 화면(``/brain?tab=onto&kind=cq``)의 모자란 줄에서 [문장으로 채우기]를 누르면 승인 대기 화면의 입력 칸으로 온다
(``/brain?tab=inbox&fill=<질문 번호>``). 그 칸 바로 아래에 그 질문(표의 일반화한 질문 — 손님 글이 아니다)과 모자란 것을 한 줄씩
보이는 말이 이 표 **한 곳**이다(화면 길 :mod:`foms.web.brain` 이 읽어 템플릿에 넘기고, 시험지 화면은 :func:`fill_kinds` 로 어느 줄에
링크를 달지 가른다).

- 지식 종류 · 연결 종류마다 (모자란 말 · 적는 예시). 예시는 지어낸 짧은 글이다 — 금액 · 사람 이름 · 손님 글 없음.
- 문장으로 고치기가 **만들 수 없는 것**(:data:`.change_request_model.CREATE_TYPES` 밖 — 가격 규칙 · 사장님 결정 · 기준 답 문구,
  설계서 12절)은 "이 칸으로 못 채워요 — <어디서>" 로 정직하게 적고 예시를 두지 않는다. 채울 수 있나는 손으로 적지 않고
  ``CREATE_TYPES`` 로 가른다(분석기가 바뀌면 안내도 같이 바뀐다 — 시험이 표와 맞춘다).
- ERP 재료(``erp:`` — 주문 · 일정)는 회사 지식으로 채우지 않으므로 안내에 넣지 않는다(시험지 화면이 이미 'ERP 붙으면 풀림'으로 가른다).
- 지식 카드의 '아직 아무 지식에도 안 이어졌어요 — 문장으로 잇기'(설계 글 2026-11-26 온톨로지 잇기 7.4)는 같은 길로
  ``fill=item:<지식 키>`` 를 보낸다 — :func:`fill_item` 이 그 지식 이름으로 입력 칸 글(:data:`LINK_PREFILL`)을 미리 채운다(보는 사람이
  볼 수 있는 지식만 · 이 길만 미리 채운다 — 시험지 길은 예전처럼 채우지 않는다).
- 질문 번호는 표(:data:`.ontology_cqs.CQS`)에 있는 것만 받는다. 무엇이 모자란지는 보는 사람의 보기 범위로 센 점수
  (:func:`.ontology_view.ontology_summary`)에서 읽는다 — 시험지 화면과 같은 수.
"""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainObject
from foms.services.brain.change_request_model import CREATE_TYPES
from foms.services.brain.constants import ALLOWED_LINKS, LINK_KINDS
from foms.services.brain.display import LINK_DISPLAY, TYPE_DISPLAY
from foms.services.brain.labels import pref_of
from foms.services.brain.ontology_cqs import CQS, ERP_NEEDS
from foms.services.brain.ontology_view import ontology_summary
from foms.services.brain.read import visible_clauses
from foms.services.brain.scope import Viewer

__all__ = ["FILL_ID_MAX", "FILL_ITEM", "Hint", "LINK_HINTS", "LINK_PREFILL", "TYPE_HINTS", "fill_hint", "fill_item", "fill_kinds",
           "hint_for", "link_prefill"]

#: 주소 ``fill`` 값 길이 상한(질문 번호는 ``E02`` 꼴 — 더 긴 값은 읽지 않는다).
FILL_ID_MAX = 8
#: 지식 카드에서 온 ``fill`` 값의 머리(``item:<지식 키>`` — 키는 120자까지) · 미리 채우는 글 꼴(사장님이 '…'를 고쳐 적는다).
FILL_ITEM, ITEM_KEY_MAX = "item:", 120
LINK_PREFILL = "'{name}'{object_mark} …에 연결해 줘"


class Hint(NamedTuple):
    """모자란 것 하나의 안내 — 말 · 예시(못 채우는 것이면 ``None``)."""

    gap: str
    example: Optional[str]


#: 지식 종류 → 안내. 문장으로 고치기가 못 만드는 종류(가격 규칙 · 사장님 결정 · 기준 답 문구)는 예시 없이 어디서 채우는지만.
TYPE_HINTS: dict[str, Hint] = {
    "build_rule": Hint("제작 조건이 없습니다. 만들 수 있는 조건과 만들 수 없는 조건을 적어 주세요.",
                       "ㄱ자 코너장은 여닫이 문으로만 만듭니다"),
    "situation": Hint("상황이 없습니다. 고객이 어떤 상황에서 묻는지와 그때 어떻게 하는지 적어 주세요.",
                      "천장에 보가 지나가는 집은 보 아래에 맞춰 장을 나눠 답니다"),
    "spec": Hint("규격이 없습니다. 두께, 깊이, 높이처럼 정해진 크기를 적어 주세요.",
                 "붙박이장 문짝 두께는 18mm입니다"),
    "term": Hint("용어가 없습니다. 고객이 쓰는 말이 무슨 뜻인지 적어 주세요.",
                 "'무몰딩'은 천장과 장 사이에 마감판을 대지 않는 것입니다"),
    "policy": Hint("정책이 없습니다. 고객에게 적용하는 회사 규칙을 적어 주세요.",
                   "시공 뒤 1년 안에 생긴 하자는 무료로 고쳐 드립니다"),
    "fact": Hint("사실이 없습니다. 회사 사정, 업무 분담, 일하는 순서를 있는 그대로 적어 주세요.",
                 "쇼룸은 없고 시공 사례 사진을 보내 드립니다"),
    "product_line": Hint("제품 라인이 없습니다. 판매하는 제품 종류를 적어 주세요.",
                         "드레스룸 시스템장도 판매합니다"),
    "option": Hint("옵션이 없습니다. 추가하거나 고를 수 있는 것을 적어 주세요.",
                   "붙박이장에 LED 조명을 추가할 수 있습니다"),
    "process_step": Hint("공정 단계가 없습니다. 일하는 순서의 한 단계를 적어 주세요.",
                         "실측 다음에는 도면 확인 단계가 있습니다"),
    "price_rule": Hint("가격 규칙은 이 입력란으로 채울 수 없습니다. 금액은 견적 계산기에서 수정하고, 가격 규칙 항목은 Claude에게 "
                       "말씀해 주세요.", None),
    "owner_decision": Hint("사장님 결정은 이 입력란으로 채울 수 없습니다. 결정 내용을 Claude에게 말씀해 주시면 결정 기록과 함께 등록합니다.", None),
    "template": Hint("기준 답 문구는 이 입력란으로 채울 수 없습니다. 고객에게 나가는 문구라 Claude에게 말씀해 주세요.", None),
}

#: 연결 종류 → 안내. 괄호 안은 시험지 화면의 이름(같은 것을 찾을 수 있게).
LINK_HINTS: dict[str, Hint] = {
    "requires": Hint("'필요' 연결이 없습니다. 무엇을 하려면 무엇이 꼭 함께 있어야 하는지 적어 주세요.",
                     "상부장 LED 조명은 콘센트 옵션이 꼭 함께 있어야 합니다"),
    "excludes": Hint("'제외' 연결이 없습니다. 함께 할 수 없는 두 가지를 적어 주세요.",
                     "미닫이 문은 ㄱ자 코너장에 달 수 없습니다"),
    "at_step": Hint("'공정 단계' 연결이 없습니다. 정책이나 사실이 일의 어느 단계에서 쓰이는지 적어 주세요.",
                    "잔금은 시공을 마친 날에 받습니다"),
    "applies_to": Hint("'적용' 연결이 없습니다. 규칙이 어느 제품이나 옵션에 적용되는지 적어 주세요.",
                       "무몰딩 조건은 붙박이장에만 적용됩니다"),
    "broader": Hint("'상위 항목' 연결이 없습니다. 좁은 것이 어느 넓은 것에 속하는지 적어 주세요.",
                    "ㄱ자 코너장은 붙박이장의 한 종류입니다"),
    "decided_by": Hint("'근거 결정' 연결이 없습니다. 어느 사장님 결정으로 정한 정책인지 적어 주세요. "
                       "그 결정이 회사 지식에 있어야 연결할 수 있습니다.",
                       "리뷰 적립 정책은 지난달 사장님 결정으로 정했습니다"),
    "value_from": Hint("'값 출처' 연결이 없습니다. 값을 어느 계산기나 설정에서 가져오는지 적어 주세요. "
                       "그 계산기나 설정이 회사 지식에 있어야 연결할 수 있습니다.",
                       "도어를 추가할 때 금액은 견적 계산기의 도어 항목에서 가져옵니다"),
}


def _type_fillable(item_type: str) -> bool:
    return item_type in CREATE_TYPES and item_type in TYPE_HINTS


def _link_fillable(kind: str) -> bool:
    return kind in LINK_KINDS and kind in LINK_HINTS and bool(ALLOWED_LINKS[kind][0])


def fill_kinds() -> dict[str, list[str]]:
    """문장으로 채울 수 있는 지식 종류 · 연결 종류 — 시험지 화면이 줄마다 링크를 달지 가른다(``data-fill-kinds``)."""
    return {"types": sorted(t for t in TYPE_HINTS if _type_fillable(t)),
            "links": sorted(k for k in LINK_HINTS if _link_fillable(k))}


def hint_for(*, item_type: Optional[str] = None, kind: Optional[str] = None) -> dict[str, Any]:
    """모자란 것 하나 → ``{"gap", "example", "fillable"}``. 표에 없는 종류는 화면 이름으로 짧게(못 채움)."""
    if item_type is not None:
        hint, fillable = TYPE_HINTS.get(item_type), _type_fillable(item_type)
    else:
        hint, fillable = LINK_HINTS.get(kind or ""), _link_fillable(kind or "")
    if hint is None:
        label = TYPE_DISPLAY.get(item_type or "", LINK_DISPLAY.get(kind or "", (item_type or kind or "",)))[0]
        return {"gap": f"{label}: 지식 부족", "example": None, "fillable": False}
    return {"gap": hint.gap, "example": hint.example if fillable else None, "fillable": fillable}


def _known_id(raw: Any) -> Optional[str]:
    code = str(raw or "").strip()[:FILL_ID_MAX]
    return code if any(cq.cq_id == code for cq in CQS) else None


def fill_hint(session: Any, viewer: Viewer, raw_id: Any, *, today: datetime.date) -> Optional[dict[str, Any]]:
    """입력 칸 아래 안내 — 표에 없는 번호면 ``None``(안내 없이 지금 칸 그대로).

    Args:
        session: 읽기 세션.
        viewer: 보는 사람(점수는 그 사람의 보기 범위로 센다 — 시험지 화면과 같은 수).
        raw_id: 주소의 ``fill`` 값.
        today: KST 오늘.

    Returns:
        ``{"id", "question", "gaps": [{"gap", "example", "fillable"}], "example"}`` — 회사 지식 재료(ERP 밖)만, 표의 차례
        (필요한 종류 → 연결). ``example`` 은 채울 수 있는 첫 모자람의 예시(없으면 ``None``).
    """
    code = _known_id(raw_id)
    if code is None:
        return None
    rows = ontology_summary(session, viewer, today=today)["cq"]["rows"]
    row = next(r for r in rows if r["id"] == code)
    gaps = [hint_for(item_type=n["type"]) for n in row["needs"] if not n["have"] and n["type"] not in ERP_NEEDS]
    gaps += [hint_for(kind=link["kind"]) for link in row["links"] if not link["have"]]
    example = next((g["example"] for g in gaps if g["fillable"] and g["example"]), None)
    return {"id": code, "question": row["question"], "gaps": gaps, "example": example}


def _object_mark(word: str) -> str:
    """목적격 조사 — 마지막 글자 받침이 있으면 '을', 없으면 '를'(한글이 아니면 '을(를)')."""
    last = word[-1:]
    if not "가" <= last <= "힣":
        return "을(를)"
    return "를" if (ord(last) - ord("가")) % 28 == 0 else "을"


def link_prefill(name: str) -> str:
    """지식 이름 → 입력 칸에 미리 채울 글(:data:`LINK_PREFILL`)."""
    return LINK_PREFILL.format(name=name, object_mark=_object_mark(name))


def fill_item(session: Any, viewer: Viewer, raw: Any, *, today: datetime.date) -> Optional[str]:
    """``fill=item:<지식 키>`` → 입력 칸에 미리 채울 글. 머리가 다르거나 · 키가 너무 길거나 · 보는 사람이 볼 수 없는 지식이면
    ``None``(칸을 비운 채 그대로). 이름은 카드 제목과 같은 한글 이름(없으면 이름)."""
    value = str(raw or "")
    key = value[len(FILL_ITEM):]
    if not value.startswith(FILL_ITEM) or not key or len(key) > ITEM_KEY_MAX:
        return None
    row = session.execute(select(BrainObject.name, BrainObject.payload).where(
        BrainObject.item_key == key, *visible_clauses(viewer, today))).first()
    name = " ".join(str(pref_of(row.name, row.payload) or "").split()) if row is not None else ""
    return link_prefill(name) if name else None
