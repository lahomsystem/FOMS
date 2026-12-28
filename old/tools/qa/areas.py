"""제품 파일을 업무 구역으로 나누고, 구역마다 크기를 센다.

    python -X utf8 tools/qa/areas.py [--root <코드 폴더>] [--list <구역 이름>] [--unowned]

파일의 주인은 `tools/qa/area_owners.tsv` 가 정한다. 두 구역이 나눠 갖는 파일은 줄이 둘 이상이고, 셀 때는 먼저 적힌 구역에 넣는다.
표에 없는 파일만 여기서 고른다. 새 코드 폴더는 그 구역이 `__init__.py` 에 적은 OLD_AREA 를 따르고, 나머지는 파일 길에 든 낱말을 위에서부터 맞춰 보고 처음 맞는 구역에 넣는다.
`--unowned` 는 표에 아직 없는 파일과 어림한 구역을 보여 준다. 표에 주인을 적으면 사라진다.
시험은 그 파일 이름에 든 낱말로만 나눈 어림값이다.
"""
from __future__ import annotations

import argparse
import ast
import csv
import re
import subprocess
from collections import defaultdict
from functools import cache
from pathlib import Path

AREAS = [  # (구역, 길에서 찾을 꼴) — 먼저 적은 쪽이 이긴다
    ("네이버", r"naver"),
    ("견적 계산기", r"wdcalc|estimate"),
    ("협력사", r"partner"),
    ("회사 지식", r"brain|ontology"),
    ("상담 AI · AI 직원", r"cs_agent|cs-agent|ai_staff|ai-staff|cs_draft|drawing_agent|cs_loop|cs_realtime|cs_image|evals"),
    ("수당 · 시공비", r"installer_pay|installer-pay|commission|my-statement"),
    ("채널톡", r"^(?!.*settle).*channel"),
    ("완료", r"completion|api/cs/dashboard\.py"),
    ("정산", r"settle"),
    ("시공", r"complete-gate"),
    ("주문", r"order_payment"),
    ("도면", r"drawing|wizard|(?<!re)quest(?!ion)|pen[-_]"),
    ("생산", r"production|factory|remake|packing|bom"),
    ("출고", r"shipment|shipping|dayoff|crew|schedule_recommend|load-(?:pick|split)"),
    ("시공", r"construction|installer"),
    ("AS", r"(?:^|[/_.-])(?:as|cs)(?=[/_.-])"),
    ("실측", r"measure|regional|metropolitan|map_|/map|erp_map|geocode|address"),
    ("알림", r"notif|push|alimtalk|kakao|notice|sms|alert"),
    ("파일 · 공유 링크", r"/files|storage|attach|upload|share|thumb|heic|photo|image|lightbox|camera"),
    ("관리자 · 기록", r"admin|audit|security_log|user[-_]|menu_config|rum|error_log|ops_|backup"),
    ("현황판 · 검색", r"dashboard|search|queue|read_model|history|grid|calendar"),
    ("주문", r"order|(?<!re)quest|erp_actions|erp_action|tasks|erp-date|erp_product|erp_sync|customer"),
]
SHARED = "공용 틀 · 로그인"
COMMON = ("foms/platform/", "foms/core/", "frontend/shell/")
NEW_CODE = re.compile(r"(?:foms/areas|frontend|templates)/([^/]+)/")
FRAME = "templates/partials/shared/"
ROOT = Path(__file__).resolve().parents[2]
TOP = ("foms", "templates", "static/js", "static/css")
ROOTS = {"app.py", "db.py", "models.py", "run.py", "wdcalculator_db.py", "wdcalculator_models.py", "static/sw.js"}
OWNERS = "tools/qa/area_owners.tsv"


@cache
def owners(root: Path) -> dict[str, list[str]]:
    """주인 표: 파일 → 구역 이름들. 표가 없는 폴더에서는 빈 표다."""
    table = root / OWNERS
    found: dict[str, list[str]] = defaultdict(list)
    if table.is_file():
        with table.open(encoding="utf-8", newline="") as lines:
            for row in csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE):
                found[row["파일"]].append(row["구역"])
    return dict(found)


@cache
def old_area(init: Path) -> str | None:
    """새 구역 꾸러미가 적어 둔 옛 구역 이름. 앱을 싣지 않으려고 글자로만 읽는다."""
    if not init.is_file():
        return None
    for node in ast.parse(init.read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "OLD_AREA" for t in node.targets):
            return ast.literal_eval(node.value)
    return None


def area_of(name: str, root: Path = ROOT) -> str:
    """파일의 구역 이름. 나눠 갖는 파일은 먼저 적힌 구역이다."""
    return areas_of(name, root)[0]


def areas_of(name: str, root: Path = ROOT) -> list[str]:
    """파일을 맡은 구역 모두. 나눠 갖는 파일은 둘 이상이다."""
    return owners(root).get(name) or [guess(name, root)]


def guess(name: str, root: Path = ROOT) -> str:
    """표에 없는 파일의 구역을 파일 길로 어림한다."""
    if name in ROOTS or name.startswith(COMMON):
        return SHARED
    folder = NEW_CODE.match(name)
    declared = folder and old_area(root / "foms/areas" / folder[1] / "__init__.py")
    if declared:
        return declared
    area = next((area for area, shape in AREAS if re.search(shape, name)), SHARED)
    # 틀 조각 폴더의 이름 shared 가 share 낱말에 걸린다. 다른 낱말에 먼저 걸린 구역 조각은 그대로 둔다.
    return SHARED if name.startswith(FRAME) and area == "파일 · 공유 링크" else area


def tracked(root: Path) -> list[str]:
    """git 이 관리하는 파일."""
    return subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, encoding="utf-8", check=True).stdout.splitlines()


def is_product(name: str) -> bool:
    """서비스가 실제로 쓰는 파일인가(시험 · 도구 · 남의 라이브러리는 아니다)."""
    return (Path(name).suffix in {".py", ".js", ".css", ".html"} and "/vendor/" not in name
            and (name in ROOTS or name.startswith(tuple(t + "/" for t in TOP))))


def unowned(root: Path) -> list[str]:
    """주인 표에 없는 제품 파일. 새 구역의 코드는 폴더가 주인을 말해 주므로 뺀다."""
    def in_new_area(name: str) -> bool:
        folder = NEW_CODE.match(name)
        return name.startswith(("foms/core/", "frontend/")) or bool(folder and (root / "foms/areas" / folder[1]).is_dir())

    return [f for f in tracked(root) if is_product(f) and f not in owners(root) and not in_new_area(f)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--list")
    ap.add_argument("--unowned", action="store_true")
    a = ap.parse_args()
    if a.unowned:
        for name in unowned(a.root):
            print(f"{name}\t{guess(name, a.root)}")
        return 0
    total: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for name in tracked(a.root):
        kind = Path(name).suffix.lstrip(".")
        test = name.startswith("tests/") and Path(name).name.startswith("test_") and kind == "py"
        if not test and not is_product(name):
            continue
        area = area_of(Path(name).name if test else name, a.root)
        if not test and a.list in areas_of(name, a.root):
            print(name)
        text = (a.root / name).read_text(encoding="utf-8-sig", errors="replace")
        row = total[area]
        row["시험" if test else kind] += text.count("\n")
        if test:
            continue
        row["파일"] += 1
        if kind == "py":
            nodes = list(ast.walk(ast.parse(text)))
            row["주소"] += len(re.findall(r"^\s*@\w+\.route\(", text, re.M))
            row["긴 함수"] += sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.end_lineno - n.lineno >= 50 for n in nodes)
            row["저장"] += len(re.findall(r"\.commit\(\)", text))
    if a.list:
        return 0
    cols = ["파일", "py", "js", "css", "html", "주소", "긴 함수", "저장", "시험"]
    print("| 구역 | 합계 줄 | " + " | ".join(cols) + " |\n|---|" + "---|" * (len(cols) + 1))
    size = lambda r: r["py"] + r["js"] + r["css"] + r["html"]
    for area, row in sorted(total.items(), key=lambda kv: size(kv[1])):
        print(f"| {area} | {size(row):,} | " + " | ".join(f"{row[c]:,}" for c in cols) + " |")
    print("합계", f"{sum(size(r) for r in total.values()):,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
