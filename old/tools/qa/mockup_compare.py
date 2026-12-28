"""U5b 시안 비교 명령 — 시안 HTML 과 실제 화면을 같은 크기 · 같은 상태로 띄워 견주고 보고서를 남긴다.

    python tools/qa/mockup_compare.py --mockup <html> --mock-state "<탭> > <단추>" \
        --url <주소> --state "<탭> > <줄> > <단추>" --viewport pc --scope "<선택자나 제목>" \
        [--data installer_pay [--tree <옛 판 나무>]] [--base local|staging] [--login admin|installer|shipper] [--out <폴더>]
    python tools/qa/mockup_compare.py --url <주소> --words-only

끝 코드: 0 같음 · 1 다름(상태 단계를 못 누른 것 포함) · 2 도구 오류 · 3 빈 화면.
상태 단계는 글자(탭 · 단추 · 링크 이름)나 `css=<선택자>` 로 적는다. 견주기 자체는 mockup_diff 가 한다.
로그인 이름표만 적는다(계정 · 비밀번호는 보고서에 없다): 준비물 서버는 `LOGINS`, 스테이징은 환경 변수 `FOMS_COMPARE_USER_<이름표>` ·
`FOMS_COMPARE_PASSWORD_<이름표>`(없으면 `FOMS_COMPARE_USER` · `FOMS_COMPARE_PASSWORD`).
설계서: docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md [D] · [H3] · §6.2.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.qa import mockup_diff as md  # noqa: E402
from tools.qa import mockup_extract as mx  # noqa: E402
from tools.qa.cdn_shelf import send  # noqa: E402
from tools.qa.mockup_compare_report import (  # noqa: E402
    CODE_NAMES, DIFF, EMPTY, SAME, TOOL, draw_images, words_table, write_report)

NOT_IN_REAL = "시안의 단추 · 창이 실제에 없음"
MOCK_WAIT_MS, REAL_WAIT_MS, RETRY_MS = 1500, 15000, 250
DATA_START = {"installer_pay": "/erp/settlement", "installer_dayoff": "/erp/construction/dashboard",
              "installer_dayoff:shipper": "/erp/shipment"}
LOGIN_LABELS = ("admin", "installer", "shipper")  # tools/qa/fixtures.LOGIN_LABELS 와 같은 낱말
STAGING_ENV = ("FOMS_COMPARE_STAGING_URL", "FOMS_COMPARE_USER", "FOMS_COMPARE_PASSWORD")
OUTSIDE = re.compile(r"^https?://(?!127\.0\.0\.1[:/]|localhost[:/])")

SCOPE_JS = r"""(title) => {
  document.querySelectorAll('[data-cmp-scope]').forEach(e => e.removeAttribute('data-cmp-scope'));
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading],legend,caption')]
    .filter(h => norm(h.innerText) === title && (!h.checkVisibility || h.checkVisibility()));
  for (const h of heads) {
    const box = h.closest('[role=dialog],dialog,section,table,form');
    if (box) { box.setAttribute('data-cmp-scope', '1'); return true; }
  }
  return false;
}"""
EMPTY_JS = r"""(sel) => { const root = sel ? document.querySelector(sel) : document.body;
  const vis = e => !e.checkVisibility || e.checkVisibility();
  const rows = [...document.querySelectorAll('tr')].filter(tr => tr.querySelector('td') && vis(tr)).length;
  const tables = [...document.querySelectorAll('table')].filter(vis).length;
  const words = /(자료|내역|데이터|결과|목록|항목)(이|가)? ?없/.test((root && root.innerText) || '');
  return {tables, rows, words}; }"""
BOX_JS = r"""(sel) => { const e = sel ? document.querySelector(sel) : document.body; if (!e) return null;
  const r = e.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; }"""


class StepMissing(Exception):
    """상태 단계를 실제 화면에서 못 누름."""


# ---------------- 화면 다루기 ----------------
def press_with_wait(page: Any, label: str, wait_ms: int) -> bool:
    """단계 하나를 누른다. 자료가 늦게 뜰 수 있어 `wait_ms` 동안 되풀이해 찾는다. `css=` 는 선택자."""
    waited = 0
    while True:
        if label.startswith("css="):
            loc = page.locator(label[4:]).locator("visible=true")
            if loc.count():
                loc.first.click()
                page.wait_for_timeout(mx.SETTLE_MS)
                return True
        elif mx.press_step(page, label):
            return True
        if waited >= wait_ms:
            return False
        page.wait_for_timeout(RETRY_MS)
        waited += RETRY_MS


def reach(page: Any, steps: list[str], wait_ms: int) -> dict[str, Any]:
    """단계를 차례로 누른다. 못 누르면 거기서 멈춘다."""
    for label in steps:
        if not press_with_wait(page, label, wait_ms):
            return {"steps": steps, "reached": False, "missing": label}
    return {"steps": steps, "reached": True, "missing": None}


def resolve_scope(page: Any, scope: str | None) -> str | None:
    """`--scope` 가 제목 글자면 그 제목을 품은 창 · 구역 · 표에 표시를 달아 선택자로 바꾼다."""
    if not scope:
        return None
    if page.evaluate(SCOPE_JS, scope):
        return "[data-cmp-scope]"
    return scope


def grab(page: Any, scope: str | None, src_lines: list[str] | None, shot: Path) -> dict[str, Any]:
    """견줄 영역의 글자 덩어리 · 영역 상자 · 화면 사진을 얻는다. 영역이 없으면 LookupError."""
    sel = resolve_scope(page, scope)
    got = mx.extract_from_page(page, sel, src_lines)
    got["box"] = page.evaluate(BOX_JS, sel)
    got["fill"] = page.evaluate(EMPTY_JS, sel)
    page.screenshot(path=str(shot))
    return got


def login(page: Any, base: str, user: str, password: str) -> None:
    """준비물 서버 · 스테이징의 /login 폼으로 들어간다."""
    page.goto(base + "/login")
    page.fill("#username", user)
    page.fill("#password", password)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    if "/login" in page.url:  # 로그인 실패를 '시안과 다름'으로 착각하지 않게 여기서 멈춘다
        raise LookupError(f"로그인 실패: '{user}' 로 들어가지 못했습니다")


def real_url(url: str | None, base: str) -> str:
    """실제 주소: 파일이면 file 주소, 경로만 있으면 base 를 붙인다."""
    u = url or ""
    if u.startswith(("http://", "https://", "file:")):
        return u
    p = Path(u)
    if u and p.suffix.lower() in (".html", ".htm") and p.exists():
        return p.resolve().as_uri()
    return base.rstrip("/") + "/" + u.lstrip("/")


# ---------------- 한 번 견주기 ----------------
def capture_mock(pw: Any, a: argparse.Namespace, tmp: Path) -> dict[str, Any]:
    """시안을 띄워 상태까지 가서 뽑는다. 상태 · 영역을 못 찾으면 도구 오류(시안 쪽 잘못)."""
    src = Path(a.mockup).resolve()
    annotated = tmp / "annotated.html"
    src_lines = mx.annotate_mockup(src, annotated)
    ctx = mx.make_context(pw, a.viewport)
    try:
        page = ctx.new_page()
        page.goto(annotated.as_uri())
        page.wait_for_timeout(mx.SETTLE_MS)
        st = reach(page, mx.parse_state(a.mock_state), MOCK_WAIT_MS)
        if not st["reached"]:
            raise LookupError(f"시안에서 상태 단계를 못 누름: {st['missing']}")
        return grab(page, a.scope, src_lines, tmp / "mock.png")
    finally:
        ctx.browser.close()


def login_label(a: argparse.Namespace) -> str:
    """로그인 이름표. 모르는 이름표는 멈춘다 — 관리자로 슬쩍 넘어가지 않는다."""
    label = getattr(a, "login", None) or "admin"
    if label not in LOGIN_LABELS:
        raise LookupError(f"모르는 로그인 이름표 '{label}' 입니다(있는 것: {', '.join(LOGIN_LABELS)})")
    return label


def check_login(a: argparse.Namespace) -> None:
    """이름표가 알려진 것이고, 관리자가 아닌 이름표는 그 계정이 있는 곳(준비물 서버 · 스테이징)에서만 쓴다."""
    if login_label(a) != "admin" and not a.data and a.base != "staging":
        raise LookupError(f"로그인 '{a.login}' 은 --data(준비물 서버, 예 installer_dayoff)나 --base staging 에서만 쓸 수 있습니다")


def staging_login(label: str) -> tuple[str, str, str]:
    """스테이징 (주소, 사용자, 비밀번호). 이름표별 환경 변수가 없으면 기본 환경 변수."""
    base, user, pw = (os.environ.get(k, "") for k in STAGING_ENV)
    if label != "admin":  # 관리자 계정으로 슬쩍 넘어가지 않는다 — 보고서에 그 이름표가 적히기 때문
        user = os.environ.get(f"FOMS_COMPARE_USER_{label.upper()}", "")
        pw = os.environ.get(f"FOMS_COMPARE_PASSWORD_{label.upper()}", "")
        if not (user and pw):
            raise LookupError(f"스테이징 '{label}' 계정 환경 변수(FOMS_COMPARE_USER_{label.upper()} · _PASSWORD_)가 없습니다")
    return base, user, pw


def start_path(a: argparse.Namespace) -> str:
    """주소를 안 줬을 때 준비물의 시작 주소(이름표별 따로 있으면 그것)."""
    return DATA_START.get(f"{a.data}:{a.login}") or DATA_START.get(a.data, "/")


LOOK_ONLY = ("stylesheet", "font", "script", "image")


def _outside(route: Any) -> None:
    """바깥 주소는 화면 꾸밈 파일(GET 으로 받는 꾸밈 · 글꼴 · 스크립트 · 그림)만 받고 나머지는 막는다.

    꾸밈까지 막으면 실제 화면이 꾸밈 없이 찍혀 비교가 늘 '다름'이 된다(2026-12-18 판정 일꾼이 찾음).
    """
    req = route.request
    if req.method == "GET" and req.resource_type in LOOK_ONLY:
        send(route)
    else:
        route.abort()


def _open_real(page: Any, a: argparse.Namespace, server: Any) -> None:
    """실제 화면을 연다. 내 컴퓨터 서버면 바깥 주소는 꾸밈 파일만 받고 막는다 — 바깥으로 보내는 요청 0 이 준비물의 약속이다."""
    label = login_label(a)
    if a.base != "staging":
        page.context.route(OUTSIDE, _outside)
    if server is not None:
        login(page, server.base_url, *server.login_for(label))
        page.goto(real_url(a.url or start_path(a), server.base_url))
    elif a.base == "staging":
        base, user, pw = staging_login(label)
        if not base:
            raise LookupError(f"스테이징 주소가 없습니다: 환경 변수 {STAGING_ENV[0]}")
        login(page, base, user, pw)
        page.goto(real_url(a.url, base))
    else:
        page.goto(real_url(a.url, "http://127.0.0.1:5000"))
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(mx.SETTLE_MS)


def capture_real(pw: Any, a: argparse.Namespace, tmp: Path, server: Any) -> dict[str, Any]:
    """실제 화면을 열어 상태까지 간다. 단계 · 영역이 없으면 StepMissing."""
    ctx = mx.make_context(pw, a.viewport)
    try:
        page = ctx.new_page()
        _open_real(page, a, server)
        st = reach(page, mx.parse_state(a.state), REAL_WAIT_MS)
        if not st["reached"]:
            page.screenshot(path=str(tmp / "real.png"))
            raise StepMissing(st["missing"])
        try:
            return grab(page, a.scope, None, tmp / "real.png")
        except LookupError as exc:
            raise StepMissing(f"영역 {a.scope}") from exc
    finally:
        ctx.browser.close()


def start_server(name: str, tree: str | None) -> Any:
    """준비물 서버를 띄운다."""
    from tools.qa.fixtures import FixtureServer

    return FixtureServer(name, tree=tree).start()


def run_capture(a: argparse.Namespace, tmp: Path) -> tuple[dict, dict | None, str | None]:
    """시안 · 실제를 뽑는다. (시안, 실제 또는 None, 못 누른 단계)."""
    from playwright.sync_api import sync_playwright

    server = start_server(a.data, a.tree) if a.data else None
    try:
        with sync_playwright() as pw:
            mock = capture_mock(pw, a, tmp)
            try:
                return mock, capture_real(pw, a, tmp, server), None
            except StepMissing as exc:
                return mock, None, str(exc)
    finally:
        if server is not None:
            server.stop()


def is_empty(real: dict) -> bool:
    """빈 화면: 글자 덩어리가 없거나, 화면에 표가 있는데 자료 줄이 0 이거나, '자료가 없습니다'류 글이 보임."""
    f = real.get("fill") or {}
    return not real["items"] or (f.get("tables", 0) > 0 and f.get("rows", 0) == 0) or bool(f.get("words"))


def compare_rows(mock: dict, real: dict) -> list[dict]:
    """mockup_diff 로 견주고, 시안 줄 칸은 뽑기의 줄 이름(`~L줄` 포함)으로 채운다."""
    rows = md.compare_items(mock["items"], real["items"], md.load_token_map())
    for r in rows:
        if r.get("m"):
            r["mock"] = r["m"].get("lineLabel") or r["mock"]
    return rows


def compare(a: argparse.Namespace) -> tuple[int, Path]:
    """한 번 견주기. (끝 코드, report.json 경로)."""
    notes: list[str] = []
    if not a.mockup:
        raise LookupError("--mockup 이 없습니다")
    check_login(a)
    a.viewport = a.viewport or "pc"
    out = Path(a.out or tempfile.mkdtemp(prefix="mockup_compare_"))
    with tempfile.TemporaryDirectory(prefix="mockup_compare_") as td:
        tmp = Path(td)
        mock, real, missing = run_capture(a, tmp)
        rows = compare_rows(mock, real) if real else [md._row(m, None, md.MISSING, []) for m in mock["items"]]
        if missing:
            code = DIFF
            notes.append(f"{NOT_IN_REAL}: {missing}")
        elif is_empty(real):
            code = EMPTY
            notes.append("실제 화면이 비어 있음(표 줄 0 이거나 자료 없음)")
        else:
            code = DIFF if md.has_difference(rows) else SAME
        draw_images(out, tmp, mock, real, rows, mx.VIEWPORTS[a.viewport]["device_scale_factor"])
    return code, write_report(a, out, code, rows, notes, real)


def words_only(a: argparse.Namespace) -> int:
    """`--words-only`: 실제 화면 글만 뽑아 '쓰지 않을 낱말' 표를 낸다."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        ctx = mx.make_context(pw, a.viewport or "pc")
        try:
            page = ctx.new_page()
            _open_real(page, a, None)
            got = mx.extract_from_page(page, resolve_scope(page, a.scope))
        finally:
            ctx.browser.close()
    print("\n".join(words_table([i["text"] for i in got["items"]])))
    return SAME


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="시안과 실제 화면을 견주어 보고서를 남깁니다")
    for name in ("--mockup", "--mock-state", "--url", "--state", "--scope", "--data", "--tree", "--out"):
        ap.add_argument(name, default=None if name not in ("--mock-state", "--state") else "")
    ap.add_argument("--viewport", default=None, choices=sorted(mx.VIEWPORTS))
    ap.add_argument("--login", default=None, help="로그인 이름표: " + " · ".join(LOGIN_LABELS))
    ap.add_argument("--base", default="local", choices=("local", "staging"))
    ap.add_argument("--words-only", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.words_only:
            return words_only(a)
        code, report = compare(a)
    except Exception as exc:  # noqa: BLE001 — 도구 오류는 모두 끝 코드 2 로 알린다
        print(f"도구 오류: {type(exc).__name__}: {exc}", file=sys.stderr)
        return TOOL
    print(f"{CODE_NAMES[code]} (끝 코드 {code}) — 보고서 {report}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
