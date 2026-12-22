"""생산 전체 화면 작업 시트 — 설계서 §12.2 (2026-11-09, 안 2 "도면 먼저 작업 화면").

도면 전부(이미지 썸네일 + PDF 는 파일 열기)·전화·주소·시공팀·공정 5줄·불량 칩 4·단추(옆 시트와 같은 계약).
금액 없음(D7). 인라인 style·script 없음. 쿼리 수는 옆 시트와 같은 수준(고정 상한).
"""

from __future__ import annotations

import copy
import datetime
import re
from pathlib import Path

from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production_sheet_view import _format_at_kst, _prod_sheet_drawing_files
from models import Order, OrderEvent, ProductionRun, User
from tests.support.query_count import count_queries as _count_queries

ROOT = Path(__file__).resolve().parents[2]
SHEET_URL = "/erp/production/sheet/{id}"


def _make_user(client, username: str, team: str | None, role: str = "STAFF", *, lead: bool | None = None) -> User:
    """``lead=True`` = 반장 — 주문 전체 단추([보류] · [제작 시작] · [제작 시작 취소] · [제작 완료])는 반장 · 관리자에게만 그린다(UI 평가 G10, 2026-11-29)."""
    user = User(username=username, password=generate_password_hash("pw"), role=role, team=team, name=username, is_active=True,
                production_lead=lead)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    # 작업 시트 단추는 쓰기 팀 + 태블릿(foms_ptr=coarse) 또는 PC [고치기] 켬일 때만 그린다(설계서 2026-11-21-production-pc-viewer §4 · §5).
    # 이 파일은 공장 태블릿 화면을 본다 — PC 보기 전용은 test_production_pc_viewer.
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    return user


def _seed_order(*, with_run: bool = True) -> Order:
    today = get_today_kst()
    sd = {
        "workflow": {"stage": "PRODUCTION"},
        "parties": {"customer": {"name": "김하늘", "phone": "010-1234-5678"}},
        "site": {"address_full": "서울 송파구 올림픽로 300, 101동 1203호"},
        "schedule": {
            "measurement": {"date": (today - datetime.timedelta(days=12)).isoformat()},
            "construction": {"date": (today + datetime.timedelta(days=3)).isoformat()},
        },
        "shipment": {"construction_workers": ["박성민", {"name": "최우진"}]},
        "items": [
            {"product_name": "거실장", "spec_width": "3100", "quantity": 1, "price": 1234000, "material": "화이트 오크"},
            {"product_name": "몰딩 벽박이장", "spec_width": "2160", "quantity": 1, "price": 890000},
        ],
        "notes": "모서리 라운드 처리",
        "drawing_current_files": [
            {"key": "drawings/a.png", "filename": "거실장 정면.png"},
            {"key": "drawings/b.jpg", "filename": "거실장 측면.jpg"},
            {"key": "drawings/c.pdf", "filename": "상세.pdf"},
        ],
        "production": {
            "steps": [
                {"key": "cut", "label": "재단", "done": True, "at": "2026-11-09T00:12:00+00:00", "by_name": "이철호"},
                {"key": "assemble", "label": "조립", "done": False, "at": None, "by_name": None},
            ],
            "defects": [{"reason": "파손", "at": "2026-11-08T08:05:00+00:00", "by_name": "이철호"}],
        },
    }
    order = Order(
        received_date=today.isoformat(), customer_name="김하늘", phone="010-1234-5678", address="서울 송파구",
        product="거실장", manager_name="관리", status="PRODUCTION", is_erp_order=True,
        structured_data=sd, erp_stage_code="PRODUCTION", erp_construction_date=(today + datetime.timedelta(days=3)).isoformat(),
    )
    db_session.add(order)
    db_session.commit()
    if with_run:
        db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
        db_session.commit()
    return order




def test_생산팀은_전체_화면_시트에서_도면_연락처_공정_단추를_본다(client) -> None:
    _make_user(client, "sheet_prod_staff", "PRODUCTION")
    order = _seed_order()
    response, n_queries = _count_queries(lambda: client.get(SHEET_URL.format(id=order.id)))
    assert response.status_code == 200
    html = response.get_data(as_text=True)

    # 머리: 이름·#id·품목·시공일 요일
    assert "김하늘" in html and f"#{order.id}" in html and "거실장" in html
    assert "시공 " in html and "(" in html
    # 고객: 전화 글자 + tel 링크, 주소 + 지도, 실측·시공팀
    assert "010-1234-5678" in html and 'href="tel:01012345678"' in html
    assert "서울 송파구 올림픽로 300" in html and "map.kakao.com" in html
    assert "시공팀 박성민, 최우진" in html
    # 도면: 이미지 2 썸네일 + PDF 파일 열기 1, 첫 장 캡션
    assert html.count("data-foms-sheet-dwg-th=") == 2
    assert html.count("파일 열기") == 1
    assert "도면 1 / 2" in html and "/api/files/view/drawings/a.png" in html
    # 공정 3줄(재단 · 조립 · 검수 — 엣지는 보기만이라 줄에 없다, 도장 없음, D15): 재단 끝(누가·몇 시), 조립이 지금 여기. 2026-11-27 사장님 "도면이 주, 작업 시트는 보기": 도면 있는 주문은
    # 체크 칸 대신 보기 줄 셋 — 손으로 켜 둔 옛 재단 칸은 "완료 · 이철호 11/9 09:12 · 작업 시트에서 완료"(반장 아닌 생산팀은 끄는 길 없음)
    assert html.count("data-foms-sheet-step=") == 0 and html.count("data-foms-sheet-line=") == 3 and 'data-foms-sheet-line="edge"' not in html
    assert '<span>재단</span> <small class="fpp-note is-ok">완료 · 이철호 11/9 09:12 · 작업 시트에서 완료</small>' in html
    assert 'is-now" data-foms-sheet-line="assemble"' in html and ">1/3<" in html
    # 불량: 최근 1줄 + 칩 4
    assert "최근 불량 · 파손" in html
    assert html.count("data-foms-sheet-defect-reason=") == 4
    # 단추: 반장 아닌 생산팀은 [불량 알리기]만(UI 평가 G10, 2026-11-29) — 주문 전체 단추는 반장 · 관리자만
    assert "data-foms-sheet-defect-toggle" in html and "data-tablet-sheet-action=\"production-" not in html
    assert "생산 완료" not in html
    # 특이사항, 금액 없음(D7)
    assert "모서리 라운드 처리" in html
    assert "1234000" not in html and "1,234,000" not in html and "890000" not in html
    # 배선 세트 + 페이지 JS·CSS
    assert "js/foms/tablet-domain-sheets.js" in html and "data-foms-reason-sheet" in html
    assert "js/production/foms-production-sheet-page.js" in html and "css/contexts/production/sheet.css" in html
    # 쿼리 수: 사용자·주문·run·게이트·변경 이벤트 정도 — N+1 없음
    assert n_queries <= 14, n_queries
    # 반장: 제작중 → 보류 · 제작 취소 · 제작 완료(옆 시트와 같은 계약, 글만 제작 완료)
    _make_user(client, "sheet_prod_lead", "PRODUCTION", lead=True)
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert 'data-tablet-sheet-action="production-hold"' in html
    assert 'data-tablet-sheet-action="production-cancel"' in html
    assert 'data-tablet-sheet-action="production-complete"' in html and ">제작 완료<" in html
    assert "생산 완료" not in html


def test_제작대기_주문은_제작_시작_단추를_보인다(client) -> None:
    _make_user(client, "sheet_prod_staff2", "PRODUCTION", lead=True)
    order = _seed_order(with_run=False)
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert 'data-tablet-sheet-action="production-start"' in html and ">제작 시작<" in html
    assert 'data-tablet-sheet-action="production-complete"' not in html
    # 제작 전엔 '지금 여기' 표시 없음
    assert "is-now" not in html


def test_팀_없으면_403_없는_주문은_404(client) -> None:
    # 도면팀은 2026-11-21 보는 팀(설계서 production-pc-viewer §9-1) — 막히는 쪽은 첫 화면을 못 보는 사람(목록 밖 팀 글자)이다.
    # 팀 없는 직원은 2026-11-27 부터 보기만(설계서 옛 생산 보드 없애기 §4) — 작업 시트도 연다.
    _make_user(client, "sheet_drawing_staff", "DRAWING")
    order = _seed_order()
    assert client.get(SHEET_URL.format(id=order.id)).status_code == 200
    _make_user(client, "sheet_noteam_staff", None)
    assert client.get(SHEET_URL.format(id=order.id)).status_code == 200
    _make_user(client, "sheet_other_team_staff", "WAREHOUSE")
    assert client.get(SHEET_URL.format(id=order.id)).status_code == 403
    _make_user(client, "sheet_prod_staff3", "PRODUCTION")
    assert client.get(SHEET_URL.format(id=order.id + 999)).status_code == 404


def test_템플릿에_인라인_style_script_없음() -> None:
    text = (ROOT / "templates/production/sheet.html").read_text(encoding="utf-8")
    assert 'style="' not in text
    assert "<script>" not in text
    home = (ROOT / "templates/production/home.html").read_text(encoding="utf-8")
    assert 'style="' not in home and "<script>" not in home


def test_도면_목록과_시각_규칙() -> None:
    files = _prod_sheet_drawing_files({"drawing_current_files": [
        {"key": "d/1.PNG", "filename": "1.PNG"}, {"key": "d/2.pdf", "filename": "2.pdf"}, {"filename": "키 없음"},
    ]})
    assert [f["kind"] for f in files] == ["image", "file"]
    assert files[0]["view"] == "/api/files/view/d/1.PNG" and files[0]["download"] == "/api/files/download/d/1.PNG"
    assert _format_at_kst("2026-11-09T00:12:00+00:00") == "11/9 09:12"
    assert _format_at_kst("2026-11-09T00:12:00Z") == "11/9 09:12"
    assert _format_at_kst("") == "" and _format_at_kst("이상") == ""


# --------------------------------------------------------------------------- #
# 11-21 시안 안 2 맞춤(사용자 "목업대로") — 아래 단추 줄 · 검수 전 회색 [제작 완료] · 지금 여기 · W×D×H · 저장/연결 한 줄
# --------------------------------------------------------------------------- #
def _all_steps_done(order: Order) -> None:
    sd = dict(order.structured_data)
    sd["production"] = dict(sd["production"], steps=[
        {"key": k, "label": k, "done": True, "at": "2026-11-09T00:12:00+00:00", "by_name": "이철호"}
        for k in ("cut", "assemble", "inspect")
    ])
    order.structured_data = sd
    db_session.commit()


def _complete_button(html: str) -> str:
    import re
    return re.search(r'<button [^>]*data-tablet-sheet-action="production-complete"[^>]*>.*?</button>', html, re.S).group(0)


def test_검수_전_제작_완료는_회색이고_누를_수_없다(client) -> None:
    """회색 · 막힘은 그대로 — 2026-11-22 부터 진짜 disabled 없이 aria-disabled 만(누르면 남은 공정을 알린다,
    test_production_sheet_tap_explains)."""
    _make_user(client, "sheet_prod_gate1", "PRODUCTION", lead=True)
    order = _seed_order()  # 공정 1/3
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    btn = _complete_button(html)
    assert "foms-prod-page__btn--off" in btn and "foms-prod-page__btn--pri" not in btn
    assert " disabled" not in btn and 'aria-disabled="true"' in btn and "data-foms-sheet-complete" in btn
    assert ">제작 완료<" in btn and "검수까지 끝나면 눌러요" in btn and "data-foms-sheet-complete-hint>" in btn


def test_검수까지_끝나면_제작_완료가_파랗다(client) -> None:
    _make_user(client, "sheet_prod_gate2", "PRODUCTION", lead=True)
    order = _seed_order()
    _all_steps_done(order)
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    btn = _complete_button(html)
    assert "foms-prod-page__btn--pri" in btn and "foms-prod-page__btn--off" not in btn
    assert " disabled" not in btn and "aria-disabled" not in btn
    assert "data-foms-sheet-complete-hint hidden" in btn and ">3/3<" in html
    assert "지금 여기" not in html  # 다 끝나면 '지금' 칸이 없다


def test_공정_칸을_한_칸도_안_켠_주문은_제작_완료가_파랗다(client) -> None:
    """11-21 사용자 "공정 칸을 쓴 주문만 막기": 한 칸도 안 켠 주문은 규칙 밖 — 서버가 그대로 완료시키니 단추도 파랑."""
    _make_user(client, "sheet_prod_gate3", "PRODUCTION", lead=True)
    order = _seed_order()
    sd = dict(order.structured_data)
    sd["production"] = dict(sd["production"], steps=[dict(s, done=False, at=None, by_name=None)
                                                    for s in sd["production"]["steps"]])
    order.structured_data = sd
    db_session.commit()
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    btn = _complete_button(html)
    assert "foms-prod-page__btn--pri" in btn and "foms-prod-page__btn--off" not in btn
    assert " disabled" not in btn and "data-foms-sheet-complete-hint hidden" in btn


def test_아래_단추_줄_지금_여기_치수_연결_한_줄(client) -> None:
    _make_user(client, "sheet_prod_foot", "PRODUCTION", lead=True)
    order = _seed_order()
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    side = html.split('class="foms-prod-page__side"', 1)[1]
    scroll, foot = side.split('class="foms-prod-page__foot"', 1)
    # 위 굴러가는 칸: 공정(최근 불량 줄 포함) · 바뀐 것 · 만들 것 · 고객(11-21 순서). 단추는 없다
    assert 'class="foms-prod-page__side-scroll"' in scroll and 'aria-label="공정"' in scroll and "최근 불량 · 파손" in scroll
    assert "data-tablet-sheet-action" not in scroll and "data-foms-sheet-defect-toggle" not in scroll
    # 아래 줄: [불량 알리기] · [보류] 한 줄 → 칩 → 큰 단추 → 저장 · 연결
    pair = foot.split('class="foms-prod-page__pair"', 1)[1].split("</div>", 1)[0]
    assert pair.index("data-foms-sheet-defect-toggle") < pair.index('data-tablet-sheet-action="production-hold"')
    assert foot.index("data-foms-sheet-defect-reasons") < foot.index('data-tablet-sheet-action="production-complete"')
    assert foot.index('data-tablet-sheet-action="production-complete"') < foot.index("data-foms-sheet-status")
    assert "data-foms-sheet-net>연결 좋음<" in foot
    # 공정: 지금 칸(조립)은 줄 색(is-now), 끝난 칸은 누가 · 몇 시. 도면 있는 주문의 보기 줄은 '지금 여기' 대신 진행 글("조립 미정" —
    # 사장님 2026-11-27 "도면이 주, 작업 시트는 보기")
    assert html.count("지금 여기") == 0 and "완료 · 이철호 11/9 09:12 · 작업 시트에서 완료" in html
    assert 'is-now" data-foms-sheet-line="assemble"' in html and '<span>조립</span> <small class="fpp-note is-miss">미정</small>' in html
    # 만들 것: 품목마다 'W×D×H · 수량'(시드는 가로만 있어 W 만)
    assert "<span>거실장</span><span>W3100 · 1</span>" in html and "<span>W2160 · 1</span>" in html


def test_만들_것_치수는_있는_축만_칸마다() -> None:
    from foms.services.production_sheet_view import _prod_sheet_spec_rows_view
    rows = _prod_sheet_spec_rows_view([
        {"product_name": "거실장", "spec_width": "3100", "spec_depth": "500", "spec_height": "2300", "quantity": 1},
        {"product_name": "장", "spec_rows": [{"w": "1200", "d": "600", "h": "2300"}, {"spec_width": "900", "spec_height": "2100"}]},
        {"product_name": "빈 것"},
    ])
    assert [r["whd"] for r in rows] == ["W3100 × D500 × H2300", "W1200 × D600 × H2300 / W900 × H2100", ""]
    assert rows[1]["w"] == "2100" and rows[2]["w"] == "-"  # 옆 시트가 쓰는 총 가로 폭은 그대로


def test_아래_단추_줄은_가로_태블릿에서만_바닥에_붙는다() -> None:
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    gate = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"
    head, _, rest = css.partition(gate)
    block = rest.split("\n}\n", 1)[0]
    assert ".foms-prod-page__side { overflow: hidden; padding-bottom: 12px; }" in block
    assert ".foms-prod-page__side-scroll { flex: 1 1 auto; min-height: 0; overflow-y: auto;" in block
    assert ".foms-prod-page__foot { flex-shrink: 0;" in block
    assert "overflow-y: auto" not in head.split(".foms-prod-page__side-scroll", 1)[1].split("}", 1)[0]  # 밖(PC · 세로)에서는 안 굴린다
    assert ".foms-prod-page__pair { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);" in head
    assert ".foms-prod-page__btn--off, .foms-prod-page__btn--off:disabled, .foms-prod-page__btn--off:hover { opacity: 1;" in head
    assert ".foms-prod-page__btn:disabled > * { pointer-events: none; }" in head


def test_시트_JS는_공정을_체크하면_제작_완료를_바로_바꾼다() -> None:
    """11-21 서버도 같은 규칙: 공정 API 응답의 complete_ready(서버 한 함수)로 단추를 바꾼다 — 응답이 없을 때만
    (오프라인 줄 세움) 칸 모양으로 미리 보인다. 단추는 시트 루트 안에서만 찾는다(옆 시트 갈래는 2026-11-27 지움)."""
    js = (ROOT / "static/js/production/foms-production-sheet-page.js").read_text(encoding="utf-8")
    assert "function syncComplete(serverReady)" in js and "[data-foms-sheet-complete]" in js and "[data-foms-sheet-complete-hint]" in js
    assert "typeof serverReady === 'boolean' ? serverReady" in js
    assert "buttons.every(function (b) { return b.getAttribute('aria-pressed') === 'true'; })" in js
    # 오프라인 미리 판정도 서버와 같다 — 한 칸도 안 켰으면 규칙 밖(파랑, 11-21 "공정 칸을 쓴 주문만 막기")
    assert "|| buttons.every(function (b) { return b.getAttribute('aria-pressed') !== 'true'; })" in js
    assert "renderSteps(payload.steps, payload.complete_ready)" in js and "syncComplete(serverReady);" in js
    assert js.count("syncComplete();") == 1  # 목록 없이 한 칸만 바꿀 때(오프라인 줄 세움)
    assert "var completeBtn = page.querySelector('[data-foms-sheet-complete]');" in js and "var completeBase = 'foms-prod-page__btn';" in js
    assert ".foms-prod-sheet" not in js and "completeScope" not in js  # 옛 옆 시트 갈래(루트 밖 단추 · 옆 시트 단추 꼴) 없음
    assert "completeBase + '--pri'" in js and "completeBase + '--off'" in js
    # 지금 여기 · 연결 한 줄은 전체 화면 시트에만(옆 시트에는 data-foms-sheet-net 이 없다)
    assert "var nowText = netEl ? '지금 여기' : '';" in js and "(isNow ? nowText : '')" in js
    assert "navigator.onLine !== false && !netFailed" in js
    # 옆 시트 템플릿은 2026-11-27 옛 생산 보드와 함께 지웠다(JS 의 옆 시트 갈래는 sheet-page.js 몫 — 뒤에 정리).


def test_오른쪽_칸은_공정_바뀐_것_만들_것_고객_순서(client) -> None:
    """11-21 사용자 결정 — 바닥 단추 줄을 고정해(53d1c5bb6) 굴러가는 칸이 작아졌고, 공정 칸을 켜야 [제작 완료]가
    풀리므로 공정 4칸 줄을 위로. 마크업 순서 = 읽기 · 키보드 순서(CSS order 아님). 보류 사유는 공정 바로 위(11-26 사장님
    결정 — 첫 화면에서 보이게), 바뀐 것 → 만들 것 → 특이사항 → 고객. 옆 시트(tablet_sheet.html)는 그대로(고객 → … → 공정)."""
    from foms.services.datetime_kst import now_utc_naive
    _make_user(client, "sheet_prod_order", "PRODUCTION")
    order = _seed_order()
    now = now_utc_naive()
    sd = dict(order.structured_data)
    sd["production"] = {**sd["production"], "hold": {"active": True, "reason": "자재 기다림", "at": now.isoformat()}}
    order.structured_data = sd
    order.erp_stage_updated_at = now - datetime.timedelta(days=4)
    db_session.add(OrderEvent(order_id=order.id, event_type="CONSTRUCTION_DATE_CHANGED",
                              payload={"from": (get_today_kst() + datetime.timedelta(days=5)).isoformat(),
                                       "to": (get_today_kst() + datetime.timedelta(days=3)).isoformat()},
                              created_at=now - datetime.timedelta(hours=5)))
    db_session.commit()
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    scroll = html.split('class="foms-prod-page__side-scroll"', 1)[1].split('class="foms-prod-page__foot"', 1)[0]
    marks = ["보류 · <strong>자재 기다림</strong>", 'aria-label="공정"', 'aria-label="변경 알림"',
             'aria-label="만들 것"', 'aria-label="특이사항"', 'aria-label="고객"']
    pos = [scroll.find(m) for m in marks]
    assert -1 not in pos, dict(zip(marks, pos))
    assert pos == sorted(pos), dict(zip(marks, pos))
    # 보류 사유 줄이 굴러가는 칸의 맨 앞이고, 공정이 첫 상자다(그 사이에 다른 상자 · 안내 줄이 없다)
    head = scroll[: pos[1]].rsplit("<section", 1)[0]  # 공정 상자 여는 글자 앞까지
    assert head.count("<section") == 0 and head.count("<p") == 1 and "callout--hold" in head
    # 순서는 마크업으로 — CSS order 로 바꾸지 않는다
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    assert not re.search(r"(?<![\w-])order\s*:", css)


# ── AS 주문(사장님 2026-12-07 — AS 도면 맨 앞 · 보기만 · 내용 띠) ──
def _make_as_order(order, *, files=None, content: str = "") -> None:
    import copy

    from sqlalchemy.orm.attributes import flag_modified

    sd = copy.deepcopy(order.structured_data)
    if files is not None:
        sd["as_drawing"] = {"rounds": [{"round_id": "asd_1", "status": "TRANSFERRED", "files": files}]}
    if content:
        sd["shipment"] = {**(sd.get("shipment") or {}), "as_content": content}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.status = "AS_RECEIVED"
    db_session.commit()


_AS_TWO = [{"key": "orders/1/as/a.png", "filename": "a.png", "sheet_id": "s1"},
           {"key": "orders/1/as/b.png", "filename": "b.png", "sheet_id": "s2"}]


def test_AS_도면이_있으면_맨_앞_큰_그림과_AS_이름(client) -> None:
    _make_user(client, "as_page_a", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order, files=_AS_TWO, content="문짝 틀어짐")
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert 'data-foms-sheet-dwg-cap>AS 도면 1 / 2</p>' in html
    assert 'src="/api/files/view/orders/1/as/a.png"' in html
    assert html.count("data-foms-sheet-dwg-view-only") == 2
    assert 'data-foms-sheet-dwg-cap="AS 도면 2 / 2"' in html and 'data-foms-sheet-dwg-cap="도면 1 / 2"' in html  # 처음 도면 이미지 2장 기준
    assert "<span>AS 1</span>" in html and "<span>AS 2</span>" in html
    # 도면이 있어도 내용 띠가 나온다(사장님 2026-12-22 "AS 건 상세 들어가면 as 내용이 안보여" #6033)
    assert 'data-foms-sheet-as-band><b>AS 내용</b><span><i>문짝 틀어짐</i></span>' in html and "data-foms-sheet-as-empty" not in html


def test_AS_도면은_있고_내용이_없으면_빈_띠를_안_띄운다(client) -> None:
    _make_user(client, "as_page_none", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order, files=_AS_TWO)
    assert "data-foms-sheet-as-band" not in client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)


def test_AS_도면이_있어도_메모만_있는_내용이_나오고_돈_글은_뺀다(client) -> None:
    _make_user(client, "as_page_memo", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order, files=_AS_TWO)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"] = {**(sd.get("shipment") or {}), "as_log": [
        {"type": "memo", "text": "도어 재제작", "ts": "2026-12-16T10:00:00"},
        {"type": "memo", "text": "12/18<br>50,000원 입금 완료", "ts": "2026-12-18T10:00:00"}]}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert 'data-foms-sheet-as-band><b>AS 내용</b><span><i>도어 재제작</i></span>' in html and "입금" not in html


def test_AS_내용만_있으면_그림_위_띠(client) -> None:
    _make_user(client, "as_page_b", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order, content="문짝 틀어짐")
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert 'data-foms-sheet-as-band><b>AS 내용</b><span' in html and "문짝 틀어짐" in html
    assert "data-foms-sheet-dwg-view-only" not in html and 'data-foms-sheet-dwg-cap="도면 1 / 2"' in html


def test_AS_내용_띠는_적은_줄마다_한_줄(client) -> None:
    """사장님 2026-12-22 "as내역글이 다 붙어서 가독성이 떨어져" — 줄을 붙이지도, 두 줄에서 자르지도 않는다."""
    _make_user(client, "as_page_ln", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order, content="플랩도어 푸쉬 3개\n상부 라운드EP 교체\n보링 위치 오류")
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert "<i>플랩도어 푸쉬 3개</i><i>상부 라운드EP 교체</i><i>보링 위치 오류</i></span>" in html
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    band = re.search(r"\.foms-prod-page__dwband\.is-as span \{([^}]*)\}", css).group(1)
    assert "line-clamp" not in band and "overflow: hidden" not in band


def test_AS_도면도_내용도_없으면_안내_띠(client) -> None:
    _make_user(client, "as_page_c", "PRODUCTION")
    order = _seed_order()
    _make_as_order(order)
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert "AS 도면도 AS 내용도 아직 없어요" in html and "data-foms-sheet-as-band" in html


def test_AS_도면이_하나도_없으면_빈자리에_AS_내용_전체(client) -> None:
    _make_user(client, "as_page_d", "PRODUCTION")
    order = _seed_order()
    import copy

    from sqlalchemy.orm.attributes import flag_modified

    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"] = []
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _make_as_order(order, content="문짝 틀어짐\n경첩 교체")
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    assert "data-foms-sheet-as-empty" in html and "<p>문짝 틀어짐\n경첩 교체</p>" in html.replace("<p>", "<p>", 1) or "문짝 틀어짐\n경첩 교체" in html


def test_일반_주문은_AS_흔적이_화면에_없다(client) -> None:
    _make_user(client, "as_page_e", "PRODUCTION")
    order = _seed_order()
    html = client.get(SHEET_URL.format(id=order.id)).get_data(as_text=True)
    for mark in ("data-foms-sheet-as-band", "data-foms-sheet-as-empty", "data-foms-sheet-dwg-cap=\"", "view-only", "AS 도면", "AS 내용"):
        assert mark not in html, mark
    assert 'data-foms-sheet-dwg-cap>도면 1 / 2</p>' in html
