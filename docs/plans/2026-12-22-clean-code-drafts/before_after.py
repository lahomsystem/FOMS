"""고치기 전과 뒤의 화면 · API 응답 · 저장 결과가 같은지 비교한다.

    python before_after.py --repo <저장소> --old <옛 코드 폴더> --new <새 코드 폴더> \\
        --data phone_sheets --as admin [--phone] [--urls <주소 목록 파일>] [주소 ...]

같은 견본 자료를 심은 서버 둘(옛 코드 · 새 코드)을 띄우고 같은 주소를 불러 응답을 글자 그대로 비교한다.
/erp/ 화면은 전체 페이지와 탭을 눌렀을 때 오는 조각, 두 가지를 모두 부른다.
주소 목록에 `POST /주소 {"칸": "값"}` 처럼 적으면 저장까지 해 보고, 끝에 DB 의 모든 줄과 바깥으로 나가려던 요청을 비교한다.
실행할 때마다 바뀌는 것(보안 토큰 · nonce · 요청 번호 · 시각 · 자산 판 번호)만 지우고 비교한다.
다음도 실패로 본다: 양쪽이 똑같이 200번대가 아님 · 응답 머리글이 다름 · SQL 횟수가 늘어남 · 비교한 주소가 없음.
종료 코드: 0 모두 같음 · 1 다른 것이 있음 · 2 서버가 못 뜸 · 로그인 실패.

이 도구가 못 보는 것: 견본 자료가 지나가지 않는 갈래. 바꾼 줄이 실제로 돌았는지는 line_hits.py 로 따로 본다.
"""
from __future__ import annotations

import argparse
import difflib
import http.cookiejar
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PHONE_UA = ("Mozilla/5.0 (Linux; Android 14; SM-S921N) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Mobile Safari/537.36")
PC_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"

#: 실행할 때마다 달라지는 것. 규칙마다 (이름, 찾을 꼴, 바꿀 글).
NOISE = [
    ("nonce", re.compile(r'nonce="[^"]*"'), 'nonce=""'),
    ("csrf", re.compile(r'(csrf[-_]?token"?\s*(?:content|value)?\s*[=:]\s*")[^"]*'), r"\1"),
    ("request_id", re.compile(r'("request_id"\s*:\s*")[^"]*'), r"\1"),
    ("release", re.compile(r'(data-foms-release=")[^"]*'), r"\1"),
    ("asset_pin", re.compile(r"([?&](?:amp;)?v=)[\w.\-]+"), r"\1"),
    ("clock", re.compile(r"\b\d{2}:\d{2}:\d{2}(?:\.\d+)?"), "HH:MM:SS"),
    ("epoch", re.compile(r"\b1[78]\d{8}(?:\d{3})?(?:\.\d+)?\b"), "EPOCH"),
    ("uuid", re.compile(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b"), "UUID"),
    ("password", re.compile(r"pbkdf2:[\w:$]+"), "PASSWORD"),
]

#: 같아야 하는 응답 머리글.
HEADERS = ("Content-Type", "Cache-Control", "Vary", "X-FOMS-ERP-FRAGMENT", "X-FOMS-ERP-FRAGMENT-TIER")
SHELL = {"X-FOMS-ERP-SHELL": "1"}


class Client:
    """서버 하나에 로그인해 주소를 부르는 손님."""

    def __init__(self, base: str, agent: str) -> None:
        self.base, self.agent = base, agent
        self.seen: dict[str, str] = {}
        self.token = ""
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def fetch(self, path: str, form: dict[str, str] | None = None, body: str | None = None,
              extra: dict[str, str] | None = None) -> tuple[int, str, str]:
        """(상태 번호, 마지막 주소, 본문)을 돌려준다. 4xx · 5xx 도 예외 없이 돌려준다. 머리글은 self.seen 에 남는다."""
        data = body.encode() if body is not None else urllib.parse.urlencode(form).encode() if form else None
        headers = {"User-Agent": self.agent, "Origin": self.base, "Referer": self.base + "/", **(extra or {})}
        if body is not None:
            headers.update({"Content-Type": "application/json", "X-CSRF-Token": self.token, "X-CSRFToken": self.token})
        try:
            res = self.opener.open(urllib.request.Request(self.base + path, data=data, headers=headers), timeout=60)
        except urllib.error.HTTPError as err:
            res = err
        with res:
            self.seen = dict(res.headers.items())
            return res.status, res.url.replace(self.base, ""), res.read().decode("utf-8", "replace")

    def login(self, user: str, password: str) -> bool:
        """로그인 폼으로 들어간다."""
        self.fetch("/login")
        _, url, _ = self.fetch("/login", {"username": user, "password": password})
        _, _, page = self.fetch("/add")
        token = re.search(r'name="csrf-token" content="([^"]+)"', page)
        self.token = token.group(1) if token else ""
        return "/login" not in url


def clean(text: str, base: str) -> str:
    """실행할 때마다 바뀌는 것을 지운다."""
    text = text.replace(base, "BASE")
    for _, pattern, repl in NOISE:
        text = pattern.sub(repl, text)
    return text


def sql_count(headers: dict[str, str]) -> int:
    """응답 머리글에 적힌 SQL 횟수. 적혀 있지 않으면 0."""
    found = re.search(r"sql=[\d.]+/(\d+)", headers.get("X-FOMS-REQ-DIAG", ""))
    return int(found.group(1)) if found else 0


def compare(line: str, old: Client, new: Client, shell: bool = False) -> tuple[str, list[str]]:
    """목록의 한 줄을 양쪽 서버에 보내 (판정, 다른 줄)을 돌려준다."""
    _, path, body = line.split(" ", 2) if line.startswith("POST ") else ("GET", line, None)
    if shell:
        path += ("&" if "?" in path else "?") + "foms_shell=fragment"
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(lambda c: c.fetch(path, body=body, extra=SHELL if shell else None), (old, new))
    if a[:2] != b[:2]:
        return f"다름 상태 {a[0]} {a[1]} -> {b[0]} {b[1]}", []
    if a[0] >= 300:
        return f"다름 양쪽 다 {a[0]} 이라 확인한 것이 없음", [a[2][:200]]
    heads = [f"{h}: {old.seen.get(h)} -> {new.seen.get(h)}" for h in HEADERS if old.seen.get(h) != new.seen.get(h)]
    if heads:
        return "다름 머리글", heads
    before, after = sql_count(old.seen), sql_count(new.seen)
    left, right = clean(a[2], old.base), clean(b[2], new.base)
    if left != right:
        lines = [ln[:220] for ln in difflib.unified_diff(left.splitlines(), right.splitlines(), n=0, lineterm="")][2:]
        return f"다름 {a[0]} {len(left):,}자 -> {len(right):,}자", lines
    if after > before:
        return f"다름 SQL {before}번 -> {after}번", []
    return f"같음 {a[0]} {len(left):,}자 SQL {before}->{after}", []


def db_rows(server) -> list[str]:
    """서버가 쓴 DB 의 모든 줄을 글로 돌려준다."""
    db = sqlite3.connect(Path(server._tmp.name) / "qa.db")
    names = [n for (n,) in db.execute("select name from sqlite_master where type='table' order by name")]
    rows = [f"{n} {row}" for n in names for row in db.execute(f'select * from "{n}" order by 1')]
    db.close()
    return [clean(r, server.base_url) for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--data", default="phone_sheets")
    ap.add_argument("--as", dest="who", default="admin")
    ap.add_argument("--phone", action="store_true")
    ap.add_argument("--urls")
    ap.add_argument("--show", type=int, default=12)
    ap.add_argument("paths", nargs="*")
    a = ap.parse_args()
    sys.path.insert(0, a.repo)
    from tools.qa.fixtures import FixtureServer

    paths = a.paths + ([x.strip() for x in Path(a.urls).read_text(encoding="utf-8").splitlines()
                        if x.strip() and not x.startswith("#")] if a.urls else [])
    servers = [FixtureServer(a.data, tree=str(Path(t).resolve())) for t in (a.old, a.new)]
    try:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda s: s.start(), servers))
        clients = [Client(s.base_url, PHONE_UA if a.phone else PC_UA) for s in servers]
        for client, server in zip(clients, servers):
            if not client.login(*server.login_for(a.who)):
                print("로그인 실패", server.tree)
                return 2
        bad = 0
        visits = [(p, shell) for p in paths for shell in ((False, True) if p.startswith("/erp/") else (False,))]
        for path, shell in visits:
            verdict, lines = compare(path, *clients, shell=shell)
            bad += verdict.startswith("다름")
            print(f"{verdict:<44} {'[조각] ' if shell else ''}{path[:110]}")
            for ln in lines[: a.show]:
                print("      ", ln)
        if any(p.startswith("POST ") for p in paths):
            rows = [db_rows(s) for s in servers]
            lines = [ln[:400] for ln in difflib.unified_diff(*rows, n=0, lineterm="")][2:]
            sent = [[clean(x, s.base_url) for x in s.egress_requests()] for s in servers]
            bad += bool(lines) + (sent[0] != sent[1])
            print(f"{'다름' if lines else '같음'} DB {len(rows[0]):,}줄 · {'다름' if sent[0] != sent[1] else '같음'} 바깥 요청 {len(sent[0])}건")
            for ln in lines[: a.show]:
                print("      ", ln)
        print(f"\n비교 {len(visits)} · 다름 {bad} · 막힌 바깥 요청 {[len(s.egress_requests()) for s in servers]}")
        return 1 if bad or not visits else 0
    except RuntimeError as err:
        print(err)
        return 2
    finally:
        for server in servers:
            server.stop()


if __name__ == "__main__":
    raise SystemExit(main())
