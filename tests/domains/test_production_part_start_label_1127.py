"""도면 카드 [작업 시작] → [<파트> 시작] (사장님 2026-11-27 "재단 탭 = 재단 시작, 엣지 탭 = 엣지 시작 ....이런식으로 텍스트 변경해")
+ 쓰기 뒤 '남은 공정' 바로 반영(같은 날 "작업시작 하면 내 공정에 바로바로 실시간 반영 되게 > 지금은 딜레이가 있던데").

* 카드 단추(서버 home_parts.html pp_act · JS crew.render · 크게 보기는 카드 단추를 복사)가 파트 탭마다 [재단 시작] · [엣지 시작] ·
  [조립 시작] · [검수 시작](같은 날 오후 [<파트> 같이 작업] · [<파트> 시작 취소]도 — test_production_part_named_buttons_1127). 파트 이름은 완료 단추 [<파트> 완료]와 같은 낱말 원본(``PRODUCTION_PART_LABELS`` → 판 ``part_label`` → JS cfg.label).
* 같은 단추가 여는 창: 제목 "엣지 시작할까요?" · 실행 단추 [엣지 시작] · 끝난 뒤 알림 "엣지 시작했어요"(누른 단추 말 그대로).
* 그대로인 것(대조군): [기본] · 서버 넘김 글. 작업 시트 바뀐 기록 낱말은 같은 날 '작업 시작' → '시작'(test_production_record_words_tone_1127).
* 바로 반영: 위 탭 숫자는 서버가 그릴 때만 적혀(쓰기 응답 · 30초 받아 오기는 카드만) 옛 숫자였고, 셸이 60초 받아 둔 탭 사본을 다시 끼웠다.
  쓰기 성공 → parts.js 가 'foms:prod-parts-written' → parts-fresh.js 가 위 탭 · 지금 주소 셸 사본을 버리고(요청 0), 주문 칸이 바뀐
  쓰기(제작 시작 · 그 시작 되돌림 ``run_cancelled`` · 공정 칸 · 제작 완료)만 ``?view=counts`` 한 번(그리기 없이 숫자). 쓰기 길 쿼리는 그대로.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.production.part_constants import PART_ASSEMBLE, PART_CUT, PART_EDGE, PRODUCTION_PART_LABELS
from tests.domains.test_production_home_query_count import _count_queries
from tests.domains.test_production_multi_holder_board import _act, _node, _post
from tests.support import production_words_work as work_words
from tests.support.asset_urls import hashed_asset_ref
from tests.support.production_factory_seed import HOME_NONE
from tests.support.production_find import card_of
from tests.support.production_open_home import HOME, cohort, open_home  # noqa: F401
from tests.support.production_part_claim_seed import ONE, login, make_order, make_user
from tests.support.production_roles import FIRST_WORK, LAST_WORK, NEXT_WORK
from tests.support.production_words_factory import TAB_CHANGES
from tests.support.production_words_home import TAB_REMAINING

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
TPL = ROOT / "templates/production/partials/home_parts.html"
PARTS = (("cut", "재단"), ("edge", "엣지"), ("assemble", "조립"), ("inspect", "검수"))


def test_labels_come_from_the_one_part_name_source():
    assert tuple(PRODUCTION_PART_LABELS.items()) == PARTS  # 새 상수 없이 완료 단추와 같은 원본


@pytest.mark.parametrize("part,label", [(p, lb) for p, lb in PARTS if p != "edge"])
def test_part_account_board_says_part_start(client, cohort, part, label):
    # 검수는 재단 · 조립이 끝나야 열린다(검수 전 칸 — 엣지는 2026-12-10 부터 보기만이라 안 본다) — 앞 두 칸을 켜 둔 주문으로 잰다
    order = make_order(2, steps_done=(FIRST_WORK, NEXT_WORK) if part == LAST_WORK else ())
    act = _act(card_of(open_home(client, make_user(f"가짜{label}", part=part), day="none"), order))
    assert f'data-pp-act="take">{work_words.start(part)}</button>' in act
    assert ">작업 시작<" not in act  # 옛 글 없음
    others = [work_words.start(key) for key, lb in PARTS if lb != label]
    assert not any(f">{word}<" in act for word in others)  # 음성 대조 — 다른 파트 이름을 쓰지 않는다


def test_edge_board_has_no_start_button(client, cohort):
    """엣지 판 = 보기만(사장님 2026-12-10) — 파트 계정 · 반장 · 관리자 누구에게도 [엣지 시작]이 없다."""
    order = make_order(2)
    for who in (make_user("박엣지", part=PART_EDGE), make_user("박반장", lead=True), make_user("관리", team="CS", role="ADMIN")):
        page = open_home(client, who, part=PART_EDGE, day="none")
        act = _act(card_of(page, order))
        assert "<button" not in act and work_words.start(PART_EDGE) not in page, who.name


def test_lead_and_admin_boards_say_picked_part_start(client, cohort):
    order = make_order(2)
    lead = make_user("박반장", lead=True)
    asm = _act(card_of(open_home(client, lead, part=PART_ASSEMBLE, day="none"), order))
    assert f'data-pp-act="take">{work_words.start(PART_ASSEMBLE)}</button>' in asm and 'data-pp-act="check"' not in asm  # 11-28 흐름: 미정 칸 시작만
    admin = make_user("관리", team="CS", role="ADMIN")
    cut = _act(card_of(open_home(client, admin, part=PART_CUT, day="none"), order))
    assert f'data-pp-act="basic">{work_words.BASIC}</button>' in cut and f'data-pp-act="take">{work_words.start(PART_CUT)}</button>' in cut  # [기본]은 그대로
    view = _act(card_of(open_home(client, make_user("상담", team="CS"), part=PART_CUT, day="none"), order))
    assert "<button" not in view  # 보기만 = 단추 없음(그대로)


def test_js_redraw_window_and_notice_use_the_same_word(client, cohort, tmp_path):
    order = make_order(3, run=False)  # 첫 카드 = 제작 시작도 같이
    me = make_user("박조립", part=PART_ASSEMBLE)
    page = tmp_path / "assemble.html"
    page.write_text(open_home(client, me, day="none"), encoding="utf-8")
    took = _post(client, me, {"order_id": order.id, "drawing_key": order.keys[0], "part": PART_ASSEMBLE, "action": "take",
                              "seen": "none", "seen_me": "none"})
    assert took["success"] is True and took["data"]["run_started"] is True
    res = _node(page, {"posts": [took], "steps": [
        {"do": "parity"}, {"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}, {"do": "card", "key": order.keys[1]}]})
    out = res["out"]
    assert out[0]["cards"] == 3 and out[0]["diffs"] == []  # 서버 칸 = JS 가 다시 그린 칸([조립 시작] 포함)
    w, started = out[1]["modal"], work_words.start(PART_ASSEMBLE)
    assert (w["title"], w["run"]["text"], w["line"]) == (
        work_words.start_ask(PART_ASSEMBLE), started, f"{work_words.NOBODY} → {work_words.WORKING} · {me.name}")  # 11-27 앞말 미정
    assert w["body"] == work_words.FIRST_SHEET_STARTS  # 제작 시작 한 줄은 그대로
    assert out[2]["status"] == f"{started}했어요 · 제작 시작도 같이 됐어요" and out[2]["modal"]["hidden"] is True
    act = out[3]["card"]["act"]
    assert [(a["tag"], a["act"], a["text"]) for a in act[0]["kids"]] == [
        ("button", "basic", work_words.NO_ASSEMBLY), ("button", "take", started)]


def test_source_contract_start_words_and_untouched_words():
    crew = (JS / "foms-production-parts-crew.js").read_text(encoding="utf-8")
    modal = (JS / "foms-production-parts-modal.js").read_text(encoding="utf-8")
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    tpl = TPL.read_text(encoding="utf-8")
    assert tpl.count('data-pp-act="take">{{ pb.part_label }} 시작</button>') == 2 and 'data-pp-act="take">작업 시작<' not in tpl  # 11-28 흐름: 반장 · 파트 엣지 칸이 한 줄로
    assert "LABEL + ' 시작', 'take')" in crew and "'작업 시작', 'take'" not in crew
    assert "title: LABEL + ' 시작할까요?'" in modal and "run: LABEL + ' 시작'" in modal and "작업을 시작할까요" not in modal
    # 알림 = 누른 단추 말 + 했어요("엣지 시작했어요") — 정규식이 '시작'으로 끝나는 단추를 그대로 받는다
    assert "/(완료|시작|취소)$/.test(p.run || '')) ? p.run + '했어요'" in parts
    # 11-27 오후 [같이 작업] · [시작 취소]에도 파트 이름(사장님 "둘 다 파트 이름 붙이기") — 자세한 글은 test_production_part_named_buttons_1127
    assert "LABEL + ' 같이\\u00a0작업', 'join'" in crew and 'data-pp-act="release">{{ pb.part_label }} 시작&nbsp;취소</button>' in tpl
    assert "run: LABEL + ' 시작 취소'" in modal and "p.run + ' 시작했어요'" in parts
    sheet = (JS / "foms-production-sheet-parts.js").read_text(encoding="utf-8")
    assert "take: '시작'" in sheet and "'작업 시작'" not in sheet  # 작업 시트 바뀐 기록 낱말 — 단추 말과 맞춤(11-27, test_production_record_words_tone_1127)
    viewer = (JS / "foms-production-parts-viewer.js").read_text(encoding="utf-8")
    assert "copy = el.cloneNode(true)" in viewer and "시작" not in viewer  # 크게 보기는 카드 단추를 복사(글을 따로 짓지 않음)


# --------------------------------------------------------------------------- #
# 일 2 — 쓰기 뒤 '남은 공정' 바로 반영
# --------------------------------------------------------------------------- #
COUNTS = f"{HOME}?view=counts"
FRESH = JS / "foms-production-parts-fresh.js"
FRESH_HARNESS = ROOT / "tests/support/production_parts_fresh_node_check.js"
ADMIN_TABS = [{"href": HOME, "small": None}, {"href": f"{HOME}?tab=steps", "small": "3"},
              {"href": f"{HOME}?tab=changes", "small": "0"}, {"href": f"{HOME}?tab=all", "small": None}]
HERE = f"{HOME}?tab=parts&part={FIRST_WORK}&day=none"


def _nav(html: str) -> dict:
    """위 탭 숫자 — '남은 공정 N' · '바뀐 것 N'(서버가 그린 화면)."""
    steps = re.search(TAB_REMAINING + r' <small(?: data-unit="건")?>(\d+)</small>', html)  # 단위 '건'(UI 평가 D4 — 문 안만)
    changed = re.search(TAB_CHANGES + r' <small(?: data-unit="건")?(?: class="is-hot")?>(\d+)</small>', html)
    return {"making": int(steps.group(1)) if steps else None, "changed": int(changed.group(1))}


def _counts(client) -> dict:
    resp = client.get(COUNTS)
    assert resp.status_code == 200 and resp.headers["Cache-Control"] == "private, no-store"
    body = resp.get_json()
    assert body["success"] is True and body["error"] is None
    return body["data"]["counts"]


def _old(counts: dict) -> dict:
    """옛 두 숫자('남은 공정 N' · '바뀐 것 N') — 태블릿 문 안 숫자 길은 새 탭 숫자 mine · crew 도 싣는다(2026-11-28 흐름)."""
    return {k: counts[k] for k in ("making", "changed")}


def _take(client, who, order, j: int) -> dict:
    return _post(client, who, {"order_id": order.id, "drawing_key": order.keys[j], "part": FIRST_WORK, "action": "take",
                               "seen": "none", "seen_me": "none"})


def test_counts_view_matches_the_drawn_tabs_and_moves_with_first_card(client, cohort):
    admin = make_user("관리", team="CS", role="ADMIN")
    order = make_order(3, run=False)  # 제작 대기 — 아직 '남은 공정' 줄에 없다
    login(client, admin)
    before = _counts(client)
    assert set(before) == {"making", "changed", "mine", "crew"}  # 태블릿 문 안(쿠키 없음 = 넓은 화면으로 봄) — 새 탭 숫자 키도
    assert _old(before) == _nav(open_home(client, admin, part=FIRST_WORK, day="none"))  # 화면과 같은 함수 · 같은 묘비
    took = _take(client, admin, order, 0)
    assert took["data"]["run_started"] is True  # 첫 카드 = 제작 시작(STARTING_ACTIONS)
    after = _counts(client)
    assert after["making"] == before["making"] + 1 and after["changed"] == before["changed"]
    assert _old(after) == _nav(open_home(client, admin, part=FIRST_WORK, day="none"))  # 다시 그린 화면과 같다
    # 음성 대조 — 둘째 카드 [시작]은 주문 칸을 안 바꾼다(제작 시작 · 공정 칸 없음) → 옛 숫자 그대로, 작업 중 장만 +1
    again = _take(client, admin, order, 1)
    assert again["data"]["run_started"] is False and again["data"]["order_step"] is None
    now = _counts(client)
    assert _old(now) == _old(after) and (now["crew"], now["mine"]) == (after["crew"] + 1, after["mine"] + 1)


def test_start_cancel_rollback_recounts_and_remaining_number_goes_down(client, cohort):
    """시작 취소로 제작 대기로 돌아가면(run_cancelled — 2026-11-27 start_rollback) '남은 공정 N'이 그 자리에서 준다. 서버 답은 진짜 API JSON."""
    admin = make_user("관리", team="CS", role="ADMIN")
    order = make_order(2, run=False)
    login(client, admin)
    before = _counts(client)
    assert _take(client, admin, order, 0)["data"]["run_started"] is True
    during = client.get(COUNTS).get_json()
    assert during["data"]["counts"]["making"] == before["making"] + 1
    cancel = {"order_id": order.id, "drawing_key": order.keys[0], "part": FIRST_WORK, "action": "release", "seen": "need",
              "seen_me": "held", "seen_by": admin.id}
    released = _post(client, admin, cancel)["data"]
    assert (released["run_cancelled"], released["run_started"], released["order_step"]) == (True, False, None)
    reply = client.get(COUNTS).get_json()
    assert reply["data"]["counts"] == before  # 서버 숫자가 원래대로
    tabs = [dict(t, small=str(during["data"]["counts"]["making"])) if "tab=steps" in t["href"] else t for t in ADMIN_TABS]
    out = _fresh({"tabs": tabs, "here": HERE, "reply": reply, "steps": [
        {"type": "foms:prod-parts-written", "detail": {"action": "release", "data": released}},
        {"type": "foms:prod-parts-written", "detail": {"action": "release", "data": dict(released, run_cancelled=False)}}]})
    assert out[0]["calls"] == [{"url": COUNTS, "method": "GET", "cache": "no-store"}]
    assert out[0]["smalls"][1] == {"text": str(before["making"]), "hot": False}  # 화면 숫자가 그 자리에서 준다
    assert out[1]["calls"] == []  # 음성 대조 — 다른 도면이 남아 제작 시작이 그대로인 시작 취소는 받지 않는다


def test_counts_view_is_lighter_than_a_screen_and_the_write_path_is_unchanged(client, cohort):
    admin = make_user("관리", team="CS", role="ADMIN")
    order = make_order(4, run=False)
    open_home(client, admin, tab="steps", day="none")  # warmup(첫 요청의 한 번뿐인 쿼리 빼기)
    _counts(client)
    _, q_counts = _count_queries(lambda: client.get(COUNTS))
    _, q_steps = _count_queries(lambda: client.get(HOME_NONE + "&tab=steps"))
    _, q_parts = _count_queries(lambda: client.get(f"{HOME_NONE}&tab=parts&part={FIRST_WORK}"))
    # 태블릿 문 안 숫자 길은 '작업 중 N'(2026-11-28 흐름)을 세려고 표시 줄 한 번을 더 읽는다 — 표시 줄을 안 읽는 '남은 공정' 화면과 같고
    # 도면 카드 화면보다 가볍다. 문 밖(PC)은 지금 그대로 한 번 적다.
    assert q_counts <= q_steps and q_counts < q_parts, (q_counts, q_steps, q_parts)
    client.set_cookie("foms_ptr", "fine", domain="localhost")
    _counts(client)
    _, q_counts_pc = _count_queries(lambda: client.get(COUNTS))
    client.delete_cookie("foms_ptr", domain="localhost")
    assert q_counts == q_counts_pc + 1, (q_counts, q_counts_pc)
    assert q_counts <= 11  # 첫 화면 절대 상한(test_production_home_query_count ABS_QUERY_CAP)과 같은 줄
    body = {"order_id": order.id, "drawing_key": order.keys[0], "part": FIRST_WORK, "action": "take", "seen": "none", "seen_me": "none"}
    resp, q_write = _count_queries(lambda: client.post(ONE, json=body))
    assert resp.status_code == 200 and resp.get_json()["data"]["run_started"] is True
    assert "counts" not in resp.get_json()["data"]  # 쓰기 응답에 숫자 읽기를 얹지 않았다
    print(f"QUERIES counts={q_counts} steps={q_steps} parts={q_parts} write_first_card={q_write}")


def test_counts_view_door_is_the_screen_door(client, cohort):
    """숫자 길은 화면 문(can_view_production_home)과 같은 답 — 화면을 못 보는 사람은 숫자도 못 보고, 보는 사람은 둘 다 연다.
    팀 없는 직원은 2026-11-27 부터 첫 화면을 보기만 하므로(옛 보드 없애기 ②) 닫힌 쪽 표본은 목록 밖 팀 글자 계정이다."""
    login(client, make_user("목록밖팀", team="WAREHOUSE"))
    assert client.get(HOME_NONE).status_code == 403 and client.get(COUNTS).status_code == 403  # 같은 문
    login(client, make_user("팀없음", team=None))
    assert client.get(HOME_NONE).status_code == 200 and client.get(COUNTS).status_code == 200


def _fresh(want: dict) -> list:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(FRESH_HARNESS), str(FRESH), json.dumps(want, ensure_ascii=False)], capture_output=True,
                          text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_js_written_event_drops_tab_copies_and_recounts_only_on_order_change(client, cohort):
    admin = make_user("관리", team="CS", role="ADMIN")
    make_order(2, run=False)
    assert hashed_asset_ref("js/production/foms-production-parts-fresh.js") in open_home(client, admin, part=FIRST_WORK, day="none")
    reply = client.get(COUNTS).get_json()  # 진짜 서버 답
    reply["data"]["counts"]["changed"] = 2  # '바뀐 것' 빨간 점 켜짐도 본다(숫자만 바꾼 같은 꼴)
    making = reply["data"]["counts"]["making"]
    out = _fresh({"tabs": ADMIN_TABS, "here": HERE, "reply": reply, "steps": [
        {"type": "foms:prod-parts-written", "detail": {"action": "take", "data": {"run_started": True, "order_step": None}}},
        {"type": "foms:prod-parts-written", "detail": {"action": "take", "data": {"run_started": False, "order_step": None}}},
        {"type": "foms:prod-parts-written", "detail": {"action": "done", "data": {"run_started": False,
                                                                                 "order_step": {"key": FIRST_WORK, "done": True}}}},
        {"type": "foms:prod-parts-written", "detail": {"action": "bulk", "data": {"run_started": [], "order_steps": []}}},
        {"type": "foms:prod-parts-written", "detail": {"action": "complete", "data": {}}},
        {"type": "foms:part-card-updated", "detail": {"key": "x"}}]})
    every = [HERE] + [t["href"] for t in ADMIN_TABS]
    assert all(o["dropped"] == every for o in out)  # 어느 쓰기 · 받아 오기 고치기든 위 탭 · 지금 주소 사본을 버린다
    assert all(o["listeners"] == 1 for o in out)  # 두 번 실려도 리스너는 한 번
    first = out[0]
    assert first["calls"] == [{"url": COUNTS, "method": "GET", "cache": "no-store"}]
    assert first["smalls"][1] == {"text": str(making), "hot": False} and first["smalls"][2] == {"text": "2", "hot": True}
    assert out[1]["calls"] == [] and out[3]["calls"] == []  # 음성 대조 — 주문 칸이 안 바뀐 쓰기 · 0장 일괄은 받지 않는다
    assert len(out[2]["calls"]) == 1 and len(out[4]["calls"]) == 1  # 공정 칸 켜짐 · 제작 완료는 한 번
    assert out[5]["calls"] == []  # 받아 오기 고치기(남의 손)는 사본만 버린다 — 새 실시간 장치 없음


def test_js_part_account_without_steps_tab_never_recounts():
    tabs = [ADMIN_TABS[0], ADMIN_TABS[2], ADMIN_TABS[3]]  # 파트 계정 = '남은 공정' 탭 없음(D50)
    out = _fresh({"tabs": tabs, "here": HOME, "reply": {"success": True, "data": {"counts": {}}},
                  "steps": [{"type": "foms:prod-parts-written", "detail": {"action": "take", "data": {"run_started": True}}}]})
    assert out[0]["calls"] == [] and out[0]["dropped"] == [HOME] + [t["href"] for t in tabs]


def test_source_contract_written_event_and_script_order():
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    ok = parts.split("if (result.ok && body.success === true) {", 1)[1].split("if (result.status === 0", 1)[0]
    assert "document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action: p.action, data: data } }))" in ok
    assert parts.count("foms:prod-parts-written") == 1  # 성공 길에서만(거절 · 끊김은 안 쏜다)
    fresh = FRESH.read_text(encoding="utf-8")
    assert len(parts.splitlines()) <= 300 and len(fresh.splitlines()) <= 300
    assert "invalidateFragmentCache" in fresh and "'/erp/production/home?view=counts'" in fresh
    assert "setInterval" not in fresh and "WebSocket" not in fresh and "EventSource" not in fresh  # 새 실시간 장치 없음
    shell = (ROOT / "static/js/runtime/erp-shell.js").read_text(encoding="utf-8")
    assert "window.FOMS_ERP_SHELL.invalidateFragmentCache = invalidateFragmentCache;" in shell  # 쓰는 셸 문은 이미 있는 것
    tpl = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert tpl.index("foms-production-parts-sync.js") < tpl.index("foms-production-parts-fresh.js') }}")
    assert "foms-production-parts.js') }}" in tpl  # 12-17 b: 나눠 시공 앞 날 몫도 제작 완료 창(F6) · 12-03 k: 영어 보기 — 알림 글을 띄우기 전에 바꾼다 · 12-02 k: 옛 도면 기록 닫기 표지 뺌(답 195) · 11-28 r: 반장 시작 창 사람 고르기 · 11-27 [<파트> 같이 작업] 알림 · 11-28 [시작 취소] 창 한 줄 · "창에 보인 대로만 된다"로 한 번씩 더
