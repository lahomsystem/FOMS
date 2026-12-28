"""설명글만 고친 묶음에서 코드가 그대로인지 증명한다.

파이썬은 설명글(docstring)을 뺀 구문 트리(AST)가 같은지, JS · CSS 는 주석을 뺀 줄이 글자까지 같은지 본다.

    python -X utf8 same_code.py --old <옛 코드 폴더> --new . <파일 ...>

종료 코드: 0 모두 같음 · 1 다른 파일이 있음 · 2 읽지 못했거나 볼 줄 모르는 파일.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import re
import sys
from pathlib import Path

from pygments.lexers import CssLexer, JavascriptLexer
from pygments.token import Comment, String

_HOLDERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
#: 검사 도구가 읽는 주석. 설명처럼 보여도 지우면 검사 결과가 달라진다.
MARKS = re.compile(r"(?:#|//|/\*)\s*(?:noqa|failopen:|perf-ok|type: ignore|pragma|smoke-select:|eslint-|@ts-)[^\n]*")
_LEXERS = {".js": JavascriptLexer, ".css": CssLexer}


def python_code(text: str) -> list[str]:
    """설명글을 뺀 구문 트리를 한 줄씩 돌려준다. 설명글만 있던 몸통에는 ``pass`` 를 넣어 비교한다."""
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, _HOLDERS) and ast.get_docstring(node, clean=False) is not None:
            node.body = node.body[1:]
        if isinstance(node, _HOLDERS):
            node.body = [n for n in node.body if not isinstance(n, ast.Pass)] or [ast.Pass()]
    return ast.dump(tree, indent=1).splitlines()


def text_code(text: str, suffix: str) -> list[str]:
    """주석을 뺀 줄 가운데 빈 줄이 아닌 것만 돌려준다. 여러 줄 글자(백틱) 안의 빈 줄은 코드이므로 남긴다."""
    lexer = _LEXERS[suffix](stripnl=False, ensurenl=False)
    kept = "".join(
        "\n" * value.count("\n") if token in Comment else value.replace("\n\n", "\n␤\n␤\n") if token in String else value
        for token, value in lexer.get_tokens(text)
    )
    return [line.rstrip() for line in kept.splitlines() if line.strip()]


def code_of(path: Path) -> list[str]:
    """파일 하나에서 설명을 뺀 코드 줄을 돌려준다."""
    text = path.read_text(encoding="utf-8")
    code = python_code(text) if path.suffix == ".py" else text_code(text, path.suffix)
    return code + [f"도구가 읽는 주석: {line}" for line in sorted(MARKS.findall(text))]


def main() -> int:
    """파일마다 앞뒤를 비교해 다른 자리를 보여 준다."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, default=Path("."))
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    worst = 0
    for name in args.files:
        if Path(name).suffix not in {".py", *_LEXERS}:
            print(f"볼 줄 모르는 파일: {name}")
            worst = 2
            continue
        try:
            old, new = code_of(args.old / name), code_of(args.new / name)
        except (OSError, SyntaxError, UnicodeDecodeError) as error:
            print(f"읽지 못함: {name} — {error}")
            worst = 2
            continue
        if old == new:
            print(f"같음: {name}")
            continue
        worst = max(worst, 1)
        print(f"다름: {name}")
        shown = [line for line in difflib.unified_diff(old, new, lineterm="", n=0) if line[:3] not in {"---", "+++"}]
        print("\n".join("  " + line for line in shown[:12]))
    return worst


if __name__ == "__main__":
    sys.exit(main())
