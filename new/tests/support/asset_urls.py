"""화면 파일 주소(``asset_url``)를 확인하는 시험이 함께 쓰는 도우미.

템플릿은 css · js 를 ``{{ asset_url('js/….js') }}`` 로 부르고, 서버가 파일 내용에서 버전을 만들어
``/static/js/….js?v=<sha256 앞 12자리>`` 로 내보낸다(설계서
``docs/specs/2026-12-23-asset-url-auto_SPEC.md``). 그래서 시험에는 날짜 번호를 적지 않는다.

- 템플릿 원문을 볼 때: ``asset_url_call`` (한 번 부르는 글자) · ``asset_calls`` (부르는 차례)
- 그려진 HTML 을 볼 때: ``hashed_asset_ref`` (파일 내용에서 나온 주소)
- 화면을 옮길 때 진입 JS 가 차례대로 싣는 목록: ``entry_chain``
- 여러 CSS 를 묶어 부르는 조각: ``css_bundle`` · ``css_bundle_text``

기대값은 **구현(foms/services/asset_urls.py)을 거치지 않고** hashlib 로 여기서 직접 계산한다 —
구현이 틀리면 시험이 따라 틀리는 순환을 막는다.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
STATIC_ROOT = REPO_ROOT / "static"
TEMPLATE_ROOT = REPO_ROOT / "templates"

#: 2026-09-29 에 가장 먼저 asset_url 로 바꾼 파일.
ASSET_URL_PILOT_TEMPLATE = "templates/orders/partials/erp_order_js.html"

#: 계획서가 고정한 버전 길이(sha256 16진 앞 12자리).
ASSET_HASH_LENGTH = 12

#: 진입 JS 가 싣는 파일 목록 · CSS 묶음 조각이 있는 자리(목록의 정본).
JS_CHAIN_DIR = TEMPLATE_ROOT / "partials" / "shared" / "js_chains"
CSS_BUNDLE_DIR = TEMPLATE_ROOT / "partials" / "shared" / "css_bundles"

#: 회사 값에 적힌 브랜드 로고. 이름이 변수로 적혀 템플릿이 ``asset_url`` 로 부른다.
BRAND_LOGOS = ("images/lahom-logo.png", "images/haud-logo.png")

_JINJA_COMMENT_RE = re.compile(r"\{#.*?#\}", re.S)
_ASSET_CALL_RE = re.compile(r"asset_url\(\s*['\"]([^'\"]+)['\"]\s*\)")

#: 새 코드와 옛 코드의 파일을 가르는 줄: {% if area_is_new('이름') %}새것{% else %}옛것{% endif %}
_AREA_IF_RE = re.compile(r"\{%-?\s*if area_is_new\(['\"](\w+)['\"]\)\s*-?%\}")
_IF_TAG_RE = re.compile(r"\{%-?\s*(if|for|else|endif|endfor)\b.*?%\}", re.S)


def _close_branch(source: str, start: int) -> tuple[re.Match[str] | None, re.Match[str] | None]:
    """start 바로 앞에서 연 갈림 줄의 else 와 endif. 안에 든 다른 if 는 건너뛴다."""
    depth, middle = 0, None
    for tag in _IF_TAG_RE.finditer(source, start):
        word = tag.group(1)
        if word in ("if", "for"):
            depth += 1
        elif depth == 0 and word == "else":
            middle = tag
        elif word in ("endif", "endfor"):
            if depth == 0:
                return middle, tag
            depth -= 1
    return None, None


def in_use(source: str) -> str:
    """템플릿 원문에서 설명을 지우고, 갈림 줄은 지금 스위치대로 화면에 나갈 쪽만 남긴 글.

    파일을 통째로 감싼 갈림 줄처럼 갈림 줄 안에 다른 if 가 들어 있어도 제 짝을 찾는다.
    """
    text = strip_jinja_comments(source)
    switched_on = os.environ.get("FOMS_NEW_AREAS", "").split(",")
    start = 0
    while opened := _AREA_IF_RE.search(text, start):
        middle, end = _close_branch(text, opened.end())
        if end is None:
            start = opened.end()
            continue
        new = text[opened.end():(middle or end).start()]
        old = text[middle.end():end.start()] if middle else ""
        text = text[:opened.start()] + (new if opened.group(1) in switched_on else old) + text[end.end():]
        start = opened.start()
    return text


def expected_asset_version(rel_path: str) -> str:
    """static 기준 상대 경로 파일의 sha256 16진 앞 12자리."""
    data = (STATIC_ROOT / rel_path).read_bytes()
    return hashlib.sha256(data).hexdigest()[:ASSET_HASH_LENGTH]


def hashed_asset_ref(rel_path: str) -> str:
    """렌더된 HTML 에 나와야 하는 ``<rel_path>?v=<내용 해시>`` 조각."""
    return f"{rel_path}?v={expected_asset_version(rel_path)}"


def with_logo_hashes(html: str) -> str:
    """옛 화면의 로고 주소에 내용 번호를 붙인다. 새 화면은 로고를 ``asset_url`` 로 부른다."""
    for logo in BRAND_LOGOS:
        html = html.replace(f'/static/{logo}"', f'/static/{hashed_asset_ref(logo)}"')
    return html


def asset_url_call(rel_path: str) -> str:
    """템플릿 원문에 있어야 하는 ``{{ asset_url('<rel_path>') }}`` 호출 글자."""
    return "{{ asset_url('%s') }}" % rel_path


def strip_jinja_comments(source: str) -> str:
    """``{# … #}`` 설명을 지운 템플릿 원문(설명 속 파일 이름을 부른 것으로 세지 않게)."""
    return _JINJA_COMMENT_RE.sub("", source)


def asset_calls(source: str) -> list[str]:
    """템플릿 원문이 ``asset_url`` 로 부르는 파일 경로를 적힌 차례대로 돌려준다."""
    return _ASSET_CALL_RE.findall(strip_jinja_comments(source))


def entry_chain(name: str) -> list[str]:
    """진입 JS 하나가 차례대로 싣는 파일 경로.

    ``name`` 은 진입 JS 이름이다: ``"erp-dashboard-entry"`` · ``"measurement-entry"`` ·
    ``"shipment-entry"``. 목록이 비어 있으면 시험이 아무것도 안 보고 통과하게 되므로 바로 멈춘다.
    """
    return _calls_in(JS_CHAIN_DIR / f"{name}.html")


def css_bundle(name: str) -> list[str]:
    """CSS 묶음 조각 하나가 차례대로 부르는 파일 경로(위에서 아래가 곧 CSS 우선순위다)."""
    return _calls_in(CSS_BUNDLE_DIR / f"{name}.html")


def css_bundle_text(name: str) -> str:
    """CSS 묶음이 부르는 파일들의 내용을 부르는 차례대로 이어 붙인 글."""
    return "\n".join((STATIC_ROOT / rel).read_text(encoding="utf-8") for rel in css_bundle(name))


def _calls_in(path: Path) -> list[str]:
    calls = asset_calls(in_use(path.read_text(encoding="utf-8")))
    assert calls, f"{path.relative_to(REPO_ROOT).as_posix()}: asset_url 로 부르는 파일이 하나도 없다"
    return calls
