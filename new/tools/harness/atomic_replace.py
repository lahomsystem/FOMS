"""임시 파일을 제자리에 바꿔 넣는 공용 길 — Windows 잠금에 막히면 짧게 다시 시도한다.

백신 · 색인기 · 다른 훅이 막 쓴 파일을 잠깐 쥐고 있으면 Windows 에서 `os.replace` 가
`PermissionError`(WinError 5 · 32)로 실패한다. 훅 · 장부 · 로그의 원자적 쓰기는 모두 여기를 거친다.
합쳐서 약 1초(`ATTEMPTS` × `DELAY_SEC`) 안에 풀리지 않으면 예전처럼 그 예외를 그대로 올린다 —
호출한 쪽의 고장 기록 길이 그대로 받는다(2026-12-12 `bash_pre` 고장).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

#: 다시 시도하는 횟수(처음 시도 포함). 쉬는 시간 합은 (ATTEMPTS - 1) × DELAY_SEC ≈ 0.95초.
ATTEMPTS = 20
DELAY_SEC = 0.05


def _is_windows() -> bool:
    """Windows 인지 — 시험에서 바꿔 두 경우를 모두 본다."""
    return os.name == "nt"


def replace_with_retry(src: str | os.PathLike[str], dst: str | os.PathLike[str]) -> None:
    """`os.replace(src, dst)` 를 하되 Windows 에서 `PermissionError` 면 짧게 몇 번 다시 시도한다.

    Windows 가 아니면(POSIX 의 EACCES 는 잠금이 아니라 권한 문제) 다시 시도 없이 바로 올린다.

    파라미터: src 임시 파일 · dst 바꿔 넣을 자리.
    반환: 없음. 끝내 막히면 마지막 `PermissionError` 를 그대로 올린다(임시 파일은 호출한 쪽이 치운다).
    """
    attempts = ATTEMPTS if _is_windows() else 1
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(DELAY_SEC)


def discard(path: str | os.PathLike[str]) -> None:
    """임시 파일을 지운다. 이미 없거나 지울 수 없으면 조용히 넘어간다(원래 예외를 가리지 않으려고)."""
    try:
        os.unlink(path)
    except OSError:
        pass


def atomic_write_text(path: str | os.PathLike[str], text: str, *, tmp_suffix: str | None = None) -> None:
    """같은 폴더 임시 파일에 UTF-8 로 쓰고 `replace_with_retry` 로 바꿔 넣는다. 실패하면 임시 파일을 지운다.

    파라미터: path 최종 자리 · text 파일 전체 글 · tmp_suffix 임시 이름 꼬리(기본 `.<pid>.tmp`).
    반환: 없음.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + (tmp_suffix or f".{os.getpid()}.tmp"))
    try:
        tmp.write_text(text, encoding="utf-8", newline="")
        replace_with_retry(tmp, target)
    except BaseException:
        discard(tmp)
        raise
