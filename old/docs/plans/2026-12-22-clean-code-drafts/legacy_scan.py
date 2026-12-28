"""옛 코드 후보 찾기 — 아무도 부르지 않는 것과, 옛 길 · 새 길을 고르는 스위치를 모은다.

    python -X utf8 legacy_scan.py --out <폴더>        # 저장소 맨 위에서

글자가 어디에도 나오지 않는다는 뜻일 뿐이다. 지우기 전에 반드시 한 곳씩 열어 확인한다.
나오는 파일: switches.txt(스위치) · templates.txt · static.txt · routes.txt · columns.txt · scripts.txt · packages.txt
"""
from __future__ import annotations

import argparse
import ast
import importlib
import importlib.metadata as metadata
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ENV_NAME = re.compile(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)+")
TOKEN = re.compile(r"[A-Za-z0-9_\-]+")
ROOT_FILES = ("app.py", "db.py", "models.py", "run.py", "wdcalculator_db.py", "wdcalculator_models.py")
SWITCH = re.compile(r"_(ENABLED|DISABLED|COHORT|MODE|ON|OFF|FLAG|V2|V3|WATCHDOG|LANE)(_|$)")


def tracked(*folders: str) -> list[Path]:
    """git 이 관리하는 파일."""
    done = subprocess.run(["git", "-c", "core.quotepath=false", "ls-files", *folders], capture_output=True, text=True, encoding="utf-8")
    return [Path(line) for line in done.stdout.splitlines() if line]


def read(path: Path) -> str:
    """글자로 읽는다. 그림 같은 파일은 빈 글로 본다."""
    try:
        return path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return ""


def switches(product: dict[Path, str], everything: dict[Path, str]) -> list[str]:
    """환경 변수를 읽는 곳. 이름 · 읽는 자리 · 그 이름이 나오는 다른 곳의 수."""
    places: dict[str, set[str]] = defaultdict(set)
    for path, text in product.items():
        if path.suffix != ".py" or "env" not in text.lower():
            continue
        tree = ast.parse(text)
        named = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                if ENV_NAME.fullmatch(node.value.value):
                    named.update({t.id: node.value.value for t in node.targets if isinstance(t, ast.Name)})
        for node in ast.walk(tree):
            args = node.args if isinstance(node, ast.Call) else [node.slice] if isinstance(node, ast.Subscript) else []
            holder = ast.unparse(node.func if isinstance(node, ast.Call) else node.value) if args else ""
            if not args or not re.search(r"env|flag|truthy|_on\b|enabled", holder, re.I):
                continue
            for arg in args[:2]:
                value = arg.value if isinstance(arg, ast.Constant) else named.get(getattr(arg, "id", ""))
                if isinstance(value, str) and ENV_NAME.fullmatch(value):
                    default = ast.unparse(args[1])[:30] if len(args) > 1 and arg is args[0] else ""
                    places[value].add(f"{path.as_posix()}:{node.lineno}" + (f" (기본 {default})" if default else ""))
    rows = []
    for name in sorted(places, key=lambda n: (not SWITCH.search(n), n)):
        docs = sum(name in t for p, t in everything.items() if p.parts[0] == "docs")
        tests = sum(name in t for p, t in everything.items() if p.parts[0] == "tests")
        rows.append(f"{'스위치' if SWITCH.search(name) else '값    '} {name}  문서 {docs} · 시험 {tests}\n      " + "\n      ".join(sorted(places[name])))
    return rows


def unnamed_files(files: list[Path], strip: str, product: dict[Path, str]) -> list[str]:
    """다른 제품 파일 어디에도 경로가 나오지 않는 파일. 파일 이름만 나오면 따로 적는다."""
    whole = "\n".join(text for path, text in product.items())
    rows = []
    for path in files:
        inside = path.relative_to(strip).as_posix()
        own = read(path)
        if whole.count(inside) - own.count(inside) > 0:
            continue
        bare = whole.count(path.name) - own.count(path.name)
        rows.append(f"{len(own.splitlines()):>6}줄  {path.as_posix()}" + (f"   (이름만 {bare}번 나옴)" if bare else ""))
    return rows


def routes(app, product: dict[Path, str]) -> list[str]:
    """주소마다: 화면 · JS · 안드로이드 · 다른 파이썬이 부르는 흔적이 없는 것."""
    called = set(re.findall(r"url_for\(\s*['\"]([\w.]+)['\"]", "\n".join(product.values())))
    tokens = {path: set(TOKEN.findall(text)) for path, text in product.items() if path.suffix in {".js", ".html", ".kt", ".java", ".xml"}}
    rows = []
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        parts = [p for p in re.sub(r"<[^>]*>", "", rule.rule).split("/") if p]
        if rule.endpoint in called or rule.endpoint == "static" or not parts:
            continue
        if any(all(part in found for part in parts) for found in tokens.values()):
            continue
        view = app.view_functions[rule.endpoint]
        rows.append(f"{','.join(sorted(rule.methods - {'HEAD', 'OPTIONS'})):<10} {rule.rule}  ← {view.__module__}.{view.__name__}")
    return rows


def columns(product: dict[Path, str]) -> list[str]:
    """모델 칸 가운데 모델 파일 밖의 제품 코드에 이름이 한 번도 안 나오는 것."""
    outside = set()
    for path, text in product.items():
        if path.name not in {"models.py", "wdcalculator_models.py"}:
            outside |= set(re.findall(r"\w+", text))
    rows = []
    for name in ("models.py", "wdcalculator_models.py"):
        for cls in [n for n in ast.parse(product[Path(name)]).body if isinstance(n, ast.ClassDef)]:
            lost = [t.id for n in cls.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                    and getattr(n.value.func, "id", "") in {"Column", "relationship", "mapped_column"}
                    for t in n.targets if isinstance(t, ast.Name) and t.id not in outside]
            if cls.name not in outside:
                rows.append(f"{name}  표 {cls.name} — 모델 이름이 제품 코드에 안 나옴")
            elif lost:
                rows.append(f"{name}  {cls.name}: {', '.join(lost)}")
    return rows


def scripts(everything: dict[Path, str]) -> list[str]:
    """scripts · tools 의 파일마다 누가 이름을 부르는지와 마지막 커밋 날."""
    log = subprocess.run(["git", "log", "--format=@%cs", "--name-only", "--", "scripts", "tools", "SCheduler", "data"], capture_output=True,
                         text=True, encoding="utf-8").stdout
    last, day = {}, ""
    for line in log.splitlines():
        if line.startswith("@"):
            day = line[1:]
        elif line:
            last.setdefault(line, day)
    groups = {"실행": ("foms", "app.py", "start.sh", "predeploy.sh", "Dockerfile", ".github", "railway.toml", "railway-worker.toml",
                      "railway-cron.toml", "railway-domain-sidefx.toml", ".claude", "scripts", "tools", "static", "templates"),
              "시험": ("tests",), "안내서": ("docs", "AGENTS.md", "CLAUDE.md", "README.md")}
    rows = []
    for path in [p for p in everything if p.parts[0] in {"scripts", "tools", "SCheduler", "data"} and p.name != "__init__.py"]:
        stem = path.stem if path.suffix == ".py" else path.name
        counts = {title: sum(stem in text for p, text in everything.items() if p.parts[0] in tops and p != path) for title, tops in groups.items()}
        rows.append((counts["실행"] > 0, last.get(path.as_posix(), "?"), f"{last.get(path.as_posix(), '?')}  실행 {counts['실행']} · 시험 {counts['시험']} · "
                     f"안내서 {counts['안내서']}  {len(everything[path].splitlines()):>5}줄  {path.as_posix()}"))
    return [row for _, _, row in sorted(rows)]


def packages(everything: dict[Path, str]) -> list[str]:
    """requirements 에 적혔지만 import 하는 곳이 없는 패키지."""
    imported = set()
    for path, text in everything.items():
        if path.suffix == ".py" and path.parts[0] != "docs":
            imported |= set(re.findall(r"^\s*(?:from|import)\s+(\w+)", text, re.M))
    modules = defaultdict(set)
    for module, owners in metadata.packages_distributions().items():
        for owner in owners:
            modules[owner.lower().replace("_", "-")].add(module)
    rows = []
    for name in ("requirements.txt", "requirements-dev.txt"):
        for line in read(Path(name)).splitlines():
            found = re.match(r"([A-Za-z0-9_.\-]+)(\[[^\]]*\])?\s*([=<>!~].*)?", line.split("#")[0].strip())
            if not found or not line.strip() or line.startswith(("#", "-")):
                continue
            package = found.group(1).lower().replace("_", "-")
            if not modules.get(package):
                rows.append(f"{name}  {line.strip()[:70]} — 이 컴퓨터에 설치되지 않아 모름")
            elif not modules[package] & imported:
                rows.append(f"{name}  {line.strip()[:70]} — import 하는 곳 없음")
    return rows


def main() -> int:
    """일곱 목록을 만들어 폴더에 적는다."""
    parser = argparse.ArgumentParser(description="옛 코드 후보 찾기")
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, os.getcwd())
    app = importlib.import_module("app").app
    everything = {p: read(p) for p in tracked() if p.suffix not in {".png", ".jpg", ".webp", ".ico", ".woff2", ".pdf", ".xlsx"}}
    product = {p: t for p, t in everything.items() if p.parts[0] in {"foms", "templates", "static", "android"} or p.as_posix() in ROOT_FILES}
    server = product | {p: t for p, t in everything.items() if p.parts[0] in {"tools", "scripts"}}
    lists = {
        "switches": switches(server, everything),
        "templates": unnamed_files([p for p in product if p.parts[0] == "templates"], "templates", server),
        "static": unnamed_files([p for p in tracked("static")], "static", server),
        "routes": routes(app, server),
        "columns": columns(server),
        "scripts": scripts(everything),
        "packages": packages(everything),
    }
    for name, rows in lists.items():
        (out / f"{name}.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
        print(f"{name:<10} {len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
