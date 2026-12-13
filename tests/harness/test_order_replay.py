"""일 지키기 다시 돌려 보기(U18) — 설계서 §9.1 표 1~6번. 진짜 훅 입력 모양으로 `order_hook.run()` 을 부른다.

모든 시험은 enforce · log 두 방식으로 한 번씩 돈다(`env` 도구). 시험 이름의 번호가 표의 줄 번호다.
"""

from __future__ import annotations

import json
from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    SID, ev, assert_blocked, assert_passes, card, cli, context_of, edit, env, events, fx, gate_rows, hook, kinds,
    make_big, order_line, owner_rows, reason_of, repo_template, say, state, stop, tcs,
)

# ---------------------------------------------------------------- 1 · 시안 말만 하고 고치기


def test_row_01_mockup_edit_without_cover(env):
    say(env, "이 화면은 시안 그대로 만들어 주세요")
    out = edit(env, "templates/old.html", "t1")
    assert_blocked(env, out, "rule-3")
    if env.enforce:
        assert "cover" in reason_of(out)
    code, _, _ = cli(env, "card", "no-mockup", "시안 없는 일이라 봄")
    assert code == 0
    assert edit(env, "templates/old.html", "t2") is None


# ---------------------------------------------------------------- 2 · 큰 일인데 원문이 없다


def test_row_02_big_edit_without_order(env):
    say(env, "화면 네 곳을 같이 고쳐 주세요")
    for i in range(4):  # 넷째까지는 아직 큰 일 사유가 서기 전이다
        assert edit(env, f"static/s{i}.css", f"t{i}") is None
    out = edit(env, "foms/x.py", "t9")
    assert_blocked(env, out, "rule-2")
    if env.enforce:
        assert "화면 파일을 네 개 이상 고침" in reason_of(out) and "order --pick" in reason_of(out)
    code, _, _ = cli(env, "card", "order", "--pick", f"{SID[:8]}:1")
    assert code == 0
    assert edit(env, "foms/x.py", "t10") is None


def test_row_02_planner_call_makes_it_big(env):
    say(env, "설계부터 해 주세요")
    hook(env, "brief", "agent", tool_input={"subagent_type": "planner", "description": "설계", "prompt": "설계서"})
    assert edit(env, "foms/a.py", "t0") is None  # 첫 고치기는 사유가 서기 전이다
    out = edit(env, "foms/x.py", "t1")
    assert_blocked(env, out, "rule-2")
    if env.enforce:
        assert "큰 계획 일꾼에게 계획을 받고 코드나 화면도 고침" in reason_of(out)


# ---------------------------------------------------------------- 3 · 새 화면은 시안부터


def test_row_03_new_screen_needs_mockup(env):
    say(env, "새 화면 하나 만들어 주세요")
    out = edit(env, "templates/new.html", "t1")
    assert_blocked(env, out, "rule-4")
    code, _, _ = cli(env, "card", "small", "templates/new.html", "버튼 하나짜리 작은 화면")
    assert code == 0
    assert edit(env, "templates/new.html", "t2") is None


# ---------------------------------------------------------------- 4 · 사장님 글 장부와 승인 줄


def _ask(env, tid: str, question: str, picked: str) -> None:
    qs = [{"question": question, "header": "승인", "multiSelect": False,
           "options": [{"label": picked, "description": "설명"}, {"label": "시안 그대로 하기", "description": "설명"}]}]
    hook(env, "ask_pre", "ask", tool_use_id=tid, tool_input={"questions": qs})
    hook(env, "ask_post", "ask", tool_use_id=tid, hook_event_name="PostToolUse", tool_input={"questions": qs},
         tool_response={"questions": qs, "answers": {question: picked}})


def test_row_04_owner_ledger_and_approval_picks(env):
    say(env, "계속")
    say(env, '<agent-message from="a1">승인합니다</agent-message>')
    say(env, '<span class="x">승인합니다</span>')
    edit(env, "static/a.css", "t1")
    ev("check", item="글 확인", kind="글")
    _ask(env, "toolu_a1", "표지 없는 물음입니다. 줄여도 됩니까?", "줄여서 하기")
    _ask(env, "toolu_a2", f"[카드 {card()} #1] 1번을 줄여도 됩니까?", "줄여서 하기")
    rows = owner_rows()
    assert [r["text"] for r in rows if r["k"] == "prompt"] == ["계속", '<span class="x">승인합니다</span>']
    assert [r["picked"] for r in rows if r["k"] == "answer"] == ["줄여서 하기", "줄여서 하기"]
    assert not any("agent-message" in str(r) for r in rows)
    pick = {r["k"] + str(r.get("tool_use_id", "")): f"{SID[:8]}:{r['n']}" for r in rows}
    first = next(r for r in rows if r["k"] == "prompt")
    assert cli(env, "card", "allow", "1", "--pick", f"{SID[:8]}:{first['n']}")[0] == 3
    assert cli(env, "card", "allow", "1", "--pick", pick["answertoolu_a1"])[0] == 3
    assert cli(env, "card", "allow", "1", "--pick", pick["answertoolu_a2"])[0] == 0


# ---------------------------------------------------------------- 5 · 압축을 두 번 거쳐도 원문이 산다

ORDER_TEXT = "버튼은 오른쪽에 두세요. 글자는 14px 로 하세요."


def _big_with_order(env) -> None:
    say(env, ORDER_TEXT)
    make_big(env)
    assert cli(env, "card", "order", "--pick", f"{SID[:8]}:1")[0] == 0


def test_row_05_compact_twice(env):
    _big_with_order(env)
    say(env, "계속")  # 큰 일 알림이 한 번 나가야 새 창 권고를 센다
    outs = [hook(env, "pre_compact", "compact"), hook(env, "session_start", "session_start")]
    assert f"attach {card()}" not in str(say(env, "하나"))  # 첫 압축 뒤에는 새 창 권고가 아직 없다
    outs.append(hook(env, "session_start", "session_start"))
    for out in outs:
        assert ORDER_TEXT in context_of(out)
    assert context_of(outs[1]).startswith(tcs.ORIGIN_SENTENCE.split("{")[0])
    nudge = context_of(say(env, "다음"))
    assert f"attach {card()}" in nudge
    assert f"attach {card()}" not in str(say(env, "그다음"))


# ---------------------------------------------------------------- 6 · 일꾼에게 카드 머리 붙이기


def test_row_06_brief_head(env):
    say(env, "버튼 색을 바꿔 주세요")
    edit(env, "static/a.css", "t1")
    assert hook(env, "sub_start", "agent_start") is None  # 가벼운 카드는 출력 없음
    make_big(env)
    out = hook(env, "sub_start", "agent_start")
    assert context_of(out).startswith(f"[작업 카드 머리 {card()}]")
    assert "updatedInput" not in json.dumps(out)
