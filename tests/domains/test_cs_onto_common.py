"""'상담 전체 공통' 묶음 상황을 상담 AI 가 늘 읽는다(설계서 2026-12-09-brain-common-situation-group · 사장님 12-09 "상황에 맞게
파악해 대응해").

완료 기준: 묶음이 있으면 손님 글 이름표와 상관없이 상황 · 걸린 기준 답 줄이 늘 실린다 · 대화 처음 · 끝 · 글이 온 시각으로 알아채라는
안내가 들어간다 · 묶음이 없으면(지금 운영) 칸이 글자까지 그대로다 · 글자 상한을 넘으면 뒤 상황 · 뒤 기준 답부터 자른다 · 보기 조건
밖 줄은 싣지 않는다. 합성 값만(꾸민 이름 · 글).
"""

from __future__ import annotations

import pytest

from db import db_session
from foms.services.brain.apply import apply_change
from foms.services.brain.constants import SITUATION_GROUP_HEAD
from foms.services.brain.proposals import Proposer, propose_retire
from foms.services.brain.store import current_object
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_cases import QUOTE
from foms.services.cs_agent import onto_block as block_module
from foms.services.cs_agent.onto_block import FOLLOW_HEAD, MAX_CHARS, ONTO_BLOCK_HEAD, WIDE_CHARS
from foms.services.cs_agent.onto_common import (
    COMMON_CHARS, COMMON_HEAD, COMMON_RULES, MAX_ANSWERS, MAX_SITUATIONS, TEXT_CHARS, common_block, common_lines,
)
from foms.services.cs_agent.onto_settings import ONTO_FOLLOW_FIELD, ONTO_GRAPH_FIELD, ONTO_WIDE_FIELD
from foms.services.cs_agent.onto_wide import onto_lines
from models import SystemSetting
from tests.domains.test_cs_drafting import FakeBrain, channel, customer, result, run, turn  # noqa: F401
from tests.domains.test_brain_plan_labels import PHONE
from tests.domains.test_cs_onto_graph import DAY, DOC, _products
from tests.support.brain_support import NOW, create, link, person
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

ASK = "합성장 합성 손잡이 문의요"
HELLO = "안녕하세요"  # 어떤 이름표에도 맞지 않는 글
GROUP = f"{SITUATION_GROUP_HEAD}cs-common"
ON = {ONTO_GRAPH_FIELD: True}


def _doc(doc_id):
    return {**DOC, "doc_id": doc_id}


def _situation(admin, slug, name, *, text="합성 상황 글.", answers=(), group=GROUP, **extra):
    """묶음 아래 상황 하나 + 기준 답들(``answers`` = (지식 id, 이름) 짝)."""
    key = f"cs/situation/{slug}"
    create(db_session, admin, key, item_type="situation", layer="cs", name=name, text=text, **extra)
    if group:
        link(db_session, admin, "broader", key, group)
    for doc_id, tpl_name in answers:
        create(db_session, admin, f"cs/tpl-{doc_id}", item_type="template", layer="cs", name=tpl_name,
               payload={**_doc(doc_id), "intents": ["hours"]})
        link(db_session, admin, "answers", f"cs/tpl-{doc_id}", key)
    return key


def _group(admin, key=GROUP, **extra):
    return create(db_session, admin, key, item_type="situation", layer="cs", name="합성 상담 전체 공통",
                  text="합성 묶음 글.", **extra)


def _retire(admin, key):
    row = current_object(db_session, key)
    change = propose_retire(db_session, key=key, base_version=row.version, reason="합성 은퇴",
                            proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, change.id, actor=admin, now=NOW)


def _lines(text=HELLO, cfg=ON):
    block, _clash = onto_lines(db_session, cfg, [text], brand="LAHOM", day=DAY, now=NOW)
    return block


@pytest.fixture
def admin(app):
    person_ = person(db_session, "onto_common_admin")
    _products(person_)
    create(db_session, person_, "common/spec-door", item_type="spec", name="합성 문 규격",
           payload={"value": 18, "unit": "mm"})
    link(db_session, person_, "applies_to", "common/spec-door", "product_line/lahom-1")
    db_session.commit()
    return person_


def test_group_is_always_loaded_even_when_no_label_matches_and_the_guide_is_in(admin):
    _group(admin)
    _situation(admin, "first", "합성 첫인사", text="대화가 막 시작됐다.",
               answers=[("tpl-greet", "합성 첫인사 기준 답")])
    _situation(admin, "closed", "합성 상담 시간 밖", answers=[("tpl-closed", "합성 시간 밖 기준 답")])
    db_session.commit()
    block = _lines(HELLO)  # 이름표로 찾은 물건은 하나도 없다
    assert block[0] == COMMON_HEAD and block[1:3] == COMMON_RULES
    text = "\n".join(block)
    assert f"{QUOTE}합성 상담 시간 밖 — 합성 상황 글. → 기준 답 [tpl-closed] 합성 시간 밖 기준 답" in text
    assert f"{QUOTE}합성 첫인사 — 대화가 막 시작됐다. → 기준 답 [tpl-greet] 합성 첫인사 기준 답" in text
    assert "대화의 처음과 끝" in text and "지금(KST)" in text and "알아챈다" in text
    assert ONTO_BLOCK_HEAD not in text and "합성 상담 전체 공통" not in text  # 묶음 이름은 싣지 않는다
    assert not any(head in text for head in ("situation/", "cs/", "common/", "product_line/"))  # 키 없음


def test_group_comes_first_and_item_block_follows_within_the_one_cap(admin):
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    block = _lines(ASK)
    assert block[0] == COMMON_HEAD
    at = block.index(ONTO_BLOCK_HEAD)
    assert f"{QUOTE}합성장" in block[at:] and block[:at] == tuple(common_lines(db_session, brand="LAHOM", day=DAY))
    assert sum(len(line) + 1 for line in block) <= MAX_CHARS  # 둘을 합쳐도 한 칸 상한 안
    wide = _lines(ASK, {**ON, ONTO_FOLLOW_FIELD: True, ONTO_WIDE_FIELD: True})
    assert wide[0] == COMMON_HEAD and ONTO_BLOCK_HEAD in wide and sum(len(line) + 1 for line in wide) <= WIDE_CHARS


def test_without_a_group_nothing_changes_byte_for_byte(admin):
    assert common_lines(db_session, brand="LAHOM", day=DAY) == ()
    assert _lines(HELLO) == ()  # 지금 운영 — 묶음도 없고 이름표도 안 맞으면 칸이 없다
    before = _lines(ASK)
    assert before[0] == ONTO_BLOCK_HEAD
    _group(admin)  # 묶음만 있고 걸린 상황이 없다
    _situation(admin, "loose", "합성 묶음 밖 상황", group=None, answers=[("tpl-loose", "합성 밖 기준 답")])
    db_session.commit()
    assert _lines(HELLO) == ()
    assert "\n".join(_lines(ASK)).encode("utf-8") == "\n".join(before).encode("utf-8")


def test_graph_switch_off_keeps_the_block_empty(admin):
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    assert _lines(HELLO, {}) == () and _lines(HELLO, {ONTO_FOLLOW_FIELD: True}) == ()


def test_over_the_cap_cuts_later_situations_then_later_answers_first(admin):
    _group(admin)
    long_name = "합" * 20
    for i in range(MAX_SITUATIONS + 2):
        _situation(admin, f"s{i:02d}", f"합성 상황 {i:02d} {long_name}", text="글" * 300,
                   answers=[(f"a{i:02d}-{j}", f"합성 기준 답 {i:02d}-{j} {long_name}") for j in range(MAX_ANSWERS + 1)])
    db_session.commit()
    block = common_lines(db_session, brand="LAHOM", day=DAY)
    text = "\n".join(block)
    assert sum(len(line) + 1 for line in block) <= COMMON_CHARS
    assert "합성 상황 00" in text and "합성 상황 0" + str(MAX_SITUATIONS + 1) not in text  # 앞 상황이 남고 뒤 상황이 빠진다
    assert sum(line.startswith(QUOTE) for line in block) < MAX_SITUATIONS  # 상한 글자 때문에 상황 수 상한보다 먼저 잘린다
    assert "[a00-0]" in text and "[a00-1]" not in text  # 기준 답은 상황마다 하나까지
    assert max(line.count("글") for line in block) <= TEXT_CHARS  # 상황 글은 100자까지만
    assert sum(len(line) + 1 for line in _lines(ASK)) <= MAX_CHARS


def test_fits_when_short_and_keeps_answers_in_order(admin):
    _group(admin)
    _situation(admin, "a", "합성 짧은 상황", answers=[("tpl-x", "합성 가"), ("tpl-y", "합성 나"), ("tpl-z", "합성 다")])
    db_session.commit()
    text = "\n".join(common_lines(db_session, brand="LAHOM", day=DAY))
    assert text.count("기준 답 [") == MAX_ANSWERS  # 상황마다 하나까지


def test_out_of_sight_lines_are_not_loaded(admin):
    _group(admin)
    ok = _situation(admin, "ok", "합성 보이는 상황", answers=[("tpl-ok", "합성 보이는 답")])
    _situation(admin, "hidden", "합성 관리자 상황", visibility="admin")
    _situation(admin, "other", "합성 하우드 상황", brand="HAUD")
    gone = _situation(admin, "gone", "합성 은퇴 상황")
    create(db_session, admin, "cs/tpl-admin", item_type="template", layer="cs", name="합성 관리자 답", visibility="admin",
           payload={**_doc("tpl-admin"), "intents": ["hours"]})
    link(db_session, admin, "answers", "cs/tpl-admin", ok)
    other_group = create(db_session, admin, "situation/other-bundle", item_type="situation", layer="cs",
                         name="합성 다른 묶음", text="합성 글.")  # 키 머리가 묶음이 아니다
    _situation(admin, "elsewhere", "합성 다른 묶음 소속", group=other_group.item_key)
    _retire(admin, gone)
    db_session.commit()
    text = "\n".join(common_lines(db_session, brand="LAHOM", day=DAY))
    assert "합성 보이는 상황" in text and "[tpl-ok]" in text
    for absent in ("합성 관리자 상황", "합성 하우드 상황", "합성 은퇴 상황", "합성 관리자 답", "합성 다른 묶음"):
        assert absent not in text


def test_a_hidden_or_other_brand_group_loads_nothing(admin):
    _group(admin, visibility="admin")
    _situation(admin, "first", "합성 첫인사")
    db_session.commit()
    assert common_lines(db_session, brand="LAHOM", day=DAY) == ()


def _settings(**values):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, version=1, setting_value={**st.DEFAULTS, **values}))
    db_session.commit()


def _draft(channel, chat, text):
    customer(channel, chat, text=text)
    brain_fn = FakeBrain(result())
    run(channel, brain_fn=brain_fn)
    (request,) = brain_fn.requests
    return request


def test_the_real_draft_request_carries_the_common_lines(channel):
    admin = person(db_session, "onto_common_draft_admin")
    _group(admin)
    _situation(admin, "first", "합성 첫인사")  # 채널 준비물의 지식 문서와 맞추지 않게 기준 답은 달지 않는다
    db_session.commit()
    _settings(**{ONTO_GRAPH_FIELD: False})
    assert _draft(channel, "cc-1", HELLO).onto_lines == ()  # 칸을 끄면(처음 값) 그대로
    _settings(**ON)
    got = _draft(channel, "cc-2", HELLO).onto_lines
    assert got[0] == COMMON_HEAD and f"{QUOTE}합성 첫인사 — 합성 상황 글." in got


def test_common_texts_are_short_and_the_cap_is_500():
    assert COMMON_CHARS == 500 and MAX_ANSWERS == 1 and MAX_SITUATIONS == 6
    assert len(COMMON_HEAD) + sum(len(rule) for rule in COMMON_RULES) < 200


def test_five_real_sized_situations_all_fit_in_the_cap(admin):
    _group(admin)
    sizes = [(30, 11), (23, 14), (27, 7), (29, 8), (34, 23)]  # 운영 12-09 실제 다섯 상황 — (상황 글 자, 기준 답 id 자)
    for i, (text_len, id_len) in enumerate(sizes):
        doc_id = f"{i}" + "d" * (id_len - 1)
        _situation(admin, f"r{i}", f"합성 상황 {i}", text="글" * text_len, answers=[(doc_id, doc_id)])
    db_session.commit()
    block = common_lines(db_session, brand="LAHOM", day=DAY)
    assert sum(len(line) + 1 for line in block) <= COMMON_CHARS
    assert sum(line.startswith(QUOTE) for line in block) == 5 and sum("→ 기준 답 [" in line for line in block) == 5


def test_a_situation_in_the_common_block_is_not_loaded_again_by_name(admin):
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    text_in = f"{ASK} 합성 첫인사 문의"
    for cfg in (ON, {**ON, ONTO_FOLLOW_FIELD: True}, {**ON, ONTO_FOLLOW_FIELD: True, ONTO_WIDE_FIELD: True}):
        block = _lines(text_in, cfg)
        assert sum(line.startswith(f"{QUOTE}합성 첫인사 —") for line in block) == 1  # 공통 칸에만 한 번
        assert f"{QUOTE}합성장" in block  # 대조군: 이름이 맞은 제품은 그대로 실린다
    _situation(admin, "loose", "합성 묶음 밖 상황", group=None)  # 대조군: 공통 칸 밖 상황은 이름 맞춤으로 실린다
    db_session.commit()
    keys_in = common_block(db_session, brand="LAHOM", day=DAY)[1]
    assert keys_in == {"cs/situation/first"}
    assert any(line == f"{QUOTE}합성 묶음 밖 상황" or line.startswith(f"{QUOTE}합성 묶음 밖 상황 —") for line in _lines(f"{ASK} 합성 묶음 밖 상황 문의",
                                                                         {**ON, ONTO_FOLLOW_FIELD: True}))


def test_follow_only_path_puts_common_first_within_the_cap(admin):
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    block = _lines(ASK, {**ON, ONTO_FOLLOW_FIELD: True})  # 넓혀 읽기 없이 따라가기만
    assert block[0] == COMMON_HEAD and ONTO_BLOCK_HEAD in block and FOLLOW_HEAD not in block
    assert sum(len(line) + 1 for line in block) <= MAX_CHARS
    assert _lines(HELLO, {**ON, ONTO_FOLLOW_FIELD: True})[0] == COMMON_HEAD  # 물건이 없어도 공통 칸은 실린다


def test_masked_names_and_texts_drop_out_of_the_common_block(admin):
    _group(admin)
    _situation(admin, "leak-name", f"합성 {PHONE} 상황", answers=[("tpl-a", "합성 가림 상황 답")])
    _situation(admin, "leak-text", "합성 글 새는 상황", text=f"합성 {PHONE} 글", answers=[("tpl-b", f"합성 {PHONE} 답"),])
    _situation(admin, "ok", "합성 멀쩡한 상황", answers=[("tpl-c", "합성 멀쩡한 답")])
    db_session.commit()
    block = common_lines(db_session, brand="LAHOM", day=DAY)
    text = "\n".join(block)
    assert PHONE not in text and "합성 가림 상황 답" not in text  # 이름이 걸린 상황은 그 아래 기준 답까지 통째로 빠진다
    assert f"{QUOTE}합성 글 새는 상황\n" in text  # 글만 걸리면 이름만 싣는다
    assert "[tpl-b]" not in text  # 이름이 걸린 기준 답만 빠진다
    assert f"{QUOTE}합성 멀쩡한 상황" in text and "[tpl-c]" in text


def test_the_reserve_can_cut_the_item_block_but_never_the_other_way(admin, monkeypatch):
    before = _lines(ASK)
    assert before[0] == ONTO_BLOCK_HEAD
    size = sum(len(line) + 1 for line in before)
    monkeypatch.setattr(block_module, "MAX_CHARS", size + 5)
    assert _lines(ASK) == before  # 공통 칸이 없으면 꼭 맞게 든다
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    block = _lines(ASK)
    assert block[0] == COMMON_HEAD  # 공통 칸은 먼저 잡히고
    assert ONTO_BLOCK_HEAD not in block and f"{QUOTE}합성장" not in "\n".join(block)  # 예약 때문에 걸린 물건 칸이 잘린다
