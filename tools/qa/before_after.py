"""고치기 전과 뒤의 화면 · API 응답 · 저장 결과 · 밖으로 나가는 일이 같은지 비교한다.

    python -X utf8 tools/qa/before_after.py --old <옛 코드 폴더> --new <새 코드 폴더> \\
        --data phone_sheets --as admin [--phone] [--db pg] [--new-env 이름=값] [--must-run foms/areas/...] \\
        [--urls <주소 목록 파일>] [주소 ...]

같은 견본 자료를 심은 서버 둘(옛 코드 · 새 코드)을 같은 시각에 멈춰 놓고 띄운 뒤, 같은 요청을 보내 글자 그대로 비교한다.
주소 목록은 한 줄에 하나씩 적는다(# 은 설명글):
    /erp/shipment?date=2026-12-24                         화면. /erp/ 는 온 페이지와 탭 조각을 모두 부른다
    POST /api/orders/1/memo {"text": "가"}                JSON 저장. PUT · PATCH · DELETE 도 같다
    POST /edit/1 form {"name": "가", "photo": "@png"} => 302   폼 전송. "@png" 는 작은 그림 파일
    @installer PUT /api/orders/1 {"text": ""} => 403      다른 계정으로, 거절되는 것까지 비교
`=> 번호` 가 없으면 200번대여야 한다. 저장 요청마다 DB 의 모든 줄을 비교하고, 끝에는 저장한 뒤 버린 목록 캐시 · 대기열에 넣은 일 · 실시간 신호 · 바깥으로 보내려던 요청의 내용을 비교한다.
주소마다 답의 판정을 한 줄 적고, 늘어난 SQL 과 다르게 저장된 줄은 답이 다르더라도 따로 한 줄씩 적는다. 답이 화면이면 번호 뒤에 HTML 이라고 적는다.
다음도 실패로 본다: 응답 머리글이 다름 · 폼을 저장한 뒤 뜨는 안내 글(flash)이 다름 · SQL 횟수가 늘어남 · 비교한 주소가 없음 · `--must-run` 의 함수가 하나도 돌지 않음.
종료 코드: 0 모두 같음 · 1 다른 것이 있음 · 2 서버가 못 뜸 · 로그인 실패 · 주소 목록을 못 읽음.

이 도구가 못 보는 것: 견본 자료가 지나가지 않는 갈래. `--must-run` 이 돌지 않은 줄을 알려 주니 그 줄은 시험이나 눈으로 확인한다.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import datetime
import difflib
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from types import CodeType
from typing import Any, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa import compare_server  # noqa: E402
from tools.qa.bones import bones  # noqa: E402
from tools.qa.fixtures import FixtureServer  # noqa: E402

PHONE_UA = ("Mozilla/5.0 (Linux; Android 14; SM-S921N) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Mobile Safari/537.36")
PC_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"

#: 실행할 때마다 달라지는 것. (찾을 꼴, 바꿀 글). 시각은 가리지 않는다 — 서버의 시계를 멈춰 두었다.
NOISE = [
    (re.compile(r'nonce="[^"]*"'), 'nonce=""'),
    (re.compile(r'(csrf[-_]?token"?\s*(?:content|value)?\s*[=:]\s*")[^"]*'), r"\1"),
    (re.compile(r'("request_id"\s*:\s*")[^"]*'), r"\1"),
    (re.compile(r'(data-foms-release=")[^"]*'), r"\1"),
    # 그림 주소에 판 번호가 붙고 안 붙고는 같은 그림이다. 스크립트와 CSS 는 번호가 있는지까지 견준다.
    (re.compile(r"(/static/[^\s\"'|?)]+\.(?:png|webp|svg|jpe?g|gif|ico))\?v=[\w.\-]+"), r"\1"),
    (re.compile(r"([?&](?:amp;)?v=)[\w.\-]+"), r"\1"),
    (re.compile(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b"), "UUID"),
    (re.compile(r"(?<![0-9a-zA-Z])(?:[0-9a-f]{32}|[0-9a-f]{40})(?![0-9a-zA-Z])"), "HEX"),  # 무작위 번호와 그 지문
    (re.compile(r"(\d{8}_\d{6}_)[0-9a-f]{8}(?=_)"), r"\1RANDOM"),  # 올린 파일의 저장 이름
    # 머리글이 붙은 짧은 번호: AS 기록 · AS 도면 · 도면 수정 요청 · 빈 도면 정리 · 검수 사진 · 새 주문 초안
    (re.compile(r"(?<![0-9a-zA-Z])(al_\d{13}_|asd_|fr_|blank-|inspect_|new\.)[0-9a-f]{4,16}(?![0-9a-zA-Z])"), r"\1RANDOM"),
    (re.compile(r"pbkdf2:[\w:$]+"), "PASSWORD"),
    (re.compile(r"(X-Amz-(?:Credential|Date|Signature)=)[^&\"'\s<>\\]+"), r"\1"),  # 보관함 주소의 서명과 그 시각
]

#: 세션 쿠키에 실려 다음 화면에 한 번 뜨는 안내 글(flash). 머리글과 함께 견준다.
NOTICE = "안내 글"
#: 첫 주소에서 화면이 나올 때까지 따라가는 횟수.
FIRST_SCREEN_HOPS = 5
#: 같아야 하는 응답 머리글.
HEADERS = ("Content-Type", "Cache-Control", "Vary", "Location", "Set-Cookie", NOTICE, "X-FOMS-ERP-FRAGMENT", "X-FOMS-ERP-FRAGMENT-TIER")
SHELL = {"X-FOMS-ERP-SHELL": "1"}
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
LINE = re.compile(r"(?:@(?P<who>\w+)\s+)?(?:(?P<method>GET|POST|PUT|PATCH|DELETE)\s+)?(?P<path>/\S*)"
                  r"(?:\s+(?P<form>form\s+)?(?P<body>\{.*\}))?(?:\s+=>\s*(?P<status>\d{3}))?")
#: 서버의 답 하나: (상태 번호, 머리글, 본문).
Answer = tuple[int, dict[str, str], str]


@dataclass(frozen=True)
class Visit:
    """주소 목록의 한 줄."""

    text: str
    path: str
    method: str = "GET"
    who: str = ""
    json_body: str | None = None
    form: dict[str, str] | None = None
    status: int | None = None
    shell: bool = False

    @classmethod
    def parse(cls, line: str) -> "Visit":
        """한 줄을 읽는다. 꼴이 다르면 ValueError."""
        found = LINE.fullmatch(line.strip())
        if not found:
            raise ValueError(f"주소 목록을 읽지 못했습니다: {line}")
        body = json.loads(found["body"]) if found["body"] else None
        return cls(text=line.strip(), path=found["path"], method=found["method"] or "GET", who=found["who"] or "",
                   json_body=found["body"] if body is not None and not found["form"] else None,
                   form=body if found["form"] else None, status=int(found["status"]) if found["status"] else None)

    def as_fragment(self) -> "Visit":
        """탭을 눌렀을 때 오는 조각을 부르는 요청."""
        path = self.path + ("&" if "?" in self.path else "?") + "foms_shell=fragment"
        return Visit(text="[조각] " + self.text, path=path, who=self.who, status=self.status, shell=True)

    def expects(self, status: int) -> bool:
        return status == self.status if self.status else 200 <= status < 300


def multipart(form: dict[str, str]) -> tuple[bytes, str]:
    """파일이 든 폼을 (본문, Content-Type)으로 만든다."""
    mark, out = "qa-form-boundary", b""
    for name, value in form.items():
        is_file = value == "@png"
        extra = '; filename="qa.png"\r\nContent-Type: image/png' if is_file else ""
        out += f'--{mark}\r\nContent-Disposition: form-data; name="{name}"{extra}\r\n\r\n'.encode()
        out += (PNG if is_file else str(value).encode()) + b"\r\n"
    return out + f"--{mark}--\r\n".encode(), f"multipart/form-data; boundary={mark}"


def header(heads: dict[str, str], name: str) -> str:
    """머리글 하나. 없으면 빈 글. 스테이징은 이름을 소문자로 보내서 크고 작은 글자를 가리지 않는다."""
    return next((value for given, value in heads.items() if given.lower() == name.lower()), "")


def flashed(cookie: str) -> str:
    """세션 쿠키에 실린 안내 글. 쿠키는 서명이 그때그때 달라 통째로 견줄 수 없어서 이 글만 꺼낸다. 다른 쿠키면 빈 글."""
    packed, body = cookie.startswith("."), cookie.lstrip(".").split(".")[0]
    try:
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        session = json.loads(zlib.decompress(raw) if packed else raw)
    except (ValueError, zlib.error):
        return ""
    notices = session.get("_flashes") if isinstance(session, dict) else None
    return json.dumps(notices, ensure_ascii=False) if notices else ""


class _StayPut(urllib.request.HTTPRedirectHandler):
    """다른 주소로 보내는 응답을 따라가지 않고 그대로 돌려준다."""

    def redirect_request(self, *args: Any, **kw: Any) -> None:
        return None


class Client:
    """서버 하나에 로그인해 주소를 부르는 손님."""

    def __init__(self, base: str, agent: str) -> None:
        self.base, self.agent = base, agent
        self.token = ""
        self.cookies: dict[str, str] = {}
        self.opener = urllib.request.build_opener(_StayPut())

    def send(self, visit: Visit, step: int = 0) -> Answer:
        """서버의 답. 3xx · 4xx · 5xx 도 예외 없이 돌려준다."""
        headers = {"User-Agent": self.agent, "Origin": self.base, "Referer": self.base + "/", compare_server.STEP_HEADER: str(step),
                   "Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.items())}
        data = None
        if visit.json_body is not None:
            data, headers["Content-Type"] = visit.json_body.encode(), "application/json"
        elif visit.form is not None and "@png" in visit.form.values():
            data, headers["Content-Type"] = multipart(visit.form)
        elif visit.form is not None:
            data = urllib.parse.urlencode(visit.form).encode()
        if visit.method != "GET":
            headers.update({"X-CSRF-Token": self.token, "X-CSRFToken": self.token})
        if visit.shell:
            headers.update(SHELL)
        request = urllib.request.Request(self.base + visit.path, data=data, headers=headers, method=visit.method)
        try:
            res = self.opener.open(request, timeout=60)
        except urllib.error.HTTPError as err:
            res = err
        with res:
            return res.status, {**dict(res.headers.items()), **self._keep_cookies(res)}, res.read().decode("utf-8", "replace")

    def _keep_cookies(self, res: Any) -> dict[str, str]:
        """받은 쿠키를 담아 두고, 비교할 것만 돌려준다: 값을 뺀 이름과 속성, 안내 글."""
        shown, notices = [], ""
        for raw in res.headers.get_all("Set-Cookie") or []:
            pair, _, attributes = raw.partition(";")
            name, _, value = pair.partition("=")
            self.cookies[name] = value
            shown.append(f"{name};{attributes}")
            notices += flashed(value)
        return {"Set-Cookie": " | ".join(sorted(shown)), NOTICE: notices}

    def login(self, user: str, password: str) -> bool:
        """로그인 폼으로 들어간다."""
        self.send(Visit("", "/login"))
        _, heads, _ = self.send(Visit("", "/login", "POST", form={"username": user, "password": password}))
        token = re.search(r'name="csrf-token" content="([^"]+)"', self._first_screen())
        self.token = token.group(1) if token else ""
        return "/login" not in (header(heads, "Location") or "/login")

    def _first_screen(self) -> str:
        """로그인하면 처음 뜨는 화면. 첫 주소가 역할마다 다른 화면으로 보내면 따라간다."""
        path, page = "/", ""
        for _ in range(FIRST_SCREEN_HOPS):
            code, heads, page = self.send(Visit("", path))
            if not 300 <= code < 400:
                break
            where = urllib.parse.urlsplit(urllib.parse.urljoin(path, header(heads, "Location")))
            path = urllib.parse.urlunsplit(("", "", where.path, where.query, ""))
        return page


def clean(text: str, base: str) -> str:
    """실행할 때마다 바뀌는 것을 지운다."""
    text = text.replace(base, "BASE")
    for pattern, repl in NOISE:
        text = pattern.sub(repl, text)
    return text


def shorten(line: str, pair: str) -> str:
    """400자까지만. 긴 줄은 짝이 되는 줄과 처음 갈라지는 곳이 보이도록 그 100자 앞에서 시작한다."""
    start = max(0, len(os.path.commonprefix([line, pair])) - 100) if len(line) > 400 else 0
    return f"{'…' if start else ''}{line[start:start + 400]}"


def changed_lines(old: list[str], new: list[str]) -> list[str]:
    """달라진 줄만 - / + 로."""
    out = []
    for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new).get_opcodes():
        if tag != "equal":
            left, right = old[a:b], new[c:d]
            out += [f"@@ -{a + 1} +{c + 1} @@",
                    *("-" + shorten(x, y) for x, y in zip(left, right + [""] * len(left))),
                    *("+" + shorten(y, x) for y, x in zip(right, left + [""] * len(right)))]
    return out


def is_html(heads: dict[str, str], body: str) -> bool:
    """답이 화면인지. Flask 는 꼴을 적지 않은 글도 text/html 로 보내므로, 태그로 시작하는지까지 본다."""
    return header(heads, "Content-Type").startswith("text/html") and body.lstrip().startswith("<")


def verdicts(visit: Visit, old: Answer, new: Answer) -> list[tuple[str, list[str]]]:
    """[(판정, 다른 줄)]. 첫째는 답이고, 새 코드가 SQL 을 더 부르면 하나가 더 붙는다.

    화면은 뼈대와 글이 같으면 같다고 한다. 새 틀은 클래스와 싣는 파일이 다르고, 모양은 화면을 띄워 견준다.
    """
    (code, heads, body), (new_code, new_heads, new_body) = old, new
    if code != new_code:
        return [(f"다름 상태 {code} -> {new_code}", [new_body[:200]])]
    if not visit.expects(code):
        return [(f"다름 양쪽 다 {code} (바란 번호 {visit.status or '200번대'})", [heads.get("Location", ""), " ".join(body[:400].split())[:200]])]
    before, after = (int(some[compare_server.SQL_HEADER]) for some in (heads, new_heads))
    more = [(f"다름 SQL {before}번 -> {after}번", [])] if after > before else []
    moved = [f"{name}: {heads.get(name)} -> {new_heads.get(name)}" for name in HEADERS if heads.get(name) != new_heads.get(name)]
    if moved:
        return [("다름 머리글", moved), *more]
    page = is_html(heads, body) and is_html(new_heads, new_body)
    shown = f"{code} HTML" if page else str(code)
    if body == new_body:
        return [(f"같음 {shown} {len(body):,}자 SQL {before}->{after}", []), *more]
    sizes = f"{len(body):,}자 -> {len(new_body):,}자 SQL {before}->{after}"
    rows = changed_lines(*(bones(one) if page else one.splitlines() for one in (body, new_body)))
    if page and not rows:
        return [(f"같음 {shown} 뼈대와 글 {sizes}", []), *more]
    return [(f"다름 {shown} {sizes}", rows), *more]


def compare(visit: Visit, old: Client, new: Client, step: int = 0) -> list[tuple[str, list[str]]]:
    """같은 요청을 양쪽에 함께 보내고, 실행할 때마다 바뀌는 것을 지워 판정한다."""
    def ask(client: Client) -> Answer:
        code, heads, body = client.send(visit, step)
        return code, {name: clean(value, client.base) for name, value in heads.items()}, clean(body, client.base)

    with ThreadPoolExecutor(2) as pool:
        return verdicts(visit, *pool.map(ask, (old, new)))


def db_rows(server: FixtureServer) -> list[str]:
    """서버가 쓴 DB 의 모든 줄을 글로 돌려준다."""
    if server.database_url:
        import psycopg

        opened = psycopg.connect(server.database_url)
        find = "select tablename from pg_tables where schemaname = 'public' order by 1"
    else:
        opened = sqlite3.connect(server.db_path)
        find = "select name from sqlite_master where type = 'table' order by 1"
    with contextlib.closing(opened) as db:
        names = [name for (name,) in db.execute(find).fetchall()]
        # 무작위 번호를 지운 뒤에 줄을 세운다. 먼저 세우면 번호 때문에 차례가 바뀐다.
        return sorted(clean(f"{name} {row}", server.base_url) for name in names
                      for row in db.execute(f'select * from "{name}"').fetchall())


def settled_effects(server: FixtureServer, quiet: float = 1.0, limit: float = 15.0) -> list[str]:
    """밖으로 나간 일의 목록. 응답 뒤에 따로 도는 일까지 끝나게, 장부가 `quiet` 초 동안 그대로일 때까지 기다린다."""
    path, deadline = Path(server.effects_log), time.monotonic() + limit
    size, since = -1, time.monotonic()
    while time.monotonic() < deadline and time.monotonic() - since < quiet:
        if path.stat().st_size != size:
            size, since = path.stat().st_size, time.monotonic()
        time.sleep(0.1)
    return sorted(clean(line, server.base_url) for line in path.read_text(encoding="utf-8").splitlines())


def function_lines(code: CodeType) -> set[int]:
    """함수 안에서 실행될 수 있는 줄 번호. 파일을 읽을 때 도는 줄(import · def)은 뺀다."""
    lines = {n for _, _, n in code.co_lines() if n and n != code.co_firstlineno} if code.co_flags & 0x02 else set()
    return lines.union(*(function_lines(c) for c in code.co_consts if isinstance(c, CodeType)))


def ranges(lines: set[int]) -> str:
    """{1, 2, 3, 7} -> '1-3 7'."""
    out: list[list[int]] = []
    for n in sorted(lines):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return " ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def line_report(server: FixtureServer, targets: list[str]) -> tuple[bool, list[str]]:
    """새 코드가 돌았는지와, 파일마다 돌지 않은 줄."""
    with urllib.request.urlopen(server.base_url + compare_server.LINES_PATH, timeout=30) as res:
        hits = json.load(res)
    tree, ran, out = Path(server.tree), 0, []
    for target in targets:
        files = [tree / target] if target.endswith(".py") else sorted((tree / target).rglob("*.py"))
        for path in files:
            name = path.relative_to(tree).as_posix()
            wanted = function_lines(compile(path.read_text(encoding="utf-8"), name, "exec"))
            missed = wanted - set(hits.get(name, []))
            ran += len(wanted) - len(missed)
            if wanted:
                out.append(f"{name}: {len(wanted)}줄 가운데 {len(missed)}줄 안 돎  {ranges(missed)}".rstrip())
    return ran > 0, out


def read_list(path: str) -> list[str]:
    """주소 목록 파일에서 빈 줄과 설명글을 뺀 줄."""
    return [x.strip() for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]


def print_line_report(server: FixtureServer, targets: list[str]) -> int:
    """`--must-run` 결과를 적고, 새 코드가 하나도 돌지 않았으면 1."""
    if not targets:
        return 0
    ran, report = line_report(server, targets)
    print("같음 새 코드가 돌았음" if ran else "다름 새 코드가 한 줄도 돌지 않음(스위치가 꺼져 있을 수 있다)")
    for line in report:
        print("      ", line)
    return int(not ran)


@contextlib.contextmanager
def running_pair(args: argparse.Namespace) -> Iterator[list[FixtureServer]]:
    """옛 코드 · 새 코드 서버를 같은 시각에 멈춰 띄우고, 끝나면 닫는다."""
    with contextlib.ExitStack() as stack:
        urls = [None, None]
        if args.db == "pg":
            from tools.qa.local_pg import TempPostgres

            pg = stack.enter_context(TempPostgres())
            urls = [pg.url("old"), pg.url("new")]
        base = {compare_server.CLOCK_ENV: args.clock}
        new_env = dict(pair.split("=", 1) for pair in args.new_env)
        envs = [base, {**base, **new_env, compare_server.LINES_ENV: ",".join(args.must_run)}]
        servers = [FixtureServer(args.data, tree=str(Path(tree).resolve()), env=env, database_url=url)
                   for tree, env, url in zip((args.old, args.new), envs, urls)]
        for server in servers:
            stack.callback(server.stop)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda s: s.start(), servers))
        yield servers


def add_common_arguments(ap: argparse.ArgumentParser) -> None:
    """두 비교 도구가 함께 쓰는 인자."""
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).replace(second=0, microsecond=0)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--data", default="phone_sheets")
    ap.add_argument("--as", dest="who", default="admin")
    ap.add_argument("--db", choices=("sqlite", "pg"), default="sqlite")
    ap.add_argument("--clock", default=now.isoformat(), help="두 서버를 멈춰 둘 시각(시간대까지). 기본은 지금")
    ap.add_argument("--new-env", action="append", default=[], metavar="이름=값", help="새 코드 서버에만 줄 환경변수(구역 스위치)")
    ap.add_argument("--must-run", action="append", default=[], metavar="폴더나 파일", help="새 코드 서버에서 꼭 돌아야 하는 코드")
    ap.add_argument("--show", type=int, default=12)


def compare_leftovers(servers: list[FixtureServer], show: int) -> int:
    """DB 의 모든 줄과 밖으로 나간 일을 비교해 다른 것의 수를 돌려준다."""
    bad = 0
    # 막힌 연결의 상대 이름까지 넣는다. 내용을 적지 못하는 길(메일 따위)로 나가도 드러난다
    sent = [settled_effects(s) + sorted({f"연결 {x}" for x in s.egress_requests()}) for s in servers]
    for name, (old, new) in (("DB", [db_rows(s) for s in servers]), ("밖으로 나간 일", sent)):
        lines = changed_lines(old, new)
        bad += bool(lines)
        print(f"{'다름' if lines else '같음'} {name} {len(old):,}줄")
        for line in lines[:show]:
            print("      ", line)
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_arguments(ap)
    ap.add_argument("--phone", action="store_true")
    ap.add_argument("--urls")
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args(argv)
    try:
        visits = [Visit.parse(x) for x in args.paths + (read_list(args.urls) if args.urls else [])]
        with running_pair(args) as servers:
            return compare_all(visits, servers, args)
    except (RuntimeError, ValueError, LookupError) as err:
        print(err)
        return 2


def compare_all(visits: list[Visit], servers: list[FixtureServer], args: argparse.Namespace) -> int:
    """모든 요청과 남은 것을 비교해 종료 코드를 돌려준다."""
    clients: dict[str, list[Client]] = {}
    for who in dict.fromkeys(v.who or args.who for v in visits):
        clients[who] = [Client(s.base_url, PHONE_UA if args.phone else PC_UA) for s in servers]
        for client, server in zip(clients[who], servers):
            if not client.login(*server.login_for(who)):
                raise RuntimeError(f"로그인 실패 {who} {server.tree}")
    asked = [x for v in visits for x in ([v, v.as_fragment()] if v.method == "GET" and v.path.startswith("/erp/") else [v])]
    bad, known = 0, []
    for step, visit in enumerate(asked, 1):
        found = compare(visit, *clients[visit.who or args.who], step=step)
        saved = changed_lines(*map(db_rows, servers)) if visit.method != "GET" else []  # 뒤의 저장이 덮어 쓰기 전에 본다
        if saved and saved != known:
            found, known = [*found, ("다름 저장된 줄", saved)], saved
        for verdict, lines in found:
            bad += verdict.startswith("다름")
            print(f"{verdict:<44} {visit.text[:140]}")
            for line in lines[: args.show]:
                print("      ", line[:220])
    bad += compare_leftovers(servers, args.show)
    bad += print_line_report(servers[1], args.must_run)
    print(f"\n비교 {len(asked)} · 다름 {bad}")
    return 1 if bad or not asked else 0


if __name__ == "__main__":
    raise SystemExit(main())
