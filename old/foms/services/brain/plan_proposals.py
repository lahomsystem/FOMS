"""자료 계획 → 열린 제안(설계서 7.8 '자료(제안)' · 7.5 승인 흐름 · 사장님 D130) — 사장님이 승인한 자료 계획 파일을 읽어
**옮기기 묶음 제안**(:data:`.proposals.IMPORT_PROPOSER`)으로 넣는다. **반영하지 않는다** — 카드마다 사람이 승인한다(등급 A 는
한꺼번에). 옮기기 묶음이라 AI 주 상한 · 4주 닫힘 밖이다(D130).

계획 꼴(저장소 밖 파일 — 금액이 들어 있어 저장소에 두지 않는다): ``items[]``(지식 문서 id · 이름표 · 가격 규칙 근거 종류 · 나눔 ·
사실 나눔 · 공정 단계 힌트 · 결정 번호) · ``conflicts[]`` · ``new_items[]`` · ``labels[]`` · ``links[]`` · ``rules[]`` ·
``props[]``.

- 항목마다 **고침 하나**(이름표 · 근거 종류 · 결정 번호를 실음 칸에 한 번에). 항목 키는 ``<브랜드>/<문서 id>``, 없으면
  ``common/<문서 id>``(:mod:`.doc_import` 키 꼴).
- **만들기**: 가격 규칙 나눔(자식 — 지식 문서 항목이라 문서 id · 승인 칸을 단다, 글은 대표 이름뿐이라 승인 때 고쳐 넣는다) ·
  새 항목(공정 단계 · 규격 · 용어 — 공통 / 지식 문서 유형(새 가격 규칙)은 나눔 자식과 같은 길, ``parent_hint`` 항목에서 의도 ·
  보기 범위 — 새 제작 조건은 ``applies_to`` 끝이 있어야) · 사실 나눔(규격 · 용어 · 정책 · 제작 조건 — 사실 글을 옮긴 새 항목
  ``<옛 키>-<유형>`` + 옛 사실 **은퇴 제안**, 은퇴는 새 항목이 반영된 뒤 다시 돌릴 때. 제작 조건은 ``fact_to.applies_to`` 끝이
  있어야 — 외톨이 0) · 엇갈림(갈림 · 덮어씀은 ``conflict``, 글만 고칠 것은 ``question``) +
  ``about``. ``supersedes`` 는 쓰지 않는다 — 엇갈림의 다른 쪽이 brain 항목이 아니라 바깥 사본(스토어 상세 · 매크로)이다.
- 사실 → 공정 단계는 새 항목 없이 ``at_step`` 링크로 둔다(사실이 그 단계에 매인다 — 같은 단계 항목을 여럿 만들지 않는다).
  사실 → 브랜드는 브랜드 칸 틀이 아직 없어 넘긴다(수만 센다).
- 링크(``value_from`` · ``copy_in``(``copy_hint`` — 값의 사본이 실린 양식 · 그림) · ``at_step`` · ``decided_by`` · ``about``)와
  은퇴는 :mod:`.plan_links` — 만드는 항목에 닿는 링크는 만들기 제안에 딸려 승인 한 번에 들어가고, 가격 규칙의 정본 링크 ·
  은퇴처럼 딸리지 못하는 것만 승인 뒤 다시 돌릴 때 낸다.
- 다른 이름(``labels[]``) · 규칙 → 제품 잇기 · 꼭 같이 · 같이 못 함 · 상황 연결(``links[]`` — ``applies_to`` · ``requires`` ·
  ``excludes`` · ``at_step`` · ``answers``)은 :mod:`.plan_labels`(온톨로지 4.2 — D193 · D194, 빈 재료 채우기 B — D203 · D — 3판).
- **새 상황**(``new_items[].type == "situation"`` — 빈 재료 채우기 3판 D): 상담 층 · 보기 범위 모두. 글은 **일반화한 한두 문장만**
  (한 줄 :data:`SITUATION_CHARS` 자 · 문장 :data:`SITUATION_SENTENCES` 개까지 — 아니면 ``situation_text``). 이름 · 다른 이름 · 글에
  가림 검사(:func:`foms.services.cs_agent.masking.leak_counts`)가 0 이 아닌 것이 있으면 넣지 않는다(``masked``). ``links[]`` 에
  그 상황의 ``applies_to`` 또는 ``at_step``(또는 이미 있거나 같은 계획에서 만드는 묶음 상황으로 가는 ``broader``)이 없으면
  외톨이라 넣지 않는다(``orphan_situation``). 키가 ``situation/group-`` 으로 시작하는 묶음 상황(「상담 전체 공통」)은 걸 곳이
  없어도 만든다. 상담 두뇌는 '공정 단계 · 제약 ·
  상황도 따라가기' 칸을 켜기 전까지 상황을 읽지 않는다(:mod:`foms.services.cs_agent.onto_follow`).
- 정책 속 제작 조건 문장 옮기기(``rules[]``) · 속성 칸 고침(``props[]``)은 :mod:`.plan_rules`(빈 재료 채우기 2판 C · G — D201).
- ``unsure`` · ``waiting`` 이 달린 묶음(항목 · 가격 규칙 · 사실 나눔 · 나눈 자식 · 새 항목 · 엇갈림 · 이름 · 링크 · 옮기기 ·
  속성)은 넣지 않고 센다.
- **멱등**: 이미 같은 값 · 이미 있는 항목 · 링크 · 같은 열린 제안이면 넣지 않는다. 같은 제안이 거절됐으면 :mod:`.proposals` 가
  막는다(``rejected_before``).
- 요약은 동작 · 까닭별 수와 못 찾은 가리킴의 항목 키만(글 · 이름 · 금액 없음). 커밋은 호출자 몫, 모의 실행은 저장점을 되돌린다.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import select, update

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.constants import (
    BRAND_COMMON, BRANDS, CHANGE_EXPIRED, CHANGE_OPEN, DOC_TYPES, KEY_RE, KIND_TYPES, LAYER_COMMON, LAYER_CS, MAX_TEXT,
    OP_UPDATE, PRICE_BASES, PRICE_RULE_TYPE, SCOPE_ADMIN, SCOPE_ALL, SITUATION_GROUP_HEAD, STATUS_ACTIVE, TYPE_KINDS,
)
from foms.services.brain.errors import BrainShapeError
from foms.services.brain.plan_labels import file_labels, file_rule_links, group_parents, situation_ends
from foms.services.brain.plan_links import (
    DOC_ID, LABEL_KEYS, RETYPE_NAMES, Link, Run, copy_links, create_item, decided_links, decisions_in, file_link,
    file_one, file_retire, held, is_decision_no, labels_for, one_line, open_changes, plan_problems, reason, source_name,
    resolve, step_link, value_links,
)
from foms.services.brain.plan_rules import (
    RULE_TYPE, doc_fields, file_moves, file_props, file_rules, rule_ends, rule_links, rule_payload,
)
from foms.services.brain.proposals import IMPORT_PROPOSER, after_values, known_text, propose_update
from models import SecurityLog
from foms.services.brain.schemas import ERP_STAGES, payload_props
from foms.services.brain.store import current_object, values_of
from foms.services.cs_agent.masking import leak_counts
from foms.services.datetime_kst import now_utc_naive

APPROVED_BY = "D130 자료 계획"  # 나눈 지식 문서 항목의 승인 칸(실제 승인은 카드 승인)
#: 제품 라인 · 옵션은 견적 계산기 정본에서 만든 계획(:mod:`.catalog_plan` — 설계서 2026-11-12 온톨로지 4절 1 · D179)이 쓴다.
NEW_TYPES: dict[str, str] = {"process_step": "공정 단계", "spec": "규격", "term": "용어", "product_line": "제품 라인",
                             "option": "옵션", "situation": "상황"}
#: 공통 층이 아닌 새 유형의 층(상황 = 상담 층 — 승인자 상담팀장).
NEW_LAYERS: dict[str, str] = {"situation": LAYER_CS}
SITUATION = "situation"
SITUATION_CHARS, SITUATION_SENTENCES = 200, 2
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
#: 새 항목이 계획에서 받는 틀 칸(이름표 밖) — 유형마다 이것만(값 칸 · 금액은 받지 않는다).
NEW_PROPS: dict[str, tuple[str, ...]] = {"product_line": ("price_unit", "door_kinds", "quote_kind"),
                                         "option": ("category", "price_kind", "option_kind", "unit")}
CONFLICT_TYPES: dict[str, str] = {"supersede": "conflict", "conflict_item": "conflict", "edit_text": "question"}
CALC_PREFIX, ABOUT_PREFIX = "calc:", "about:"
#: 설명 칸이 꼭 있어야 하는 새 유형 — 계획에 글이 없으면 이름을 글로.
_LABEL_TEXT = frozenset({"spec", "product_line", "option"})
_PAYLOAD = "payload."


# ── 항목(지식 문서에서 옮긴 것) ─────────────────────────────────────────
def _row(run: Run, doc_id: Any) -> Optional[BrainObject]:
    """계획 id → 지금 항목(그 브랜드 먼저, 없으면 공통)."""
    if not isinstance(doc_id, str) or not DOC_ID.fullmatch(doc_id):
        return None
    for prefix in (run.brand.lower(), BRAND_COMMON.lower()):
        row = current_object(run.session, f"{prefix}/{doc_id}")
        if row is not None:
            return row
    return None


def _update(run: Run, row: BrainObject, item: Mapping[str, Any], price: Optional[Mapping[str, Any]]) -> None:
    """이름표 · 근거 종류(+ 계획에 적힌 가격 규칙 틀 칸) · 결정 번호 · 글 고침(``text_fix``)을 고침 하나로."""
    want = labels_for(item, row.item_type)
    heads, decisions = (["한글 이름과 비슷한 말을 붙여요"] if want else []), []
    if price is not None and price.get("basis") in PRICE_BASES:
        names = [p.path[len(_PAYLOAD):] for p in payload_props(PRICE_RULE_TYPE)]
        want.update({name: price[name] for name in names if name in price and name not in LABEL_KEYS})
        heads.append("금액을 어디서 가져오는지 적어요")
        decisions.append("D115")
    if row.item_type == "owner_decision" and is_decision_no(item.get("decision_no")):
        want["decision_no"] = item["decision_no"]
        heads.append("사장님 결정 번호를 적어요")
    payload = dict(row.payload or {})
    new = {**payload, **want}
    after: dict[str, Any] = {"payload": new} if want and new != payload else {}
    heads = heads if after else []
    fix = one_line(item.get("text_fix"), MAX_TEXT)  # 승인된 글 고침(D147 맞춤법만 · D148 · D149) — 같으면 싣지 않는다
    if fix is not None and fix != values_of(row)["text"]:
        after["text"] = fix
        heads.append("승인된 글의 맞춤법 · 뜻을 고쳐요")
        decisions += decisions_in(item.get("text_fix_why"))
    if not after:
        run.skipped["same"] += 1
    elif any(after_values(c.fields) == after for c in open_changes(run.session, OP_UPDATE, row.item_key)):
        run.skipped["open_proposal"] += 1
    else:
        file_one(run, OP_UPDATE, lambda: propose_update(
            run.session, key=row.item_key, base_version=row.version, after=after,
            reason=reason(" · ".join(heads), decisions), proposer=IMPORT_PROPOSER,
            evidence=[run.ref(item["id"])], now=run.now, known=run.known))


def _doc_create(run: Run, block: Mapping[str, Any], *, kind: Any, cid: Any, parent: Optional[BrainObject],
                why: str, decided: Any = None, ends: Iterable[str] = ()) -> Optional[tuple[str, str]]:
    """새 지식 문서 항목(가격 규칙 나눔 자식 · 새 가격 규칙) — 문서 id · 승인 칸, 의도 · 꼬리표 · 근거 파일 · 보기 범위는 부모에서
    (부모가 없으면 비움 · '내부 모두'). 글은 계획의 ``text``(없으면 대표 이름 — 승인 때 고쳐 넣는다). 정본 · 사본 · 결정 · 적용
    대상(``ends``) 링크는 만들기 제안의 딸린 줄로 함께 싣는다(:func:`.plan_links.create_item`).
    (키, 유형)을 돌려준다(꼴이 틀리면 ``None``)."""
    if kind not in KIND_TYPES or not isinstance(cid, str) or not DOC_ID.fullmatch(cid):
        run.skipped["shape"] += 1
        return None
    item_type, layer = KIND_TYPES[kind]
    basis = block.get("basis") if item_type == PRICE_RULE_TYPE and block.get("basis") in PRICE_BASES else None
    label, base = one_line(block.get("pref_label"), 200) or cid, (parent.payload if parent is not None else None) or {}
    payload = {**labels_for(block, item_type, pref=False), "doc_id": cid, "intents": list(base.get("intents") or []),
               "tags": list(base.get("tags") or []), "source": base.get("source"), "approved_by": APPROVED_BY,
               "approved_at": run.today, **({"basis": basis} if basis else {}),
               **(rule_payload(block) if item_type == RULE_TYPE else {})}
    key = f"{(parent.item_key.split('/')[0] if parent is not None else run.brand.lower())}/{cid}"
    prices = tuple(r for r in (resolve(run, h) for h in (block.get("value_from_hint") or []) if basis)
                   if r and r.startswith(CALC_PREFIX))[:3]
    if basis:
        value_links(run, key, item_type, block.get("value_from_hint"), basis, cid)
    copy_links(run, key, item_type, block.get("copy_hint"), cid)
    if decided is not None:
        decided_links(run, key, item_type, decided, cid)
    run.links += rule_links(run, key, ends, cid)
    create_item(run, key=key, brand=parent.brand if parent is not None else run.brand, layer=layer, item_type=item_type,
                ref_id=cid, why=why, extra=prices,
                values={"name": label, "text": one_line(block.get("text"), MAX_TEXT) or label,
                        "visibility": parent.visibility if parent is not None else SCOPE_ALL,
                        "checked_at": run.today, "payload": payload})
    return key, item_type


def _child(run: Run, parent: BrainObject, item: Mapping[str, Any], child: Any) -> None:
    """가격 규칙 나눔 자식 하나(:func:`_doc_create` — 키 머리 · 브랜드는 부모 것)."""
    if isinstance(child, Mapping) and not held(run, child):
        _doc_create(run, child, kind=child.get("kind") or item.get("kind"), cid=child.get("id"), parent=parent,
                    why=reason("한 글에 여러 값이 섞여 있어서 값마다 나눠요", ("D115",)))


def _retype(run: Run, row: BrainObject, item: Mapping[str, Any], target: str) -> str:
    """사실 나눔 — 사실 글을 옮긴 새 항목(``<옛 키>-<유형>``) 만들기 + 옛 사실 은퇴(새 항목 반영 뒤). 새 키를 돌려준다.

    이름은 계획의 ``pref_label``, 없으면 옛 사실 이름(계획에 이름이 빠져도 기계 번호가 이름이 되지 않게)."""
    key, old = f"{row.item_key}-{target}", values_of(row)
    payload = labels_for(item, target, pref=False)
    if target in DOC_TYPES:  # 지식 문서 유형(정책 · 제작 조건) — 문서 칸은 옛 사실에서(같은 승인 글), 문서 id 는 겹치지 않게
        base = row.payload or {}
        payload.update(doc_fields(base, f"{base.get('doc_id') or item['id']}-{target}"))
    if target == RULE_TYPE:
        payload.update(rule_payload(item.get("fact_to")))
    create_item(run, key=key, brand=row.brand, layer=LAYER_COMMON, item_type=target, ref_id=item["id"],
                values={"name": one_line(item.get("pref_label"), 200) or old["name"] or item["id"], "text": old["text"],
                        "visibility": old["visibility"], "checked_at": old["checked_at"], "payload": payload or None},
                why=reason(f"사실 글을 {RETYPE_NAMES[target]} 지식으로 옮겨요", ("D103",)))
    run.retires.append((row.item_key, key, target, item["id"]))
    return key


def _price_block(run: Run, row: BrainObject, item: Mapping[str, Any]) -> Optional[Mapping[str, Any]]:
    """가격 규칙 항목의 계획 묶음(가격 규칙이 아니거나 보류면 ``None``)."""
    price = item.get("price_rule") if row.item_type == PRICE_RULE_TYPE else None
    return price if isinstance(price, Mapping) and not held(run, price) else None


def _items(run: Run, items: Iterable[Mapping[str, Any]]) -> None:
    """옮긴 항목 — 고침 · 나눔 · 사실 나눔 · 링크 모으기."""
    for item in items:
        if held(run, item):
            continue
        row = _row(run, item["id"])
        if row is None:
            run.skipped["item_missing"] += 1
            continue
        fact_to = item.get("fact_to") if row.item_type == "fact" and isinstance(item.get("fact_to"), Mapping) else None
        target = fact_to.get("type") if fact_to is not None and not held(run, fact_to) else None
        price = _price_block(run, row, item)
        if item.get("brand_split") and row.brand == BRAND_COMMON:
            run.skipped["brand_split_common"] += 1  # D125 — 공통 항목을 브랜드마다 둘로 나누는 일은 이 도구 밖
        key, key_type = row.item_key, row.item_type
        ends = rule_ends(run, fact_to.get("applies_to")) if target == RULE_TYPE else None
        if ends == []:  # 외톨이 제작 조건 0 — 걸 제품 라인 · 옵션이 없으면 나누지 않는다
            run.skipped["orphan_rule"] += 1
            continue
        tail_done = False
        if target in RETYPE_NAMES:
            key, key_type = f"{row.item_key}-{target}", target
            run.links += rule_links(run, key, ends or (), item["id"])  # 링크는 만들기 전에 모아 딸린 줄로 싣는다
            _tail_links(run, key, key_type, item)
            tail_done = True
            _retype(run, row, item, target)
            run.skipped["retyped"] += 1  # 옛 사실은 고치지 않는다 — 이름표 · 링크는 새 항목으로
        else:
            if target is not None:  # 공정 단계 = at_step 링크로만 · 브랜드 = 브랜드 칸 틀이 없어 사실 그대로
                run.skipped[f"retype_{target}" if target in ("process_step", "brand") else "retype_unknown"] += 1
            _update(run, row, item, price)
        if price is not None:
            children = price.get("split_into") or []
            for child in children:
                _child(run, row, item, child)
            if not children and price.get("basis") in PRICE_BASES:
                value_links(run, row.item_key, row.item_type, price.get("value_from_hint"), price["basis"], item["id"])
            if price.get("condition_hint"):
                run.skipped["condition_hint"] += len(price["condition_hint"])  # 값이 아니라 조건 경계 — 링크 종류 없음
        if not tail_done:
            _tail_links(run, key, key_type, item)


def _tail_links(run: Run, key: str, key_type: str, item: Mapping[str, Any]) -> None:
    """옮긴 항목의 사본 자리 · 공정 단계 · 결정 번호 링크 모으기."""
    copy_links(run, key, key_type, item.get("copy_hint"), item["id"])
    step_link(run, key, key_type, item.get("process_step_hint"), item["id"])
    decided_links(run, key, key_type, item.get("decided"), item["id"])


# ── 새 항목 · 엇갈림 ─────────────────────────────────────────────────────
def _stage_of(new: Mapping[str, Any]) -> str:
    """새 공정 단계의 ERP 단계 정본 코드(``erp`` 가리킴, 없으면 키 끝 — 대문자)."""
    return str(new.get("erp") or new.get("key") or "").rsplit("/", 1)[-1].upper()


def situation_text(value: Any) -> Optional[str]:
    """상황 글 — 한 줄 :data:`SITUATION_CHARS` 자 · 문장 :data:`SITUATION_SENTENCES` 개까지(아니면 ``None``)."""
    text = one_line(value, SITUATION_CHARS)
    if text is None or len([part for part in _SENTENCE_END.split(text) if part.strip()]) > SITUATION_SENTENCES:
        return None
    return text


def _situation_problem(key: str, label: str, payload: Mapping[str, Any], text: Optional[str],
                       linked: frozenset[str]) -> Optional[str]:
    """새 상황을 넣지 않을 까닭(모듈 설명 — 글 · 가림 · 외톨이), 없으면 ``None``. 묶음 상황은 걸 곳이 없어도 만든다."""
    if text is None:
        return "situation_text"
    words = [label, text, *(word for name in ("aliases", "hidden_labels") for word in payload.get(name) or [])]
    if any(any(leak_counts(word).values()) for word in words if isinstance(word, str)):
        return "masked"
    return None if key in linked or key.startswith(SITUATION_GROUP_HEAD) else "orphan_situation"


def _group_exists(run: Run, key: str, made: set[str]) -> bool:
    """묶음 상황이 이미 살아 있거나(은퇴 · 사용 중지가 아닌 지금 판) 같은 계획에서 만들어지나 — 상담 AI 가 읽는 조건과 같다."""
    row = None if key in made else current_object(run.session, key)
    return key in made or (row is not None and row.item_type == SITUATION and row.status == STATUS_ACTIVE)


def _ordered(rows: Iterable[Any]) -> list[Any]:
    """새 항목 줄 — 묶음 상황을 앞으로(그 아래 상황이 묶음을 알아보게). 나머지 차례는 그대로."""
    def is_group(new: Any) -> bool:
        return isinstance(new, Mapping) and new.get("type") == SITUATION and str(new.get("key") or "").lower().startswith(
            SITUATION_GROUP_HEAD)
    rows = list(rows)
    return [n for n in rows if is_group(n)] + [n for n in rows if not is_group(n)]


def _born_links(key: str, item_type: str, rows: Any) -> list[Link]:
    """계획이 새 항목에 붙인 키 꼴로 정해지는 연결(``born_links`` — ``[종류, 끝 키]`` 줄, 이 항목 → 끝) — 만들기 제안의
    딸린 줄로 싣는다. 끝 유형은 같은 유형으로 본다(옵션 → 묶음 ``broader``)."""
    out: list[Link] = []
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, (list, tuple)) and len(row) == 2 and all(isinstance(part, str) for part in row):
            out.append(Link(row[0], key, item_type, row[1], item_type, key))
    return out


def _new_items(run: Run, rows: Iterable[Any], linked: frozenset[str] = frozenset(),
               grouped: Optional[Mapping[str, frozenset[str]]] = None) -> None:
    """새 항목(공정 단계 · 규격 · 용어 · 제품 라인 · 옵션 — 공통 층, 상황 — 상담 층) + 정본 링크(만들기 제안에 딸려 승인 때 같이 들어간다). 브랜드는
    계획 칸 ``brand``(라홈 · 하우드 — 제품 라인), 없으면 공통. ``linked`` = ``links[]`` 에 연결이 있는 상황 키, ``grouped`` =
    묶음 상황으로 가는 ``broader`` 가 있는 상황 키 → 묶음 키들(그 묶음이 있어야 외톨이가 아니다)."""
    made: set[str] = set()
    for new in _ordered(rows):
        if not isinstance(new, Mapping) or held(run, new):
            continue
        item_type, key = new.get("type"), str(new.get("key") or "").lower()
        if item_type in TYPE_KINDS and KEY_RE.fullmatch(key):  # 지식 문서 유형(새 가격 규칙 등) — 나눔 자식과 같은 길
            ends = rule_ends(run, new.get("applies_to")) if item_type == RULE_TYPE else None
            if ends == []:  # 외톨이 제작 조건 0
                run.skipped["orphan_rule"] += 1
                continue
            _doc_create(run, new, kind=TYPE_KINDS[item_type], cid=key.rsplit("/", 1)[-1],
                        parent=_row(run, new.get("parent_hint")), decided=new.get("decided"), ends=ends or (),
                        why=reason("새로 알게 된 지식이에요", decisions_in(new.get("decided"), new.get("why"))))
            continue
        if item_type not in NEW_TYPES or not KEY_RE.fullmatch(key):
            run.skipped["unknown_type" if KEY_RE.fullmatch(key) else "shape"] += 1
            continue
        label, payload = one_line(new.get("pref_label"), 200) or key, labels_for(new, item_type, pref=False)
        props = new.get("props") if isinstance(new.get("props"), Mapping) else {}
        payload.update({name: props[name] for name in NEW_PROPS.get(item_type, ()) if props.get(name) not in (None, "", [])})
        brand = new.get("brand") if new.get("brand") in BRANDS else BRAND_COMMON
        refs = list(new.get("value_from_hint") or [])
        if item_type == "process_step":
            stage = _stage_of(new)
            if stage in ERP_STAGES:
                payload["erp_stage"], refs = stage, [f"erp:stage/{stage.lower()}"]
            elif new.get("erp"):  # ERP 단계를 짚었는데 틀린 값 — 막는다
                run.skipped["shape"] += 1
                continue
            # 짚은 ERP 단계가 없고 키 끝도 단계가 아니면 주문 전 단계(상담 · 견적) — 단계 없이 만든다
        text = one_line(new.get("text"), MAX_TEXT) or (label if item_type in _LABEL_TEXT else None)
        if item_type == SITUATION:
            text = situation_text(new.get("text"))
            under = any(_group_exists(run, head, made) for head in (grouped or {}).get(key, ()))
            problem = _situation_problem(key, label, payload, text, linked | {key} if under else linked)
            if problem:
                run.skipped[problem] += 1
                continue
            if key.startswith(SITUATION_GROUP_HEAD):
                made.add(key)
        value_links(run, key, item_type, refs, None, key)
        create_item(run, key=key, brand=brand, layer=NEW_LAYERS.get(item_type, LAYER_COMMON), item_type=item_type,
                    ref_id=key, values={"name": label, "visibility": SCOPE_ALL, "payload": payload or None, "text": text},
                    why=reason(f"새로 정리한 {NEW_TYPES[item_type]}이에요", decisions_in(new.get("why"))),
                    links=_born_links(key, item_type, new.get("born_links")))


def _conflicts(run: Run, rows: Iterable[Any]) -> None:
    """엇갈림 — 갈림 · 덮어씀은 ``conflict``, 글만 고칠 것은 ``question`` 항목 + ``about``(만들기 제안에 딸려 승인 때 같이 들어간다).

    키는 다루는 항목 id · 요약 글의 지문(같은 계획을 다시 돌려도 같은 키). 층 · 보기 범위는 다루는 항목이 모두 같으면 그 값,
    섞이면 공통 층 · 관리 범위(좁게)."""
    for conflict in rows:
        if not isinstance(conflict, Mapping) or held(run, conflict):
            continue
        item_type, summary = CONFLICT_TYPES.get(conflict.get("action")), conflict.get("summary")
        about = [a for a in conflict.get("about") or [] if isinstance(a, str)]
        found = [r for r in (_row(run, a) for a in about) if r is not None]
        if len(found) < len(about):
            run.skipped["item_missing"] += len(about) - len(found)
        if item_type is None or not isinstance(summary, str) or not summary.strip():
            run.skipped["unknown_type" if item_type is None else "shape"] += 1
            continue
        if not found:
            run.skipped["conflict_without_item"] += 1
            continue
        digest = hashlib.sha1(json.dumps([sorted(about), summary], ensure_ascii=False).encode("utf-8")).hexdigest()[:10]
        key, ref_id = f"{item_type}/{run.brand.lower()}-{digest}", f"{item_type}-{digest}"
        decisions = decisions_in(conflict.get("resolved_by"), conflict.get("settled_by_earlier"))
        layers, scopes, name = {r.layer for r in found}, {r.visibility for r in found}, " ".join(summary.split())
        shown = found[:3]  # 카드가 두 글을 나란히 보이는 수 — 보이지 않는 항목에는 about 을 걸지 않는다(사람 눈을 거친 것만 들어간다)
        run.links += [Link("about", key, item_type, r.item_key, r.item_type, ref_id) for r in shown]
        create_item(run, key=key, brand=run.brand, layer=layers.pop() if len(layers) == 1 else LAYER_COMMON,
                    item_type=item_type, ref_id=ref_id,
                    values={"name": name if len(name) <= 80 else name[:79] + "…", "text": summary.strip(),
                            "visibility": scopes.pop() if len(scopes) == 1 else SCOPE_ADMIN,
                            "payload": {"plan_action": conflict["action"],
                                        **({"decisions": list(decisions)} if decisions else {})}},
                    why=reason("두 곳에 다르게 적혀 있어요" if item_type == "conflict" else "글을 고칠 곳이 있어요", decisions),
                    extra=tuple(f"{ABOUT_PREFIX}{r.item_key}" for r in shown))


# ── 진입점 ───────────────────────────────────────────────────────────────
#: 계획 칸(요약에 수만 센다).
PLAN_PARTS: tuple[str, ...] = ("items", "new_items", "conflicts", "labels", "links", "rules", "props")


def file_plan(session: Any, plan: Mapping[str, Any], *, brand: str, apply: bool, source: Optional[str] = None,
              now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """자료 계획을 열린 제안으로 넣는다(반영 없음). ``apply`` 가 아니면 같은 일을 저장점 안에서 하고 되돌린다(쓰기 0) —
    꼴 · 관문 · 바깥 자리 검사까지 그대로 돌아 수가 넣을 때와 같다.

    Args:
        brand: 계획의 브랜드(항목 키 머리 — ``<브랜드>/<문서 id>``, 없으면 ``common/<문서 id>``).
        source: 근거 자리 계획 이름(없으면 계획 ``schema`` 에서).

    Raises:
        BrainShapeError: 계획 꼴이 틀렸다(자리만 — 글 없음).
    """
    problems = plan_problems(plan)
    if problems:
        raise BrainShapeError(problems)
    run = Run(session, brand, source or source_name(plan), now or now_utc_naive(), known_text(session))
    run.steps = {_stage_of(n): str(n.get("key") or "").lower() for n in plan.get("new_items") or []
                 if isinstance(n, Mapping) and n.get("type") == "process_step"}
    savepoint = session.begin_nested()
    try:
        _items(run, plan.get("items") or [])
        _new_items(run, plan.get("new_items") or [], situation_ends(plan.get("links") or []),
                   group_parents(plan.get("links") or []))
        _conflicts(run, plan.get("conflicts") or [])
        file_labels(run, plan.get("labels") or [])  # 다른 이름 · 규칙 → 제품 잇기(온톨로지 4.2 — D193 · D194)
        file_rule_links(run, plan.get("links") or [])
        file_rules(run, plan.get("rules") or [])  # 정책 속 제작 조건 문장 옮기기 · 속성 칸(빈 재료 채우기 2판 C · G — D201)
        file_props(run, plan.get("props") or [])
        for retire in run.retires:
            file_retire(run, *retire)
        file_moves(run)
        for link in run.links:
            file_link(run, link)
    except Exception:
        savepoint.rollback()
        raise
    if apply:
        savepoint.commit()
    else:
        savepoint.rollback()
    return {"applied": bool(apply), "brand": brand,
            "plan": {name: len(plan.get(name) or []) for name in PLAN_PARTS},
            **run.summary()}


def withdraw_open(session: Any, *, source: str, now: datetime.datetime) -> int:
    """이 계획(근거 자리 ``plan:<source>#``)이 넣고 **아직 아무도 결정하지 않은** 옮기기 제안을 거둔다 — '기간 끝남'으로 닫고
    ``decided_action='withdraw'`` · 감사 한 줄. 결정된(반영 · 거절) 제안 · 다른 근거 · 사람 · AI 제안은 건드리지 않는다.
    계획을 고친 뒤 다시 넣기 전에 쓴다(같은 제안이 둘 뜨지 않게). 거둔 수를 돌려준다."""
    prefix = f"plan:{source}#"
    rows = session.execute(select(BrainChange.id, BrainChange.evidence).where(
        BrainChange.status == CHANGE_OPEN, BrainChange.proposed_by == IMPORT_PROPOSER.name)).all()
    ids = [change_id for change_id, evidence in rows
           if isinstance(evidence, list) and any(isinstance(e, str) and e.startswith(prefix) for e in evidence)]
    if ids:
        session.execute(update(BrainChange).where(BrainChange.id.in_(ids), BrainChange.status == CHANGE_OPEN)
                        .values(status=CHANGE_EXPIRED, decided_at=now, decided_action="withdraw")
                        .execution_options(synchronize_session="fetch"))
        session.add(SecurityLog(user_id=None, action="BRAIN_WITHDRAW", target_type="brain_change", target_id=None,
                                timestamp=now, message=f"BRAIN_WITHDRAW count={len(ids)}",
                                detail={"count": len(ids), "source": source[:60]}))
    return len(ids)
