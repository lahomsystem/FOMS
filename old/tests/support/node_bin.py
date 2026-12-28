"""node 실행 파일 경로 — 본문이 같던 `_node` 복사본을 한 곳으로 모았다."""

import shutil


def node_path():
    """PATH 의 node 경로를 돌려준다(없으면 시험 실패)."""
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    return node
