"""온톨로지 탭 자료 — Palantir Ontology Manager 꼴(설계서 2026-11-12 온톨로지 7절 · 사장님 D187 · D188). **읽기만**.

- 왼쪽 목록(:func:`ontology_summary`): 물건 종류(묶음 · 수 · 표준 이름) · 연결 종류(허용 짝 · 수 · 표준 이름) · 동작 종류 ·
  능력 질문(:mod:`.ontology_cqs`)마다 '답 재료가 있나'와 점수.
- 오른쪽 상세(:func:`ontology_type`): 고른 종류의 속성 틀(:data:`.schemas.TYPE_SCHEMAS` — 자료형 · 꼭 · 단위 · 고른 값 · 범위 ·
  표준 이름 · **채움**(지금 볼 수 있는 항목 가운데 값이 있는 수)) · 나가는 · 들어오는 연결(개수 규칙 · 지금 수) · 정본 바깥 자리 ·
  예시 항목.
- 종류 · 칸 · 연결은 코드 + 설계서가 정본이다(화면에서 고치지 않는다 — master brain 7.7). 수는 모두 보는 사람의 보기 범위 · 유효
  기간 안(:func:`.read.visible_clauses`)만 센다. 종류 수 · 질문 재료는 상태 '사용 중'만(은퇴 · 초안 뺌).
- **능력 질문 잣대**(설계 글 2026-11-29-brain-cq-ruler 3.1): (가) 재료가 이어졌나 = 재료 종류마다 쓸 수 있는 항목 하나 이상 + 요구
  연결 종류마다 **그 질문 재료끼리** 살아 있는 연결 하나 이상(:func:`_own_links` — 시작 · 끝 모두 쓸 수 있는 항목, 값 정본은 시작만).
  (나) 시험에서 맞혔나 = 부르는 쪽이 넘긴 주간 AI 시험 값(``exam`` — 회사 지식 쪽은 AI 직원 쪽을 읽지 않는다). 상태 넷: 맞게 답함 ·
  시험 안 봄 · 모자람 · 사람이 정함(근거가 사람 판단 — 연결 요구 없음). 맨 위 숫자는 맞게 답함 수다. (가)는 아직 종류 기준이다 —
  같은 종류면 뜻이 달라도 센다(키 기준은 5단계).
- **ERP 물건 칸**(접목판 ``erp_read`` 스위치가 켜진 사람만 — 설계서 2026-11-14-foms-graft 3.8): 왼쪽 목록에 ``erp`` 칸(물건 종류 열 ·
  할 일 종류 · ERP 재료가 드는 질문 수)이 붙고, 능력 질문의 ERP 재료는 읽기 도구가 있는 종류면 '있음'으로 센다(켜기 전 점수
  ``covered_before`` 를 같이 싣는다). 오른쪽 상세는 :func:`ontology_erp_type`. 꺼진 사람의 답은 지금과 글자까지 같다.
  ERP 물건 · 할 일은 코드 목록(:mod:`foms.services.erp_ontology.objects` · :mod:`foms.services.erp_actions.registry`)이 정본 — DB 를
  읽지 않는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import aliased

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.actions import ACTIONS, AGENT_ACTION_TYPES
from foms.services.brain.browse import compress_types
from foms.services.brain.constants import (
    ALLOWED_LINKS, EXTERNAL_TYPES, LINK_KINDS, STATUS_ACTIVE, TYPE_LAYERS, TYPES, cardinality, external_type,
    link_allowed,
)
from foms.services.brain.interfaces import INTERFACES, violations as interface_violations
from foms.services.brain.display import LAYER_LABELS, LINK_DISPLAY, TYPE_DISPLAY, TYPE_GROUPS, link_side_label
from foms.services.brain.ontology_cqs import CQS, ERP_NEED_TYPES, ERP_NEEDS, HUMAN_BASIS
from foms.services.brain.quality import linked_share
from foms.services.brain.read import visible_clauses
from foms.services.brain.schemas import CHOICE_LABELS, TYPE_SCHEMAS
from foms.services.brain.scope import Viewer, scope_clause
from foms.services.brain.store import in_force, is_current
from foms.services.brain.usage import usage_total
from foms.services.erp_actions.registry import ACTIONS as ERP_ACTIONS
from foms.services.erp_actions.registry import MODE_HUMAN, MODE_LINK, ActionSpec, level_label
from foms.services.erp_ontology.objects import OBJECT_TYPES, ORDER_PROPS, get_type, masked_props

__all__ = [
    "ERP_KNOWLEDGE", "ERP_LINKS", "LINK_STANDARDS", "PROP_STANDARDS", "TYPE_STANDARDS", "WRAP_LABELS", "erp_ready_needs",
    "ontology_erp_type", "ontology_summary", "ontology_type",
]

#: 물건 종류 → 표준 어휘의 짝(schema.org · SKOS · PROV-O · ODRL · SOSA · SHACL). ``foms:`` 는 우리 어휘.
TYPE_STANDARDS: dict[str, str] = {
    "brand": "schema:Brand", "product_line": "schema:ProductGroup", "option": "schema:Product",
    "spec": "schema:PropertyValue", "build_rule": "sh:NodeShape", "policy": "odrl:Policy",
    "price_rule": "schema:PriceSpecification", "owner_decision": "prov:Activity", "term": "skos:Concept",
    "fact": "schema:Claim", "process_step": "schema:HowToStep", "situation": "schema:Question",
    "template": "schema:Answer", "lesson": "prov:Entity", "tone": "schema:CreativeWork", "image_read_rule": "sh:NodeShape",
    "part_kind": "skos:Concept", "bom_rule": "sh:NodeShape", "drawing_rule": "sh:NodeShape", "case": "sosa:Observation",
    "image_read": "sosa:Observation", "photo_observation": "sosa:Observation", "conflict": "prov:Entity",
    "question": "schema:Question",
}
#: 연결 종류 → 표준 속성(역방향이면 ``^``).
LINK_STANDARDS: dict[str, str] = {
    "applies_to": "odrl:target", "requires": "foms:requires", "excludes": "foms:excludes",
    "value_from": "prov:wasQuotedFrom", "copy_in": "prov:alternateOf", "supersedes": "dcterms:replaces",
    "evidence_of": "^prov:wasDerivedFrom", "caused_by": "foms:causedBy", "fixed_by": "foms:fixedBy",
    "about": "dcterms:subject", "decided_by": "prov:wasGeneratedBy", "at_step": "^schema:step", "uses": "prov:used",
    "answers": "^schema:acceptedAnswer", "refines": "prov:wasRevisionOf", "broader": "skos:broader",
    "part_of": "schema:isPartOf", "quantity_from": "schema:eligibleQuantity",
}
#: 속성 자리 → 표준 속성(없으면 ``foms:<칸>``).
PROP_STANDARDS: dict[str, str] = {
    "text": "skos:definition", "checked_at": "dcterms:modified", "valid_from": "schema:validFrom",
    "valid_to": "schema:validThrough", "evidence_ref": "prov:wasDerivedFrom", "payload.pref_label": "skos:prefLabel",
    "payload.aliases": "skos:altLabel", "payload.hidden_labels": "skos:hiddenLabel", "payload.broader": "skos:broader",
    "payload.unit": "qudt:unit", "payload.value": "schema:value", "payload.low": "schema:minValue",
    "payload.high": "schema:maxValue", "payload.regions": "schema:areaServed", "payload.weekdays": "schema:dayOfWeek",
    "payload.time_windows": "schema:hoursAvailable", "payload.decision_no": "dcterms:identifier",
    "payload.decided_on": "dcterms:date", "payload.occurred_at": "sosa:resultTime",
    "payload.lead_days": "schema:deliveryLeadTime", "payload.category": "schema:category",
}
_EXAMPLES = 8
_SCAN_CAP = 5000  # 채움을 셀 때 읽는 항목 상한(회사 지식은 수천 개 아래 — 넘으면 표본)
#: ERP 물건 사이 연결(시작 · 연결 말 · 끝) — 지금 표 · 칸이 잇는 것만(설계서 3.2 표). 새 표 · 새 칸 없음.
ERP_LINKS: tuple[tuple[str, str, str], ...] = (
    ("erp:order", "품목", "erp:order_item"), ("erp:order", "고객", "erp:customer"), ("erp:order", "현장", "erp:site"),
    ("erp:order", "방문", "erp:visit"), ("erp:order", "도면", "erp:drawing"), ("erp:order", "생산", "erp:production_run"),
    ("erp:order", "출고", "erp:shipment"), ("erp:order", "협력사 발주", "erp:partner_order"),
    ("erp:order", "AS", "erp:as_case"), ("erp:as_case", "AS 방문", "erp:visit"),
)

#: ERP 물건 종류 → 이어진 지식 유형(온톨로지 머리 '지식 쪽' 칩 — 판 ⑩). 지식 카드 '쓰인 곳'의 ERP 짝
#: (:func:`foms.services.brain.usage_view._erp_link` — 제품 라인 → 주문 품목 · 공정 단계 → 주문 단계)과 같은 규칙이다.
ERP_KNOWLEDGE: dict[str, tuple[str, ...]] = {
    "erp:order": ("product_line", "process_step"), "erp:order_item": ("product_line",),
}
#: 할 일 이름 → (화면에 먼저 보일 쉬운 말, 작은 글로 붙일 코드 길 이름) — 온톨로지 '감싸는 지금 기능' 칸(판 ⑩ · 점검 w2-11).
#: 할 일 목록(:data:`foms.services.erp_actions.registry.ACTIONS`)의 ``wraps`` 는 개발자 글이라 화면에 그대로 내지 않는다.
#: 할 일이 늘면 여기에도 한 줄 — 빠지면 시험(tests/domains/test_graft_onto_erp.py)이 잡는다. 코드 길이 없으면 빈 글.
WRAP_LABELS: dict[str, tuple[str, str]] = {
    "schedule_construction": ("시공 일정 등록", "write_construction_schedule"),
    "move_construction": ("시공 일정 변경", "write_construction_schedule"),
    "schedule_as_visit": ("AS 방문일 지정", "schedule_as_cycle"),
    "register_as": ("AS 접수", "register_as_from_payload"),
    "send_measure_alimtalk": ("알림톡 발송(실측 예약)", "send_alimtalk"),
    "add_construction_note": ("시공 메모에 한 줄 추가", "construction_note"),
    "advance_stage": ("작업 승인(다음 단계로 넘기기)", "approve_quest_from_payload"),
    "assign_draftsman": ("도면 담당자 지정", "assign_draftsman_from_payload"),
    "move_measurement": ("주문 정보 수정(실측 날짜)", "update_order_field_from_payload"),
    "send_construction_alimtalk": ("시공일 안내 알림톡 발송", "send_construction_alimtalk"),
    "cancel_order": ("주문 화면에서 담당자가 직접 취소", ""),
}


def _type_row(item_type: str, counts: dict[str, int]) -> dict[str, Any]:
    label, color, icon = TYPE_DISPLAY.get(item_type, (item_type, "", "fa-circle"))
    return {"type": item_type, "label": label, "icon": icon, "count": int(counts.get(item_type, 0)),
            "standard": TYPE_STANDARDS.get(item_type, f"foms:{item_type}"),
            "layers": [LAYER_LABELS.get(layer, layer) for layer in sorted(TYPE_LAYERS.get(item_type, ()))]}


def _counts(session: Any, viewer: Viewer, today: datetime.date) -> dict[str, int]:
    """종류 → 쓸 수 있는 항목 수(보기 범위 · 유효 기간 안 · 상태 '사용 중')."""
    query = (select(BrainObject.item_type, func.count())
             .where(*visible_clauses(viewer, today), BrainObject.status == STATUS_ACTIVE).group_by(BrainObject.item_type))
    return {item_type: int(n) for item_type, n in session.execute(query)}


def _own_links(session: Any, viewer: Viewer, today: datetime.date) -> dict[tuple[str, str, str], int]:
    """(시작 종류, 연결 종류, 끝 종류) → 살아 있는 연결 수 — 지금 판 · 유효 기간 안, 시작 · 끝 모두 쓸 수 있는 항목(끝이 바깥
    자리면 그 자리 꼴 — :func:`.constants.external_type`). 끝은 왼쪽 결합이라 쓸 수 없는 brain 끝은 종류가 비어 빠진다."""
    end = aliased(BrainObject)
    usable = and_(end.item_key == BrainLink.to_key, is_current(end), scope_clause(viewer, end.visibility),
                  in_force(end, today), end.status == STATUS_ACTIVE)
    # 끝 항목이 없을 때만 끝 키(바깥 자리 꼴은 파이썬에서 가른다) — 고를 칸 · 묶는 칸에 값 자리를 두지 않는다(PostgreSQL)
    loose = case((end.item_type.is_(None), BrainLink.to_key))
    query = (select(BrainObject.item_type, BrainLink.kind, end.item_type, loose, func.count())
             .join(BrainObject, BrainObject.item_key == BrainLink.from_key).outerjoin(end, usable)
             .where(is_current(BrainLink), in_force(BrainLink, today), *visible_clauses(viewer, today),
                    BrainObject.status == STATUS_ACTIVE)
             .group_by(BrainObject.item_type, BrainLink.kind, end.item_type, loose))
    out: dict[tuple[str, str, str], int] = {}
    for start, kind, to, key, n in session.execute(query):
        to = to or (external_type(key) if key else None)
        if to is not None:
            out[(start, kind, to)] = out.get((start, kind, to), 0) + int(n)
    return out


def _link_counts(session: Any, viewer: Viewer, today: datetime.date) -> dict[tuple[str, str], int]:
    """(시작 유형, 링크 종류) → 지금 링크 수 — 시작 항목을 볼 수 있는 것만."""
    query = (select(BrainObject.item_type, BrainLink.kind, func.count())
             .join(BrainObject, BrainObject.item_key == BrainLink.from_key)
             .where(is_current(BrainLink), *visible_clauses(viewer, today))
             .group_by(BrainObject.item_type, BrainLink.kind))
    return {(item_type, kind): int(n) for item_type, kind, n in session.execute(query)}


def _actions() -> list[dict[str, Any]]:
    rows = [{"name": a.name, "label": a.label, "summary": a.summary, "stage": a.stage, "agent": False}
            for a in ACTIONS.values() if a.ui]
    rows += [{"name": a.name, "label": a.label, "summary": a.summary, "stage": a.stage, "agent": True}
             for a in AGENT_ACTION_TYPES.values()]
    return rows


def erp_ready_needs() -> frozenset[str]:
    """읽기 도구가 있는 ERP 재료(능력 질문의 ``erp:order`` · ``erp:schedule`` 가운데) — 코드 목록만 본다."""
    return frozenset(need for need, code in ERP_NEED_TYPES.items()
                     if (obj := get_type(code)) is not None and obj.readable)


def _own_count(own: dict[tuple[str, str, str], int], kind: str, materials: frozenset[str]) -> int:
    """그 질문 재료끼리 이어진 그 종류 연결 수 — 값 정본(끝이 지도 밖)은 시작만 본다."""
    return sum(n for (start, k, end), n in own.items()
               if k == kind and start in materials and (kind == "value_from" or end in materials))


def _state(human: bool, covered: bool, exam: Optional[dict[str, int]]) -> str:
    """질문 상태 넷(모듈 설명) — 사람이 정함 · 모자람((가) 안 됨 또는 틀린 문제) · 시험 안 봄 · 맞게 답함(모두 맞음)."""
    if human:
        return "human"
    if not covered:
        return "short"
    if not exam or not exam.get("judged"):
        return "untested"
    return "answered" if exam.get("right") == exam.get("judged") else "short"


def _coverage(counts: dict[str, int], own: dict[tuple[str, str, str], int],
              erp_have: frozenset[str] = frozenset(), linked_pct: Optional[int] = None,
              exam: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """능력 질문마다 (가) · 상태 · 칩 수(모듈 설명). ERP 재료는 ``erp_have`` 에 든 것만 '있음'(처음 값 — 없음).

    ``own`` = :func:`_own_links`. ``exam`` = 주간 AI 시험 값(``{"by_cq": {질문: {"right", "judged"}}, "run_at", "tagged",
    "untagged"}`` — 없으면 모두 판정 없음). ``linked_pct`` = 살아 있는 지식 가운데 실제로 이어진 비율(:func:`.quality.linked_share`)."""
    marks = (exam or {}).get("by_cq") or {}
    rows = []
    for cq in CQS:
        materials = frozenset(n for n in cq.needs if n not in ERP_NEEDS)
        needs = [{"type": n, "label": ERP_NEEDS.get(n) or TYPE_DISPLAY.get(n, (n,))[0], "erp": n in ERP_NEEDS,
                  "count": 0 if n in ERP_NEEDS else int(counts.get(n, 0)),
                  "have": n in erp_have if n in ERP_NEEDS else counts.get(n, 0) > 0} for n in cq.needs]
        links = []
        for kind in cq.links:
            n = _own_count(own, kind, materials)
            links.append({"kind": kind, "label": LINK_DISPLAY.get(kind, (kind,))[0], "count": n, "have": n > 0})
        human, covered = cq.basis == HUMAN_BASIS, all(x["have"] for x in (*needs, *links))
        mark = marks.get(cq.cq_id)
        tested = {"right": int(mark["right"]), "judged": int(mark["judged"])} if mark else None
        rows.append({"id": cq.cq_id, "domain": cq.domain, "question": cq.question, "basis": cq.basis, "needs": needs,
                     "links": links, "human": human, "covered": covered, "exam": tested,
                     "state": _state(human, covered, tested)})
    states = {name: sum(1 for row in rows if row["state"] == name) for name in ("answered", "untested", "short", "human")}
    info = ({"run_at": exam.get("run_at"), "tagged": int(exam.get("tagged") or 0),
             "untagged": int(exam.get("untagged") or 0)} if exam else None)
    return {"rows": rows, "covered": sum(1 for row in rows if row["covered"]), "total": len(rows),
            "linked_pct": linked_pct, **states, "exam_info": info}


def _erp_action_row(spec: ActionSpec) -> dict[str, Any]:
    """할 일 종류 한 줄 — 이름 · 감싼 기능 · 대상 · 수준 상한 · 갈래 · 어디서 결정하나."""
    if spec.mode == MODE_HUMAN:
        where = "사장님이 PC에서 처리"
    elif spec.mode == MODE_LINK:
        where = "주문 화면에서 처리"
    else:
        where = "휴대폰 승인" if spec.phone_ok else "PC 승인"
    target = get_type(spec.target)
    plain, code = WRAP_LABELS.get(spec.name, (spec.label, ""))
    return {"name": spec.name, "label": spec.label, "wraps": spec.wraps, "wraps_label": plain, "wraps_code": code,
            "target": spec.target,
            "target_label": target.label if target is not None else spec.target, "level_label": level_label(spec),
            "mode": spec.mode, "where": where}


def _erp_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """왼쪽 목록 ``erp`` 칸 — 물건 종류 열 · 할 일 종류 · ERP 재료가 드는 능력 질문 수."""
    return {"types": [{"type": o.type, "label": o.label, "sub": o.sub, "icon": o.icon, "readable": o.readable,
                       "masked": o.masked} for o in OBJECT_TYPES],
            "actions": [_erp_action_row(spec) for spec in ERP_ACTIONS.values()],
            "cq_erp": sum(1 for row in rows if any(n["erp"] for n in row["needs"]))}


def ontology_summary(session: Any, viewer: Viewer, *, today: datetime.date, erp: bool = False,
                     exam: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """왼쪽 목록 자료 — 종류 묶음 · 연결 종류 · 동작 · 능력 질문 점수. ``erp`` = 접목판 ERP 읽기가 켜진 사람(ERP 칸 · 재료).
    ``exam`` = 주간 AI 시험 값(:func:`foms.services.ai_staff.evals_cq.cq_exam` — 부르는 쪽이 넘긴다, 없으면 판정 없음)."""
    counts = _counts(session, viewer, today)
    per_link = _link_counts(session, viewer, today)
    own = _own_links(session, viewer, today)
    link_totals: dict[str, int] = {}
    for (_type, kind), n in per_link.items():
        link_totals[kind] = link_totals.get(kind, 0) + n
    groups = [{"key": key, "label": label, "types": [_type_row(t, counts) for t in types if t in TYPES]}
              for key, label, types in TYPE_GROUPS if any(t in TYPES for t in types)]
    links = []
    for kind in LINK_KINDS:
        starts, ends = ALLOWED_LINKS[kind]
        label, color, _out, _in = LINK_DISPLAY.get(kind, (kind, "", "", ""))
        links.append({"kind": kind, "label": label, "standard": LINK_STANDARDS.get(kind, f"foms:{kind}"),
                      "from": compress_types([t for t in (*TYPES, *EXTERNAL_TYPES) if t in starts]),
                      "to": compress_types([t for t in (*TYPES, *EXTERNAL_TYPES) if t in ends]),
                      "count": link_totals.get(kind, 0), "open": bool(starts)})
    share = linked_share(session, viewer, today=today)
    linked_pct = share["pct"]
    broken = {name: len(keys) for name, keys in interface_violations(session, today=today).items()}
    out = {"groups": groups, "links": links, "actions": _actions(),
           "cq": _coverage(counts, own, linked_pct=linked_pct, exam=exam),
           "health": {"unlinked": share["alive"] - share["linked"], "violations": broken,
                      "violations_total": sum(broken[i.name] for i in INTERFACES if i.enforced)},
           "total": sum(counts.values()), "group_labels": {key: label for key, label, _t in TYPE_GROUPS}}
    if erp:  # 켜기 전 (가) 수를 같이 적는다(시험지를 쉽게 만든 것이 아니라 재료가 생긴 것 — 설계서 3.8)
        cq = _coverage(counts, own, erp_ready_needs(), linked_pct, exam)
        cq["covered_before"] = out["cq"]["covered"]
        out.update(cq=cq, erp=_erp_summary(cq["rows"]))
    return out


def _value(row: BrainObject, path: str) -> Any:
    if path.startswith("payload."):
        return (row.payload or {}).get(path[len("payload."):]) if isinstance(row.payload, dict) else None
    return getattr(row, path, None)


def _props(rows: list[BrainObject], item_type: str) -> list[dict[str, Any]]:
    out = []
    for prop in TYPE_SCHEMAS.get(item_type, ()):
        filled = sum(1 for row in rows if _value(row, prop.path) not in (None, "", [], {}))
        labels = CHOICE_LABELS.get(prop.path, {})
        out.append({"path": prop.path, "label": prop.label, "datatype": prop.datatype,
                    "required": "always" if prop.required else "active" if prop.when_active else "",
                    "unit": prop.unit, "low": prop.low, "high": prop.high,
                    "choices": [{"value": c, "label": labels.get(c, c)} for c in prop.choices],
                    "standard": PROP_STANDARDS.get(prop.path, "foms:" + prop.path.rsplit(".", 1)[-1]),
                    "filled": filled, "total": len(rows)})
    return out


def _type_links(item_type: str, per_link: dict[tuple[str, str], int]) -> list[dict[str, Any]]:
    order = (*TYPES, *EXTERNAL_TYPES)
    out = []
    for kind in LINK_KINDS:
        starts, ends = ALLOWED_LINKS[kind]
        label = LINK_DISPLAY.get(kind, (kind,))[0]
        out_label, in_label = link_side_label(kind, "out", item_type), link_side_label(kind, "in", item_type)
        if item_type in starts:
            targets = [t for t in order if t in ends and link_allowed(item_type, kind, t)]
            if targets:
                low, high = cardinality(item_type, kind)
                out.append({"kind": kind, "label": label, "direction": "out", "phrase": out_label,
                            "ends": compress_types(targets), "min": low, "max": high,
                            "count": per_link.get((item_type, kind), 0),
                            "standard": LINK_STANDARDS.get(kind, f"foms:{kind}"),
                            "external": [t for t in targets if t in EXTERNAL_TYPES]})
        if item_type in ends:
            sources = [t for t in order if t in starts and link_allowed(t, kind, item_type)]
            if sources:
                out.append({"kind": kind, "label": label, "direction": "in", "phrase": in_label,
                            "ends": compress_types(sources), "min": 0, "max": None,
                            "count": sum(per_link.get((t, kind), 0) for t in sources),
                            "standard": LINK_STANDARDS.get(kind, f"foms:{kind}"), "external": []})
    return out


def ontology_type(session: Any, viewer: Viewer, item_type: str, *, today: datetime.date) -> Optional[dict[str, Any]]:
    """오른쪽 상세 — 모르는 종류면 ``None``(404)."""
    if item_type not in TYPES:
        return None
    rows = list(session.execute(select(BrainObject).where(BrainObject.item_type == item_type,
                                                          *visible_clauses(viewer, today))
                                .order_by(usage_total(BrainObject).desc(), BrainObject.item_key)
                                .limit(_SCAN_CAP)).scalars())
    per_link = _link_counts(session, viewer, today)
    counts = _counts(session, viewer, today)
    return {**_type_row(item_type, counts),
            "props": _props(rows, item_type), "schema": item_type in TYPE_SCHEMAS,
            "links": _type_links(item_type, per_link),
            "examples": [{"key": r.item_key, "name": r.name, "brand": r.brand, "status": r.status}
                         for r in rows[:_EXAMPLES]],
            "cq": [cq.cq_id for cq in CQS if item_type in cq.needs]}


def _erp_props() -> list[dict[str, Any]]:
    """주문 속성 ↔ 지금 칸(설계서 3.2 '실제 정본') — 쓰기를 맡는 할 일은 화면 이름으로."""
    out = []
    for prop in ORDER_PROPS:
        via = [ERP_ACTIONS[name].label for name in prop.via if name in ERP_ACTIONS]
        out.append({"key": prop.key, "name": prop.name, "column": prop.column, "shape": prop.shape,
                    "access": prop.access, "access_label": prop.access_label, "via": " · ".join(via),
                    "note": prop.note})
    return out


def _erp_links(code: str) -> list[dict[str, Any]]:
    """그 물건 종류의 나가는 · 들어오는 연결(:data:`ERP_LINKS`)."""
    rows = []
    for start, label, end in ERP_LINKS:
        if code in (start, end):
            other = end if start == code else start
            obj = get_type(other)
            rows.append({"rel": label, "direction": "out" if start == code else "in", "type": other,
                         "label": obj.label if obj is not None else other})
    return rows


def ontology_erp_type(code: Any) -> Optional[dict[str, Any]]:
    """ERP 물건 종류 상세(``GET /api/brain/ontology/erp/<종류>``) — 모르는 종류는 ``None``(404). DB 를 읽지 않는다."""
    obj = get_type(code)
    if obj is None:
        return None
    needs = {need for need, mapped in ERP_NEED_TYPES.items() if mapped == obj.type}
    is_order = obj.type == "erp:order"
    return {"type": obj.type, "label": obj.label, "sub": obj.sub, "icon": obj.icon, "readable": obj.readable,
            "read_note": obj.read_note, "hidden": obj.masked,
            "source": {"table": obj.table, "json": obj.json, "text": obj.source, "read_path": obj.read_path,
                       "history": obj.history},
            "knowledge": [{"type": t, "label": TYPE_DISPLAY.get(t, (t,))[0]} for t in ERP_KNOWLEDGE.get(obj.type, ())],
            "masked": len(masked_props()) if is_order else 0, "props": _erp_props() if is_order else [],
            "links": _erp_links(obj.type),
            "actions": [_erp_action_row(spec) for spec in ERP_ACTIONS.values() if spec.target == obj.type],
            "cq": [cq.cq_id for cq in CQS if needs & set(cq.needs)]}
