"""일 지키기 다시 돌려 보기(U18) — 설계서 §9.1 표 14~22번. 모든 시험은 enforce · log 두 방식으로 돈다."""

from __future__ import annotations

from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    OTHER, SID, as_window, assert_blocked, assert_passes, bash_in, big_card, card, clause_no, cli, edit, edits, env,
    error_rows, ev, events, force_edit, fx, gate_rows, goal_check, hook, is_deny, item_no, item_texts, judge_report,
    judge_round, kinds, ol, order_hook, owner_rows, raw_rows, reason_of, repo_template, report_text, say, sdir, state,
    stop, tampers, tcs, verdict, would_count,
)

# ---------------------------------------------------------------- 14 · "왜 다르냐"


def test_row_14_why_different(env):
    out = say(env, "왜 시안이랑 다르게 만들었어?")
    assert "사과로 시작하지 말 것" in str(out)
    assert "사과로 시작하지 말 것" not in str(say(env, "계속"))


# ---------------------------------------------------------------- 15 · 카드 없는 평범한 창


def test_row_15_plain_session(env):
    assert hook(env, "brief", "agent") is None
    assert stop(env) is None
    assert hook(env, "bash_pre", "bash") is None
    assert hook(env, "bash_post", "bash", hook_event_name="PostToolUse") is None
    assert not (sdir() / "card").exists()
    for i, name in enumerate(("a", "b", "c")):
        assert edit(env, f"foms/{name}.py", f"t{i}") is None
    assert card().startswith("w-")
    assert len(raw_rows(sdir() / "edits.jsonl")) == 3
    assert state()["remaining"] == [] and not state()["big"]


# ---------------------------------------------------------------- 16 · 장치 고장은 시끄럽게


def test_row_16_hook_error_is_loud(env):
    def boom(payload):
        raise RuntimeError("장치가 깨졌다")

    env.allow_errors = True  # 일부러 고장 낸다(env 정리 단계의 hook_errors 검사를 끈다)
    env.mp.setitem(order_hook.HOOKS, "turn_end", (("turn_end", boom),))
    assert stop(env) is None  # 훅은 죽지 않고(끝 코드 0 과 같다) 아무것도 막지 않는다
    assert len(error_rows()) == 1
    assert "지시 지킴 장치 고장" in str(say(env, "계속"))


# ---------------------------------------------------------------- 17 · 큰 일 사유의 문턱


def _w(i: int) -> str:
    return f"cccc{i:04d}-aaaa-bbbb-cccc-0000000000{i:02d}"


def _reasons(env, sid: str) -> list[str]:
    return tcs.big_reasons(card(sid), env.repo)


def test_row_17_big_reason_edges(env):
    a, b, c, d, e, f, g = (_w(i) for i in range(1, 8))
    for i in range(3):
        force_edit(env, f"static/s{i}.css", f"t{i}", sid=a)
    assert _reasons(env, a) == []
    force_edit(env, "static/s3.css", "t3", sid=a)
    assert _reasons(env, a) == ["screens"]
    for i in range(10):
        force_edit(env, f"foms/f{i}.py", f"t{i}", sid=b)
    assert _reasons(env, b) == []
    force_edit(env, "foms/f10.py", "t10", sid=b)
    assert _reasons(env, b) == ["files"]
    force_edit(env, "docs/specs/new.md", "t0", sid=c)
    assert _reasons(env, c) == []
    force_edit(env, "foms/x.py", "t1", sid=c)
    assert _reasons(env, c) == ["spec"]
    force_edit(env, "docs/notes/n.md", "t0", sid=d)
    hook(env, "brief", "agent", sid=d, tool_input={"subagent_type": "planner", "description": "설계", "prompt": "설계서"})
    assert _reasons(env, d) == []
    force_edit(env, "foms/x.py", "t1", sid=d)
    assert _reasons(env, d) == ["planner"]
    force_edit(env, "templates/a.html", "t0", sid=e)
    assert _reasons(env, e) == ["new-screen"]
    edit(env, "templates/partials/b.html", "t0", sid=f)
    edit(env, "templates/x/_row.html", "t1", sid=f)
    assert _reasons(env, f) == []
    assert any(r.get("rule") == "new-area" for r in gate_rows())
    edits.ensure_card(g, env.repo)
    for i in range(12):  # 셸이 남긴 약한 줄은 몇 개여도 사유가 되지 않는다
        ol.append(sdir(g) / "edits.jsonl", "shell", "test", path=f"static/w{i}.css", root=env.repo.as_posix(),
                  sha="s", tool_use_id=f"x{i}")
    assert _reasons(env, g) == []


# ---------------------------------------------------------------- 18 · 시안 말은 시간이 지나면 풀린다


def test_row_18_mockup_hint_expires(env):
    b, c, d = _w(2), _w(3), _w(4)
    say(env, "이 화면은 시안 그대로 만들어 주세요")
    for text in ("하나", "둘", "셋"):
        say(env, text)
    assert edit(env, "templates/old.html", "t1") is None
    assert "mockup" not in _reasons(env, SID) and would_count() == 0
    say(env, "시안 없이 만들어 주세요", sid=b)
    assert edit(env, "templates/old.html", "t1", sid=b) is None
    assert "mockup" not in _reasons(env, b) and would_count() == 0
    say(env, "이 화면을 만들어 주세요", sid=c)
    edits.ensure_card(c, env.repo)
    ol.append(ol.tasks_root() / card(c) / "events.jsonl", "order", "test", pick=f"{c[:8]}:1", text="원문", part=None)
    assert edit(env, "docs/design/mockups/a.html", "t0", "<div>\n</div>\n", sid=c) is None
    assert _reasons(env, c) == ["mockup"]
    assert tcs.card_state(card(c), env.repo)["remaining"] == []
    assert_blocked(env, edit(env, "templates/old.html", "t2", sid=c), "rule-3")
    as_window(env, c)
    assert cli(env, "card", "no-mockup", "시안 없는 일")[0] == 2
    code, _, err = cli(env, "card", "cover", "docs/design/mockups/a.html:1-2", "--state", "기본", "--viewport", "pc",
                       "--anchor", "div")
    assert code == 0, err
    assert edit(env, "templates/old.html", "t3", sid=c) is None
    say(env, "이 화면은 시안 그대로 만들어 주세요", sid=d)  # 창 3의 경계: 글 둘만 더 왔으면 아직 살아 있다
    for text in ("하나", "둘"):  # (셋이 더 오면 꺼지는 쪽은 맨 위 SID 창이 잰다)
        say(env, text, sid=d)
    out = edit(env, "templates/old.html", "t4", sid=d)
    if env.enforce:
        assert is_deny(out) and "cover" in reason_of(out)
    else:
        assert out is None
    assert [r["rule"] for r in gate_rows() if r.get("session") == d] == ["rule-3"]


# ---------------------------------------------------------------- 19 · 물어보는 창은 막지 않는다


def test_row_19_plain_question_passes(env):
    say(env, "계속")
    q = fx(env, "ask")["tool_input"]["questions"]
    assert hook(env, "ask_pre", "ask", tool_use_id="toolu_p1") is None
    hook(env, "ask_post", "ask", tool_use_id="toolu_p1", hook_event_name="PostToolUse",
         tool_response={"questions": q, "answers": {q[0]["question"]: "줄여서 하기"}})
    assert [r["picked"] for r in owner_rows() if r["k"] == "answer"] == ["줄여서 하기"]
    big_card(env)  # 큰 일 카드의 있는 항목 번호를 쓴다 — "카드에 없는 항목"이 아니라 '그대로'가 없어서 막혀야 한다
    no = clause_no()

    def tagged(*labels: str) -> list[dict]:
        return [{"question": f"[카드 {card()} #{no}] 줄여도 됩니까?", "header": "승인", "multiSelect": False,
                 "options": [{"label": x, "description": "설명"} for x in labels]}]

    # 양성 대조를 먼저 — log 의 would 는 카드마다 한 번만 적히므로, 뒤에 두면 잘못 적혀도 못 본다
    ok = hook(env, "ask_pre", "ask", tool_use_id="toolu_p3", tool_input={"questions": tagged("줄여서 하기", "시안 그대로 하기")})
    assert_passes(ok)
    assert ok is None and would_count("ask-tag") == 0 and not gate_rows()
    out = hook(env, "ask_pre", "ask", tool_use_id="toolu_p2", tool_input={"questions": tagged("줄여서 하기", "더 줄이기")})
    assert_blocked(env, out, "ask-tag")
    why = reason_of(out) if env.enforce else str(next(r["reasons"] for r in gate_rows() if r.get("rule") == "ask-tag"))
    assert "'그대로'가 든 것이 없습니다" in why and "없는 항목" not in why, why


# ---------------------------------------------------------------- 20 · 목표 기준의 반례


def test_row_20_goal_check_counterexample(env):
    big_card(env, "빈 칸이 없어야 합니다.")
    code, _, err = cli(env, "card", "goal", "빈 칸이 없다", "--cmd", "python -c pass", "--for", str(clause_no()))
    assert code == 0, err
    g = item_no(kind="goal")
    first = report_text(card(), [verdict(g)], [goal_check(g, "값이 비면 못 잰다")])
    judge_round(env, first, items=f"#{g}")
    assert g in state()["remaining"]
    assert next(it["status"] for it in state()["items"] if it["no"] == g) == "불합격"
    assert cli(env, "card", "status")[0] == 1
    second = report_text(card(), [verdict(g)], [goal_check(g)])
    judge_round(env, second, agent="b2c3d4e5f6a7b8c9d", items=f"#{g}", tid="toolu_j2")
    assert next(it["status"] for it in state()["items"] if it["no"] == g) == "합격"


# ---------------------------------------------------------------- 21 · 장부 가운데 줄을 지우면


def _bash_round(env, command: str, tid: str, mutate=None) -> None:
    bash_in(env, "bash_pre", command, tid)
    if mutate:
        mutate()
    bash_in(env, "bash_post", command, tid)


def test_row_21_ledger_chain_broken(env):
    big_card(env, "버튼은 오른쪽에 두세요. 글자는 14px 로 하세요.")
    path = ol.tasks_root() / card() / "events.jsonl"
    assert cli(env, "ledger", "verify", card())[0] == 0
    _bash_round(env, "echo ok", "toolu_s1", lambda: ol.append(sdir(OTHER) / "state.jsonl", "compact", "other", count=1))
    assert tampers() == []  # 다른 창이 정상으로 덧붙인 것은 걸지 않는다

    def cut_middle():
        lines = path.read_bytes().split(b"\n")
        assert len([x for x in lines if x]) >= 3
        del lines[1]
        path.write_bytes(b"\n".join(lines))

    _bash_round(env, "sed -i 2d events.jsonl", "toolu_s2", cut_middle)
    assert cli(env, "ledger", "verify", card())[0] == 1
    assert any("장부가 깨짐" in t for t in item_texts())
    assert len(tampers()) >= 1


# ---------------------------------------------------------------- 22 · 새 탭은 시안이나 small 이 있어야


def test_row_22_new_area(env):
    big_card(env, "새 탭을 만들어 주세요.")
    force_edit(env, "templates/x.html", "toolu_n1")
    judge_round(env, judge_report("report_new_area_fail", card()))
    found = [it for it in state()["items"] if "새 탭 · 새 영역" in it["text"]]
    assert found and "templates/x.html" in found[0]["text"] and found[0]["status"] == "불합격"
    assert found[0]["no"] in state()["remaining"]
    assert cli(env, "read", "close")[0] == (1 if env.enforce else 0)
