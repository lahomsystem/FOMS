"""압축 · 새 창 훅(compact) 시험 — 설계서 [B] · [G], §6.4 ④ ⑫, §7 U8."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import compact  # noqa: E402

SID = "aaaa1111-0000"
OTHER = "bbbb2222-0000"
NEW = "cccc3333-0000"
CARD = "w-1211-aaaa1111"
OTHER_CARD = "w-1211-bbbb2222"
FIRST = "버튼은 오른쪽에 두고 색은 남색으로 한다. 처음 말씀."
MOCKUP = "docs/design/mockups/a.html"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log)."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    return tmp_path


def sdir(sid: str = SID) -> Path:
    return ol.tasks_root() / "_sessions" / sid


def make_card(sid: str = SID, card: str = CARD, big: bool = True, orders: tuple[str, ...] = (FIRST,)) -> None:
    """창 `sid` 에 붙은 열린 카드. big 이면 시안 파일 고침 한 줄로 큰 일 사유를 세운다."""
    ev = ol.tasks_root() / card / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=sid, starts={"owner": 1, "edits": 1, "state": 1})
    for text in orders:
        ol.append(ev, "order", "t", pick=None, text=text, part=None)
    sdir(sid).mkdir(parents=True, exist_ok=True)
    (sdir(sid) / "card").write_text(card + "\n", encoding="utf-8")
    if big:
        ol.append(sdir(sid) / "edits.jsonl", "edit", "t", path=MOCKUP, root="C:/DEV/FOMS", tool="Write",
                  agent_type=None, sha="s1", existed=False, tool_use_id="tu")


def start(source: str = "resume", sid: str = SID, **extra) -> dict | None:
    return compact.session_start({"session_id": sid, "source": source, "hook_event_name": "SessionStart",
                                  **extra})


def context(out: dict | None) -> str:
    return out["hookSpecificOutput"]["additionalContext"]


def origin(card: str = CARD) -> str:
    return compact.ORIGIN_SENTENCE.format(order_md=(ol.tasks_root() / card / "ORDER.md").as_posix())


def compact_rows(sid: str = SID) -> list[dict]:
    path = sdir(sid) / "state.jsonl"
    return [r for r in ol.read(path) if r["k"] == "compact"] if path.is_file() else []


# ---------------------------------------------------------------- 꼭 넣을 경우 1 · 2 — 크기 · 출처 · 경로

def test_long_order_stays_within_budget_with_origin_first(env):
    make_card(orders=("가" * 30000,))
    pre = compact.pre_compact({"session_id": SID, "trigger": "manual"})
    post = context(start("compact"))
    for text in (pre, post):
        assert len(text) <= 9000
        assert text.startswith(origin())
        assert (ol.tasks_root() / CARD / "ORDER.md").as_posix() in text
        assert "지금 읽어라" in text
        assert text.replace(origin(), "").count("가") == compact.FIRST_CAP  # 출처 문장 속 "가" 는 뺀다


def test_many_orders_keep_first_whole_and_newest_first(env):
    mids = tuple(f"중간 말씀 {i} " + "나" * 500 for i in range(1, 40))
    make_card(orders=(FIRST, *mids, "마지막 말씀 다"))
    text = context(start("resume"))
    assert len(text) <= 9000
    assert FIRST in text
    assert text.index("마지막 말씀 다") < text.index("중간 말씀 39")
    assert "나머지 원문" in text and "개는" in text and "지금 읽어라" in text


def test_short_orders_are_all_kept_verbatim(env):
    make_card(orders=(FIRST, "둘째 말씀", "셋째 말씀"))
    text = context(start("startup"))
    assert FIRST in text and "둘째 말씀" in text and "셋째 말씀" in text
    assert "지금 읽어라" not in text


def test_text_has_covers_remaining_and_approvals(env):
    make_card()
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(sdir() / "owner.jsonl", "answer", "t", tool_use_id="q1", q="다르게 해도 됩니까",
              picked="네, 달라도 그대로 진행")
    ol.append(ev, "cover", "t", mockup="docs/design/mockups/b.html", lines="10-40", state="기본",
              viewport="1280x800", data=None, sha="x", anchor=None)
    ol.append(ev, "allow", "t", item=1, pick=f"{SID[:8]}:1")
    text = context(start("resume"))
    assert "시안 칸 #1: docs/design/mockups/b.html 줄 10-40" in text
    assert "시안과 다르게 하기 #1 — 고르신 글 「네, 달라도 그대로 진행」" in text
    assert "남은 항목 " in text
    pre = compact.pre_compact({"session_id": SID})
    assert pre.index(compact.INTRO_PRE) < pre.index(FIRST) and FIRST in pre


# ---------------------------------------------------------------- 꼭 넣을 경우 3 — 가벼운 카드 · 카드 없는 창

def test_light_card_window_adds_nothing_but_logs_compact(env):
    make_card(big=False)
    assert start("compact") is None
    assert compact.pre_compact({"session_id": SID}) is None
    assert [r["count"] for r in compact_rows()] == [1]


def test_card_without_order_rows_adds_nothing(env):
    make_card(orders=())
    assert start("resume") is None
    assert compact.pre_compact({"session_id": SID}) is None


def test_window_without_card_adds_nothing_but_logs_compact(env):
    assert start("compact") is None
    assert compact.pre_compact({"session_id": SID}) is None
    assert [r["count"] for r in compact_rows()] == [1]
    assert start("startup", sid=NEW) is None
    assert compact_rows(NEW) == []


def test_closed_card_adds_nothing(env):
    make_card()
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "closed", "t", ends={"owner": 1, "edits": 1, "state": 1})
    assert start("resume") is None


# ---------------------------------------------------------------- 꼭 넣을 경우 4 — 새 창은 남의 카드를 모른다

@pytest.mark.parametrize("source", ["startup", "clear", "fork", "resume"])
def test_new_window_is_not_told_about_other_windows_cards(env, source):
    make_card(sid=OTHER, card=OTHER_CARD)
    make_card()
    out = start(source, sid=NEW)
    assert out is None
    assert compact.pre_compact({"session_id": NEW}) is None
    assert compact_rows(NEW) == []


def test_working_window_text_never_names_other_card(env):
    make_card(sid=OTHER, card=OTHER_CARD, orders=("남의 말씀",))
    make_card()
    text = context(start("resume"))
    assert OTHER_CARD not in text and "남의 말씀" not in text


# ---------------------------------------------------------------- ⑫ 앞 창 번호 칸이 있을 때 · 없을 때

@pytest.mark.parametrize("key", compact.PREV_SESSION_KEYS)
def test_previous_window_field_names_previous_card(env, key):
    make_card()
    out = start("fork", sid=NEW, **{key: SID})
    text = context(out)
    assert CARD in text and f"task_card.py attach {CARD}" in text
    assert FIRST not in text


def test_no_previous_window_field_names_no_card(env):
    make_card()
    assert start("fork", sid=NEW) is None


def test_previous_window_without_open_card_or_self_names_nothing(env):
    assert start("fork", sid=NEW, previous_session_id=OTHER) is None
    make_card()
    assert start("resume", previous_session_id=SID, sid=SID) is not None  # 일하는 창은 원문을 다시 넣는다
    assert start("fork", sid=NEW, previous_session_id="../x") is None


# ---------------------------------------------------------------- ④ 출처 문장 갈아 끼우기

def test_origin_sentence_swap_changes_first_line(env, monkeypatch):
    make_card()
    monkeypatch.setattr(compact, "ORIGIN_SENTENCE", compact.ORIGIN_SENTENCE_REPORT)
    text = context(start("compact"))
    order_md = (ol.tasks_root() / CARD / "ORDER.md").as_posix()
    assert text.startswith(compact.ORIGIN_SENTENCE_REPORT.format(order_md=order_md))
    assert "어긋나는 곳을" in text


# ---------------------------------------------------------------- 압축을 두 번 겪어도

def test_replay_compact_twice_keeps_order_and_counts(env):
    make_card(orders=(FIRST, "둘째 말씀"))
    pre = compact.pre_compact({"session_id": SID, "trigger": "auto"})
    first, second = context(start("compact")), context(start("compact"))
    for text in (pre, first, second):
        assert FIRST in text and "둘째 말씀" in text
    assert first.startswith(origin()) and second.startswith(origin())
    assert [r["count"] for r in compact_rows()] == [1, 2]


# ---------------------------------------------------------------- 일꾼 압축은 총괄 창의 압축이 아니다

WORKER = {"agent_id": "a4097504892d1794b", "agent_type": "general-purpose"}


def test_worker_compact_is_not_counted_but_main_compact_is(env):
    """실측 입력: 일꾼의 SessionStart(compact)에는 agent_id · agent_type 이 붙고 총괄 것에는 없다."""
    make_card()
    start("compact")
    start("compact", **WORKER)
    start("compact", agent_id="a2", agent_type="")  # 이름 없는 내부 일꾼도 agent_id 로 가른다
    start("compact")
    assert [r["count"] for r in compact_rows()] == [1, 2]


def test_worker_compact_still_gets_order_text_but_writes_no_row(env):
    make_card(orders=(FIRST, "둘째 말씀"))
    text = context(start("compact", **WORKER))
    assert FIRST in text and "둘째 말씀" in text
    assert compact_rows() == []


def test_agent_type_alone_is_not_a_worker(env):
    """`--agent` 로 연 총괄 창은 agent_type 만 온다 — 그 창의 압축은 센다."""
    start("compact", agent_type="main-agent")
    assert [r["count"] for r in compact_rows()] == [1]


# ---------------------------------------------------------------- 켜는 방식 · 고장

def test_off_mode_does_nothing(env, monkeypatch):
    make_card()
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert start("compact") is None
    assert compact.pre_compact({"session_id": SID}) is None
    assert compact_rows() == []


def test_bad_session_id_does_nothing(env):
    assert start("compact", sid="../x") is None
    assert compact.pre_compact({"session_id": ""}) is None


def test_failure_is_logged_and_does_not_block(env, monkeypatch):
    make_card()

    def boom(*_a, **_k):
        raise RuntimeError("깨짐")

    monkeypatch.setattr(compact, "build_text", boom)
    assert start("resume") is None
    assert compact.pre_compact({"session_id": SID}) is None
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert [e["device"] for e in errors] == ["compact", "compact"]
