"""node 로 JS 점검 스크립트를 돌리는 도우미 — 여러 시험 파일의 같은 복사본(`_run` · `_node`)을 모았다."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run_node_check(check: Path, page: Path, steps: list[dict], **want) -> list[dict]:
    """``check`` 스크립트에 화면 파일 · 단계 · 기대값을 넘겨 돌리고 ``out`` 목록을 돌려준다."""
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(check), str(page), json.dumps({"steps": steps, **want}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["out"]


def run_page_check(check: Path, html: str, tmp_path: Path, want: dict) -> dict:
    """그린 화면(``html``)과 ``want`` 를 파일로 넘겨 ``check`` 를 돌리고 결과 전체를 돌려준다(서버 답이 길어 명령 줄에 못 싣는 점검)."""
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    page, spec = tmp_path / "page.html", tmp_path / "want.json"
    page.write_text(html, encoding="utf-8")
    spec.write_text(json.dumps(want, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run([node, str(check), str(page), str(spec)], capture_output=True, text=True,
                          encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def eval_in_node(script_path, expr: str):
    """``script_path`` 를 require 한 node 안에서 ``expr`` 를 계산해 JSON 으로 돌려받는다."""
    script = ("global.window={};global.document={querySelector(){return null}};"
              f"require({json.dumps(str(script_path))});"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60,
                         check=True).stdout
    return json.loads(out)
