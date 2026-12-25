"""AUDIT-LOG P4 C2 — 쓰기 라우트 감사 커버리지 스캐너.

운영 실측(2026-08-08)이 드러낸 것: 쓰기 라우트 172개 중 102개(59%)가 감사 기록을 전혀
남기지 않았다. 배선을 한 번 채워도 **새 라우트가 기록 없이 들어오면 커버리지는 다시
떨어진다**. 그래서 커버리지를 인벤토리로 고정하고 드리프트를 CI 에서 막는다
(선례: ``failopen_scan.py`` / ``order_mutation_writer_scan.py``).

**쓰기 라우트**: ``@<bp>.route(..., methods=[... POST|PUT|PATCH|DELETE ...])`` 로 등록된
함수. GET 전용 라우트는 대상이 아니다(열람 기록은 P4 D 단계 소관).

**분류**

* ``AUDITED`` — 라우트 본문이, 또는 같은 모듈 안에서 그 라우트가 부르는 함수가
  감사 writer 를 호출한다. 감사 writer 신호는 :data:`AUDIT_SIGNALS`
  (``log_access`` · ``SecurityLog`` · ``emit_attachment_event`` · ``log_security_event``).
* ``EXEMPT`` — 기록할 가치가 없다고 판단해 allowlist 에 사유와 함께 올린 라우트
  (계산기 프리뷰·자동저장 draft·조회성 POST 등). "원장 도배 방지"가 이유다.
* ``UNAUDITED`` — 위 둘 중 어느 것도 아닌 쓰기 라우트. 시험 코드의 ``_KNOWN_UNAUDITED``
  (``tests/domains/test_audit_coverage_inventory.py``)에 이름으로 핀 되고,
  **그 밖에 새로 생기면 게이트가 red** 다(줄어드는 것은 언제나 허용).

호출 추적은 같은 모듈 안 고정점 + **``foms/`` 안 import 를 따라 :data:`MAX_DEPTH` 단계**
까지 본다. 얇은 위임 래퍼(``foms/api/orders/__init__.py`` 가 ``field_update.py`` 의
``*_response`` 를 부르는 구조)를 기록 없음으로 오판하지 않기 위해서다. 패키지 밖(서드파티)
호출은 따라가지 않는다.

새 구역의 함수(``foms/areas/``)는 옛 주소를 이어받아 데코레이터가 없다. 어느 쓰기 주소를 대신하는지는
:mod:`tools.harness.audit_new_areas` 가 구역의 표를 읽어 잇는다.

수치 보기(인벤토리는 2026-11-30 부터 커밋하지 않는다 — 시험이 그 자리에서 훑는다)::

    python tools/harness/audit_coverage_scan.py
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, deque
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from tools.harness.audit_new_areas import WRITE_METHODS, new_addresses, route_methods  # noqa: E402 — 바로 실행해도 저장소의 모듈을 찾게 한 뒤에 부른다

FOMS_DIR = REPO_ROOT / "foms"
ALLOWLIST_PATH = REPO_ROOT / "docs" / "harness" / "foms_audit_coverage_allowlist.json"

#: 감사 원장(``security_logs``)에 행을 남기는 호출 이름. 이 중 하나에 도달하면 AUDITED.
AUDIT_SIGNALS = frozenset({
    "log_access",
    "SecurityLog",
    "emit_attachment_event",
})

CLASSIFICATIONS = ("AUDITED", "EXEMPT", "UNAUDITED")


def _calls(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[bool, set[tuple[str | None, str]]]:
    """함수 본문이 감사 writer 를 바로 부르는지와, 따라가 볼 이름들. ``함수`` 는 ``(None, 함수)``, ``앞.함수()`` 는 ``(앞, 함수)`` 다.

    데코레이터는 보지 않는다. ``@role_required`` 는 막힌 사람만 기록하므로, 세면 저장 기록이 없어도 있는 것이 된다.
    부르지 않고 이름만 넘긴 함수도 모은다. ``{"approve": approve}[action]()`` 처럼 골라 부르는 자리가 있다.
    """
    names: set[tuple[str | None, str]] = set()
    is_recorded = False
    for child in (inner for line in node.body for inner in ast.walk(line)):
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
            names.add((None, child.id))
        elif isinstance(child, ast.Call):
            func = child.func
            is_recorded |= (func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")) in AUDIT_SIGNALS
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
                names.add((func.value.id, func.attr))
    return is_recorded, names


#: import 를 따라 들어갈 최대 깊이(순환·비용 상한). 얇은 위임 래퍼는 1~2 로 충분하다.
MAX_DEPTH = 4


def _module_functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    """모듈 안 함수 정의(중첩 포함)를 이름으로 색인한다.

    :param tree: 모듈 AST.
    :return: ``{함수명: 정의 노드}`` (동명이인은 마지막 정의가 이긴다 — 스캐너 보수성).
    """
    found: dict[str, ast.FunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[node.name] = node
    return found


def _resolve_import_target(path: Path, node: ast.ImportFrom) -> Path | None:
    """``from ... import`` 가 가리키는 ``foms/`` 안 모듈 파일을 찾는다.

    :param path: import 를 담고 있는 모듈 파일 경로.
    :param node: ImportFrom 노드.
    :return: 대상 모듈 파일 경로. 패키지 밖이거나 찾지 못하면 ``None``.
    """
    if node.level:  # 상대 import — 현재 패키지 기준으로 올라간다.
        base = path.parent
        for _ in range(node.level - 1):
            base = base.parent
        parts = (node.module or "").split(".") if node.module else []
    else:
        parts = (node.module or "").split(".")
        if not parts or parts[0] != "foms":
            return None
        base = REPO_ROOT
    target = base.joinpath(*parts) if parts else base
    for candidate in (target.with_suffix(".py"), target / "__init__.py"):
        if candidate.exists():
            return candidate
    return None


def _submodule(package: Path, name: str) -> Path | None:
    """``from 묶음 import 이름`` 의 이름이 함수가 아니라 모듈일 때 그 파일."""
    if package.name != "__init__.py":
        return None
    for candidate in (package.parent / f"{name}.py", package.parent / name / "__init__.py"):
        if candidate.exists():
            return candidate
    return None


class _ModuleIndex:
    """모듈별 함수 색인·import 맵 캐시(파일 반복 파싱 방지)."""

    def __init__(self) -> None:
        self._trees: dict[Path, ast.Module] = {}
        self._modules: dict[Path, dict[str, Path]] = {}
        self._originals: dict[Path, dict[str, str]] = {}
        self._calls: dict[int, tuple[bool, set[tuple[str | None, str]]]] = {}
        self._functions: dict[Path, dict[str, ast.FunctionDef]] = {}
        self._imports: dict[Path, dict[str, Path]] = {}

    def load(self, path: Path) -> tuple[dict[str, ast.FunctionDef], dict[str, Path]]:
        """모듈의 ``(함수 색인, 이름→정의 모듈 경로)`` 를 돌려준다.

        :param path: 모듈 파일 경로.
        :return: 함수 색인과 import 맵.
        """
        if path in self._functions:
            return self._functions[path], self._imports[path]
        try:
            tree = self.tree(path)
        except (OSError, SyntaxError):
            self._modules[path] = {}
            self._originals[path] = {}
            self._functions[path] = {}
            self._imports[path] = {}
            return {}, {}
        functions = _module_functions(tree)
        imports: dict[str, Path] = {}
        modules: dict[str, Path] = {}
        originals: dict[str, str] = {}
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            target = _resolve_import_target(path, node)
            if target is None:
                continue
            for alias in node.names:
                name = alias.asname or alias.name
                imports[name] = target
                originals[name] = alias.name
                if (module := _submodule(target, alias.name)) is not None:
                    modules[name] = module
        self._functions[path] = functions
        self._imports[path] = imports
        self._modules[path] = modules
        self._originals[path] = originals
        return functions, imports

    def tree(self, path: Path) -> ast.Module:
        """파일을 읽은 구문 나무. 한 파일을 두 번 읽지 않는다."""
        if path not in self._trees:
            self._trees[path] = ast.parse(path.read_text(encoding="utf-8"))
        return self._trees[path]

    def calls(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[bool, set[tuple[str | None, str]]]:
        """:func:`_calls` 와 같다. 여러 라우트가 함께 부르는 함수를 한 번만 훑는다."""
        if id(node) not in self._calls:
            self._calls[id(node)] = _calls(node)
        return self._calls[id(node)]

    def modules(self, path: Path) -> dict[str, Path]:
        """``from 묶음 import 모듈`` 로 가져온 이름 → 그 모듈 파일."""
        self.load(path)
        return self._modules[path]

    def find(self, path: Path, name: str) -> tuple[Path, ast.FunctionDef] | None:
        """``path`` 에서 ``name`` 으로 부르는 함수의 정의. 별명과 다시 내보낸 이름은 끝까지 따라간다."""
        module: Path | None = path
        seen: set[tuple[Path, str]] = set()
        while module is not None and (module, name) not in seen:
            seen.add((module, name))
            functions, imports = self.load(module)
            if name in functions:
                return module, functions[name]
            module, name = imports.get(name), self._originals[module].get(name, name)
        return None


def _audit_reachable(start: ast.FunctionDef | ast.AsyncFunctionDef, path: Path, index: _ModuleIndex) -> bool:
    """감사 writer 호출에 도달하는지 따라간다(같은 모듈 고정점 + import 추적).

    :param start: 시작 함수 정의 노드.
    :param path: 시작 함수가 있는 모듈 경로.
    :param index: 모듈 색인 캐시.
    :return: 감사 writer 에 도달하면 True.
    """
    seen: set[int] = set()
    # 얕은 것부터 본다. 깊은 길로 먼저 닿으면 같은 함수를 얕은 길에서 다시 보지 않아 결과가 실행마다 달라진다.
    queue: deque[tuple[ast.FunctionDef | ast.AsyncFunctionDef, Path, int]] = deque([(start, path, 0)])
    while queue:
        node, node_path, depth = queue.popleft()
        if id(node) in seen:
            continue
        seen.add(id(node))
        is_recorded, names = index.calls(node)
        if is_recorded:
            return True
        modules = index.modules(node_path)
        for owner, name in names:
            inside = node_path if owner is None else modules.get(owner)
            found = index.find(inside, name) if inside else None
            if found is None:
                continue
            if found[0] == node_path:
                queue.appendleft((found[1], node_path, depth))
            elif depth < MAX_DEPTH:
                queue.append((found[1], found[0], depth + 1))
    return False


def _relative(path: Path) -> str:
    """저장소 기준 경로. 저장소 밖(시험용 견본)이면 절대 경로를 그대로 쓴다."""
    return (path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path).as_posix()


def _scan_file(path: Path, allow: dict[str, str], index: _ModuleIndex) -> list[dict[str, Any]]:
    """파일 1개의 쓰기 라우트를 분류한다.

    :param path: 대상 ``.py`` 경로.
    :param allow: ``"경로::엔드포인트" -> 사유`` allowlist.
    :param index: 모듈 색인 캐시.
    :return: 라우트 레코드 목록.
    """
    tree = index.tree(path)
    relative = _relative(path)
    records: list[dict[str, Any]] = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        methods: set[str] = set()
        for decorator in node.decorator_list:
            methods |= route_methods(decorator)
        if not methods & WRITE_METHODS:
            continue

        key = f"{relative}::{node.name}"
        if key in allow:
            classification = "EXEMPT"
        elif _audit_reachable(node, path, index):
            classification = "AUDITED"
        else:
            classification = "UNAUDITED"
        records.append({
            "path": relative,
            "endpoint": node.name,
            "lineno": node.lineno,
            "methods": sorted(methods & WRITE_METHODS),
            "classification": classification,
        })
    return records


def scan(allow: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """``foms/`` 전체의 쓰기 라우트를 스캔한다.

    :param allow: allowlist(생략 시 파일에서 읽는다).
    :return: ``(path, endpoint)`` 정렬된 레코드 목록.
    """
    allow = load_allowlist() if allow is None else allow
    index = _ModuleIndex()
    records: list[dict[str, Any]] = []
    for path in sorted(FOMS_DIR.rglob("*.py")):
        records.extend(_scan_file(path, allow, index))
    records.extend(scan_new_areas(REPO_ROOT, allow, index))
    records.sort(key=lambda r: (r["path"], r["endpoint"]))
    return records


def scan_new_areas(root: Path, allow: dict[str, str], index: _ModuleIndex) -> list[dict[str, Any]]:
    """새 구역이 이어받은 쓰기 주소를 분류한다.

    면제는 옛 함수의 까닭을 물려받는다. 다만 옛 함수가 실제로 기록을 남기면 물려받지 않는다.
    "기록은 아래 함수가 남긴다"며 면제한 자리에서 새 코드가 기록을 빠뜨려도 드러나야 하기 때문이다.
    """
    records = []
    for new in new_addresses(root, index):
        reason_from = new.old or new.view
        key = f"{_relative(reason_from.path)}::{reason_from.node.name}"
        old_records = new.old is not None and _audit_reachable(new.old.node, new.old.path, index)
        if _audit_reachable(new.view.node, new.view.path, index):
            classification = "AUDITED"
        elif key in allow and not old_records:
            classification = "EXEMPT"
        else:
            classification = "UNAUDITED"
        records.append({
            "path": _relative(new.view.path),
            "endpoint": new.view.node.name,
            "lineno": new.view.node.lineno,
            "methods": sorted(new.methods),
            "classification": classification,
            "replaces": key if new.old else None,
        })
    return records


def load_allowlist() -> dict[str, str]:
    """기록 면제 라우트 allowlist 를 읽는다.

    :return: ``"경로::엔드포인트" -> 사유``. 파일이 없으면 빈 dict.
    """
    if not ALLOWLIST_PATH.exists():
        return {}
    data = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    return {entry["key"]: entry["reason"] for entry in data.get("exempt", [])}


def build_inventory(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """스캔 결과를 인벤토리 문서 형태로 만든다.

    :param records: 스캔 레코드.
    :return: 인벤토리 dict(커밋하지 않는다).
    """
    records = list(records)
    counts = Counter(r["classification"] for r in records)
    audited = counts.get("AUDITED", 0)
    covered_base = len(records) - counts.get("EXEMPT", 0)
    return {
        "packet": "AUDIT-LOG-P4-C2",
        "summary": (
            "Write-route audit coverage inventory for foms/. Every POST/PUT/PATCH/DELETE route "
            "is classified AUDITED (reaches a security_logs writer) / EXEMPT (allowlisted as "
            "not worth recording) / UNAUDITED (writes without leaving a trace). The gate keeps "
            "the UNAUDITED set from growing: a new write route must either record who did it or "
            "be added to the allowlist with a reason."
        ),
        "scope": "foms/**.py",
        "audit_signals": sorted(AUDIT_SIGNALS),
        "baselines": {
            "total": len(records),
            "unaudited": counts.get("UNAUDITED", 0),
        },
        "classification_counts": {key: counts.get(key, 0) for key in CLASSIFICATIONS},
        "coverage_percent": round(100.0 * audited / covered_base, 1) if covered_base else 100.0,
        "unaudited_sites": [
            {"path": r["path"], "endpoint": r["endpoint"], "lineno": r["lineno"],
             "methods": r["methods"]}
            for r in records if r["classification"] == "UNAUDITED"
        ],
        "routes": records,
    }


def main() -> int:
    """CLI 진입점 — 수치를 찍는다.

    :return: 프로세스 exit code(항상 0 — 판정은 시험이 한다).
    """
    parser = argparse.ArgumentParser(description="쓰기 라우트 감사 커버리지 스캔")
    parser.add_argument("--check", action="store_true",
                        help="예전 호출과 맞추려고 남겼다 — 언제나 수치만 찍고 파일은 쓰지 않는다")
    parser.parse_args()

    inventory = build_inventory(scan())
    print(f"[audit-coverage] total={inventory['baselines']['total']} "
          f"unaudited={inventory['baselines']['unaudited']} "
          f"coverage={inventory['coverage_percent']}%")
    for site in inventory["unaudited_sites"]:
        print(f"  UNAUDITED {site['path']}::{site['endpoint']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
