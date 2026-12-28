"""훅이 쓰는 sha256 · sha1 — 파이썬 내장 구현을 먼저 쓴다(2026-12-17 훅 빠르게).

`hashlib` 은 불러올 때 OpenSSL(`_hashlib`) DLL 을 올린다. 훅 한 번에 약 8ms 로, 훅 시간의 5% 쯤이었다.
파이썬에 함께 들어 있는 `_sha2` · `_sha1`(3.12)은 DLL 없이 같은 알고리즘이라 값이 똑같다.
없는 파이썬(3.11 이하 등)이면 `hashlib` 으로 돌아간다.
"""
from __future__ import annotations

try:
    from _sha1 import sha1
    from _sha2 import sha256
except ImportError:  # pragma: no cover — 내장 모듈 이름이 다른 파이썬
    from hashlib import sha1, sha256

__all__ = ["sha1", "sha256"]
