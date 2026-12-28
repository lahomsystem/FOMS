"""JS 원문을 시험에서 다루는 도우미 — 함수 하나 뜯어내기 · node 로 식 계산하기(복사본을 모았다)."""

from __future__ import annotations

import json
import subprocess


def extract_function(source: str, name: str) -> str:
    """JS 원문에서 함수 하나를 통째로 뜯어낸다(중괄호 균형으로 끝을 찾는다).

    즉시실행 IIFE 는 통째로 Node 에서 돌지 않으므로(`document` 를 만진다), 규칙만 실제 실행으로
    못박을 때 함수 하나만 떼어낸다.

    Returns:
        `function name(...) { ... }` 원문.
    """
    start = source.index("function " + name + "(")
    depth = 0
    for index in range(source.index("{", start), len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise AssertionError(name + " 함수의 끝을 못 찾았다")


def node_eval(view_path, expr: str, data: object = None):
    """`view_path` JS 를 `v` 로, `data` 를 JSON 으로 싣고 `expr` 를 node 로 계산해 JSON 으로 돌려받는다."""
    script = (f"const v = require({json.dumps(str(view_path))});"
              f"const data = {json.dumps(data, ensure_ascii=False)};"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60,
                         check=True).stdout
    return json.loads(out)
