"""정적 자원 캐시 헤더 가드 (성능 회귀 방지).

배경: 서비스워커 + WhiteNoise가 css/js를 모두 no-cache로 두면 브라우저가 매
네비게이션마다 ~수십 개 css/js를 재검증(304)한다 → 적은 web 워커(운영 2 vCPU)에서
정적 요청 폭주 → 탭전환 지연(운영 실측 2~5초 들쭉날쭉).

수정: `_versioned_static_cache_middleware`가 ?v= 값이 파일 내용 지문과 같은 css/js에 한해
하루 max-age를 부여(내용이 바뀌면 주소가 바뀌므로 안전). 지문이 다른 ?v= · 미버전 ·
sw.js · manifest는 no-cache 유지(신선도/SW 컨트롤러 보호).

이 테스트는 그 동작을 고정해 회귀를 막는다. 정책: docs/guides/PERFORMANCE_GUARDRAILS.md
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import pytest
from flask import Flask, render_template

from foms.platform.app_factory import _is_current_static_version
from foms.services import asset_urls
from tests.support.asset_urls import expected_asset_version
from tests.support.frame_paths import with_old_tags

ROOT = Path(__file__).resolve().parents[2]
LAYOUT_HEAD = ROOT / "templates" / "partials" / "shared" / "layout_head.html"
A2HS_JS = ROOT / "static" / "js" / "foms" / "a2hs-prompt.js"
LAYOUT_SCRIPTS = ROOT / "templates" / "partials" / "shared" / "layout_scripts.html"
FOMS_P2_BUNDLE = ROOT / "templates" / "partials" / "shared" / "foms_p2_surface_bundle.html"


def _cc(client, path: str) -> tuple[int, str]:
    resp = client.get(path)
    return resp.status_code, (resp.headers.get("Cache-Control") or "")


_CSS = "css/foundation/erp-pro.css"
_JS = "js/orders/erp-order-shared.js"
_ONE_DAY = "public, max-age=86400"


@pytest.mark.parametrize("rel_path", [_CSS, _JS])
def test_current_content_version_gets_one_day(client, rel_path: str) -> None:
    """``?v=`` 가 파일 내용 지문이면 하루 캐시(GET · HEAD · 304 모두)."""
    url = f"/static/{rel_path}?v={expected_asset_version(rel_path)}"
    first = client.get(url)
    assert first.status_code == 200 and first.headers.get("Cache-Control") == _ONE_DAY
    head = client.head(url)
    assert head.status_code == 200 and head.headers.get("Cache-Control") == _ONE_DAY
    again = client.get(url, headers={"If-None-Match": first.headers["ETag"]})
    assert again.status_code == 304 and again.headers.get("Cache-Control") == _ONE_DAY
    encoded = client.get(url.replace("/", "%2F").replace("%2Fstatic%2F", "/static/"))
    assert encoded.status_code == 200 and encoded.headers.get("Cache-Control") == _ONE_DAY


@pytest.mark.parametrize("query", [
    "v=test", "v=" + "2026" + "1223" + "a", "v=", "rev={good}", "v={good}&v=other", "v=other&v={good}", "v={good}&v={good}",
])
def test_other_version_values_must_revalidate(client, query: str) -> None:
    """지문과 다른 값(손 번호 · 빈 값 · 여러 값)은 버전 없는 파일과 똑같이 매번 확인."""
    resp = client.get(f"/static/{_CSS}?" + query.format(good=expected_asset_version(_CSS)))
    assert resp.status_code == 200
    assert resp.headers.get("Cache-Control") == "no-cache"


def test_missing_and_odd_paths_get_no_day_cache_and_are_not_remembered(client) -> None:
    """없는 파일 · 곧지 않은 경로는 하루 캐시도 없고 지문 기억에도 남지 않는다."""
    good = expected_asset_version(_CSS)
    asset_urls.clear_asset_url_cache()
    for path in ("css/nope.css", "css//foundation/erp-pro.css", "css/./foundation/erp-pro.css",
                 "../app.js", "css/%2e%2e/%2e%2e/app.js"):
        resp = client.get(f"/static/{path}?v={good}")
        assert "max-age=86400" not in (resp.headers.get("Cache-Control") or ""), path
    assert not asset_urls._VERSION_CACHE


def test_version_check_never_reads_outside_static(tmp_path) -> None:
    """지문이 맞는 값을 붙여도 static 밖 파일은 견주지 않는다(음성 대조: 안의 파일은 참)."""
    static_dir = tmp_path / "static"
    static_dir.mkdir()
    (static_dir / "in.js").write_bytes(b"in")
    (tmp_path / "out.js").write_bytes(b"out")
    app = Flask(__name__, static_folder=str(static_dir))
    inside, outside = (asset_urls.content_hash(str(p)) for p in (static_dir / "in.js", tmp_path / "out.js"))
    assert _is_current_static_version(app, "/static/in.js", f"v={inside}")
    for path in ("/static/../out.js", "/static/..\\out.js", "/static/" + str(tmp_path / "out.js"),
                 "/static//" + (tmp_path / "out.js").as_posix(), "/static/in\x00.js"):
        assert not _is_current_static_version(app, path, f"v={outside}"), path


def test_hash_error_keeps_the_response(client, monkeypatch) -> None:
    """지문 셈이 오류를 내도 파일은 나가고 하루 캐시만 빠진다."""
    def broken(*_args, **_kwargs):
        raise OSError("읽기 실패")

    monkeypatch.setattr("foms.platform.app_factory.static_file_version", broken)
    resp = client.get(f"/static/{_CSS}?v={expected_asset_version(_CSS)}")
    assert resp.status_code == 200 and resp.data
    assert resp.headers.get("Cache-Control") == "no-cache"


def test_unversioned_css_stays_no_cache(client) -> None:
    """버전 없이 부른 css 는 no-cache 유지 — 배포 신선도 보호."""
    _, cc = _cc(client, "/static/css/foundation/erp-pro.css")
    assert cc == "no-cache", f"unversioned css must revalidate, got {cc!r}"


def test_service_worker_stays_no_cache(client) -> None:
    """sw.js 컨트롤러는 항상 재검증(no-cache) — 캐시되면 SW 업데이트가 막힌다."""
    status, cc = _cc(client, "/static/sw.js")
    assert status == 200
    assert "no-cache" in cc, f"sw.js must be no-cache, got {cc!r}"


def test_layout_head_has_cdn_preconnect() -> None:
    """CDN 3 origin preconnect로 콜드 TLS 왕복 선점(첫 로딩 지연 축소, Wave 4-B)."""
    head = LAYOUT_HEAD.read_text(encoding="utf-8")
    for origin in (
        "https://cdn.jsdelivr.net",
        "https://cdnjs.cloudflare.com",
        "https://cdn.socket.io",
    ):
        assert re.search(
            r"""<link\b[^>]*\brel\s*=\s*["']preconnect["'][^>]*\bhref\s*=\s*["']"""
            + re.escape(origin)
            + r"""["']""",
            head,
            re.I,
        ), f"preconnect link 누락: {origin}"


def test_service_worker_registration_is_global_not_shell_gated() -> None:
    """SW 등록은 전 페이지(데스크톱 포함) — mobile-shell DOM 게이트 제거 정책 고정(Wave 4-B).

    데스크톱 full page load에서도 sw.js staticCacheFirst의 css/js 재검증 흡수를 받으려면
    등록 함수가 [data-erp-mobile-shell] 존재 여부로 조기 return하면 안 되고, 스크립트가
    전역(layout_scripts.html)에서 로드돼야 한다. A2HS 설치 배너 노출은 maybePrompt 내부의
    shell 게이트로 모바일 한정 유지(동작 무변경).
    """
    a2hs = A2HS_JS.read_text(encoding="utf-8")
    # SW 등록 SSOT(Phase 3B): a2hs 는 직접 register 대신 sync.js 의 helper 를 경유한다.
    assert "window.fomsRegisterServiceWorker" in a2hs, (
        "a2hs 가 등록 SSOT(window.fomsRegisterServiceWorker)를 경유하지 않는다."
    )
    reg_start = a2hs.index("function registerPwaServiceWorker")
    reg_end = a2hs.index("}", a2hs.index("fomsRegisterServiceWorker", reg_start))
    reg_body = a2hs[reg_start:reg_end]
    assert "data-erp-mobile-shell" not in reg_body, (
        "registerPwaServiceWorker가 여전히 mobile-shell 게이트로 막혀 있다 "
        "— 데스크톱 SW가 등록되지 않는다."
    )
    # A2HS 배너 게이트는 유지(모바일 한정 노출).
    assert 'querySelector("[data-erp-mobile-shell]")' in a2hs

    # 전역 로드: layout_scripts.html이 defer로 로드하고, 모바일 P2 번들에서는 승격 제거.
    scripts = LAYOUT_SCRIPTS.read_text(encoding="utf-8")
    assert re.search(
        r"""<script\b[^>]*a2hs-prompt\.js[^>]*\bdefer\b""", scripts, re.I | re.S
    ), "layout_scripts.html이 a2hs-prompt.js를 defer로 전역 로드하지 않는다"
    bundle = FOMS_P2_BUNDLE.read_text(encoding="utf-8")
    assert not re.search(
        r"""<script\b[^>]*a2hs-prompt\.js""", bundle, re.I | re.S
    ), "a2hs-prompt.js가 전역 승격 후에도 P2 번들에 <script>로 남아 중복 로드된다"


def test_weak_etag_revalidation_returns_304(client) -> None:
    """압축 응답의 weak ETag(``W/"x"``)를 되돌려도 304 여야 한다 (RFC 7232 weak 비교).

    2026-09-11 운영·스테이징 실측: 브라우저가 받은 ETag 를 그대로 보내면 200 + 전체 본문이
    왔고 ``W/`` 세 글자만 떼면 304 였다. 압축이 ETag 를 weak 로 만드는 것은 옳고 틀린 쪽은
    비교다 — ``If-None-Match`` 는 weak 비교라 ``W/"x"`` 가 ``"x"`` 와 일치해야 한다.
    그 결함이 살아 있으면 **캐시 만료 뒤 첫 재검증마다 전량 재다운로드**가 된다.

    측정 함정 주의: HEAD 로 ETag 를 모으면 본문이 없어 압축이 안 걸리고 strong 값이 와서
    이 결함이 안 보인다. 실제 브라우저 경로는 GET 이다.
    """
    path = "/static/js/orders/erp-order-shared.js?v=test"
    first = client.get(path)
    etag = first.headers.get("ETag")
    assert etag, "정적 응답에 ETag 가 없다"

    weak = etag if etag.startswith("W/") else 'W/' + etag
    again = client.get(path, headers={"If-None-Match": weak})

    assert again.status_code == 304, (
        f"weak ETag {weak!r} 재검증이 304 가 아니다(status={again.status_code}, "
        f"{len(again.data)}바이트) — 재검증마다 전량 재다운로드가 된다")
    assert not again.data


_STYLESHEET_HREF_RE = re.compile(
    r"""<link\b(?=[^>]*\brel=["']stylesheet["'])[^>]*\bhref=["']([^"']+)["']""", re.I
)
_ANY_IMPORT_RE = re.compile(r"""@import\s+url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)


def _stylesheet_fetches(html: str) -> list[str]:
    """렌더된 HTML 이 받는 stylesheet URL 을 받는 순서대로(같은 URL 은 한 번) 돌려준다.

    top-level <link> 를 순서대로 따라가며 로컬 /static/ CSS 의 @import 를 깊이 우선으로 편다.
    브라우저는 한 문서 안에서 **같은 URL** 은 한 번만 받지만 쿼리(`?v=`)가 다르면 다른 자원이다.
    """
    fetched: list[str] = []

    def visit(url: str) -> None:
        if url in fetched:
            return
        fetched.append(url)
        path = urlsplit(url).path
        if urlsplit(url).netloc or not path.startswith("/static/"):
            return
        css = ROOT / path.lstrip("/")
        if not css.is_file():
            return
        code = re.sub(r"/\*.*?\*/", "", css.read_text(encoding="utf-8"), flags=re.S)
        for child in _ANY_IMPORT_RE.findall(code):
            visit(urljoin(url, child))

    for href in _STYLESHEET_HREF_RE.findall(html):
        visit(href)
    return fetched


def test_foms_tokens_fetched_once_per_page(app, client) -> None:
    """foms-tokens.css 를 페이지마다 한 번만, erp-pro.css 보다 먼저 받는다(이중 다운로드 회귀 방지).

    2026-10-01 성능 원장 P2 첫 로드 ③: layout_head 의 `foms-tokens.css?v=` 링크와
    `erp-pro/01-intro-tokens.css` 의 무버전 `@import url("../foms-tokens.css")` 가 URL 이 달라
    같은 파일을 두 번 받았고, 두 번째는 HTML → erp-pro → 01-intro-tokens → foms-tokens 직렬
    사슬의 넷째 단이었다(스테이징 407→528→662→793ms). 실제 렌더 결과로 잰다:
    erp-pro 를 싣는 두 레이아웃(공용 layout_head 화면, 채널톡 오류 화면) 모두에서
    ① 어떤 로컬 CSS 파일도 서로 다른 URL 로 두 번 받지 않고 ② 토큰은 정확히 한 번
    ③ erp-pro.css 보다 먼저 받는다.
    """
    resp = client.get("/login")
    assert resp.status_code == 200, f"/login 렌더 실패: {resp.status_code}"
    pages = {"layout_head(/login)": with_old_tags(resp.get_data(as_text=True))}
    with app.test_request_context("/channel/wam/"):
        pages["channel/wam_error.html"] = render_template("channel/wam_error.html", message="x")

    for name, html in pages.items():
        fetched = _stylesheet_fetches(html)
        by_path: dict[str, list[str]] = {}
        for url in fetched:
            if url.startswith("/static/"):
                by_path.setdefault(urlsplit(url).path, []).append(url)
        dupes = {p: urls for p, urls in by_path.items() if len(urls) > 1}
        assert not dupes, f"{name}: 같은 CSS 를 다른 URL 로 두 번 받는다 — {dupes}"

        tokens = by_path.get("/static/css/foundation/foms-tokens.css", [])
        assert len(tokens) == 1, f"{name}: foms-tokens.css 를 {len(tokens)}번 받는다 — {fetched}"
        erp_pro = by_path.get("/static/css/foundation/erp-pro.css", [])
        assert erp_pro, f"{name}: erp-pro.css 를 못 찾았다 — {fetched}"
        assert fetched.index(tokens[0]) < fetched.index(erp_pro[0]), (
            f"{name}: 토큰이 erp-pro.css 보다 늦게 온다 — {fetched}"
        )
