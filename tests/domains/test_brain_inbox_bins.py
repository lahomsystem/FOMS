"""'승인 대기' 네 묶음 · 한글 제목 · 첫 탭 · 쉬운 말(설계서 7.9 단계 1 · 사장님 11-03 "사용법이 너무 어려워").

묶음은 서버가 정한다 — 이름표 칸만 바뀌는 고침 ① · 엇갈림 · 질문 만들기 ③ · 사본 자리 링크 ④ · 그 밖 ②(대조군: 이름표 + 다른 칸,
글 고침, 다른 링크는 ②). ① · ④ 는 '금액이 바뀔 수 있어요' 대신 '글과 금액은 그대로'를 보인다.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from db import db_session
from foms.services.brain.display import approval_meaning
from foms.services.brain.inbox import inbox
from foms.services.brain.inbox_bins import bulk_ok_any_grade, card_bin
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.schemas import diff_rows
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_object
from tests.support.brain_review_support import items, people, review_world
from tests.support.brain_support import NOW, REASON, agent_judge

LATER = NOW + datetime.timedelta(minutes=5)
ROOT_JS = Path(__file__).resolve().parents[2] / "static/js/brain"


@pytest.fixture(autouse=True)
def _agent_judge():
    with agent_judge():
        yield


def _payload(before, after):
    return {"payload": {"before": before, "after": after}}


LABELS_ONLY = _payload({"doc_id": "x", "pref_label": None}, {"doc_id": "x", "pref_label": "첫인사 상용구",
                                                             "aliases": ["인사말"]})


@pytest.mark.parametrize("op, item_type, fields, link_kind, want", [
    ("update", "template", LABELS_ONLY, None, "names"),
    ("update", "price_rule", _payload({"pref_label": "가"}, {"pref_label": "나", "basis": "calc"}), None, "content"),
    ("update", "template", {**LABELS_ONLY, "text": {"before": "가", "after": "나"}}, None, "content"),
    ("update", "template", _payload({"pref_label": "가"}, {"pref_label": "가"}), None, "content"),  # 바뀐 칸 없음
    ("create", "conflict", {"name": {"before": None, "after": "엇갈림"}}, None, "decide"),
    ("create", "question", {"name": {"before": None, "after": "질문"}}, None, "decide"),
    ("create", "price_rule", {"name": {"before": None, "after": "새 값"}}, None, "content"),
    ("link_add", None, None, "copy_in", "mark"),
    ("link_add", None, None, "value_from", "content"),
    ("retire", "policy", None, None, "content"),
])
def test_bins_are_decided_by_what_changes(op, item_type, fields, link_kind, want):
    assert card_bin(op, item_type, fields, link_kind) == want
    assert bulk_ok_any_grade(op, item_type, fields, link_kind) is (want in ("names", "mark"))


def test_meaning_is_one_warning_line_and_drops_the_price_warning_when_amounts_cannot_change():
    from foms.services.brain.display import INBOX_NOTE
    names = approval_meaning("update", "price_rule", "names")
    assert names == "이름만 바뀝니다(다른 이름 포함). 안내 내용과 금액은 바뀌지 않습니다." and "금액이 바뀔 수 있습니다" not in names
    assert approval_meaning("update", "price_rule", "content") == "고객에게 안내하는 금액이 바뀔 수 있습니다. 숫자를 확인해 주세요."
    assert approval_meaning("link_add", None, "mark") == "표시만 바뀝니다. 안내 내용과 금액은 바뀌지 않습니다."
    assert approval_meaning("create", "template") == "고객에게 그대로 나가는 문구입니다."
    assert approval_meaning("update", "lesson") == ""  # 되풀이 안내는 카드에 없다(대조군)
    assert "승인하면" in INBOX_NOTE and "변경 이력" in INBOX_NOTE  # 위에 한 번만


def test_label_changes_of_a_type_without_schema_are_shown_as_named_rows_not_json():
    rows = diff_rows("template", LABELS_ONLY)
    assert [(r["label"], r["after"]) for r in rows] == [("한글 이름", "첫인사 상용구"), ("비슷한 말", ["인사말"])]
    mixed = diff_rows("template", _payload({"doc_id": "x"}, {"doc_id": "y", "pref_label": "가"}))
    assert [r["label"] for r in mixed] == ["한글 이름", "기타 세부 항목"]  # 이름표 밖 칸은 한 줄로(대조군)


def test_inbox_cards_carry_bin_and_korean_title(app):
    world = review_world(db_session)
    admin = world["people"]["admin"]
    door = current_object(db_session, "common/door")
    labels = propose_update(db_session, key="common/door", base_version=door.version,
                            after={"payload": {**(door.payload or {}), "pref_label": "여닫이 문"}},
                            reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")
    db_session.commit()
    cards = {c["main"]["id"]: c for c in inbox(db_session, viewer_of(admin), now=LATER)["cards"]}
    assert cards[labels.id]["bin"] == "names" and cards[labels.id]["title"] == "여닫이 문"
    assert "안내 내용과 금액은 바뀌지 않습니다" in cards[labels.id]["main"]["meaning"]
    price = cards[world["changes"]["price"]]
    assert price["bin"] == "content" and price["title"] == price["name"]  # 한글 이름이 없으면 이름(대조군)


def _client(app, user_id):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
    return client


def test_first_tab_is_inbox_only_when_there_is_something_to_decide(app):
    who = people(db_session)
    items(db_session, who["admin"])
    db_session.commit()
    empty = _client(app, who["admin"].id).get("/brain").get_data(as_text=True)
    assert 'nav-link active" id="brain-tab-search-btn"' in empty  # 결정할 것이 없으면 찾기
    propose_update(db_session, key="cs/lesson/photo", base_version=1, after={"name": "사진 먼저 꼭 받기"}, reason=REASON,
                   proposer=Proposer.user(who["admin"].id), now=NOW, known="")
    db_session.commit()
    html = _client(app, who["admin"].id).get("/brain").get_data(as_text=True)
    assert 'nav-link active" id="brain-tab-inbox-btn"' in html
    assert "승인 대기" in html and "지식 찾기" in html and "더 보기" in html and "brain-inbox-bins.js" in html
    assert html.index('id="brain-tab-inbox-btn"') < html.index('id="brain-tab-search-btn"') < html.index("더 보기")
    assert 'class="dropdown-item" id="brain-tab-table-btn"' in html  # 지식 표는 더 보기 안
    assert "넣기" not in html.split('id="brain-tab-inbox"')[1].split("</section>")[0]  # 승인 대기 칸 글에 '넣기' 없음


# ── 2단계: ① 이름 표 · ④ 한 번에(D151) ──────────────────────────────────
def _label_change(admin, key, label):
    row = current_object(db_session, key)
    return propose_update(db_session, key=key, base_version=row.version,
                          after={"payload": {**(row.payload or {}), "pref_label": label}},
                          reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")


def _tpl(admin):
    from tests.support.brain_review_support import DOC
    from tests.support.brain_support import create
    return create(db_session, admin, "lahom/tpl", item_type="template", layer="cs", brand="LAHOM", name="greeting",
                  text="안녕하세요", payload={"doc_id": "tpl", "intents": ["hours"], **DOC})


def test_admin_bulk_approves_label_only_changes_of_any_grade_and_refuses_mixed_batches(app):
    from foms.persistence.brain.models import BrainChange
    from foms.services.brain.decide import bulk_apply
    from foms.services.brain.errors import BrainShapeError

    world = review_world(db_session)
    admin, cs_mgr = world["people"]["admin"], world["people"]["cs_mgr"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")  # 상용구 = 등급 B
    price = _label_change(admin, "common/shipping", "운임 추가비")  # 가격 규칙 = 등급 B
    db_session.commit()
    assert {tpl.grade, price.grade} == {"B"}
    with pytest.raises(BrainShapeError):  # 글이 바뀌는 등급 B(운임 글 고침)가 섞이면 통째 거절
        bulk_apply(db_session, [tpl.id, world["changes"]["price"]], actor=admin, now=LATER)
    with pytest.raises(BrainShapeError):  # 상담팀장도 ④ · 글 고침은 못 넓힌다 — 글이 바뀌는 등급 B 가 섞이면 통째 거절
        bulk_apply(db_session, [tpl.id, world["changes"]["price"]], actor=cs_mgr, now=LATER)
    db_session.rollback()
    assert db_session.get(BrainChange, tpl.id).status == "open"  # 아무것도 안 썼다
    out = bulk_apply(db_session, [tpl.id, price.id], actor=admin, now=LATER)
    db_session.commit()
    assert sorted(a["id"] for a in out["applied"]) == sorted([tpl.id, price.id]) and out["failed"] == []
    assert current_object(db_session, "lahom/tpl").payload["pref_label"] == "첫인사 상용구"
    assert current_object(db_session, "lahom/tpl").text == "안녕하세요"  # 글은 그대로


def test_inbox_marks_label_only_b_changes_bulk_ok_for_the_admin_only(app):
    world = review_world(db_session)
    admin = world["people"]["admin"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")
    db_session.commit()
    card = next(c for c in inbox(db_session, viewer_of(admin), now=LATER)["cards"] if c["main"]["id"] == tpl.id)
    assert card["bin"] == "names" and card["main"]["bulk_ok"] is True and card["title"] == "첫인사 상용구"
    assert card["main"]["confirm"] is None  # 관리자의 이름표만 고침은 확인 칸 없음(D151 — 확인할 글 · 금액이 없다)
    price = next(c for c in inbox(db_session, viewer_of(admin), now=LATER)["cards"]
                 if c["main"]["id"] == world["changes"]["price"])
    assert price["main"]["bulk_ok"] is False  # 글이 바뀌는 등급 B 는 한 장씩(대조군)
    pref = next(r for r in card["main"]["fields"] if r["field"] == "payload.pref_label")
    assert pref["editable"] is True and pref["label"] == "한글 이름"


def test_renamed_label_is_approved_with_the_edited_name_on_a_type_without_schema(app):
    from foms.services.brain.decide import apply_decision

    world = review_world(db_session)
    admin = world["people"]["admin"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")
    db_session.commit()
    apply_decision(db_session, tpl.id, actor=admin, base_version=tpl.base_version, now=LATER,
                   edits={"payload.pref_label": "첫 인사 상용구"},
                   confirm={"field": "payload.pref_label", "value": "첫 인사 상용구"})
    db_session.commit()
    assert current_object(db_session, "lahom/tpl").payload["pref_label"] == "첫 인사 상용구"


def test_copy_targets_read_as_place_names():
    from foms.services.brain.inbox_bins import ref_label
    assert ref_label("form:lahom-option-table") == "기본 옵션표"
    assert ref_label("store:lahom-main") == "스마트스토어 상세 · lahom-main"
    assert ref_label("lahom/ep") == "lahom/ep" and ref_label(None) == ""


# ── 3단계: ② 문장 카드 ───────────────────────────────────────────────────
def test_content_card_carries_sentence_price_line_and_who_can_see(app):
    from foms.services.brain.external import catalog_source
    from foms.services.brain.proposals import propose_create
    from tests.support.brain_support import synth_catalog, values

    world = review_world(db_session)
    admin = world["people"]["admin"]
    made = propose_create(db_session, key="common/handle-extra", brand="COMMON", layer="common", item_type="price_rule",
                          values=values("손잡이 추가비", text="손잡이를 바꾸는 옵션이에요. 금액은 견적 계산기 값을 따라요.",
                                        checked_at="2026-11-03", payload={"doc_id": "handle-extra", "basis": "calc",
                                                                         "approved_by": "합성", "approved_at": "2026-11-03"}),
                          reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="",
                          evidence=["plan:synth#handle", "calc:option/3:5"])
    db_session.commit()
    with catalog_source(synth_catalog):
        cards = {c["main"]["id"]: c for c in inbox(db_session, viewer_of(admin), now=LATER)["cards"]}
    main = cards[made.id]["main"]
    assert cards[made.id]["bin"] == "content"
    assert main["sentence"] == "손잡이를 바꾸는 옵션이에요. 금액은 견적 계산기 값을 따라요."
    assert len(main["prices"]) == 1 and main["prices"][0]["exists"] is True and "300" in main["prices"][0]["value"]
    assert main["visible_to"] == "내부 직원 모두"
    shipping = cards[world["changes"]["price"]]["main"]  # 글 고침 제안 — 새 글, 계산기 자리 없음(대조군)
    assert shipping["sentence"] == "지역별 운임 새 기준" and shipping["prices"] == []


# ── 4단계: ③ 질문 카드(D152) ─────────────────────────────────────────────
def _question(admin, about_key, text="스토어 상세는 '2주 이내', 회사 지식은 '실측일로부터 5~7일'"):
    from foms.services.brain.proposals import propose_create
    from tests.support.brain_support import values
    return propose_create(db_session, key="conflict/lahom-synth1", brand="COMMON", layer="common", item_type="conflict",
                          values=values("시공 기간이 두 곳에 다르게 적혀 있어요", text=text),
                          reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="",
                          evidence=["plan:synth#c1", f"about:{about_key}", "about:common/missing"])


def test_question_card_shows_the_knowledge_side_and_answer_codes_close_it(app):
    from foms.persistence.brain.models import BrainChange
    from foms.services.brain.decide import apply_decision, reject_decision

    world = review_world(db_session)
    admin = world["people"]["admin"]
    q = _question(admin, "common/door")
    db_session.commit()
    card = next(c for c in inbox(db_session, viewer_of(admin), now=LATER)["cards"] if c["main"]["id"] == q.id)
    door = current_object(db_session, "common/door")
    assert card["bin"] == "decide"
    assert card["main"]["about"] == [{"key": "common/door", "title": door.name, "text": door.text or "",
                                      "version": door.version, "changed_since": False}]  # 없는 항목은 빠진다(대조군)
    assert "2주 이내" in card["main"]["sentence"]
    # '바깥 글이 맞아요' = 지식 글 고침 제안 → 바로 승인 → 질문을 그 까닭으로 닫음(화면이 부르는 차례 그대로)
    edit = propose_update(db_session, key="common/door", base_version=door.version, after={"text": "실측 뒤 2주 안"},
                          reason="사장님 답 — 바깥 글이 맞아요", proposer=Proposer.user(admin.id), now=LATER, known="")
    apply_decision(db_session, edit.id, actor=admin, base_version=door.version, now=LATER,
                   confirm={"field": "text", "value": "실측 뒤 2주 안"})
    reject_decision(db_session, q.id, actor=admin, code="outside_right", now=LATER)
    db_session.commit()
    assert current_object(db_session, "common/door").text == "실측 뒤 2주 안"
    closed = db_session.get(BrainChange, q.id)
    assert closed.status == "rejected" and closed.reject_code == "outside_right"
    from foms.services.brain.errors import BrainRejectedError
    with pytest.raises(BrainRejectedError):  # 같은 질문은 다시 열리지 않는다(거절 기록 — 7.5)
        _question(admin, "common/door")


def test_answer_codes_are_known_reject_codes_and_hidden_from_plain_reject_chips():
    from foms.services.brain.constants import ANSWER_CODES, REJECT_CODES
    from foms.services.brain.display import REJECT_LABELS
    assert set(ANSWER_CODES) <= set(REJECT_CODES) and all(code in REJECT_LABELS for code in REJECT_CODES)
    question = (ROOT_JS / "brain-inbox-question.js").read_text(encoding="utf-8")
    card = (ROOT_JS / "brain-inbox-card.js").read_text(encoding="utf-8")
    assert all(f"'{code}'" in question for code in ANSWER_CODES)
    assert "FOMS_BRAIN_INBOX_QUESTION" in card and "answers.indexOf(choice.value) < 0" in card


# ── 5단계: 지식 한 개 화면(설계서 7.9 화면 6) ────────────────────────────
def test_item_page_puts_people_words_first_and_machine_detail_inside_more(app):
    world = review_world(db_session)
    admin = world["people"]["admin"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")
    db_session.commit()
    from foms.services.brain.decide import apply_decision
    row = current_object(db_session, "lahom/tpl")
    after_aliases = {**(row.payload or {}), "aliases": ["인사말", "안녕하세요"]}
    apply_decision(db_session, tpl.id, actor=admin, base_version=tpl.base_version, now=LATER,
                   confirm={"field": "payload.pref_label", "value": "첫인사 상용구"})
    db_session.commit()
    row = current_object(db_session, "lahom/tpl")
    propose_update(db_session, key="lahom/tpl", base_version=row.version, after={"payload": after_aliases},
                          reason=REASON, proposer=Proposer.user(admin.id), now=LATER, known="")
    db_session.commit()
    html = _client(app, admin.id).get("/brain/items/lahom/tpl").get_data(as_text=True)
    head, rest = html.split('<details class="brain-prop__drawer" data-brain-card-more>', 1)
    assert '<h1 class="brain-card__title">첫인사 상용구</h1>' in head  # 영어 키(greeting)가 아니라 한글 이름
    assert "사용 중" in head and "승인을 기다리는 수정 1개" in head and "안녕하세요" in head
    assert "라홈 상담<" in head and "어디에 쓰이나" in head and "data-brain-propose-open" in head  # 유형은 칩에만(한 번)
    assert "brain-badge--confirmed" not in head and "lahom/tpl · 버전" not in head  # 기계 칸은 자세히 보기 안(확신 배지는 값만 — H2)
    assert "brain-badge--confirmed" in rest and "버전 " in rest and "lahom/tpl · 버전" not in rest and "근거 · 만든 이 · 승인자" in rest  # 키는 주소에만(F12)
    assert "한눈에" in html and "수정 기록(" in html and "연결된 지식(" in html


def test_admin_approves_a_label_only_b_change_without_confirm_but_others_still_need_it(app):
    from foms.services.brain.decide import apply_decision
    from foms.services.brain.errors import BrainConfirmError
    from foms.services.brain.review_rules import confirm_value

    world = review_world(db_session)
    admin = world["people"]["admin"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")
    db_session.commit()
    assert confirm_value(tpl.op, tpl.fields, tpl.item_type) == ("payload.pref_label", "첫인사 상용구")  # 다른 사람용
    apply_decision(db_session, tpl.id, actor=admin, base_version=tpl.base_version, now=LATER)
    db_session.commit()
    assert current_object(db_session, "lahom/tpl").payload["pref_label"] == "첫인사 상용구"
    with pytest.raises(BrainConfirmError):  # 글이 바뀌는 등급 B 는 여전히 확인 글이 있어야 한다(대조군)
        apply_decision(db_session, world["changes"]["price"], actor=admin, base_version=1, now=LATER)


def test_cs_manager_decides_label_only_changes_of_any_layer_and_type_but_nothing_else(app):
    """D167 — ① 이름표만 고침은 상담팀장도(가격 규칙 · 공통 바탕 포함). 글 고침 · 다른 팀장 · 볼 수 없는 항목은 대조군."""
    from foms.persistence.brain.models import BrainChange
    from foms.services.brain.decide import apply_decision, bulk_apply
    from foms.services.brain.errors import BrainPermissionError, BrainShapeError
    from foms.services.brain.inbox import inbox_counts

    world = review_world(db_session)
    admin, cs_mgr, dr_mgr = (world["people"][k] for k in ("admin", "cs_mgr", "dr_mgr"))
    price = _label_change(admin, "common/shipping", "운임 추가비")  # 사장님 몫 유형 · 공통 바탕
    door = _label_change(admin, "common/door", "여닫이 문")  # 공통 바탕(층 승인자 없음)
    hidden = _label_change(admin, "drawing/rule/final", "최종 도면만")  # 도면팀만 보는 항목
    db_session.commit()

    box = inbox(db_session, viewer_of(cs_mgr), now=LATER)
    mine = {c["main"]["id"]: c for c in box["cards"]}
    assert {price.id, door.id} <= set(mine) and mine[price.id]["bin"] == "names"
    assert mine[price.id]["main"]["bulk_ok"] is True and mine[price.id]["main"]["confirm"] is None
    assert world["changes"]["price"] not in mine and hidden.id not in mine  # 글 고침 · 볼 수 없는 항목은 그대로 안 보인다
    assert inbox_counts(db_session, viewer_of(cs_mgr), LATER)["cards"] == len(box["cards"])
    assert door.id not in {c["main"]["id"] for c in inbox(db_session, viewer_of(dr_mgr), now=LATER)["cards"]}

    with pytest.raises(BrainShapeError):  # 도면팀장은 이름표만이어도 등급 A 만(대조군)
        bulk_apply(db_session, [door.id], actor=dr_mgr, now=LATER)
    with pytest.raises(BrainPermissionError):
        apply_decision(db_session, door.id, actor=dr_mgr, base_version=door.base_version, now=LATER)
    db_session.rollback()
    with pytest.raises(BrainPermissionError):  # 고쳐 넣기로 글이 섞이면 상담팀장 권한은 사라진다(반영 동작이 다시 본다)
        apply_decision(db_session, price.id, actor=cs_mgr, base_version=price.base_version, now=LATER,
                       edits={"text": "운임 새 글"}, confirm={"field": "text", "value": "운임 새 글"})
    db_session.rollback()
    assert db_session.get(BrainChange, price.id).status == "open"

    out = bulk_apply(db_session, [price.id, door.id], actor=cs_mgr, now=LATER)
    db_session.commit()
    assert sorted(a["id"] for a in out["applied"]) == sorted([price.id, door.id]) and out["failed"] == []
    assert current_object(db_session, "common/shipping").payload["pref_label"] == "운임 추가비"
    assert current_object(db_session, "common/shipping").text == "지역별 운임 기준"  # 글은 그대로


def test_label_only_change_also_opens_the_current_text_and_approves_an_edited_text(app):
    """사장님 D177 — 이름표만 바꾸는 고침 제안도 지금 내용을 고칠 칸(edit_extra)으로 열고, 고친 내용으로 승인하면 항목 글이 바뀐다.
    내용이 바뀌는 제안은 edit_extra 가 없다(대조군 — 내용 칸은 이미 전 → 후 줄에 있다)."""
    from foms.services.brain.decide import apply_decision

    world = review_world(db_session)
    admin = world["people"]["admin"]
    _tpl(admin)
    tpl = _label_change(admin, "lahom/tpl", "첫인사 상용구")
    db_session.commit()
    cards = inbox(db_session, viewer_of(admin), now=LATER)["cards"]
    main = next(c for c in cards if c["main"]["id"] == tpl.id)["main"]
    assert [r["field"] for r in main["fields"]] == ["payload.pref_label"]
    assert [(r["field"], r["before"], r["after"], r["editable"]) for r in main["edit_extra"]] == [
        ("text", "안녕하세요", "안녕하세요", True)]
    price = next(c for c in cards if c["main"]["id"] == world["changes"]["price"])["main"]
    assert price["edit_extra"] == []
    apply_decision(db_session, tpl.id, actor=admin, base_version=tpl.base_version, now=LATER,
                   edits={"payload.pref_label": "첫인사 상용구", "text": "안녕하세요, 반갑습니다"})
    db_session.commit()
    row = current_object(db_session, "lahom/tpl")
    assert row.text == "안녕하세요, 반갑습니다" and row.payload["pref_label"] == "첫인사 상용구"


LEARN = "agent:cs_handoff_learning"


@pytest.mark.parametrize("proposer, kind, link_to, want", [
    (LEARN, "applies_to", "common/synth-door", "rules"),  # 밤 배우기 이어 붙이기 — 끝을 가리지 않는다(허용 짝이 제품 · 옵션)
    (LEARN, "at_step", "process_step/install", "rules"), (LEARN, "uses", "common/term-a", "rules"),
    (LEARN, "refines", "common/price-a", "rules"), (LEARN, "quantity_from", "common/spec-a", "rules"),
    (LEARN, "value_from", "calc:option/1:2", "content"),  # 금액 — 한 장씩
    (LEARN, "requires", "product_line/lahom-1", "content"), (LEARN, "excludes", "product_line/lahom-1", "content"),
    ("import", "uses", "common/term-a", "rules"), ("import", "refines", "common/price-a", "rules"),
    ("import", "quantity_from", "common/spec-a", "rules"),
    ("import", "applies_to", "common/other", "rules"),  # 옮기기 묶음의 적용도 끝을 가리지 않는다(11-27 되채우기 — 허용 짝이 제품 · 옵션)
    ("import", "at_step", "process_step/install", "rules"),
    ("import", "value_from", "calc:option/1:2", "content"), ("import", "requires", "common/other", "content"),
    ("import", "excludes", "common/other", "content"),  # 옮기기 묶음이어도 금액 · 꼭 같이 · 같이 안 됨은 한 장씩
    ("agent:cs", "uses", "common/term-a", "content"), ("user:1", "refines", "common/price-a", "content"),
    ("agent:cs_photo", "applies_to", "common/synth-door", "content"),
])
def test_rule_bin_widens_to_the_night_learning_links_of_the_widened_kinds(proposer, kind, link_to, want):
    """설계 글 2026-11-26 7.2 — 밤 배우기가 사장님께 여쭙는 잇기는 ⑥ 규칙 잇기 칸에 모인다. 금액 · 꼭 같이 · 같이 안 됨은 ② 한
    장씩, 사람 · 다른 에이전트 제안 · 빼기도 ② 그대로(대조군)."""
    from foms.services.cs_agent.handoff_learning_gates import AGENT

    ends = {"proposed_by": proposer, "link_from": "lahom/handoff-a", "link_to": link_to}
    assert card_bin("link_add", "fact", None, kind, **ends) == want
    assert bulk_ok_any_grade("link_add", "fact", None, kind, **ends) is False  # ⑥ 은 한 장씩(카드 다듬기 2단계 1)
    assert card_bin("link_remove", "fact", None, kind, **ends) == "content"
    assert LEARN == f"agent:{AGENT}"


@pytest.mark.parametrize("kind", ["requires", "excludes"])
def test_constraint_links_stay_one_card_at_a_time_even_from_the_import_batch(kind):
    """D203 — 옮기기 묶음의 꼭 같이 · 같이 못 함은 끝이 계산기 제품이어도 ② 한 장씩(⑥ 한꺼번에에 섞이지 않는다). 시작 유형이
    모두 등급 A 가 아니라 등급 A 한꺼번에 길로도 못 들어간다."""
    from foms.services.brain.constants import ALLOWED_LINKS, GRADE_A, TYPE_GRADES

    ends = {"proposed_by": "import", "link_from": "lahom/rule-a", "link_to": "product_line/lahom-1"}
    assert card_bin("link_add", "build_rule", None, kind, **ends) == "content"
    assert bulk_ok_any_grade("link_add", "build_rule", None, kind, **ends) is False
    assert card_bin("link_add", "build_rule", None, "applies_to", **ends) == "rules"  # 대조군 — 규칙 → 제품은 ⑥
    assert all(TYPE_GRADES[t] != GRADE_A for t in ALLOWED_LINKS[kind][0])
