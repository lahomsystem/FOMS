"""여러 명이 같이 작업 M3 — 도면 판 밖의 화면(설계서 2026-11-25 multi-holder §10 M3 · §11 M2 · M3 · §8-2 24 · 37 ~ 45 · §8-3 지휘 판결).

* PC 도면별 창(``GET /api/production/part-sheet``): 줄 글은 서버가 사람마다 한 조각씩("시작 이시영 · 11/25 08:10" · "완료 이시영 ·
  11/25 11:30", K6) · 상태 칸 "재단 1/2 완료" + 작은 글 "김재단 작업 중" · 모두 완료 "재단 완료"(K4) · 아무도 안 시작 "담당 미정"(K2 그대로).
* 창 JS(Node — 서버가 그린 진짜 PC 화면 + 진짜 API 응답): 단추 [완료 처리] · [완료 취소] · [모두 완료 처리] · [모두 완료 취소](K3),
  [완료 처리] = POST 한 번(action ``check`` — 판결 2, 옛 맡기 → 완료 두 요청 없음), [모두 완료 처리] 확인 창 글은 그대로("…작업 완료로
  처리할까요?" · [작업 완료]). JS 가 보낸 몸을 진짜 서버에 다시 보내 — 남이 작업 중인 장 = 남은 사람 몫 대신 완료(반장은 '작업 시작'
  줄에 안 섬) · 빈 장 = 반장 시작 + 완료 · [완료 취소] 뒤 나 하나면 시작 취소까지.
* 바뀐 기록 낱말(작업 시트 · PC 창 같은 renderLog — §8-2 24 · §8-1, 11-27 단추 말과 맞춤): "시작" · "같이 작업" · "김재단 시작 취소 (박반장)" · "완료".
* 날짜 줄 · PC 첫 화면 줄 공정 칸 아래 = 한 명 + "외 n"(같이 작업하는 사람도 셈 — part_holders 그대로), 작업 시트 칸 옆 글은 도면 수 그대로.
* '끝' → '완료'(K4 · 지휘 판결): 단계 큰 글자 "검수 완료" = 상수 하나(견주는 다섯 곳), '내 공정' [재단 완료] · PC 마우스 글 "재단 완료 · …".
  문장 속 '끝'("끝내면 다음은" · "끝냈어요") · 이벤트 이름 "검수 끝 전제"는 그대로(음성 대조).

되돌리면 실패: 줄 글을 한 명짜리 칸으로 그림 · "재단 끝" · [작업] 단추 · PC 가 take → done 두 요청 · 대신 완료가 반장을 '작업 시작'
줄에 넣음 · 다섯 곳 중 한 곳이라도 옛 글자로 견줌. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from foms.services.order_event_display import translate_admin_override_gates
from foms.services.production.part_constants import PART_ASSEMBLE, PART_CUT, PART_INSPECT
from foms.services.production.late_rule import late_spot
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from foms.services.production_home_days import _row_bar_kind
from foms.services.production_home_read_model import production_home_stage, production_home_step_queues
from tests.domains.test_production_pc_sheet import API, PC, TABLET, _login, _order, cohort  # noqa: F401
from tests.support import production_words_complete as complete_words
from tests.support import production_words_home as home_words
from tests.support import production_words_work as work_words
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET, press_edit
from tests.support.production_part_claim_seed import HISTORY, ONE, make_user
from tests.support.production_roles import FIRST_WORK, label

ROOT = Path(__file__).resolve().parents[2]
NODE_CHECK = ROOT / "tests/support/production_pc_sheet_node_checks.js"
STAMP = r"\d{1,2}/\d{1,2} \d{2}:\d{2}"


def _key(name: str, j: int) -> str:
    return f"orders/pcs/{name}_{j}.png"


def _press(client, who, oid: int, key: str, action: str, seen: str, part: str = PART_CUT, **extra) -> dict:
    _login(client, who)
    resp = client.post(ONE, json={"order_id": oid, "drawing_key": key, "part": part, "action": action, "seen": seen, **extra})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _like(lines: list[str], heads: list[str]) -> bool:
    """줄 글이 ``heads``("시작 이시영" …) 차례와 같고 모두 " · M/D HH:MM" 로 끝나는지."""
    return len(lines) == len(heads) and all(re.fullmatch(re.escape(h) + " · " + STAMP, line) for line, h in zip(lines, heads))


def _seed():
    """도면 5장 재단(검수는 손 체크 — 엣지는 보기만이라 손 체크 대상이 아니다) — 1 둘이 모두 완료 · 2 이시영만 완료(1/2) · 3 이시영 작업 중(김재단은 반장이 시작 취소) ·
    4 아무도 안 시작(김재단이 시작했다가 시작 취소) · 5 반장이 PC [완료 처리](빈 장 = 시작 + 완료)."""
    order = _order("가람", 5, done=(PART_INSPECT,))
    oid, name = order.id, order.name
    lee, kim = make_user("이시영", part=PART_CUT), make_user("김재단", part=PART_CUT)
    boss = make_user("박반장", lead=True)
    return oid, name, lee, kim, boss


def _crew_state(client, oid, name, lee, kim, boss) -> None:
    k = [_key(name, j) for j in range(5)]
    _press(client, lee, oid, k[0], "take", "none")
    assert _press(client, kim, oid, k[0], "take", "none")["joined_late"] is True  # 거의 같이 = 저절로 같이 작업(M1)
    _press(client, lee, oid, k[0], "done", "need")
    _press(client, kim, oid, k[0], "done", "need")
    _press(client, lee, oid, k[1], "take", "none")
    _press(client, kim, oid, k[1], "join", "need", seen_me="none")
    _press(client, lee, oid, k[1], "done", "need", seen_me="held")
    _press(client, lee, oid, k[2], "take", "none")
    _press(client, kim, oid, k[2], "join", "need", seen_me="none")
    _press(client, boss, oid, k[2], "remove", "need", target_user_id=kim.id)
    _press(client, kim, oid, k[3], "take", "none")
    _press(client, kim, oid, k[3], "release", "need", seen_me="held")
    _press(client, boss, oid, k[4], "check", "none")


def _sheet(client, oid: int, part: str = PART_CUT) -> dict:
    body = client.get(f"{API}?order_id={oid}&part={part}").get_json()
    assert body["success"] is True, body
    return body["data"]


def _node(page: Path, want: dict) -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(NODE_CHECK), str(page), json.dumps(want, ensure_ascii=False)], capture_output=True, text=True,
                          encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


# --------------------------------------------------------------------------- #
# PC 도면별 창 — 서버 자료(사람마다 줄 · 1/2 완료 · 모두 완료 · 빈 도면)
# --------------------------------------------------------------------------- #
def test_pc_window_rows_are_one_piece_per_person(client, cohort) -> None:
    CUT = label(PART_CUT)
    oid, name, lee, kim, boss = _seed()
    _crew_state(client, oid, name, lee, kim, boss)
    _login(client, boss)
    d = _sheet(client, oid)
    rows = d["rows"]
    assert [r["word"] for r in rows] == [work_words.done(PART_CUT), f"{CUT} 1/2 {work_words.DONE}",
                                      work_words.WORKING, work_words.NOBODY, work_words.done(PART_CUT)]
    assert [r["note"] for r in rows] == [None, f"김재단 {work_words.WORKING}", None, None, None]
    assert [r["act"] for r in rows] == ["uncheck", "check", "check", "check", "uncheck"]
    assert _like(rows[0]["lines"], ["시작 이시영", "완료 이시영", "시작 김재단", "완료 김재단"])  # 모두 보임 — 사람마다
    assert _like(rows[1]["lines"], ["시작 이시영", "완료 이시영", "시작 김재단"])
    assert _like(rows[2]["lines"], ["시작 이시영"])  # 반장이 시작 취소한 김재단은 줄에 없다
    assert rows[3]["lines"] == [work_words.NOBODY_OWNER]  # K2 그대로
    assert _like(rows[4]["lines"], ["시작 박반장", "완료 박반장"])
    assert [r["undo_releases"] for r in rows] == [False, False, False, False, True]  # 나 혼자 시작 + 완료한 장만
    for r in rows:  # 한 명짜리 옛 칸(담당 · 완료 · 본 담당)은 PC 창 자료에서 뺐다 — 줄 글은 lines 하나
        assert not {"holder", "done", "seen_by"} & set(r), r
    # 작업 시트 공정 줄은 도면 수 그대로 — "1/2 완료"는 도면 한 장 자리에만(Q11). 2026-11-27 "도면이 주, 작업 시트는 보기": 칸 옆 글
    # "도면 2/5 · 3장 미완료" 대신 보기 줄 "재단 2/5 완료 · …"(test_production_steps_view_only_1127)
    sheet = client.get(f"{SHEET}/{oid}").get_data(as_text=True)
    assert f'<span>{CUT}</span> <small class="fpp-note is-run">2/5 {work_words.DONE} · ' in sheet \
        and f"1/2 {work_words.DONE}" not in sheet


def test_pc_window_js_sends_one_check_and_server_finishes_the_rest(client, cohort, tmp_path) -> None:
    """창 JS 를 진짜 PC 화면 위에서 돌리고(Node), JS 가 보낸 몸을 진짜 서버에 다시 보낸다."""
    CUT = label(PART_CUT)
    oid, name, lee, kim, boss = _seed()
    _crew_state(client, oid, name, lee, kim, boss)
    k = [_key(name, j) for j in range(5)]
    _login(client, boss)
    press_edit(client)
    page = tmp_path / "pc.html"
    page.write_text(client.get(f"{HOME}?day={_order_day(oid)}").get_data(as_text=True), encoding="utf-8")
    sheets = {part: _sheet(client, oid, part) for part in (PART_CUT, PART_ASSEMBLE, PART_INSPECT)}
    history = client.get(HISTORY, query_string={"order_id": oid, "part": PART_CUT}).get_json()["data"]["items"]
    me = sheets[PART_CUT]["me"]
    held = {"success": True, "data": {"changed": True, "mark": {"state": "need", "holders": [
        {"user_id": lee.id, "name": "이시영", "done": False}, {"user_id": kim.id, "name": "김재단", "done": False}]}}}
    alone = {"success": True, "data": {"changed": True, "mark": {"state": "need", "holders": [{"user_id": me, "name": "박반장",
                                                                                               "done": False}]}}}
    out = _node(page, {"oid": oid, "sheets": sheets, "history": history, "key_need": k[1], "key_done": k[0], "key_mine": k[4],
                       "posts": [{"success": True, "data": {"changed": True, "proxied": True, "mark": {"state": "done"}}},
                                 held, alone, {"success": True, "data": {"changed": True, "mark": {"state": "none"}}}]})
    assert out["title"] == f"{CUT} · 도면 5장"
    assert [r["button"] for r in out["rows"]] == [work_words.UNDO_DONE, "완료 처리", "완료 처리", "완료 처리", work_words.UNDO_DONE]  # K3
    assert [r["lines"] for r in out["rows"]] == [r["lines"] for r in sheets[PART_CUT]["rows"]]  # 서버 글 그대로(JS 는 안 만든다)
    assert [(r["word"], r["note"]) for r in out["rows"]][:2] == [
        (work_words.done(PART_CUT), None), (f"{CUT} 1/2 {work_words.DONE}", f"김재단 {work_words.WORKING}")]
    assert out["tools"] == []  # 카드를 쓴 파트 — 창 머리 단추 없음
    # [완료 처리] = POST 한 번, action check(시작 · 완료를 따로 보내지 않는다 — 판결 2)
    assert [p["body"] for p in out["checkPosts"]] == [
        {"order_id": oid, "drawing_key": k[1], "part": PART_CUT, "action": "check", "seen": "need"}]
    assert [p["body"]["action"] for p in out["undoPosts"]] == ["undo"]  # 같이 작업한 장은 완료 취소만
    assert [(p["body"]["action"], p["body"]["seen"], p["body"].get("seen_by")) for p in out["minePosts"]] == [
        ("undo", "done", None), ("release", "need", me)]  # 나 혼자 시작 + 완료한 장 = 시작 취소까지
    # 도면 5장 주문 = 아무도 안 시작한 파트도 [모두 완료 처리] 없음 · 확인 창 0 · 공정 칸 쓰기 0(사장님 2026-11-27 "도면 두 장 이상이면 막기" —
    # 1장 주문의 [모두 완료 처리] 확인 창은 test_production_per_sheet_only_1127)
    assert out["allTools"] == [] and out["confirmOpen"] is False
    assert out["postsAfterCancel"] == 4
    assert out["handTools"] == ["모두 완료 취소"] and {r["word"] for r in out["handRows"]} == {work_words.done_by(PART_INSPECT, "박반장")}
    # 바뀐 기록 낱말(§8-2 24 · §8-1) — 도면마다 한 줄
    log = out["log"]
    assert re.fullmatch(rf"{CUT} 도면 1/5: 이시영 시작 {STAMP} → 김재단 같이 작업 [0-9:]+ → 이시영 완료 [0-9:]+ → 김재단 완료 [0-9:]+",
                        log[0]), log[0]
    assert re.search(r" → 김재단 같이 작업 [0-9:]+ → 김재단 시작 취소 \(박반장\) [0-9:]+$", log[2]), log[2]
    assert re.fullmatch(rf"{CUT} 도면 4/5: 김재단 시작 {STAMP} → 김재단 시작 취소 [0-9:]+", log[3]), log[3]
    assert re.fullmatch(rf"{CUT} 도면 5/5: 박반장 완료 {STAMP}", log[4]), log[4]
    assert not any("맡음" in line or "맡기" in line for line in log)
    # JS 가 보낸 [완료 처리] 몸 그대로 → 진짜 서버: 남은 사람 몫 대신 완료, 반장은 '작업 시작' 줄에 안 선다
    _login(client, boss)
    done = client.post(ONE, json=out["checkPosts"][0]["body"]).get_json()["data"]
    assert (done["proxied"], done["mark"]["state"]) == (True, "done")
    after = _sheet(client, oid)["rows"]
    assert after[1]["word"] == work_words.done(PART_CUT) and after[1]["note"] is None
    assert _like(after[1]["lines"], ["시작 이시영", "완료 이시영", "시작 김재단", "완료 박반장"])
    assert not any(line.startswith("시작 박반장") for r in after[:4] for line in r["lines"])
    # 반장 [완료 취소] 둘(JS 몸 그대로) — 나 혼자 한 장은 시작 취소까지 이어 "미정 · 담당 미정"
    for body in [p["body"] for p in out["minePosts"]]:
        assert client.post(ONE, json=body).status_code == 200, body
    mine = _sheet(client, oid)["rows"][4]
    assert (mine["word"], mine["lines"]) == (work_words.NOBODY, [work_words.NOBODY_OWNER])
    # 대신 완료 기록 줄 — "완료"(check) 낱말
    items = client.get(HISTORY, query_string={"order_id": oid, "part": PART_CUT}).get_json()["data"]["items"]
    again = _node(page, {"log_only": [i for i in items if i["drawing_key"] == k[1]], "keys": sheets[PART_CUT]["keys"]})
    assert re.search(r"→ 박반장 \([^)]*김재단[^)]*대신\) 완료 [0-9:]+$", again["log"][0]), again["log"][0]


def _order_day(oid: int) -> str:
    from db import db_session
    from models import Order

    return db_session.get(Order, oid).erp_construction_date


# --------------------------------------------------------------------------- #
# 날짜 줄 · PC 첫 화면 줄 — 칸 아래 "이시영 외 1"
# --------------------------------------------------------------------------- #
def test_date_rows_count_coworkers_in_more_n(client, cohort) -> None:
    CUT = label(PART_CUT)
    order = _order("나래", 2)
    oid, name = order.id, order.name
    lee, kim = make_user("이시영", part=PART_CUT), make_user("김재단", part=PART_CUT)
    choi = make_user("최조립", part=PART_ASSEMBLE)
    _press(client, lee, oid, _key(name, 0), "take", "none")
    _press(client, kim, oid, _key(name, 0), "take", "none")  # 같은 도면을 같이 작업
    _press(client, choi, oid, _key(name, 1), "take", "none", part=PART_ASSEMBLE)  # 대조 — 혼자 작업하는 파트
    viewer = make_user("관리", role="ADMIN", team="CS")
    day = _order_day(oid)
    _login(client, viewer)
    pc = client.get(f"{HOME}?day={day}").get_data(as_text=True).split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    cut = pc.split(f'data-foms-pc-sheet="{PART_CUT}"', 1)[1].split('data-foms-pc-sheet="', 1)[0]
    assert f'<span class="fpc-s__m"><b>이시영</b><span>{home_words.others(1)}</span>' in cut
    assert re.search(rf'data-tip="{CUT} 0/2 · 2장 미완료 · 이시영 {work_words.WORKING} · 함께 하는 사람 김재단"', pc)
    asm = pc.split(f'data-foms-pc-sheet="{PART_ASSEMBLE}"', 1)[1].split('data-foms-pc-sheet="', 1)[0]
    assert "<b>최조립</b></span>" in asm and "외 " not in asm  # 혼자면 "외 n" 없음
    _login(client, viewer, TABLET)
    tab = client.get(f"{HOME}?day={day}").get_data(as_text=True).split(f'data-foms-home-dayrow="{oid}"', 1)[1].split("</a>", 1)[0]
    assert f'<small class="fph-dr__hd" aria-hidden="true"><b>이시영</b><span>{home_words.others(1)}</span></small>' in tab
    assert '<small class="fph-dr__hd" aria-hidden="true"><b>최조립</b></small>' in tab


# --------------------------------------------------------------------------- #
# '끝' → '완료'(K4 · 지휘 판결) — 단계 큰 글자 상수 하나 · '내 공정' [재단 완료]
# --------------------------------------------------------------------------- #
def test_finished_stage_word_is_one_constant_in_five_places(app) -> None:
    """단계 큰 글자 "검수 완료"(K4) — 만드는 곳이 그린 값을 견주는 다섯 곳이 모두 '끝난 줄'로 읽는다(그린 값으로 잰다, 11-25 검토 10)."""
    CUT = label(PART_CUT)
    assert PRODUCTION_FINISHED_STAGE == "검수 완료"
    steps = [{"key": k, "label": label(k), "done": True, "now": False} for k in (PART_CUT, PART_ASSEMBLE, PART_INSPECT)]
    stage, _sub, view = production_home_stage("PRODUCTION", True, steps, False)  # 만드는 곳
    assert (stage, view) == ("검수 완료", "prod")
    row = {"id": 7, "home_stage": stage, "home_view": view, "home_steps": steps, "hold_active": False, "home_has_run": True}
    cutting = {**row, "home_stage": f"{CUT} 중", "home_steps": [dict(steps[0], done=False, now=True)] + steps[1:]}
    assert production_home_step_queues([row, cutting])["finished"] == 1  # ① 첫 화면 '검수 완료' 셈(대조: 재단 중은 안 셈)
    assert _row_bar_kind(row) == "f" and _row_bar_kind(cutting) == "p"  # ② 날짜 띠 막대 = 완료 색
    assert late_spot(row) == (None, "제작 완료 전") and late_spot(cutting) == ("early", "재단 단계")  # ③ 늦음 판정 자리
    with app.test_request_context():
        pc = str(app.jinja_env.get_template("production/partials/home_pc_macros.html").module.pc_status(row))
        tab = str(app.jinja_env.get_template("production/partials/home_date_macros.html").module.fph_row(row))
        pc_cut = str(app.jinja_env.get_template("production/partials/home_pc_macros.html").module.pc_status(cutting))
    assert pc.startswith('<span class="fpc-st is-f"') and "<b>검수 완료</b>" in pc and 'class="fpc-st is-p"' in pc_cut  # ④ PC 줄
    assert tab.lstrip().startswith('<a class="fph-dr is-f"') and '<span class="fph-dr__sg">검수 완료' in tab  # ⑤ 태블릿 날짜 줄
    # 음성 대조 — 이벤트 이름은 그대로(§8-3 끝): 관리자가 건너뛴 검사 이름 글
    assert translate_admin_override_gates({"gates": ["STEPS_INCOMPLETE"]}) == "검수 끝 전제"


def test_moving_words_stay_and_my_steps_status_says_done_rendered(client, cohort, tmp_path) -> None:
    """'내 공정' — 문장 속 움직임 말("끝내면 다음은" · "끝냈어요")은 그대로, 판 [재단 완료] 뒤 상태 줄은 "{고객} 재단 완료"(K4 · 지휘 판결).
    서버가 그린 판 · 줄 위에서 JS 를 돌려 상태 줄에 그린 글을 잰다(소스 글자 단언이 아니다)."""
    from tests.domains.test_production_my_steps_confirm import PC as STEPS_PC, _node as steps_node, _seed as steps_seed, _words as steps_words
    from tests.support.production_home_step_panel_seed import SHELL, get_html, login as steps_login, pane_html, set_cookies

    # 2026-11-27 "도면이 주, 작업 시트는 보기": 도면 있는 줄은 [재단 완료]가 없다 — [재단 완료]가 남는 도면 0장 줄 둘로 잰다
    from tests.support.production_home_step_panel_seed import add_order

    drawn, bare, _revising, _held = steps_seed()
    add_order("가짜빈집둘", 5, pngs=0)  # 판 아래 '끝내면 다음은' 손님(막히지 않은 다음 줄)
    steps_login(client)
    set_cookies(client, TABLET)
    page = get_html(client, HOME + "?tab=steps&view=fragment", SHELL)
    assert "끝내면 다음은 <b>가짜빈집둘</b>" in pane_html(page, bare.id)  # 판 아래 다음 손님 글 그대로
    steps_node(tmp_path, page, {"mode": "panel", "first": bare.id, "sheets": 0, **steps_words(),
                                "done_status": f"{bare.customer_name} {work_words.done(FIRST_WORK)}"})
    set_cookies(client, STEPS_PC)
    client.set_cookie("foms_prod_edit", str(int(time.time())), domain="localhost", path="/erp/production")
    page = get_html(client, HOME + "?tab=steps&view=fragment", SHELL)
    steps_node(tmp_path, page, {"mode": "row", "first": drawn.id, "bare": bare.id, **steps_words(),
                                "done_status": "끝냈어요. 다음 공정으로 옮겨요"})


def test_finished_rows_say_inspect_done_and_my_steps_button_says_done(client, cohort) -> None:
    full = _order("다솜", 2, done=(PART_CUT, PART_ASSEMBLE, PART_INSPECT))
    cutting = _order("라온", 0)  # 도면 0장(도면 있는 줄은 [재단 완료] 자리가 막힌다 — 사장님 2026-11-27 "도면이 주, 작업 시트는 보기")
    fid, cid, day = full.id, cutting.id, _order_day(full.id)
    boss = make_user("박반장", lead=True)
    _login(client, boss)
    pc = client.get(f"{HOME}?day={day}").get_data(as_text=True)
    row = pc.split(f'data-foms-home-dayrow="{fid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert re.search(rf'<span class="fpc-st is-f"[^>]*><b>{complete_words.STAGE_FINISHED}</b>', row)  # 완료 색 + 새 글
    other = pc.split(f'data-foms-home-dayrow="{cid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert re.search(rf'<span class="fpc-st is-w"[^>]*><b>{label(FIRST_WORK)} {work_words.NOBODY}</b>', other)  # 대조(재단 담당이 아무도 없어 "재단 미정" — UI 평가 B2 · 미정 색 D7)
    _login(client, boss, TABLET)
    tab = client.get(f"{HOME}?day={day}").get_data(as_text=True)
    trow = tab.split(f'data-foms-home-dayrow="{fid}"', 1)[0].rsplit("<a ", 1)[1]
    assert trow.startswith('class="fph-dr is-f') and f'<span class="fph-dr__sg">{complete_words.STAGE_FINISHED}' in tab
    # '내 공정' PC 줄 [재단 완료](옛 [재단 끝] — 지휘 판결), 마우스 글 "재단 완료 · …"
    _login(client, boss)
    press_edit(client)
    steps = client.get(f"{HOME}?tab=steps").get_data(as_text=True)
    assert f'</svg>{work_words.done(FIRST_WORK)}</button>' in steps and f"{label(FIRST_WORK)} 끝" not in steps
    assert f'data-tip="{work_words.done_by(PART_CUT, "박반장", "11/24 10:20")}"' in client.get(f"{HOME}?day={day}").get_data(as_text=True)
