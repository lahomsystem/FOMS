"""로그인 없이 열리는 화면과, 그 화면이 불러오는 파일이 모두 제대로 나오는지 확인한다."""

from __future__ import annotations

import html
import re
from collections import Counter
from urllib.parse import urljoin, urlsplit

from tools.ops.release_common import SITES, Answer, fetch

PAGES = ("/login", "/")
#: 서버가 두 대일 때 12번을 호출하면 한 대에만 닿을 확률은 2천분의 1쯤이다.
CALLS_PER_FILE = 12

_LINK = re.compile(r'(?:src|href)="([^"]+)"')
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_LINK = re.compile(r"""(?:@import\s+|url\(\s*)["']?(?!url\()([^"')\s;]+)""")


def check_pages(target: str) -> bool:
    """화면을 열고, 그 화면이 불러오는 파일을 한 번씩 호출한다. 모두 제대로 나오면 참."""
    site, files, opened = SITES[target], set(), True
    print(f"화면과 파일 ({site})")
    for page in PAGES:
        answer = fetch(site + page)
        found = _files_in_page(site, page, answer.body.decode("utf-8", errors="replace"))
        print(f"  {page} {answer.status} · 불러오는 파일 {len(found)}개")
        files |= found
        opened = opened and answer.status == 200 and bool(found)
    called, broken = _call_files(site, files)
    print(f"  파일 {called}개 확인 · 나쁨 {len(broken)}개")
    for line in broken:
        print(f"    {line}")
    return opened and not broken


def check_files_on_every_server(target: str, paths: list[str]) -> bool:
    """같은 파일을 여러 번 호출해 어느 서버에서나 나오는지 확인한다.

    새 파일이 옛 서버에서 404 로 나오면 그 응답이 기기에 하루 동안 저장돼, 화면이 깨진 채로 남을 수 있다.
    """
    every = True
    print(f"어느 서버에서나 나오는지 (파일마다 {CALLS_PER_FILE}번 호출)")
    for path in paths:
        got = Counter(fetch(SITES[target] + path).status for _ in range(CALLS_PER_FILE))
        print(f"  {path}  " + " · ".join(f"{status} {times}번" for status, times in got.items()))
        every = every and set(got) == {200}
    return every


def _files_in_page(site: str, page: str, text: str) -> set[str]:
    """화면이 불러오는 파일 가운데 우리 서버의 것. 다른 화면으로 가는 링크는 확장자가 없어 빠진다."""
    links = (urljoin(site + page, html.unescape(link)) for link in _LINK.findall(text))
    return {link for link in links if link.startswith(site + "/") and re.search(r"\.\w+$", urlsplit(link).path)}


def _call_files(site: str, files: set[str]) -> tuple[int, list[str]]:
    """파일을 한 번씩 호출한다. 스타일 파일이 다시 불러오는 파일도 따라간다. (호출한 수, 나쁜 것)을 돌려준다."""
    waiting, called, broken = sorted(files), set(), []
    while waiting:
        url = waiting.pop()
        if url in called:
            continue
        called.add(url)
        answer = fetch(url)
        if _is_broken(answer):
            broken.append(f"{answer.status} {answer.kind or '-'} {len(answer.body)}바이트 {url}")
        if urlsplit(url).path.endswith(".css"):
            css = _CSS_COMMENT.sub("", answer.body.decode("utf-8", errors="replace"))
            links = (urljoin(url, link) for link in _CSS_LINK.findall(css))
            waiting += [link for link in links if link.startswith(site + "/")]
    return len(called), broken


def _is_broken(answer: Answer) -> bool:
    """200 이어도 비어 있거나, 파일 대신 로그인 화면 같은 HTML 이 왔으면 제대로 나온 것이 아니다."""
    return answer.status != 200 or not answer.body or answer.kind.startswith("text/html")
