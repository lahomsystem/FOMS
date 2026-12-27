"""PC 공정 칸 → 도면 목록 창(사장님 2026-11-24 "PC 에서도 도면별로 체크, PC 는 감독 성격이 강해 세세한 정보를 볼 수 있어야 돼").

* 칸: 확정 도면 1장 이상인 줄의 PC 공정 칸만 누름 칸(role=button · data-foms-pc-sheet) — 모양 · 글 · 쿼리 수는 그대로, 도면 0장 줄 ·
  태블릿 출력은 하나도 안 바뀐다(음성 대조).
* 창 자료 ``GET /api/production/part-sheet``: 상태 글(안 봄 · 아직 · 작업 필요 · 재단 완료(옛 재단 끝 — 2026-11-25 K4) · 기본 · 손 체크
  "재단 완료 · 박반장" + "작업 시트에서 완료") · 줄 글(사람마다 "시작 …" · "완료 …" — K6) · 바뀐 기록 · 막힘(서버 글) · 안내 글(공정 칸 체크 거절
  글 그대로) · [모두 완료 처리] 조건 ·
  쓰기 가능(관리자 · 반장) · 그 줄 공정 칸 HTML(첫 화면과 같은 매크로 — 바이트까지 같음). 쿼리 3(+ 로그인 사용자).
* 쓰기는 있는 길만(part-marks · 공정 API) — 창 JS 가 부르는 대로([완료 처리] = check 한 요청, [완료 취소] = undo(→ 시작 취소), 공정 칸 켜기)
  보내 칸이 "재단 3/5" → 채움. 여러 명 같이 작업 줄은 ``test_production_multi_holder_screens.py``.
창 틀 · 스크립트 · JS · CSS 계약은 ``test_production_pc_sheet_screen.py``.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

import pytest
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api.production import part_sheet as old_sheet
from foms.areas.production_marks.routes import part_sheet as new_sheet
from foms.services.production.lang import SWITCH_ENV as LANG_SWITCH
from foms.services.production.materials import SWITCH_ENV as MATERIAL_SWITCH
from models import Order, ProductionPartMark, User
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import factory_user, mixed_order, set_cookies
from tests.support.production_find import row_of
from tests.support.production_open_home import PC, TABLET, cohort, open_home  # noqa: F401
from tests.support.production_orders import PlainOrder, lead, plain_order, put_mark, worker
from tests.support.production_part_claim_seed import Person, fresh, login, make_user, patch_sd
from tests.support.production_part_marks_play import old_and_new, own_answers
from tests.support.production_roles import FIRST_WORK, LOOK, NEXT_WORK, label, rest_after
from tests.support.query_count import count_queries as _count_queries

ROOT = Path(__file__).resolve().parents[2]
API = "/api/production/part-sheet"
# 2026-11-24 00:16 UTC = KST 11/24 09:16 · 2026-11-23 23:10 UTC = KST 11/24 08:10
T1 = datetime.datetime(2026, 11, 24, 0, 16)
T0 = datetime.datetime(2026, 11, 23, 23, 10)


def _partner() -> Person:
    from models import PartnerOrg

    org = PartnerOrg(name="가짜협력")
    db_session.add(org)
    db_session.commit()
    return make_user("협력", role="PARTNER", team=None, partner_org_id=org.id)


def _login(client, user: Person, cookies: dict | None = PC) -> Person:
    login(client, user)
    set_cookies(client, cookies or {})
    return user


def _order(name: str, n: int, *, done=(), hold: str | None = None, run: bool = True) -> PlainOrder:
    """시공일이 내일인 주문. ``done`` 공정 칸은 작업 시트에서 손으로 켠 것으로 둔다(켠 때 11/24 10:20).

    도면은 시트 신원이 없는 파일 도면이다(신원 없는 도면을 쓰는 길까지 함께 지나간다).
    """
    # 품목은 폭만 적는다 — 창의 품목 글이 "붙박이장 · W2400" 한 줄이 되게.
    items = [{"product_name": "붙박이장", "spec_width": "2400"}]
    files = [{"key": f"orders/pcs/{name}_{j}.png", "filename": f"{name}-도면{j + 1}.png"} for j in range(n)]
    made = plain_order(n, day=1, started=run, name=name, done=done, extra={"items": items, "drawing_current_files": files})
    order = PlainOrder(made.id, tuple(f["key"] for f in files), name)
    if done:
        steps = fresh(order.id).structured_data["production"]["steps"]
        patch_sd(order.id, steps=[dict(s, at="2026-11-24T01:20:00+00:00", via="sheet") if s["done"] else s
                                  for s in steps])
    if hold:
        patch_sd(order.id, hold={"active": True, "reason": hold})
    return order


def _mark(order: PlainOrder, j: int, part: str, state: str, who: Person, *, handed: str | None = None) -> None:
    fin = state in ("DONE", "BASIC")
    db_session.add(ProductionPartMark(
        order_id=order.id, drawing_key=order.keys[j], part=part, state=state,
        picked_by_user_id=None if state == "BASIC" else who.id, picked_by_name=None if state == "BASIC" else who.name,
        picked_at=T0, done_by_user_id=who.id if fin else None, done_by_name=who.name if fin else None,
        done_at=T1 if fin else None, handed_from_name=handed, handed_at=T1 if handed else None,
        updated_by_user_id=who.id, updated_at=T1))
    db_session.commit()


def _seed_five() -> PlainOrder:
    """도면 5장 재단: 완료 2(김재단) · 작업 필요 1(박재단, 박엣지에서 바뀜) · 안 봄 2."""
    kim, park = worker(None, name="김재단"), worker(None, name="박재단")
    order = _order("구슬기", 5)
    for j in (0, 1):
        _mark(order, j, FIRST_WORK, "DONE", kim)
    _mark(order, 2, FIRST_WORK, "NEED", park, handed="박엣지")
    return order


def _get(client, order, part: str):
    oid = order if isinstance(order, int) else order.id
    return client.get(f"{API}?order_id={oid}&part={part}")


def _post(client, url: str, body: dict):
    return client.post(url, json=body)


def _page(client, order: PlainOrder, device: dict[str, str] = PC) -> str:
    """이 주문의 시공일을 고른 첫 화면(로그인은 지금 그대로)."""
    return open_home(client, None, tab=None, view="day", day=fresh(order.id).erp_construction_date, device=device)


# --------------------------------------------------------------------------- #
# 칸 — 누름 칸은 도면 있는 줄만, 모양 · 글은 그대로
# --------------------------------------------------------------------------- #
def test_칸은_도면이_있는_줄만_누름_칸이고_태블릿은_그대로(client, cohort) -> None:  # noqa: F811
    order = _seed_five()
    bare = _order("빈도면", 0)
    _login(client, worker(None, name="관리", team="CS", role="ADMIN"))
    html = _page(client, order)
    row = row_of(html, order)
    assert row.count('role="button" aria-haspopup="dialog" data-foms-pc-sheet=') == 3  # 칸 셋 — 엣지는 보기만이라 칸이 없다(2026-12-10)
    for key in (FIRST_WORK, *rest_after(FIRST_WORK)):
        assert f'data-foms-pc-sheet="{key}"' in row
    assert f'data-foms-pc-sheet="{LOOK}"' not in row
    # 지금 글 그대로 — 마우스 글 · 칸 이름 · 칸 아래 이름(누름 칸 표지는 aria-label 뒤에만 붙는다)
    # 바뀐 때는 오늘이면 시각 · 어제면 "어제" · 그 전이면 날짜(part_holders.handed_text) — 준비물 시각이 고정(11/24)이라 셋 다 받는다
    assert re.search(rf'data-tip="{label(FIRST_WORK)} 2/5 · 3장 미완료 · 박재단 {work_words.WORKING} · 박엣지에서 바뀜'
                     r'(?: [0-9:]+| · 어제| · [0-9]+/[0-9]+)" tabindex="0" aria-label="[^"]+" role="button"', row)
    assert f">{label(FIRST_WORK)} 2/5</span>" in row
    assert "data-foms-pc-sheet" not in row_of(html, bare)  # 음성 대조 — 도면 0장 줄은 지금 그대로(창 없음)
    _login(client, worker(None, name="태블릿"), TABLET)
    tablet = _page(client, order, TABLET)
    assert "data-foms-pc-sheet" not in tablet and "foms-production-pc-sheet" not in tablet


# --------------------------------------------------------------------------- #
# 창 자료
# --------------------------------------------------------------------------- #
def test_창_자료는_도면_판_글_그대로와_시각(client, cohort) -> None:  # noqa: F811
    order = _seed_five()
    _login(client, worker(None, name="관리", team="CS", role="ADMIN"))
    body = _get(client, order, FIRST_WORK).get_json()
    assert body["success"] is True and body["error"] is None
    d = body["data"]
    assert (d["label"], d["total"], d["done_n"], d["customer_name"], d["order_id"]) == (label(FIRST_WORK), 5, 2, "구슬기", order.id)
    assert d["can_write"] is True and d["all"] is False and d["hand_off"] is False
    assert d["has_run"] is True and d["start_note"] is None and isinstance(d["me"], int)
    assert d["notice"] == "도면 3장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요."  # 거절 글 그대로(승인 때 고친 것 2)
    rows = d["rows"]
    assert [r["label"] for r in rows] == [f"도면 {i}/5" for i in range(1, 6)]
    assert [r["word"] for r in rows] == [work_words.done(FIRST_WORK)] * 2 + [work_words.WORKING] + [work_words.NOBODY] * 2  # 옛 "재단 끝"(K4)
    assert [r["act"] for r in rows] == ["uncheck", "uncheck", "check", "check", "check"]
    # 줄 글 = 사람마다 "시작 …" · "완료 …"(옛 한 명짜리 줄 — 요약 칸에서 푼 목록, K6)
    assert rows[0]["lines"] == ["시작 김재단 · 11/24 08:10", "완료 김재단 · 11/24 09:16"]
    assert rows[2]["lines"] == ["시작 박재단 · 11/24 08:10"] and rows[2]["note"] is None
    assert rows[2]["handed"] == "박엣지에서 바뀜 11/24 09:16"  # 작업 시트 바뀐 기록 꼴(시각까지)
    assert rows[2]["seen"] == "need" and "seen_by" not in rows[2]  # [완료 처리] = check 한 요청 — 본 담당을 안 보낸다
    assert rows[3]["lines"] == [work_words.NOBODY_OWNER] and rows[3]["block"] is None and rows[3]["item"] == "붙박이장 · W2400"
    assert rows[0]["thumb"].startswith("/erp/production/parts/thumb/") and rows[0]["image"] is True
    assert d["sheets"] == 5 and d["parts"][FIRST_WORK]["uses_cards"] is True and d["keys"][0].endswith("_0.png")
    # 그 줄 공정 칸 = 첫 화면이 그린 칸과 바이트까지 같다(체크 뒤 그대로 바꿔 끼운다)
    page = row_of(_page(client, order), order)
    assert d["cells_html"] in page and d["status_html"] in page and d["late"] in (None, "late", "tight")
    # 다른 파트 = "미정"(11-27), 담당 미정
    asm = _get(client, order, NEXT_WORK).get_json()["data"]
    # 아무도 안 시작한 파트라도 도면 5장 주문 = [모두 완료 처리] 없음(사장님 2026-11-27 "도면 두 장 이상이면 막기") · 도면마다 [완료 처리]는 그대로
    assert {r["word"] for r in asm["rows"]} == {work_words.NOBODY} and asm["all"] is False and asm["notice"] is None
    assert {r["act"] for r in asm["rows"]} == {"check"}
    # 엣지 = 보기만(2026-12-10) — 줄은 보이되 단추 · [모두 완료 처리] · 손 체크 해제가 없다
    edge = _get(client, order, LOOK).get_json()["data"]
    assert {r["word"] for r in edge["rows"]} == {work_words.NOBODY} and {r["act"] for r in edge["rows"]} == {None}
    assert edge["all"] is False and edge["hand_off"] is False


def test_제작_회차_없는_주문은_창_머리_한_줄_태블릿과_같은_글(client, cohort) -> None:  # noqa: F811
    oid = _order("노을빛", 2, run=False).id
    me = _login(client, lead(name="반장"))
    d = _get(client, oid, FIRST_WORK).get_json()["data"]
    assert d["has_run"] is False and d["start_note"] == work_words.FIRST_SHEET_STARTS and d["me"] == me.id
    modal = (ROOT / "static/js/production/foms-production-parts-modal.js").read_text(encoding="utf-8")
    assert "'" + d["start_note"] + "'" in modal  # 태블릿 도면 판 창의 지금 글과 하나(새 글 없음)


def test_막힌_주문도_완료한_장의_체크_해제는_남고_되돌림_판정은_서버_2분(client, cohort) -> None:  # noqa: F811
    """셋째 판 1 · 4: 보류 중에도 완료 취소는 되므로 [체크 해제]는 남는다. undo_releases = 보는 사람이 맡고 2분 안에 완료한 장만."""
    boss, kim = lead(name="반장"), worker(None, name="김재단")
    order = _order("한빛", 4, hold="자재 기다림")
    oid = order.id
    quick = T0 + datetime.timedelta(seconds=40)

    def add(j: int, who: Person, done_at: datetime.datetime) -> None:
        put_mark(order, j, FIRST_WORK, "DONE", who, picked_at=T0, done_at=done_at)

    add(0, boss, quick)  # 내가 맡고 40초 뒤 완료 = PC [체크] 흔적
    add(1, boss, T1)  # 내가 맡고 66분 뒤 완료 = 진짜 맡았던 장
    add(2, kim, quick)  # 남이 맡고 완료
    _login(client, boss)
    rows = _get(client, oid, FIRST_WORK).get_json()["data"]["rows"]
    assert [r["act"] for r in rows] == ["uncheck", "uncheck", "uncheck", None]
    assert [r["undo_releases"] for r in rows] == [True, False, False, False]


def test_손_체크_파트는_도면_판_손_체크_글과_통째_해제(client, cohort) -> None:  # noqa: F811
    order = _order("황보민재", 3, done=(FIRST_WORK,))
    _login(client, lead(name="반장"))
    d = _get(client, order, FIRST_WORK).get_json()["data"]
    assert d["hand_off"] is True and d["all"] is False and d["hand"] == work_words.done_by(FIRST_WORK, "박반장")
    assert {(r["word"], r["note"], r["act"]) for r in d["rows"]} == {
        (work_words.done_by(FIRST_WORK, "박반장"), "작업 시트에서 완료", None)}
    assert d["rows"][0]["lines"] == ["완료 박반장 · 11/24 10:20"] and d["can_write"] is True


def test_막힘은_서버_글_그대로(client, cohort) -> None:  # noqa: F811
    kim = worker(None, name="김재단")
    hold_id = _order("오세린", 2, hold="자재 기다림").id
    order = _order("윤서아", 2)
    for j in (0, 1):
        _mark(order, j, FIRST_WORK, "DONE", kim)
    oid = order.id
    _login(client, worker(None, name="관리", team="CS", role="ADMIN"))
    held = _get(client, hold_id, "cut").get_json()["data"]
    assert {(r["block"] or {}).get("text") for r in held["rows"]} == {"보류 · 자재 기다림"}
    assert {r["act"] for r in held["rows"]} == {None}  # 막힌 미완료 장 = 단추 없음(서버가 늘 409, 셋째 판 1)
    assert held["rows"][0]["block"]["why"] == "보류 중인 주문이에요. 작업 시트에서 [보류 해제]를 눌러 주세요."  # 관리자 = [보류 해제] 글(답 193)
    insp = _get(client, oid, "inspect").get_json()["data"]
    assert [r["block"]["text"] for r in insp["rows"]] == ["조립 미완료"] * 2 and {r["act"] for r in insp["rows"]} == {None}
    assert insp["rows"][0]["block"]["why"].startswith("아직 검수할 수 없어요. 조립(담당 미정)")  # 엣지는 앞 조건이 아니다(2026-12-10)


@pytest.mark.parametrize("who,status,write", [("admin", 200, True), ("boss", 200, True), ("part", 200, False),
                                              ("plain", 200, False), ("cs", 200, False), ("noteam", 200, False),
                                              ("otherteam", 403, False), ("partner", 403, False)])
def test_권한_보기는_생산_화면_보는_직원_쓰기는_관리자_반장(client, cohort, who, status, write) -> None:  # noqa: F811
    order = _seed_five()
    # plain = 파트도 반장도 아닌 생산팀(보기만) — 반장 따로 지정 뒤 단추 없음(공정 칸 잠금 steps_lock 과 같은 한 규칙)
    user = {"admin": lambda: worker(None, name="관리", team="CS", role="ADMIN"), "boss": lambda: lead(name="반장"),
            "plain": lambda: worker(None, name="생산보기"),
            "part": lambda: worker(FIRST_WORK, name="재단"), "cs": lambda: worker(None, name="상담", team="CS"),
            # 팀 없는 직원 = 보기만(설계서 옛 생산 보드 없애기 §4, 2026-11-27) · 목록 밖 팀 글자 = 못 봄
            "noteam": lambda: worker(None, name="팀없음", team=None),
            "otherteam": lambda: worker(None, name="다른팀", team="WAREHOUSE"),
            "partner": lambda: _partner()}[who]()
    _login(client, user)
    resp = _get(client, order, FIRST_WORK)
    assert resp.status_code == status, resp.get_json()
    if status == 200:
        assert resp.get_json()["data"]["can_write"] is write


def test_창_단추_권한은_쓰기_길과_한_규칙_보기만_생산팀은_둘_다_막힘(client, cohort) -> None:  # noqa: F811
    """can_write(단추) = 공정 칸 손 체크([모두 체크] · 통째 해제) = 도면마다 [체크] — 반장 · 관리자만(반장 따로 지정 뒤)."""
    order = _order("가온", 1)  # 도면 1장(여러 장은 공정 칸 켜기가 막힌다 — 사장님 2026-11-27)
    oid, key = order.id, order.keys[0]
    _login(client, worker(None, name="생산보기"))
    assert _get(client, oid, "cut").get_json()["data"]["can_write"] is False
    assert _post(client, f"/api/orders/{oid}/production/steps", {"key": "cut", "done": True}).status_code == 403
    assert _post(client, "/api/production/part-marks", {"order_id": oid, "drawing_key": key, "part": "cut", "action": "take",
                                                       "seen": "none"}).status_code == 403
    _login(client, lead(name="반장"))  # 대조군 — 반장은 단추가 있고 두 길 모두 된다
    assert _get(client, oid, "cut").get_json()["data"]["can_write"] is True
    assert _post(client, "/api/production/part-marks", {"order_id": oid, "drawing_key": key, "part": "cut", "action": "take",
                                                       "seen": "none"}).status_code == 200
    # 공정 칸 켜기 = 권한 문은 지나고(403 아님) 도면이 있어 409 STEP_PER_SHEET(사장님 2026-11-27 "도면이 주, 작업 시트는 보기", 옛 단언 200)
    asm = _post(client, f"/api/orders/{oid}/production/steps", {"key": "assemble", "done": True})
    assert asm.status_code == 409 and asm.get_json()["data"]["code"] == "STEP_PER_SHEET"
    edge = _post(client, f"/api/orders/{oid}/production/steps", {"key": "edge", "done": True})  # 엣지는 보기만 — 반장도 403
    assert edge.status_code == 403 and edge.get_json()["data"]["code"] == "STEP_VIEW_ONLY"


def test_질의가_틀리면_400_없는_주문_404_쿼리_셋(client, cohort) -> None:  # noqa: F811
    order = _seed_five()
    _login(client, worker(None, name="관리", team="CS", role="ADMIN"))
    for qs in ("order_id=abc&part=cut", f"order_id={order.id}&part=paint", f"order_id={order.id}",
               "part=cut"):
        assert client.get(f"{API}?{qs}").status_code == 400, qs
    assert client.get(f"{API}?order_id=999999&part=cut").status_code == 404
    assert _get(client, order, "cut").status_code == 200  # warmup
    resp, n = _count_queries(lambda: _get(client, order, "cut"))
    assert resp.status_code == 200 and n == 4, n  # 로그인 사용자 + 주문 · 표시 줄 · 지금 회차(실측 4)


# --------------------------------------------------------------------------- #
# 쓰기 = 있는 길만 — 창 JS 가 보내는 순서대로
# --------------------------------------------------------------------------- #


def test_완료_처리_한_요청_뒤_칸이_3_5_그리고_완료_취소(client, cohort) -> None:  # noqa: F811
    order = _seed_five()
    oid = order.id
    _login(client, worker(None, name="관리", team="CS", role="ADMIN"))
    key, held = order.keys[3], order.keys[2]

    def mark(drawing_key: str, action: str, seen: str, **extra) -> dict:
        resp = _post(client, "/api/production/part-marks", {"order_id": oid, "drawing_key": drawing_key, "part": "cut",
                                                            "action": action, "seen": seen, **extra})
        assert resp.status_code == 200, resp.get_json()
        return resp.get_json()["data"]

    mark(key, "check", "none")  # [완료 처리] 빈 장 = 한 요청으로 시작 + 완료(2026-11-25 판결 2)
    d = _get(client, oid, "cut").get_json()["data"]
    assert d["rows"][3]["word"] == "재단 완료" and d["rows"][3]["lines"][0].startswith("시작 관리 · ")
    assert d["rows"][3]["lines"][1].startswith("완료 관리 · ") and d["rows"][3]["undo_releases"] is True
    assert ">재단 3/5</span>" in d["cells_html"]
    assert mark(held, "check", "need")["proxied"] is True  # 남의 장(박재단) = 대신 완료 — 관리는 목록에 안 들어간다
    d = _get(client, oid, "cut").get_json()["data"]
    assert d["rows"][2]["lines"][0] == "시작 박재단 · 11/24 08:10" and d["rows"][2]["lines"][1].startswith("완료 관리 · ")
    assert len(d["rows"][2]["lines"]) == 2 and d["rows"][2]["undo_releases"] is False
    mark(key, "undo", "done")  # [완료 취소] — 나 혼자 시작 + 완료한 장이라 창 JS 는 시작 취소까지 잇는다
    mark(key, "release", "need", seen_by=d["me"])
    d = _get(client, oid, "cut").get_json()["data"]
    assert (d["rows"][3]["word"], d["rows"][3]["lines"]) == ("미정", ["담당 미정"])
    assert d["rows"][2]["word"] == "재단 완료" and ">재단 3/5</span>" in d["cells_html"]


def test_모두_체크는_공정_칸_길_그대로이고_칸이_채워진다(client, cohort) -> None:  # noqa: F811
    """2026-11-27 사장님 "도면이 주, 작업 시트는 보기": 도면이 있는 주문은 창에 [모두 완료 처리]가 없고 공정 칸 켜기도 409(옛 단언 — [모두 완료
    처리] 참 · 켜기 200 · 칸 둘 채움 — 를 막힘 단언으로). 손으로 켜 둔 옛 칸(재단)은 창 머리 [모두 완료 취소](끄기) 길이 그대로 남는다."""
    oid = _order("제갈하늘", 1, done=("cut",)).id
    _login(client, lead(name="반장"))
    before = _get(client, oid, "assemble").get_json()["data"]
    assert before["all"] is False and 'class="fpc-s is-done"' in before["cells_html"]  # 재단은 이미 칸 체크(손)
    resp = _post(client, f"/api/orders/{oid}/production/steps", {"key": "assemble", "done": True})
    assert resp.status_code == 409 and resp.get_json()["data"]["code"] == "STEP_PER_SHEET"
    after = _get(client, oid, "assemble").get_json()["data"]
    assert after["hand_off"] is False and after["all"] is False and after["cells_html"].count('class="fpc-s is-done"') == 1
    cut = _get(client, oid, "cut").get_json()["data"]
    assert cut["hand_off"] is True and cut["hand"].startswith("재단 완료 · 박반장")  # 옛 손 칸 끄기 길
    off = _post(client, f"/api/orders/{oid}/production/steps", {"key": "cut", "done": False})
    assert off.status_code == 200 and _get(client, oid, "cut").get_json()["data"]["hand_off"] is False


def _people_for_sheet() -> list[Person | None]:
    """창을 여는 사람들. 영어 계정과 2공장 반장도 있고, 볼 수 없는 사람과 로그인하지 않은 사람도 있다."""
    english = lead(name="영어반장")
    db_session.get(User, english.id).production_lang = "en"
    db_session.commit()
    return [make_user("관리", team="CS", role="ADMIN"), lead(name="반장"), english, factory_user("이공장", factory=2, lead=True),
            worker("cut", name="김재단"), _partner(), None]


@pytest.mark.parametrize("switches", ["off", "on"])
def test_new_sheet_answers_the_same(client, cohort, monkeypatch, switches) -> None:  # noqa: F811
    """주문의 처지마다, 공정마다, 보는 사람마다 옛 주소와 새 주소의 답이 글자까지 같다."""
    for name in (LANG_SWITCH, MATERIAL_SWITCH):
        monkeypatch.setenv(name, switches)
    made = _order("시공중", 2, done=("cut",))
    order = db_session.get(Order, made.id)
    order.status = order.erp_stage_code = "CONSTRUCTION"
    order.structured_data = {**order.structured_data, "workflow": {"stage": "CONSTRUCTION"}}
    db_session.commit()
    ids = [_seed_five().id, _order("보류중", 2, hold="자재 부족").id, _order("대기중", 2, run=False).id, _order("빈도면", 0).id,
           _order("손체크", 1, done=("cut",)).id, mixed_order(5).id, made.id]
    people = _people_for_sheet()
    asked = [(oid, part) for oid in ids for part in ("cut", "edge", "assemble", "inspect")]
    asked += [(999999, "cut"), (0, "cut"), ("글자", "cut"), (ids[0], "없음"), (ids[0], "")]

    def ask() -> list:
        seen = []
        for person in people:
            with client.session_transaction() as sess:
                sess.clear()
            if person:
                login(client, person)
            for oid, part in asked:
                resp = client.get(API, query_string={"order_id": oid, "part": part})
                seen.append((resp.status_code, resp.get_json(), resp.headers.get("Cache-Control")))
        return seen

    old, new = old_and_new(client, monkeypatch, ask)
    assert new == old
    assert {seen[0] for seen in old} == {200, 400, 401, 403, 404}
    labels = {seen[1]["data"]["rows"][0]["label"] for seen in old if seen[0] == 200 and seen[1]["data"]["rows"]}
    assert ("Drawing 1/5" in labels) is (switches == "on") and "도면 1/5" in labels


def test_new_sheet_says_the_same_when_reading_fails(client, monkeypatch) -> None:
    def fail(*_args):
        raise SQLAlchemyError("가짜 오류")

    for code in (old_sheet, new_sheet):
        monkeypatch.setattr(code, "order_marks", fail)
    asked = {"order_id": _order("읽기오류", 1).id, "part": "cut"}
    old, new = own_answers(client, "production_part_marks.api_part_sheet", asked, lead(name="반장").id)
    assert new == old
    assert old[0] == 500 and old[1]["data"] == {"code": "READ_FAILED"}
