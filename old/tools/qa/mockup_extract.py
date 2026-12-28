"""시안 비교 도구 — 뽑기(U4). 시안 HTML(또는 실제 화면)을 Playwright 로 띄워 상태까지 가고,
보이는 맨 끝 글자 덩어리와 모양 · 자리 · 시안 줄 번호를 뽑는다. 견주기는 mockup_diff.py(U3)의 몫이다.

뽑은 결과(dict, JSON 으로 그대로 저장 가능)::

    {
      "schema": "mockup-extract/1",
      "source": "<시안 경로 또는 실제 주소>", "source_sha256": "<시안 파일 지문, 실제 화면이면 null>",
      "viewport": {"name": "pc", "width": 2390, "height": 1142, "device_scale_factor": 1, "has_touch": false, "mobile_ua": false},
      "scope": "<선택자>", "state": {"steps": [...], "reached": true, "missing": null, "answer": null},
      "rows": <표 줄 수>, "empty": <빈 화면 글이 보이는가>,
      "items": [   # 읽는 순서(위에서 아래, 같은 줄이면 왼쪽부터). 모양은 mockup_diff.py 가 받는 항목과 같다
        {"order": 0, "kind": "tab|button|th|heading|label|placeholder|text", "text": "...",
         "x": .., "y": .., "w": .., "h": ..,                       # 화면 기준 px
         "fontSize": "15px", "fontWeight": "700", "color": "rgb(..)", "bg": "..", "effBg": "..", "radius": "8px",
         "group": "div#addModal",                                   # 같은 무리 이름(가장 가까운 창 · 표 · 영역)
         "srcLine": 424 | null,                                     # 정확한 시안 줄(정적 태그 · data-mock-line)
         "lineLabel": "L424" | "~L901" | "어림 불가"}                # 사람이 읽는 줄 이름(추정은 ~L)
      ]
    }

시안 줄 번호: 정적 태그는 정확한 줄(`L424`), 스크립트가 만든 글자는 스크립트 안에서 그 글자가 딱 한 줄에만
나올 때 추정 줄(`~L901`), 못 좁히면 "어림 불가". 요소에 `data-mock-line` 이 있으면 그 값을 정확한 줄로 쓴다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.cdn_shelf import serve_from_shelf  # noqa: E402

# 화면 크기(설계서 §6.2 P6). 기기 정보까지 함께 맞춘다 — 폰 크기만 맞추면 모바일 틀이 아니다.
VIEWPORTS: dict[str, dict[str, Any]] = {
    "pc": {"width": 2390, "height": 1142, "device_scale_factor": 1, "has_touch": False, "mobile_ua": False},
    "tablet": {"width": 1280, "height": 771, "device_scale_factor": 2, "has_touch": True, "mobile_ua": True},
    "tablet-portrait": {"width": 800, "height": 1251, "device_scale_factor": 2, "has_touch": True, "mobile_ua": True},
    "phone": {"width": 390, "height": 844, "device_scale_factor": 3, "has_touch": True, "mobile_ua": True},
}
_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
SETTLE_MS = 300
NO_LINE = "어림 불가"
MISSING = "없음"

EXTRACT_JS = r"""
(scopeSel) => {
  const root = scopeSel ? document.querySelector(scopeSel) : document.body;
  if (!root) return {error: 'scope not found: ' + scopeSel, items: []};
  const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION', 'TEMPLATE', 'TITLE', 'HEAD']);
  const kindOf = el => {
    if (el.matches('[role=tab]')) return 'tab';
    if (el.matches('button, [role=button], summary, input[type=button], input[type=submit]')) return 'button';
    if (el.matches('th')) return 'th';
    if (el.matches('h1,h2,h3,h4,h5,h6')) return 'heading';
    if (el.matches('label, .lb')) return 'label';
    return 'text';
  };
  const effBg = el => { const stack = [];
    for (let e = el; e; e = e.parentElement) { const m = (getComputedStyle(e).backgroundColor.match(/[\d.]+/g) || []).map(Number);
      const a = m.length > 3 ? m[3] : 1; if (a > 0) { stack.push([m[0], m[1], m[2], a]); if (a >= 1) break; } }
    let c = [255, 255, 255];
    for (let i = stack.length - 1; i >= 0; i--) { const [r, g, b, a] = stack[i]; c = [r * a + c[0] * (1 - a), g * a + c[1] * (1 - a), b * a + c[2] * (1 - a)]; }
    return 'rgb(' + c.map(Math.round).join(', ') + ')'; };
  const GROUP = '[role=dialog], table, form, nav, header, footer, aside, section, ul, ol, .modal, .card';
  const groupOf = el => { const g = el.closest(GROUP) || root; return g.tagName.toLowerCase() + (g.id ? '#' + g.id : ''); };
  const hidden = el => el.checkVisibility ? !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) : false;
  const items = [];
  const push = (el, text) => {
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) return null;
    const cs = getComputedStyle(el);
    const ml = el.getAttribute('data-mock-line') || el.getAttribute('data-src-line');
    items.push({kind: kindOf(el), text, x: r.left, y: r.top, w: r.width, h: r.height,
      fontSize: cs.fontSize, fontWeight: cs.fontWeight, color: cs.color, bg: cs.backgroundColor,
      effBg: effBg(el), radius: cs.borderTopLeftRadius, group: groupOf(el),
      srcLine: ml ? parseInt(ml.replace(/^L/, ''), 10) : null});
    return items[items.length - 1];
  };
  const all = [root, ...root.querySelectorAll('*')];
  for (const el of all) {
    if (SKIP.has(el.tagName) || el.closest('option, script, style')) continue;
    if (hidden(el)) continue;
    let own = '';
    for (const n of el.childNodes) if (n.nodeType === 3) own += ' ' + n.nodeValue;
    own = own.replace(/\s+/g, ' ').trim();
    if (el.matches('input, textarea') && el.placeholder) { const p = el.placeholder.trim(); if (p) { const it = push(el, p); if (it) it.kind = 'placeholder'; } continue; }
    if (el.matches('input[type=button], input[type=submit]') && el.value) own = el.value.trim();
    if (!own && el.matches('button, [role=button]') && !el.querySelector('*')) own = (el.getAttribute('aria-label') || '').trim();
    if (own) push(el, own);
  }
  items.sort((a, b) => Math.abs(a.y - b.y) < 4 ? a.x - b.x : a.y - b.y);
  const rows = root.querySelectorAll('tbody tr').length;
  return {items, rows, empty: /자료가 없|내역이 없|없습니다/.test((root.innerText || '').slice(0, 2000))};
}
"""


class _TagLines(HTMLParser):
    """시작 태그마다 (줄, 칸, 태그 이름)을 모은다. <script> 안의 글은 태그로 읽지 않는다."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.tags: list[tuple[int, int, str]] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self.tags.append((*self.getpos(), tag))


def file_sha256(path: Path) -> str:
    """시안 파일의 sha256 을 돌려준다."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def annotate_mockup(src: Path, dst: Path) -> list[str]:
    """시안 사본에 정적 태그마다 `data-src-line` 을 달고 `<base>` 로 상대 경로를 살린다. 원본 줄 목록을 돌려준다."""
    text = src.read_text(encoding="utf-8")
    lines = text.split("\n")
    parser = _TagLines()
    parser.feed(text)
    for ln, col, tag in sorted(parser.tags, reverse=True):
        s = lines[ln - 1]
        at = col + 1 + len(tag)
        if s[col:at].lower() != "<" + tag:
            continue
        lines[ln - 1] = s[:at] + f' data-src-line="{ln}"' + s[at:]
    out = re.sub(r"<head(?=[\s>])[^>]*>", lambda m: m.group(0) + f'<base href="{src.parent.as_uri()}/">',
                 "\n".join(lines), count=1)
    dst.write_text(out, encoding="utf-8")
    return text.split("\n")


def _script_lines(src_lines: list[str]) -> list[tuple[int, str]]:
    """<script> 안쪽 줄만 (줄 번호, 내용)으로 모은다."""
    out: list[tuple[int, str]] = []
    inside = False
    for i, s in enumerate(src_lines, 1):
        low = s.lower()
        if not inside and "<script" in low and "src=" not in low.split(">")[0]:
            inside = True
        if inside:
            out.append((i, s))
        if inside and "</script>" in low:
            inside = False
    return out


def guess_line(src_lines: list[str], text: str) -> str:
    """스크립트가 만든 글자의 줄: 스크립트 안에서 그 글자가 한 줄에만 나오면 `~L줄`, 아니면 '어림 불가'."""
    if not text:
        return NO_LINE
    hits = [i for i, s in _script_lines(src_lines) if text in s]
    return f"~L{hits[0]}" if len(hits) == 1 else NO_LINE


def fill_lines(items: list[dict], src_lines: list[str]) -> None:
    """읽는 순서(order)와 줄 이름(lineLabel)을 채운다. 정확한 줄은 srcLine(숫자), 추정은 lineLabel 의 `~L줄` 로만 둔다."""
    for n, it in enumerate(items):
        it["order"] = n
        it["lineLabel"] = f"L{it['srcLine']}" if it.get("srcLine") else guess_line(src_lines, it["text"])


def make_context(pw: Any, viewport: str = "pc") -> Any:
    """화면 크기 이름에 맞는 브라우저 문맥(배율 · 터치 · 모바일 UA 포함, 서비스 워커 막음)을 만든다."""
    if viewport not in VIEWPORTS:
        raise ValueError(f"viewport 는 {sorted(VIEWPORTS)} 중 하나여야 합니다: {viewport}")
    v = VIEWPORTS[viewport]
    browser = pw.chromium.launch()
    kwargs: dict[str, Any] = dict(
        viewport={"width": v["width"], "height": v["height"]}, device_scale_factor=v["device_scale_factor"],
        has_touch=v["has_touch"], is_mobile=v["mobile_ua"] and viewport == "phone",
        service_workers="block", locale="ko-KR")
    if v["mobile_ua"]:
        kwargs["user_agent"] = _MOBILE_UA
    context = browser.new_context(**kwargs)
    serve_from_shelf(context)
    return context


def press_step(page: Any, label: str) -> bool:
    """단계 하나(탭 · 단추 · 글자)를 누른다. 보이는 짝이 없으면 False(누르지 않음)."""
    for role in ("tab", "button", "link"):
        loc = page.get_by_role(role, name=label, exact=True).locator("visible=true")
        if loc.count():
            loc.first.click()
            page.wait_for_timeout(SETTLE_MS)
            return True
    loc = page.get_by_text(label, exact=True).locator("visible=true")
    if loc.count():
        loc.first.click()
        page.wait_for_timeout(SETTLE_MS)
        return True
    return False


def reach_state(page: Any, steps: list[str]) -> dict[str, Any]:
    """`탭 > 줄 > 단추` 단계를 차례로 누른다. 못 누르면 거기서 멈추고 '없음'을 답으로 남긴다."""
    state: dict[str, Any] = {"steps": list(steps), "reached": True, "missing": None, "answer": None}
    for label in steps:
        if not press_step(page, label):
            state.update(reached=False, missing=label, answer=MISSING)
            break
    return state


def extract_from_page(page: Any, scope: str | None = None, src_lines: list[str] | None = None) -> dict[str, Any]:
    """이미 열린 화면에서 글자 덩어리를 뽑는다(실제 화면에도 쓴다). `src_lines` 가 있으면 시안 줄 번호를 채운다."""
    data = page.evaluate(EXTRACT_JS, scope)
    if data.get("error"):
        raise LookupError(data["error"])
    items = data["items"]
    if src_lines is not None:
        fill_lines(items, src_lines)
    else:
        for n, it in enumerate(items):
            it["order"] = n
            it["lineLabel"] = f"L{it['srcLine']}" if it.get("srcLine") else NO_LINE
    return {"items": items, "rows": data["rows"], "empty": data["empty"]}


def parse_state(text: str | None) -> list[str]:
    """`"탭 > 줄 > 단추"` 를 단계 목록으로 쪼갠다."""
    return [s.strip() for s in (text or "").split(">") if s.strip()]


def extract_mockup(mockup: str | Path, steps: list[str] | None = None, viewport: str = "pc",
                   scope: str | None = None, screenshot: str | Path | None = None) -> dict[str, Any]:
    """시안 HTML 을 띄워 상태까지 가고 글자 덩어리를 뽑는다. 상태에 못 닿으면 `state.answer == "없음"`."""
    from playwright.sync_api import sync_playwright

    src = Path(mockup).resolve()
    with tempfile.TemporaryDirectory(prefix="mockup_extract_") as tmp:
        annotated = Path(tmp) / "annotated.html"
        src_lines = annotate_mockup(src, annotated)
        with sync_playwright() as pw:
            ctx = make_context(pw, viewport)
            try:
                page = ctx.new_page()
                page.goto(annotated.as_uri())
                page.wait_for_timeout(SETTLE_MS)
                state = reach_state(page, steps or [])
                got = extract_from_page(page, scope, src_lines)
                if screenshot:
                    page.screenshot(path=str(screenshot))
            finally:
                ctx.browser.close()
    return {"schema": "mockup-extract/1", "source": str(src), "source_sha256": file_sha256(src),
            "viewport": {"name": viewport, **VIEWPORTS[viewport]}, "scope": scope, "state": state, **got}


def find_button(result: dict[str, Any], text: str) -> str:
    """단추 `text` 의 시안 줄(`L424` 등)을 돌려준다. 단추가 없거나 그 상태에 못 닿았으면 '없음'."""
    if not result["state"]["reached"]:
        return MISSING
    for it in result["items"]:
        if it["kind"] == "button" and it["text"] == text:
            return it["lineLabel"]
    return MISSING


def main(argv: list[str] | None = None) -> int:
    """명령줄: 뽑은 결과를 JSON 으로 쓴다. 끝 코드 0 뽑음 · 1 상태에 못 닿음 · 2 도구 오류."""
    ap = argparse.ArgumentParser(description="시안 HTML 에서 글자 덩어리 · 모양 · 자리 · 시안 줄 뽑기")
    ap.add_argument("--mockup", required=True)
    ap.add_argument("--mock-state", default="")
    ap.add_argument("--viewport", default="pc", choices=sorted(VIEWPORTS))
    ap.add_argument("--scope", default=None)
    ap.add_argument("--out", default=None, help="JSON 을 쓸 파일(없으면 화면에 낸다)")
    a = ap.parse_args(argv)
    try:
        res = extract_mockup(a.mockup, parse_state(a.mock_state), a.viewport, a.scope)
    except (OSError, LookupError, ValueError) as exc:
        print(f"도구 오류: {exc}", file=sys.stderr)
        return 2
    body = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(body, encoding="utf-8")
    else:
        print(body)
    return 0 if res["state"]["reached"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
