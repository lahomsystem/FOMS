"""제품 파일을 업무 구역으로 나누고, 구역마다 크기를 센다.

    python -X utf8 tools/qa/areas.py [--root <코드 폴더>] [--list <구역 이름>]

새 코드 폴더는 그 구역이 `__init__.py` 에 적은 OLD_AREA 를 따른다. 나머지는 파일 길에 든 낱말을 위에서부터 맞춰 보고 처음 맞는 구역에 넣는다.
시험은 그 파일 이름에 든 낱말로만 나눈 어림값이다.
"""
from __future__ import annotations

import argparse
import ast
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
ROOTS = {"app.py", "db.py", "models.py", "run.py", "wdcalculator_db.py", "wdcalculator_models.py"}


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
    """파일 길에 맞는 구역 이름."""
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--list")
    a = ap.parse_args()
    total: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for name in tracked(a.root):
        kind = Path(name).suffix.lstrip(".")
        test = name.startswith("tests/") and Path(name).name.startswith("test_") and kind == "py"
        if not test and not is_product(name):
            continue
        area = area_of(Path(name).name if test else name, a.root)
        if a.list == area and not test:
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
