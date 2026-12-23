"""커밋 하나가 생산 화면 시험 파일을 몇 개 고쳤는지 git 기록만 보고 센다(읽기만 한다).

쓰는 법: python count_followups.py <저장소> <시작 날짜> [끝 날짜] [--ref origin/deploy] [--top 10]
세는 규칙: 새 시험만 더한 자리, 버전 숫자 · 설명(주석) · import 만 달라진 자리는 뺀다. 그러고도 고친 자리가 남은 커밋만 센다.
"""
from __future__ import annotations

import argparse
import collections
import re
import statistics
import subprocess
import sys

VERSION = re.compile(r"20\d{6}[a-z]{0,3}\d{0,2}|(?<=v=)[0-9a-zA-Z_.\-]+")
COMMENT = re.compile(r"\s+#.*$|^\s*#.*$")
PROD = "tests/domains/test_production_"


def _norm(lines: list[str]) -> list[str]:
    """버전 숫자 · 주석 · 빈칸을 지운 줄들(차례는 보지 않는다)."""
    out = [re.sub(r"\s+", "", COMMENT.sub("", VERSION.sub("#", x))) for x in lines]
    return sorted(x for x in out if x)


def _is_real(minus: list[str], plus: list[str]) -> bool:
    """시험을 정말로 고친 자리인가."""
    if not minus or _norm(minus) == _norm(plus):
        return False
    code = [x for x in minus + plus if COMMENT.sub("", x).strip()]
    return not all("import" in x and re.match(r"\s*(?:from|import)\s|\s*[\w, ]+\)?$", x) for x in code)


def count(repo: str, since: str, until: str | None, ref: str) -> dict[str, tuple[str, str, int]]:
    """{커밋: (날짜, 제목, 고친 생산 시험 파일 수)}. 한 파일도 안 고친 커밋은 넣지 않는다."""
    cmd = ["git", "-C", repo, "log", ref, "--no-merges", "-U0", f"--since={since}", "--format=@%H|%cI|%s", "--", "tests"]
    if until:
        cmd.insert(6, f"--until={until}")
    text = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", check=True).stdout
    meta: dict[str, tuple[str, str]] = {}
    hunks: dict[str, list[tuple[str, list[str], list[str]]]] = collections.defaultdict(list)
    commit = path = ""
    cur: tuple[str, list[str], list[str]] | None = None
    for line in text.split("\n"):
        head = re.match(r"@([0-9a-f]{40})\|([^|]*)\|(.*)", line)
        if head:
            commit, cur = head[1], None
            meta[commit] = (head[2][:16], head[3])
        elif line.startswith("diff --git"):
            path, cur = line.split(" b/")[-1], None
        elif line.startswith("@@ "):
            cur = (path, [], [])
            if path.startswith(PROD):
                hunks[commit].append(cur)
        elif cur is not None and line.startswith("-"):
            cur[1].append(line[1:])
        elif cur is not None and line.startswith("+"):
            cur[2].append(line[1:])
    out = {}
    for commit, items in hunks.items():
        files = {path for path, minus, plus in items if _is_real(minus, plus)}
        if files:
            out[commit] = (*meta[commit], len(files))
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("since")
    ap.add_argument("until", nargs="?")
    ap.add_argument("--ref", default="origin/deploy")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()
    rows = count(args.repo, args.since, args.until, args.ref)
    if not rows:
        print("고친 커밋이 없습니다.")
        return
    nums = [n for *_, n in rows.values()]
    print(f"커밋 {len(nums)}개 · 평균 {statistics.mean(nums):.2f}개 · 가운데값 {statistics.median(nums)}개"
          f" · 다섯 개 넘게 고친 커밋 {sum(n > 5 for n in nums)}개 · 열 개 이상 {sum(n >= 10 for n in nums)}개")
    for commit, (day, title, n) in sorted(rows.items(), key=lambda kv: -kv[1][2])[: args.top]:
        print(f"{n:4d}  {commit[:9]}  {day}  {title[:60]}")


if __name__ == "__main__":
    main()
