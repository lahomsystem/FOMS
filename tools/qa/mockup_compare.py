"""U5b 시안 비교 명령 — 시안 HTML 과 실제 화면을 같은 크기 · 같은 상태로 띄워 견주고 보고서를 남긴다.

    python tools/qa/mockup_compare.py --mockup <html> --mock-state "<탭> > <단추>" \
        --url <주소> --state "<탭> > <줄> > <단추>" --viewport pc --scope "<선택자나 제목>" \
        [--task <카드> --cover <칸 번호>] [--data installer_pay [--tree <옛 판 나무>]] [--base local|staging]
    python tools/qa/mockup_compare.py --task <카드> --coverage
    python tools/qa/mockup_compare.py --url <주소> --words-only

끝 코드: 0 같음 · 1 다름(상태 단계를 못 누른 것 포함) · 2 도구 오류 · 3 빈 화면.
상태 단계는 글자(탭 · 단추 · 링크 이름)나 `css=<선택자>` 로 적는다. 견주기 자체는 mockup_diff 가 한다.
설계서: docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md [D] · [H3] · §6.2.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for _p in (str(REPO), str(REPO / "tools" / "harness")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.qa import mockup_diff as md  # noqa: E402
from tools.qa import mockup_extract as mx  # noqa: E402
from tools.qa.mockup_compare_report import (  # noqa: E402
    BY, CODE_NAMES, DIFF, EMPTY, SAME, TOOL, coverage, draw_images, words_table, write_report)

NOT_IN_REAL = "시안의 단추 · 창이 실제에 없음"
MOCK_WAIT_MS, REAL_WAIT_MS, RETRY_MS = 1500, 15000, 250
DATA_START = {"installer_pay": "/erp/settlement"}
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


def _open_real(page: Any, a: argparse.Namespace, server: Any) -> None:
    """실제 화면을 연다. 내 컴퓨터 서버면 바깥 주소(CDN 등)는 막는다 — 바깥 요청 0 이 준비물의 약속이다."""
    if a.base != "staging":
        page.context.route(OUTSIDE, lambda route: route.abort())
    if server is not None:
        login(page, server.base_url, *server.login)
        page.goto(real_url(a.url or DATA_START.get(a.data, "/"), server.base_url))
    elif a.base == "staging":
        base, user, pw = (os.environ.get(k, "") for k in STAGING_ENV)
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


# ---------------- 카드 ----------------
def _cover_row(task: str, cover: int) -> tuple[Any, dict]:
    import task_card_state_items as tci
    import task_card_state_load as tcl

    data = tcl.load_card(task, REPO)
    for it in tci.build_items(data):
        if it["no"] == cover and it["kind"] == "cover":
            return data, it["row"]
    raise LookupError(f"카드 {task} 에 시안 칸 {cover} 이 없습니다")


def anchor_check(row: dict) -> tuple[str | None, bool]:
    """시안 지문이 카드와 다르면 닻으로 줄 범위를 다시 찾는다. (알림 글, 닻을 찾았나)."""
    path = Path(str(row.get("mockup") or ""))
    path = path if path.is_absolute() else REPO / path
    if not row.get("sha") or mx.file_sha256(path) == row.get("sha"):
        return None, True
    anchor = str(row.get("anchor") or "")
    needle = anchor
    if anchor.startswith("#"):
        needle = f'id="{anchor[1:]}"'
    elif anchor.startswith("."):
        needle = anchor[1:]
    lines = path.read_text(encoding="utf-8").split("\n")
    hits = [i for i, s in enumerate(lines, 1) if needle and needle in s]
    if not hits:
        return f"시안이 바뀌었는데 닻 '{anchor}' 을 못 찾음", False
    old = str(row.get("lines") or "")
    span = [int(n) for n in re.findall(r"\d+", old)[:2]] or [hits[0]]
    width = span[-1] - span[0]
    return f"시안이 바뀜: 옛 줄 L{old} → 새 줄 L{hits[0]}-{hits[0] + width}", True


def screen_shas(data: Any) -> dict[str, str]:
    """카드가 고친 화면 파일(templates/ · static/)마다 지금 파일 지문.

    파일은 장부 줄에 적힌 `root`(고친 작업 폴더)에서 찾는다. 카드를 읽는 폴더와 고친 폴더가 달라도
    장부의 마지막 지문과 같은 파일을 재야 "다시 확인" 이 헛되이 나오지 않는다.
    """
    import task_card_state_load as tcl

    roots: dict[str, Path] = {}
    for row in data.edits:
        rel = tcl.rel_path(row)
        if rel and row.get("sha"):
            roots[rel] = Path(str(row.get("root") or data.repo_root))
    out = {}
    for rel, root in roots.items():
        p = root / rel
        if tcl.is_screen(rel) and p.exists():
            out[rel] = mx.file_sha256(p)
    return out


def fill_from_cover(a: argparse.Namespace, row: dict) -> None:
    """`--task --cover` 면 비어 있는 값은 시안 칸에서 채운다."""
    a.mockup = a.mockup or str(row.get("mockup") or "")
    a.mock_state = a.mock_state or str(row.get("state") or "")
    a.viewport = a.viewport or str(row.get("viewport") or "pc")
    a.data = a.data or (str(row.get("data")) if row.get("data") else None)
    if a.mockup and not Path(a.mockup).is_absolute():
        a.mockup = str(REPO / a.mockup)


def _out_dir(a: argparse.Namespace, data: Any) -> Path:
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    if data is not None:
        return Path(data.card_dir) / "compare" / f"{stamp}-{a.cover}"
    return Path(a.out or tempfile.mkdtemp(prefix="mockup_compare_"))


def _note_ledger(data: Any, a: argparse.Namespace, report: Path, code: int) -> None:
    import order_ledger as ol

    rel = report.relative_to(data.card_dir).as_posix()
    ol.append(Path(data.card_dir) / "events.jsonl", "compare", BY, report=rel,
              sha=mx.file_sha256(report), cover=a.cover, code=code)


def compare(a: argparse.Namespace) -> tuple[int, Path]:
    """한 번 견주기. (끝 코드, report.json 경로)."""
    data, notes = None, []
    if a.task:
        data, row = _cover_row(a.task, a.cover)
        fill_from_cover(a, row)
        msg, ok = anchor_check(row)
        if msg:
            notes.append(msg)
        if not ok:
            raise LookupError(msg)
    if not a.mockup:
        raise LookupError("--mockup 이 없습니다")
    a.viewport = a.viewport or "pc"
    out = _out_dir(a, data)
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
    report = write_report(a, out, code, rows, notes, mock, real, screen_shas(data) if data else {})
    if data is not None:
        _note_ledger(data, a, report, code)
    return code, report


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
    for name in ("--mockup", "--mock-state", "--url", "--state", "--scope", "--task", "--data", "--tree", "--out"):
        ap.add_argument(name, default=None if name not in ("--mock-state", "--state") else "")
    ap.add_argument("--viewport", default=None, choices=sorted(mx.VIEWPORTS))
    ap.add_argument("--cover", type=int, default=0)
    ap.add_argument("--base", default="local", choices=("local", "staging"))
    ap.add_argument("--coverage", action="store_true")
    ap.add_argument("--words-only", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.coverage:
            if not a.task:
                raise LookupError("--coverage 에는 --task 가 있어야 합니다")
            return coverage(a.task)[0]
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
