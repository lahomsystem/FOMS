"""node 로 순수 함수 부르기 · HTML 점검 돌리기 — 본문이 같던 `_node` 복사본을 한 곳으로 모았다."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest


def node_eval(view, expr: str, data: object = None):
    """node 로 순수 함수를 부른다 — 값은 표준 입력으로(명령 줄 길이 상한을 넘지 않게)."""
    script = (f"const v = require({json.dumps(str(view))});"
              "const data = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], input=json.dumps(data, ensure_ascii=False), capture_output=True,
                         text=True, encoding="utf-8", timeout=60, check=True).stdout
    return json.loads(out)


def node_html_check(node_check, root, tmp_path, page: str, want: dict) -> None:
    """page 를 임시 HTML 로 저장하고 node 점검 스크립트에 넘긴다(node 가 없으면 건너뜀)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    path = tmp_path / f"{want['mode']}.html"
    path.write_text(page, encoding="utf-8")
    proc = subprocess.run([node, str(node_check), str(path), json.dumps(want, ensure_ascii=False)], capture_output=True, text=True,
                          encoding="utf-8", timeout=60, cwd=str(root))
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
