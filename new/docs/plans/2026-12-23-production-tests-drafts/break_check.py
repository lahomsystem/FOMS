"""앱 코드를 일부러 한 군데씩 망가뜨려 보고, 어느 시험이 잡아내는지 적는다.

시험을 합치거나 지우기 전과 뒤에 한 번씩 돌려, 잡아내는 힘이 줄지 않았는지 견주는 데 쓴다.
설계서: docs/specs/2026-12-23-production-tests_SPEC.md 7절.

반드시 버려도 되는 작업 폴더에서만 돌린다. 앱 파일을 잠깐 고쳤다가 되돌리기 때문이다.

쓰는 법::

    python break_check.py run --tree <작업 폴더> --out <결과.json> --tests <시험 목록>
    python break_check.py run --tree <작업 폴더> --out <결과.json> --tests <시험 목록> --only 4,6a
    python break_check.py table --result <결과.json> --out <표.md>
    python break_check.py compare --before <전.json> --after <뒤.json>

* 시험 목록은 한 줄에 파일 하나. 탭이 있으면 첫 칸만 읽는다.
* ``--only`` 로 돌리면 결과 파일에 있던 다른 건은 그대로 두고 고른 건만 새로 적는다.
* ``--only clean`` 은 아무것도 망가뜨리지 않은 상태만 돌린다.
* ``compare`` 는 잡아내던 시험이 하나라도 빠지면 1로 끝난다.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Optional

PYTEST_OPTIONS = ["-q", "-n0", "-p", "no:playwright", "-p", "no:cacheprovider"]
RUN_TIMEOUT_SECONDS = 1200
TEST_ENV = {"DATABASE_URL": "sqlite:///:memory:", "SECRET_KEY": "ci-secret-key", "FLASK_ENV": "testing",
            "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def test_env() -> dict[str, str]:
    """시험을 돌릴 때 쓰는 환경 변수."""
    return {**os.environ, **TEST_ENV}


def git(tree: Path, *args: str) -> str:
    """작업 폴더에서 git 을 부르고 출력을 돌려준다."""
    done = subprocess.run(["git", *args], cwd=tree, capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout.strip()


def read_tests(path: Path) -> list[str]:
    """시험 목록 파일을 읽는다(빈 줄과 # 으로 시작하는 줄은 건너뛴다)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.split("\t")[0].strip() for line in lines if line.strip() and not line.startswith("#")]


# ── 망가뜨리기와 되돌리기 ──────────────────────────────────────────────

class Broken:
    """``with`` 안에서만 앱 파일 한 군데를 바꿔 둔다. 중간에 오류가 나거나 Ctrl+C 로 멈춰도 되돌린다."""

    def __init__(self, tree: Path, case: dict[str, Any]) -> None:
        self.tree, self.case = tree, case
        self.path = tree / case["file"]
        self.original = self.path.read_bytes()
        self.stat = self.path.stat()
        self.line = 0

    def changed(self) -> bytes:
        """바꾼 뒤의 파일 내용. 옛 글자가 딱 한 번 나오지 않으면 멈춘다."""
        eol = "\r\n" if b"\r\n" in self.original else "\n"
        text = self.original.decode("utf-8")
        old, new = (self.case[k].replace("\n", eol) for k in ("old", "new"))
        count = text.count(old)
        if count != 1:
            raise ValueError(f"{self.case['id']}번: 옛 글자가 {count}번 나옵니다(딱 한 번이어야 합니다) — {self.case['file']}")
        same = len(os.path.commonprefix([self.case["old"], self.case["new"]]))
        self.line = text[:text.index(old)].count("\n") + self.case["old"][:same].count("\n") + 1
        return text.replace(old, new).encode("utf-8")

    def __enter__(self) -> "Broken":
        self.path.write_bytes(self.changed())
        return self

    def __exit__(self, *_: Any) -> None:
        self.path.write_bytes(self.original)
        os.utime(self.path, ns=(self.stat.st_atime_ns, self.stat.st_mtime_ns))
        git(self.tree, "checkout", "--", self.case["file"])
        left = git(self.tree, "status", "--short")
        if left:
            raise RuntimeError(f"{self.case['id']}번을 되돌렸는데 폴더가 깨끗하지 않습니다.\n{left}")


def app_starts(tree: Path) -> Optional[str]:
    """앱이 켜지면 None, 안 켜지면 오류 끝부분."""
    done = subprocess.run([sys.executable, "-c", "import app; print('APP_OK')"], cwd=tree, env=test_env(),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return None if done.returncode == 0 and "APP_OK" in done.stdout else (done.stdout + done.stderr)[-1500:]


# ── 시험 돌리기 ────────────────────────────────────────────────────────

def split_two(files: list[str], weights: dict[str, float]) -> list[list[str]]:
    """걸리는 시간이 비슷하도록 두 묶음으로 나눈다. 잰 시간이 없는 파일은 5초로 친다."""
    groups: list[list[str]] = [[], []]
    totals = [0.0, 0.0]
    for name in sorted(files, key=lambda f: (-weights.get(f, 5.0), f)):
        light = 0 if totals[0] <= totals[1] else 1
        groups[light].append(name)
        totals[light] += weights.get(name, 5.0)
    return [sorted(g) for g in groups if g]


def test_name(tree: Path, case: ET.Element) -> tuple[str, str]:
    """junit 기록 한 줄을 ``(파일, 파일::시험 이름)`` 으로 바꾼다."""
    name = case.get("name") or ""
    parts = (case.get("classname") or name).split(".")
    for size in range(len(parts), 0, -1):
        file = "/".join(parts[:size]) + ".py"
        if (tree / file).is_file():
            if not case.get("classname"):
                return file, f"{file}::(파일을 읽지 못함)"
            return file, "::".join([file, *parts[size:], name])
    return "", name


def read_junit(tree: Path, path: Path) -> dict[str, Any]:
    """junit 기록에서 돈 시험 수 · 빨개진 이름 · 건너뛴 수 · 파일마다 걸린 시간을 모은다."""
    out: dict[str, Any] = {"count": 0, "failed": [], "skipped": 0, "file_seconds": {}}
    for case in ET.parse(path).getroot().iter("testcase"):
        file, name = test_name(tree, case)
        out["count"] += 1
        out["file_seconds"][file] = out["file_seconds"].get(file, 0.0) + float(case.get("time") or 0)
        if case.find("failure") is not None or case.find("error") is not None:
            out["failed"].append(name)
        elif case.find("skipped") is not None:
            out["skipped"] += 1
    return out


def run_tests(tree: Path, files: list[str], weights: dict[str, float]) -> dict[str, Any]:
    """두 묶음을 나란히 돌린다(시험 프로세스는 한꺼번에 둘까지)."""
    began = time.monotonic()
    total: dict[str, Any] = {"count": 0, "failed": [], "skipped": 0, "file_seconds": {}}
    with tempfile.TemporaryDirectory(prefix="break_check_") as temp:
        jobs = []
        try:
            for number, group in enumerate(split_two(files, weights)):
                xml, log = Path(temp) / f"{number}.xml", open(Path(temp) / f"{number}.log", "wb")
                command = [sys.executable, "-m", "pytest", *PYTEST_OPTIONS, f"--junitxml={xml}", *group]
                jobs.append((subprocess.Popen(command, cwd=tree, env=test_env(), stdout=log, stderr=log), xml, log))
            for process, xml, log in jobs:
                code = process.wait(timeout=RUN_TIMEOUT_SECONDS)
                log.close()
                if code not in (0, 1, 2) or not xml.is_file():
                    tail = Path(log.name).read_text(encoding="utf-8", errors="replace")[-1500:]
                    raise RuntimeError(f"pytest 가 {code} 로 끝났습니다.\n{tail}")
                part = read_junit(tree, xml)
                for key in ("count", "failed", "skipped"):
                    total[key] += part[key]
                total["file_seconds"].update(part["file_seconds"])
        finally:
            for process, _, log in jobs:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                log.close()
    total["failed"] = sorted(set(total["failed"]))
    total["seconds"] = round(time.monotonic() - began, 1)
    return total


# ── 돌리기 명령 ────────────────────────────────────────────────────────

def save(path: Path, data: dict[str, Any]) -> None:
    """결과를 파일에 쓴다. 건이 끝날 때마다 써서 중간에 멈춰도 앞의 결과가 남는다."""
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def run_clean(tree: Path, files: list[str]) -> dict[str, Any]:
    """망가뜨리지 않은 상태로 한 번 돌린다. 여기서 빨간 시험은 기준에서 뺀다."""
    problem = app_starts(tree)
    if problem:
        raise RuntimeError(f"망가뜨리기 전부터 앱이 켜지지 않습니다.\n{problem}")
    result = run_tests(tree, files, {})
    result["file_seconds"] = {k: round(v, 2) for k, v in sorted(result["file_seconds"].items())}
    return result


def named_tests(tree: Path, case: dict[str, Any]) -> list[str]:
    """그 건에 따로 적어 둔 시험 파일(지키는 시험 · 더 돌려 보는 시험) 가운데 지금 있는 것."""
    return [f for f in case["guards"] + case.get("extra", []) if (tree / f).is_file()]


def run_case(tree: Path, case: dict[str, Any], base: list[str], clean: dict[str, Any]) -> dict[str, Any]:
    """한 건을 망가뜨리고 돌린 뒤 되돌린다."""
    files = list(dict.fromkeys(base + named_tests(tree, case)))
    row: dict[str, Any] = {"title": case["title"], "file": case["file"], "guards": case["guards"], "extra": case.get("extra", []),
                           "missing_files": [f for f in case["guards"] + case.get("extra", []) if not (tree / f).is_file()],
                           "pin": bool(case.get("pin")), "files": files, "failed": []}
    began = time.monotonic()
    with Broken(tree, case) as broken:
        row["line"] = broken.line
        row["app_error"] = app_starts(tree)
        if row["app_error"] is None:
            result = run_tests(tree, files, clean["file_seconds"])
            row["count"] = result["count"]
            row["failed"] = [n for n in result["failed"] if n not in set(clean["failed"])]
    row["seconds"] = round(time.monotonic() - began, 1)
    return row


def command_run(args: argparse.Namespace) -> int:
    """``run`` — 깨끗한 상태로 한 번, 그다음 건마다 한 번씩 돌린다."""
    tree, out = Path(args.tree).resolve(), Path(args.out).resolve()
    dirty = git(tree, "status", "--short")
    if dirty:
        print(f"작업 폴더가 깨끗하지 않아 시작하지 않았습니다. 먼저 되돌려 주세요.\n{dirty}")
        return 2
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    base = [f for f in read_tests(Path(args.tests)) if (tree / f).is_file()]
    only = [x.strip() for x in args.only.split(",") if x.strip()]
    unknown = set(only) - {c["id"] for c in cases} - {"clean"}
    if unknown:
        print(f"없는 건 번호입니다: {', '.join(sorted(unknown))}")
        return 2
    for case in cases:  # 돌리기 전에 자리를 모두 확인한다
        Broken(tree, case).changed()
    commit = git(tree, "rev-parse", "HEAD")
    data = json.loads(out.read_text(encoding="utf-8")) if only and out.is_file() else {}
    if data and data["commit"] != commit:
        print("결과 파일이 다른 커밋에서 만든 것이라 이어 적을 수 없습니다. --out 을 새 파일로 주세요.")
        return 2
    data = data or {"commit": commit, "base_tests": base, "clean": None, "cases": {}}
    everything = list(dict.fromkeys(base + [f for c in cases for f in named_tests(tree, c)]))
    if data["clean"] is None or "clean" in only or not only:
        print(f"망가뜨리지 않은 상태로 시험 파일 {len(everything)}개를 돌립니다.", flush=True)
        data["clean"] = run_clean(tree, everything)
        save(out, data)
        print(f"  시험 {data['clean']['count']}개, 빨간 것 {len(data['clean']['failed'])}개, {data['clean']['seconds']}초", flush=True)
    for case in cases:
        if only and case["id"] not in only:
            continue
        row = run_case(tree, case, base, data["clean"])
        data["cases"][case["id"]] = row
        data["finished_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        save(out, data)
        state = "앱이 켜지지 않음" if row["app_error"] else (f"시험 {len(row['failed'])}개가 잡음" if row["failed"] else "못 잡음")
        print(f"{case['id']:>4}  {state}  {row['seconds']}초  {case['title']}", flush=True)
    return 0


# ── 표 만들기 ──────────────────────────────────────────────────────────

def by_file(names: list[str]) -> dict[str, int]:
    """시험 이름들을 파일마다 센다."""
    out: dict[str, int] = {}
    for name in names:
        file = name.split("::")[0]
        out[file] = out.get(file, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def short(file: str) -> str:
    """시험 파일 이름에서 늘 같은 앞뒤 글자를 뗀다."""
    return Path(file).stem.removeprefix("test_production_")


def counted(names: list[str]) -> str:
    """``이름 3 · 이름 1`` 꼴."""
    return " · ".join(f"{short(f)} {n}" for f, n in by_file(names).items()) or "없음"


def missed_reason(row: dict[str, Any]) -> str:
    """못 잡은 건 옆에 적을 글."""
    if row["pin"]:
        return "지금은 안 잡힘 — 못 박는 시험이 생기면 다시 봄"
    return f"시험 파일 {len(row['files'])}개를 돌렸지만 모두 초록"


def command_table(args: argparse.Namespace) -> int:
    """``table`` — 결과를 사람이 읽을 표로 쓴다."""
    data = json.loads(Path(args.result).read_text(encoding="utf-8"))
    clean, base = data["clean"], set(data["base_tests"])
    rows = [(k, v) for k, v in data["cases"].items() if not v["app_error"]]
    missed = [(k, v) for k, v in rows if not v["failed"]]
    lines = ["# 망가뜨려 보기 결과", "",
             f"- 커밋 `{data['commit']}`",
             f"- 망가뜨리지 않은 상태: 시험 {clean['count']}개, 빨간 것 {len(clean['failed'])}개, {clean['seconds']}초",
             f"- 망가뜨린 것 {len(rows)}건, 잡은 것 {len(rows) - len(missed)}건, 아무도 못 잡은 것 {len(missed)}건",
             f"- 건마다 바탕 시험 파일 {len(base)}개와 그 건을 지키는 시험 파일, 더 찾아본 시험 파일을 함께 돌렸다.",
             "- 시험 파일 이름은 앞의 `test_production_` 을 떼고 적었다. 이름 뒤 숫자는 빨개진 시험 수다.", "",
             "## 지금 아무도 못 잡는 것", ""]
    lines += [f"- **{k}** {v['title']} (`{v['file']}:{v['line']}`) — {missed_reason(v)}" for k, v in missed] or ["없음"]
    lines += ["", "## 시험 하나만 잡는 것(이 시험을 지우거나 합칠 때 특히 조심)", ""]
    lines += [f"- **{k}** {v['title']} — `{v['failed'][0]}`" for k, v in rows if len(v["failed"]) == 1] or ["없음"]
    lines += ["", "## 건마다", "", "| 번호 | 망가뜨린 것 | 자리 | 지키는 시험이 잡았나 | 바탕 시험 파일에서 잡은 것 | 더 찾아본 파일에서 잡은 것 |",
              "|---|---|---|---|---|---|"]
    for key, row in rows:
        guards = [n for n in row["failed"] if n.split("::")[0] in row["guards"]]
        extra = [n for n in row["failed"] if n.split("::")[0] in row["extra"] and n not in guards]
        inside = [n for n in row["failed"] if n.split("::")[0] in base]
        answer = "정해 둔 시험이 없음" if not row["guards"] else (f"잡음: {counted(guards)}" if guards else "**못 잡음**")
        silent = [short(g) for g in row["guards"] if guards and g not in by_file(guards)]
        answer += f"<br>안 잡은 파일: {' · '.join(silent)}" if silent else ""
        lines.append(f"| {key} | {row['title']} | `{row['file']}:{row['line']}` | {answer} | "
                     f"{f'{len(inside)}개: {counted(inside)}' if inside else '없음'} | {counted(extra) if row['extra'] else ''} |")
    if clean["failed"]:
        lines += ["", "## 망가뜨리기 전부터 빨간 시험(기준에서 뺌)", "", *[f"- `{n}`" for n in clean["failed"]]]
    broken = [(k, v) for k, v in data["cases"].items() if v["app_error"]]
    if broken:
        lines += ["", "## 앱이 켜지지 않아 돌리지 못한 것", "", *[f"- {k} {v['title']}" for k, v in broken]]
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


# ── 견주기 ─────────────────────────────────────────────────────────────

def compare_case(key: str, before: dict[str, Any], after: Optional[dict[str, Any]]) -> int:
    """한 건을 견주어 줄어든 것을 보여 주고, 빠진 시험 수를 돌려준다."""
    if after is None or after["app_error"]:
        print(f"{key}: 뒤 결과가 없습니다. 이 건을 다시 돌려 주세요.")
        return 1
    old, new = set(before["failed"]), set(after["failed"])
    lost = sorted(old - new)
    if not lost:
        print(f"{key}: 그대로 잡습니다({len(old)}개 → {len(new)}개).")
        return 0
    moved_to = {name.split("::")[-1]: name for name in new - old}
    gone = [n for n in lost if n.split("::")[-1] not in moved_to]
    verdict = "이제 아무도 못 잡습니다" if not new else ("빠진 시험이 있습니다" if gone else "파일만 옮겨 갔습니다")
    print(f"{key}: {verdict}({len(old)}개 → {len(new)}개). {before['title']}")
    files = sorted(set(by_file(lost)) - set(by_file(sorted(new))))
    if files:
        print(f"    더는 잡지 못하는 파일: {', '.join(files)}")
    skipped = sorted(set(by_file(lost)) - set(after["files"]))
    if skipped:
        print(f"    뒤에는 돌리지 않은 파일: {', '.join(skipped)}")
    for name in lost:
        target = moved_to.get(name.split("::")[-1])
        print(f"    {'옮김' if target else '빠짐'}  {name}{f'  →  {target}' if target else ''}")
    return len(gone)


def command_compare(args: argparse.Namespace) -> int:
    """``compare`` — 앞뒤 결과를 건마다 견준다."""
    before, after = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (args.before, args.after))
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    lost = sum(compare_case(k, row, after["cases"].get(k)) for k, row in before["cases"].items() if not only or k in only)
    red = sorted(set(after["clean"]["failed"]) - set(before["clean"]["failed"]))
    for name in red:
        print(f"망가뜨리지 않았는데 새로 빨간 시험: {name}")
    print("줄어든 것이 없습니다." if not lost and not red else f"빠진 시험 {lost}개, 새로 빨간 시험 {len(red)}개. 하나씩 확인해 주세요.")
    return 1 if lost or red else 0


def main() -> int:
    """명령줄을 읽고 맡은 명령을 부른다."""
    parser = argparse.ArgumentParser(description="앱 코드를 일부러 망가뜨려 시험이 잡는지 본다.")
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser("run", help="망가뜨려 보고 결과를 적는다")
    run.add_argument("--tree", required=True, help="버려도 되는 작업 폴더")
    run.add_argument("--out", required=True, help="결과를 적을 json 파일(작업 폴더 밖)")
    run.add_argument("--tests", required=True, help="건마다 함께 돌릴 시험 목록 파일")
    run.add_argument("--cases", default=str(Path(__file__).with_name("cases.json")), help="망가뜨릴 건 목록")
    run.add_argument("--only", default="", help="고른 건만(쉼표로 나눔, 예: 4,6a)")
    run.set_defaults(call=command_run)
    table = commands.add_parser("table", help="결과를 표로 쓴다")
    table.add_argument("--result", required=True)
    table.add_argument("--out", required=True)
    table.set_defaults(call=command_table)
    compare = commands.add_parser("compare", help="앞뒤 결과를 견준다")
    compare.add_argument("--before", required=True)
    compare.add_argument("--after", required=True)
    compare.add_argument("--only", default="", help="고른 건만(쉼표로 나눔)")
    compare.set_defaults(call=command_compare)
    args = parser.parse_args()
    return args.call(args)


if __name__ == "__main__":
    sys.exit(main())
