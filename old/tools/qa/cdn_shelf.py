"""바깥 글꼴 · 부트스트랩 파일을 npm 에서 받아 두고(선반), 브라우저가 그 주소를 찾으면 대신 내준다.

    python -X utf8 tools/qa/cdn_shelf.py fill <폴더>     저장소에 적힌 바깥 주소를 모아 같은 판을 npm 에서 받아 둔다
    python -X utf8 tools/qa/cdn_shelf.py check <폴더>    CDN 이 열리는 컴퓨터에서 진짜 파일과 견준다
    export FOMS_CDN_SHELF=<폴더>                         견주기 도구가 선반에서 내준다. 값이 없으면 전처럼 CDN 에서 받는다

CDN 이 막힌 컴퓨터에서 그냥 견주면 옛 화면과 새 화면이 똑같이 꾸밈 없이 그려져서, '같음'이 나와도 실제 화면을 본 것이 아니다.
파일은 `<폴더>/<주소의 호스트>/<길>` 에 둔다. 종료 코드: 0 다 받음 · 바이트까지 같음, 1 못 받았거나 내용이 다른 파일이 있음.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[2]
ENV = "FOMS_CDN_SHELF"
#: 견주기 도구가 열어 두는 바깥 호스트(`same_styles.CDN`).
HOSTS = ("cdn.jsdelivr.net", "cdnjs.cloudflare.com", "fonts.googleapis.com", "fonts.gstatic.com")
ADDRESS = re.compile(r"(?:https:)?//(" + "|".join(map(re.escape, HOSTS)) + r")(/[^\s'\"`<>()\\?#&]+)")
#: 화면에 실리는 파일과 시안이 있는 곳. 빌드 결과(dist)와 받아 온 꾸러미는 뺀다.
PLACES = (("templates", "*.html"), ("static", "*.css"), ("static", "*.js"), ("frontend", "*.ts"), ("frontend", "*.css"),
          ("docs", "*.html"))
LEFT_OUT = {"dist", "node_modules"}
#: 구글 글꼴은 시안에만 있고 npm 에 같은 파일이 없다. 화면 파일에 생기면 모르는 주소로 잡는다.
ONLY_IN_MOCKUPS = ("fonts.googleapis.com", "fonts.gstatic.com")
#: `var DIR = '…@' + VERSION + '/dist/'` 처럼 이어 붙인 주소를 읽으려고 같은 파일의 글 상수를 채워 넣는다.
CONSTANT = re.compile(r"\b(?:var|let|const)\s+([A-Z][A-Z0-9_]*)\s*=\s*'([^'\n]*)'")
VERSION = r"(\d+\.\d+\.\d+(?:-[\w.]+)?)"
#: 주소의 길에서 꾸러미 이름 · 판 · 꾸러미 안의 길을 읽는 꼴.
NPM_PATH = re.compile(rf"/npm/((?:@[\w.-]+/)?[\w.-]+)@{VERSION}/(.*)")
GITHUB_PATH = re.compile(rf"/gh/([\w.-]+/[\w.-]+)@v{VERSION}/(.*)")
CDNJS_PATH = re.compile(rf"/ajax/libs/([\w.-]+)/{VERSION}/(.*)")
#: GitHub 저장소 · cdnjs 이름이 npm 에서는 어느 꾸러미인지. 뒤의 값은 주소의 길과 꾸러미 안의 길이 어긋나는 만큼이다.
#: GitHub 는 저장소의 어느 폴더가 꾸러미가 되는지, cdnjs 는 꾸러미의 어느 폴더를 내주는지를 적는다.
GITHUB_PACKAGES = {"orioncactus/pretendard": ("pretendard", "packages/pretendard/")}
CDNJS_PACKAGES = {"font-awesome": ("@fortawesome/fontawesome-free", ""), "html2canvas": ("html2canvas", "dist/")}
#: 저장소 맨 위의 줄인 CSS 는 꾸러미에 없고 jsDelivr 가 만들어 준다. 태그의 integrity 를 지나려면 바이트까지 같아야 해서,
#: 꾸러미의 CSS 를 똑같이 줄이고 jsDelivr 가 붙이는 앞뒤 주석까지 붙인다. 판이 바뀌면 앞뒤 주석도 새로 받아 적는다.
FONT_PLACE = (b"url(./woff2-dynamic-subset/", b"url(../../../packages/pretendard/dist/web/variable/woff2-dynamic-subset/")
REBUILT = {("1.3.9", "dist/web/variable/pretendardvariable-dynamic-subset.min.css"): (
    b"/**\n * Minified by jsDelivr using clean-css v5.3.3.\n"
    b" * Original file: /gh/orioncactus/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.css\n"
    b" *\n * Do NOT use SRI with dynamically generated files!"
    b" More information: https://www.jsdelivr.com/using-sri-with-dynamic-files\n */\n",
    b"\n/*# sourceMappingURL=/sm/49af798104dba87a942919357f383e653ce9152ba9bdc9bbfa8ba846a1b04235.map */")}
#: 폴더까지만 적힌 주소는 화면 코드가 파일 이름을 붙여 부른다. 꾸러미마다 실제로 부르는 것만 적는다.
FOLDER_FILES = {"onnxruntime-web": ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm")}
CSS_REFERENCE = re.compile(rb"url\(\s*['\"]?([^'\")]+)")
TAG = re.compile(r"<(?:link|script)\b[^>]*>")
INTEGRITY = re.compile(r"\bintegrity=\"(sha256|sha384|sha512)-([^\"\s]+)\"")
TYPES = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
         ".mjs": "application/javascript; charset=utf-8", ".wasm": "application/wasm",
         ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf"}
#: 다른 출처의 글꼴과 `crossorigin` · `integrity` 태그는 이 머리글이 없으면 브라우저가 버린다. CDN 도 같은 값을 준다.
OPEN_TO_ALL = {"access-control-allow-origin": "*", "cross-origin-resource-policy": "cross-origin", "timing-allow-origin": "*"}
FILLED = "filled.txt"

Fetch = Callable[[str, Path], Path]


class Source(NamedTuple):
    """어느 꾸러미(`이름@판`)의 어느 파일인지. `around` 가 있으면 꺼낸 CSS 를 줄여 그 앞뒤 글 사이에 넣는다."""

    spec: str
    member: str
    around: tuple[bytes, ...] = ()


def addresses(root: Path = ROOT) -> list[str]:
    """저장소의 화면 파일에 적힌 바깥 주소."""
    found = set()
    for place, shape in PLACES:
        for path in (root / place).rglob(shape):
            if LEFT_OUT.intersection(path.relative_to(root).parts):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for name, value in CONSTANT.findall(text):
                text = re.sub(rf"'\s*\+\s*{name}\s*\+\s*'", lambda _, v=value: v, text)
            found.update(f"https://{host}{way}" for host, way in ADDRESS.findall(text)
                         if place != "docs" or host not in ONLY_IN_MOCKUPS)
    return sorted(found)


def source_of(url: str) -> Source | None:
    """주소의 파일이 npm 의 어디에 있는지. 모르는 모양이면 None."""
    parts = urlsplit(url)
    if parts.netloc not in HOSTS or ".." in parts.path.split("/"):
        return None
    if parts.netloc == "cdnjs.cloudflare.com":
        found = CDNJS_PATH.fullmatch(parts.path)
        if found and found[1] in CDNJS_PACKAGES:
            package, folder = CDNJS_PACKAGES[found[1]]
            return Source(f"{package}@{found[2]}", folder + found[3])
        return None
    if found := NPM_PATH.fullmatch(parts.path):
        return Source(f"{found[1]}@{found[2]}", found[3])
    found = GITHUB_PATH.fullmatch(parts.path)
    return _from_repository(*found.groups()) if found else None


def _from_repository(repository: str, version: str, way: str) -> Source | None:
    """GitHub 주소. 꾸러미가 된 폴더 안의 파일이거나, 꾸러미의 파일로 다시 만들 수 있는 것만 안다."""
    if repository not in GITHUB_PACKAGES:
        return None
    package, folder = GITHUB_PACKAGES[repository]
    if way.startswith(folder):
        return Source(f"{package}@{version}", way.removeprefix(folder))
    if (version, way) in REBUILT:
        return Source(f"{package}@{version}", way.replace(".min.css", ".css"), REBUILT[version, way])
    return None


def files_of(url: str) -> list[str]:
    """그 주소 때문에 받아 둘 파일의 주소. 폴더 주소인데 무엇을 부르는지 모르면 빈 목록."""
    source = source_of(url)
    if source is None:
        return []
    if not url.endswith("/"):
        return [url]
    return [url + name for name in FOLDER_FILES.get(source.spec.rpartition("@")[0], ())]


def references(url: str, body: bytes) -> list[str]:
    """CSS 가 다시 부르는 글꼴 · 그림의 주소. 파일 안에 담긴 것(data:)은 뺀다."""
    if not url.endswith(".css"):
        return []
    found = (match.decode("utf-8", "replace").strip() for match in CSS_REFERENCE.findall(body))
    return sorted({urljoin(url, ref).split("?")[0].split("#")[0] for ref in found if not ref.startswith(("data:", "#"))})


def minified(css: bytes, before: bytes, after: bytes) -> bytes:
    """꾸러미의 글꼴 CSS 를 jsDelivr 가 내주는 모양으로 만든다."""
    body = re.sub(rb"/\*.*?\*/", b"", css, flags=re.S)
    body = re.sub(rb" ?([{};:,]) ?", rb"\1", re.sub(rb"\s+", b" ", body)).replace(b";}", b"}").strip()
    return before + body.replace(*FONT_PLACE) + after


def npm_pack(spec: str, into: Path) -> Path:
    """npm 저장소에서 꾸러미 압축 파일을 받는다. 설치하지 않으므로 그 안의 스크립트는 돌지 않는다."""
    done = subprocess.run([shutil.which("npm") or "npm", "pack", spec, "--ignore-scripts", "--pack-destination", "."],
                          cwd=into, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, timeout=600)
    packed = next(into.glob("*.tgz"), None)
    if done.returncode or packed is None:
        raise RuntimeError(f"npm pack {spec} 실패: {done.stderr.strip()[-300:]}")
    return packed


class Packages:
    """받은 꾸러미를 빈 폴더에 하나씩 풀어 두고 파일을 읽는다."""

    def __init__(self, work: Path, fetch: Fetch) -> None:
        self.work, self.fetch = work, fetch
        self.opened: dict[str, Path | None] = {}

    def read(self, source: Source) -> bytes | None:
        """꾸러미 안의 파일. 꾸러미를 못 받았거나 그런 파일이 없으면 None."""
        if source.spec not in self.opened:
            self.opened[source.spec] = self._open(source.spec)
        folder = self.opened[source.spec]
        if folder is None:
            return None
        path = next(folder.glob("*"), folder) / source.member
        if not path.resolve().is_relative_to(folder.resolve()) or not path.is_file():
            return None
        return minified(path.read_bytes(), *source.around) if source.around else path.read_bytes()

    def _open(self, spec: str) -> Path | None:
        place = Path(tempfile.mkdtemp(dir=self.work))
        out = place / "out"
        out.mkdir()
        try:
            with tarfile.open(self.fetch(spec, place)) as packed:
                packed.extractall(out, filter="data")  # 폴더 밖으로 나가는 이름과 연결은 여기서 막힌다
        except (RuntimeError, OSError, subprocess.TimeoutExpired, tarfile.TarError) as err:
            print(f"꾸러미를 받지 못했습니다 {spec}: {err}", flush=True)
            return None
        return out


def gather(wanted: list[str], folder: Path, packages: Packages) -> tuple[int, list[str]]:
    """주소들을 선반에 놓는다. CSS 가 다시 부르는 것까지 따라간다. (놓은 파일 수, 못 찾은 주소)."""
    missing = [url for url in wanted if not files_of(url)]
    todo = [one for url in wanted for one in files_of(url)]
    seen: set[str] = set()
    while todo:
        url = todo.pop()
        if url in seen:
            continue
        seen.add(url)
        source = source_of(url)
        body = None if source is None else packages.read(source)
        if body is None:
            missing.append(url)
            continue
        place = folder / urlsplit(url).netloc / urlsplit(url).path.lstrip("/")
        place.parent.mkdir(parents=True, exist_ok=True)
        place.write_bytes(body)
        todo.extend(references(url, body))
    return len(seen) - len(set(missing) & seen), sorted(set(missing))


def refused(folder: Path, root: Path = ROOT) -> list[str]:
    """태그의 integrity 값과 맞지 않아 브라우저가 버릴 파일의 주소."""
    found = set()
    for path in (root / "templates").rglob("*.html"):
        for tag in TAG.findall(path.read_text(encoding="utf-8", errors="replace")):
            address, promise = ADDRESS.search(tag), INTEGRITY.search(tag)
            if not address or not promise:
                continue
            url = "https://" + "".join(address.groups())
            held = shelved(url, folder)
            if held and base64.b64encode(hashlib.new(promise[1], held[0]).digest()).decode() != promise[2]:
                found.add(url)
    return sorted(found)


def fill(folder: Path, root: Path = ROOT, fetch: Fetch = npm_pack) -> int:
    """선반을 채운다. 같은 주소들로 이미 다 채웠으면 건너뛴다."""
    wanted = addresses(root)
    mark, listed = folder / FILLED, "\n".join(wanted) + "\n"
    if mark.is_file() and mark.read_text(encoding="utf-8") == listed and not refused(folder, root):
        print(f"선반은 이미 채워 두었습니다: {folder}")
        return 0
    mark.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="cdn_shelf_", ignore_cleanup_errors=True) as work:
        count, missing = gather(wanted, folder, Packages(Path(work), fetch))
    broken = refused(folder, root)
    for url in missing:
        print(f"못 찾음 {url}")
    for url in broken:
        print(f"integrity 값과 다름 {url}")
    print(f"선반: 주소 {len(wanted)} · 파일 {count} · 못 찾음 {len(missing)} · integrity 다름 {len(broken)} · {folder}")
    if missing or broken or not wanted:
        return 1
    mark.write_text(listed, encoding="utf-8")
    return 0


def download(url: str) -> bytes:
    """진짜 CDN 의 파일."""
    asked = urllib.request.Request(url, headers={"User-Agent": "cdn-shelf-check"})
    with urllib.request.urlopen(asked, timeout=120) as answer:
        return answer.read()


def difference(url: str, ours: bytes, get: Callable[[str], bytes]) -> str:
    """담아 둔 것이 진짜 파일과 어떻게 다른지. 바이트까지 같으면 빈 글."""
    try:
        real = get(url)
    except OSError as err:
        return f"진짜 파일을 받지 못했습니다({err})"
    if ours == real:
        return ""
    first = next((n for n, (a, b) in enumerate(zip(ours, real)) if a != b), min(len(ours), len(real)))
    return f"담아 둔 것 {len(ours):,}바이트 · 진짜 {len(real):,}바이트 · {first:,}번째 바이트부터 다릅니다"


def check(folder: Path, get: Callable[[str], bytes] = download) -> int:
    """선반의 모든 파일을 진짜 CDN 과 견준다. 하나라도 다르면 1(태그의 integrity 는 한 바이트만 달라도 파일을 버린다)."""
    files = {f"https://{host}/{path.relative_to(folder / host).as_posix()}": path
             for host in HOSTS for path in sorted((folder / host).rglob("*")) if path.is_file()}
    with ThreadPoolExecutor(8) as pool:
        found = dict(zip(files, pool.map(lambda url: difference(url, files[url].read_bytes(), get), files)))
    different = {url: why for url, why in found.items() if why}
    for url, why in different.items():
        print(f"다름 {url} — {why}")
    print(f"견줌 {len(files)} · 바이트까지 같음 {len(files) - len(different)} · 다름 {len(different)}")
    return 1 if different or not files else 0


def shelved(url: str, folder: Path) -> tuple[bytes, dict[str, str]] | None:
    """담아 둔 파일의 내용과 머리글. 선반에 없는 주소면 None."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in HOSTS:
        return None
    path = folder / parts.netloc / parts.path.lstrip("/")
    if not path.resolve().is_relative_to(folder.resolve()) or not path.is_file():
        return None
    return path.read_bytes(), {"content-type": TYPES.get(path.suffix, "application/octet-stream"), **OPEN_TO_ALL}


def send(route: Any) -> None:
    """바깥 요청을 내보낸다. 선반이 켜져 있고 담아 둔 것이면 그것을 내주고, 아니면 그대로 내보낸다."""
    folder = os.environ.get(ENV)
    if not folder:
        route.continue_()
        return
    url = route.request.url
    if found := shelved(url, Path(folder)):
        route.fulfill(status=200, body=found[0], headers=found[1])
        return
    if ADDRESS.match(url):
        print(f"선반에 없는 바깥 파일입니다. fill 을 다시 돌려 주세요: {url}", file=sys.stderr, flush=True)
    route.continue_()


def serve_from_shelf(context: Any) -> None:
    """따로 가로채지 않는 브라우저(시안 열기 등)도 선반을 쓰게 한다. 선반이 꺼져 있으면 아무것도 하지 않는다."""
    if os.environ.get(ENV):
        context.route(ADDRESS, send)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("fill", "check"))
    ap.add_argument("folder", type=Path, metavar="폴더")
    args = ap.parse_args(argv)
    return {"fill": fill, "check": check}[args.what](args.folder)


if __name__ == "__main__":
    raise SystemExit(main())
