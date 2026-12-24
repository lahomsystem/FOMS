"""지시서에 넣을 공용 도우미 표: 날짜 · 영업일 · 주소 자리의 작은 공개 함수 전부 + 여러 파일이 쓰는 작은 공개 함수."""
import ast
import collections
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
floor = int(sys.argv[2])
ALWAYS = ("foms/services/datetime_kst.py", "foms/services/common/business_calendar.py", "foms/services/common/address_query.py")
trees = {}
for path in sorted((root / "foms").rglob("*.py")):
    try:
        trees[path.relative_to(root).as_posix()] = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        pass
defs = {}
for rel, tree in trees.items():
    mod = rel[:-3].replace("/", ".").removesuffix(".__init__")
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_") and not n.decorator_list and n.end_lineno - n.lineno < 40:
            doc = (ast.get_docstring(n) or "").strip().splitlines()
            args = ", ".join(a.arg for a in n.args.args)
            defs[(mod, n.name)] = (rel, n.lineno, args, doc[0] if doc else "")
users = collections.defaultdict(set)
for rel, tree in trees.items():
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and not n.level:
            for a in n.names:
                if (n.module, a.name) in defs:
                    users[(n.module, a.name)].add(rel)
rows = collections.defaultdict(list)
for key, (rel, line, args, doc) in defs.items():
    if rel in ALWAYS or len(users[key]) >= floor:
        rows[rel].append((line, key[1], args, doc))
for rel in sorted(rows, key=lambda r: (r not in ALWAYS, r)):
    print(f"- {rel}")
    for line, name, args, doc in sorted(rows[rel]):
        print(f"  - {name}({args[:46]}) :{line} {doc[:72]}")
