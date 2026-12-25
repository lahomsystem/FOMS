"""회사 지식 준비물의 지식 항목 · 연결 · 벡터. 이름과 글은 모두 지어낸 것이다.

나무(`--tree`)의 옛 서비스로 만들기 제안을 넣고 곧바로 반영한다. 그래서 판과 이력, 릴리스가 실제와 같은 길로 생긴다.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

REASON = "준비물 자료"
DOC = {"approved_by": "시험대표", "approved_at": "2026-10-20"}
LONG_AGO = "2026-01-05"
DOOR, SLIDE, HALL = "common/door", "common/slide", "haud/hall"
FIT, ASSIGN, OLD_RULE = "common/fit", "common/rule/assign", "common/rule/old"
FACTS = tuple(f"lahom/fact-{n}" for n in range(1, 5))


@dataclass
class Seeder:
    """자료를 심는 사람과 시각. `now` 는 UTC 이고 시간대 표시가 없다."""

    db: Any
    admin: Any
    now: datetime.datetime

    def at(self, days: int, minutes: int = 0) -> datetime.datetime:
        """`now` 에서 `days` 일 전(뒤이은 `minutes` 분)."""
        return self.now - datetime.timedelta(days=days) + datetime.timedelta(minutes=minutes)

    def create(self, key: str, item_type: str, name: str, text: str, *, brand: str = "COMMON", layer: str = "common",
               days: int = 9, **values: Any) -> Any:
        """항목 하나를 만들어 반영하고 지금 줄을 돌려준다."""
        from foms.services.brain.proposals import Proposer, propose_create
        from foms.services.brain.store import current_object

        full = {"name": name, "text": text, "status": "active", "confidence": "confirmed", "visibility": "all", **values}
        if item_type in ("fact", "price_rule", "policy", "template"):
            full["payload"] = {"doc_id": key.rsplit("/", 1)[-1].replace("-", "_"), **DOC, **full.get("payload", {})}
        change = propose_create(self.db, key=key, brand=brand, layer=layer, item_type=item_type, values=full,
                                reason=REASON, proposer=Proposer.user(self.admin.id), now=self.at(days), known="")
        self.apply(change, days)
        return current_object(self.db, key)

    def apply(self, change: Any, days: int, minutes: int = 0) -> Any:
        """제안을 관리자가 반영한다."""
        from foms.services.brain.apply import apply_change

        return apply_change(self.db, change.id, actor=self.admin, now=self.at(days, minutes))

    def link(self, kind: str, start: str, end: str, days: int = 8) -> Any:
        """연결 하나를 반영한다."""
        from foms.services.brain.proposals import Proposer, propose_link

        change = propose_link(self.db, op="link_add", kind=kind, from_key=start, to_key=end, reason=REASON,
                              proposer=Proposer.user(self.admin.id), now=self.at(days))
        return self.apply(change, days)


def calculator(now: datetime.datetime) -> None:
    """견적 계산기 설정에 지어낸 제품과 손잡이 묶음을 넣는다. 계산기 자리로 가는 연결은 이 값이 있어야 만들고 유지한다."""
    from sqlalchemy.orm import Session

    from wdcalculator_db import init_wdcalculator_db, wd_calculator_engine
    from wdcalculator_models import WDCalculatorProductSettings

    options = [{"id": n, "name": f"시험 손잡이 {n}", "price": 100 * n} for n in (1, 2)]
    init_wdcalculator_db()
    with Session(wd_calculator_engine) as session:
        session.add(WDCalculatorProductSettings(
            id=1, products=[{"id": 7, "name": "시험 문짝 제품", "pricing_type": "1m", "price_1m": 2000}],
            additional_options=[{"id": 4, "name": "시험 손잡이 묶음", "options": options}], created_at=now, updated_at=now))
        session.commit()


#: (키, 종류, 이름, 글, 나머지 칸). 종류마다 하나 이상이고 보기 범위 넷과 상태 셋이 들어 있다.
ITEMS: tuple[tuple[str, str, str, str, dict[str, Any]], ...] = (
    (DOOR, "product_line", "여닫이 문짝", "앞으로 당겨 여는 문짝이다.", {"copies": ["상담 문짝 안내", "상품 설명 문짝 칸"]}),
    (SLIDE, "product_line", "미닫이 문짝", "옆으로 밀어 여는 문짝이다.", {}),
    (HALL, "product_line", "복도장", "복도 벽에 붙이는 얕은 장이다.", {"brand": "HAUD"}),
    ("common/brand", "brand", "시험 브랜드", "문짝과 장을 만드는 시험 브랜드이다.", {}),
    ("option/4-1", "option", "시험 손잡이 1", "문짝에 다는 둥근 손잡이다.", {}),
    ("option/4-2", "option", "시험 손잡이 2", "문짝에 다는 긴 손잡이다.", {}),
    ("common/spec-door", "spec", "문짝 높이 규격", "문짝 높이는 천장 높이에 맞춘다.", {"payload": {"pref_label": "문짝 높이"}}),
    ("common/spec-door-old", "spec", "문짝 높이 옛 규격", "문짝 높이는 천장보다 조금 낮게 한다.",
     {"payload": {"pref_label": "문짝 옛 높이"}}),
    (FIT, "build_rule", "문짝 맞춤 규칙", "문짝 틈은 위아래를 같게 둔다.", {"checked_at": LONG_AGO}),
    ("common/fresh", "build_rule", "문짝 새 규칙", "경첩은 문짝 높이에 맞춰 나눈다.", {"checked_at": "2026-12-01"}),
    ("common/draft", "build_rule", "문짝 초안 규칙", "아직 정하지 않은 문짝 규칙이다.", {"status": "draft"}),
    ("common/retired", "build_rule", "문짝 옛 규칙", "이제 쓰지 않는 문짝 규칙이다.", {}),
    ("common/gone", "build_rule", "기간이 끝난 규칙", "지난달까지만 쓰던 규칙이다.", {"valid_to": "2026-11-30"}),
    (ASSIGN, "build_rule", "도면 담당 정하기", "도면 담당은 시험 AI 가 제안하고 대표가 정한다.", {}),
    (OLD_RULE, "build_rule", "옛 도면 담당 규칙", "도면 담당은 영업이 고른다.", {}),
    ("common/policy", "policy", "교환 정책", "제작을 시작한 문짝은 교환하지 않는다.", {"brand": "LAHOM"}),
    ("common/discount", "price_rule", "문짝 할인 재량", "문짝 할인은 상담팀장이 정한다.",
     {"brand": "LAHOM", "visibility": "price", "checked_at": "2026-12-01"}),
    ("common/decision", "owner_decision", "문짝 안내 결정", "문짝 안내는 사진을 먼저 받고 한다.",
     {"brand": "LAHOM", "visibility": "admin", "valid_from": "2026-11-20", "evidence_kind": "decision",
      "evidence_ref": "D901", "payload": {"decision_no": "D901", "decided_on": "2026-11-20"}}),
    ("common/term", "term", "댐퍼", "문짝이 천천히 닫히게 하는 부품이다.", {"payload": {"aliases": ["완충 장치"]}}),
    ("common/step", "process_step", "실측 방문", "집에 가서 크기를 재는 단계이다.",
     {"payload": {"erp_stage": "MEASURE", "step_order": 2}}),
    ("cs/situation", "situation", "문 처짐 사진을 받음", "손님이 처진 문짝 사진을 보낸 상황이다.", {"layer": "cs"}),
    ("cs/template", "template", "문짝 안내 답", "사진을 보내 주시면 확인하고 안내하겠습니다.",
     {"layer": "cs", "payload": {"intents": ["door_guide"]}}),
    ("cs/lesson", "lesson", "문짝 상담 배운 점", "사진을 먼저 받으면 상담이 짧아진다.",
     {"layer": "cs", "visibility": "team:CS"}),
    ("cs/tone", "tone", "상담 말투", "짧고 또렷하게 답한다.", {"layer": "cs"}),
    ("drawing/part", "part_kind", "문짝 그림 조각", "도면에서 문짝을 나타내는 조각이다.", {"layer": "drawing"}),
    ("drawing/rule", "drawing_rule", "문짝 도면 규칙", "문짝 도면에는 경첩 자리를 표시한다.",
     {"layer": "drawing", "visibility": "team:DRAWING"}),
    ("common/case", "case", "문짝 높이 사례", "천장이 기운 집에서 문짝을 나누어 달았다.", {}),
    ("common/question", "question", "문짝 재질 질문", "문짝 재질 안내를 정해야 한다.", {"visibility": "admin"}),
)
LINKS = (
    ("applies_to", FIT, DOOR), ("applies_to", "drawing/rule", DOOR), ("applies_to", "common/discount", DOOR),
    ("applies_to", "cs/situation", DOOR), ("requires", FIT, SLIDE), ("copy_in", FIT, "cs/template"),
    ("value_from", DOOR, "calc:product/7"), ("value_from", "option/4-1", "calc:option/4:1"),
    ("value_from", "option/4-2", "calc:option/4:2"),
)


def items(seeder: Seeder) -> None:
    """항목과 연결을 심는다. 판이 둘 이상인 것, 은퇴한 것도 만든다."""
    for key, item_type, name, text, extra in ITEMS:
        seeder.create(key, item_type, name, text, **extra)
    for number, key in enumerate(FACTS, start=1):
        seeder.create(key, "fact", f"복도장 안내 {number}", f"복도장은 벽 {number}면에 붙일 수 있다.", brand="LAHOM", days=6)
    for row in LINKS:
        seeder.link(*row)
    _versions(seeder)
    seeder.db.commit()


def _versions(seeder: Seeder) -> None:
    from foms.services.brain.proposals import Proposer, propose_retire, propose_update

    person = Proposer.user(seeder.admin.id)
    for days, text in ((5, "앞으로 당겨 여는 문짝이다. 앞 공간이 있어야 한다."),
                       (1, "앞으로 당겨 여는 문짝이다. 앞에 문짝 폭만큼 공간이 있어야 한다.")):
        version = 1 if days == 5 else 2
        change = propose_update(seeder.db, key=DOOR, base_version=version, after={"text": text}, reason=REASON,
                                proposer=person, now=seeder.at(days), known="")
        seeder.apply(change, days)
    gone = propose_retire(seeder.db, key="common/retired", base_version=1, reason=REASON, proposer=person,
                          now=seeder.at(4))
    seeder.apply(gone, 4)


def vectors(db: Any, now: datetime.datetime) -> int:
    """지금 쓰는 항목마다 벡터 한 줄. 벡터 형이 없는 PostgreSQL 이면 표를 만들지 않고 0 을 돌려준다."""
    from sqlalchemy import select, text

    from foms.persistence.brain.models import BrainObject
    from foms.persistence.brain.vectors import vector_metadata
    from foms.services.brain.embeddings import store_vector
    from tools.qa.fixtures.knowledge_fakes import fake_vector

    if db.connection().dialect.name == "postgresql":
        if not db.execute(text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")).first():
            return 0
        db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    vector_metadata.create_all(db.connection())
    rows = db.scalars(select(BrainObject).where(BrainObject.superseded_at.is_(None), BrainObject.status == "active")
                      .order_by(BrainObject.item_key)).all()
    for row in rows:
        body = f"{row.name}\n{row.text}"
        store_vector(db, "brain_item", row.item_key, row.version, fake_vector(body), f"{row.id:064d}", now)
    db.commit()
    return len(rows)
