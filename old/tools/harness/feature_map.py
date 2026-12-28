"""기능 이름 하나로 라우트 · 서비스 · 템플릿 · JS · CSS · 시험 경로와 줄 수를 한 장에 찍는다.

일꾼 브리프에 붙여, 일꾼이 셸로 파일을 뒤지는 값을 줄이려고 만들었다(2026-12-06 사용량 절반 설계서 §3 표 12번 —
4주 동안 일꾼 값의 15%가 `cat · grep · sed · ls` 로 파일을 찾는 셸 결과였다).

사용: python tools/harness/feature_map.py <기능 낱말> [낱말 ...] [--limit N]
  예) python tools/harness/feature_map.py shipment
      python tools/harness/feature_map.py drawing wizard --limit 20

찾는 법(읽기만 한다):
  1. `foms/platform/blueprints.py` 의 `from foms.… import …` 가운데 모듈 경로나 Blueprint 이름에 낱말이 든 것 → 그 모듈 파일.
  2. foms/ · templates/ · static/js/ · static/css/ · tests/ 아래 경로에 낱말이 모두 든 파일.
  3. 1 · 2 의 파이썬 파일이 `render_template("…")` 로 부르는 템플릿.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GROUPS = (
    ("라우트(web)", "foms/web", (".py",)),
    ("라우트(api)", "foms/api", (".py",)),
    ("서비스", "foms/services", (".py",)),
    ("저장 · 기반", "foms/persistence", (".py",)),
    ("기반(platform)", "foms/platform", (".py",)),
    ("템플릿", "templates", (".html",)),
    ("JS", "static/js", (".js",)),
    ("CSS", "static/css", (".css",)),
    ("시험", "tests", (".py",)),
)
IMPORT_RE = re.compile(r"from\s+(foms\.[\w.]+)\s+import\s+\(?([^)]*?)\)?\s*$", re.M | re.S)
RENDER_RE = re.compile(r"render_template\(\s*[\"']([^\"']+)[\"']")


def _lines(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def _module_file(mod: str) -> Path | None:
    base = ROOT.joinpath(*mod.split("."))
    for cand in (base.with_suffix(".py"), base / "__init__.py"):
        if cand.exists():
            return cand
    return None


def find(words: list[str]) -> set[Path]:
    words = [w.lower() for w in words]
    hits: set[Path] = set()
    bp_src = (ROOT / "foms/platform/blueprints.py").read_text(encoding="utf-8")
    for mod, names in IMPORT_RE.findall(bp_src):
        text = (mod + " " + names).lower()
        if all(w in text for w in words):
            f = _module_file(mod)
            if f:
                hits.add(f)
                if f.name == "__init__.py":
                    hits.update(p for p in f.parent.rglob("*.py") if "__pycache__" not in p.parts)
    for _label, top, exts in GROUPS:
        for p in (ROOT / top).rglob("*"):
            if p.suffix in exts and "__pycache__" not in p.parts:
                rel = p.relative_to(ROOT).as_posix().lower()
                if all(w in rel for w in words):
                    hits.add(p)
    for p in [h for h in hits if h.suffix == ".py" and "tests" not in h.relative_to(ROOT).parts]:
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for name in RENDER_RE.findall(src):
            t = ROOT / "templates" / name
            if t.exists():
                hits.add(t)
    return hits


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="기능 낱말 → 관련 파일 지도")
    ap.add_argument("words", nargs="+")
    ap.add_argument("--limit", type=int, default=30, help="묶음마다 찍을 최대 줄 수(줄 수 큰 순)")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    hits = find(args.words)
    print(f"# 파일 지도: {' '.join(args.words)} — {len(hits)}개 파일")
    for label, top, _exts in GROUPS:
        group = sorted(
            ((p, _lines(p)) for p in hits if p.relative_to(ROOT).as_posix().startswith(top + "/")),
            key=lambda x: -x[1],
        )
        if not group:
            continue
        total = sum(n for _p, n in group)
        print(f"\n## {label} — {len(group)}개 · {total:,}줄")
        for p, n in group[: args.limit]:
            print(f"{n:>6}  {p.relative_to(ROOT).as_posix()}")
        if len(group) > args.limit:
            print(f"   … {len(group) - args.limit}개 더(--limit 로 늘림)")
    return 0 if hits else 1


if __name__ == "__main__":
    raise SystemExit(main())
