"""시험 하나하나가 무엇을 확인하는지 나눈다: 동작을 돌려 보는가, 소스 글자만 읽는가.

쓰기: python test_kinds.py [--list <종류>] [폴더]
종류: 글자만(제품 파일을 글자로 읽어 있는지만 본다) · 동작(제품 코드를 부르거나 화면 · node 를 돌린다) · 섞임 · 그 밖
"""
import argparse, ast, collections, pathlib, re

PRODUCT = re.compile(r"(?:^|[/\\\"'])(?:foms|static|templates|scripts|tools|migrations|models\.py|app\.py|db\.py)(?:[/\\.\"']|$)")
READS = {"read_text", "getsource", "read_bytes"}
RUNS = {"test_client", "evaluate", "goto", "run", "Popen", "check_output", "render_template", "render_template_string", "render", "get_template", "from_string"}


def product_names(tree: ast.Module) -> set[str]:
    """제품 코드에서 가져온 이름(파일 전체)."""
    names = set()
    for node in ast.walk(tree):
        mod = getattr(node, "module", None) if isinstance(node, ast.ImportFrom) else None
        if mod and mod.split(".")[0] in {"foms", "models", "db", "app", "scripts", "tools", "wdcalculator_db", "wdcalculator_models"}:
            names |= {a.asname or a.name for a in node.names}
        if isinstance(node, ast.Import):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names if a.name.split(".")[0] in {"foms", "models", "db", "app", "tools", "scripts"}}
    return names


def facts(node: ast.AST, imported: set[str]) -> tuple[bool, bool, set[str]]:
    """(글자로 읽나, 돌려 보나, 쓰는 이름들)."""
    reads = runs = False
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}
    for call in (n for n in ast.walk(node) if isinstance(n, ast.Call)):
        f = call.func
        name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
        base = f
        while isinstance(base, (ast.Attribute, ast.Call)):
            base = base.value if isinstance(base, ast.Attribute) else base.func
        root = getattr(base, "id", "")
        if name in READS or (name == "open" and root == "open"):
            reads = True
        elif name in RUNS or root in imported or root in {"client", "page", "auth_client", "admin_client"} or name in {"post", "put", "patch", "delete"}:
            runs = True
        elif name == "get" and call.args and isinstance(call.args[0], (ast.Constant, ast.JoinedStr)) and str(getattr(call.args[0], "value", "/")).startswith("/"):
            runs = True
    return reads, runs, used


def classify(path: pathlib.Path, shared: dict) -> list[tuple[str, int, str]]:
    """파일 안 시험마다 (이름, 줄 수, 종류). 같은 파일의 도우미와 conftest 준비물까지 따라간다."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported = product_names(tree)
    local = dict(shared)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local[node.name] = facts(node, imported)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            for target in getattr(node, "targets", None) or [node.target]:
                if isinstance(target, ast.Name):
                    local[target.id] = facts(node.value, imported)
    out = []
    for node in ast.walk(tree):
        if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")):
            continue
        reads, runs, todo = facts(node, imported)
        seen = set()
        while todo:
            name = todo.pop()
            if name in seen or name not in local or name == node.name:
                continue
            seen.add(name)
            r, x, more = local[name]
            reads, runs, todo = reads or r, runs or x, todo | more
        kind = "섞임" if reads and runs else "글자만" if reads else "동작" if runs else "그 밖"
        out.append((node.name, node.end_lineno - node.lineno + 1, kind))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", default="tests", type=pathlib.Path)
    parser.add_argument("--list")
    args = parser.parse_args()
    count, lines, file_kinds, rows = collections.Counter(), collections.Counter(), collections.Counter(), []
    shared = {}
    for conf in args.folder.rglob("conftest.py"):
        tree = ast.parse(conf.read_text(encoding="utf-8")); names = product_names(tree)
        shared.update({n.name: facts(n, names) for n in tree.body if isinstance(n, ast.FunctionDef)})
    for path in sorted(args.folder.rglob("test_*.py")):
        found = classify(path, shared)
        for name, size, kind in found:
            count[kind] += 1; lines[kind] += size; rows.append((kind, path.as_posix(), name, size))
        kinds = {k for _, _, k in found}
        file_kinds[kinds.pop() if len(kinds) == 1 else "여러 종류" if kinds else "시험 없음"] += 1
    if args.list:
        [print(*r[1:]) for r in rows if r[0] == args.list]
        return
    print("시험", dict(count), "\n줄", dict(lines), "\n파일", dict(file_kinds))


if __name__ == "__main__":
    main()
