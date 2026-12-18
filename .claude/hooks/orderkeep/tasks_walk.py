"""`tasks/` 감시 사진을 빨리 찍는다(2026-12-18 훅 빠르게 — 셸 명령 앞뒤 훅).

`os.walk` 와 같은 순서 · 같은 결과를 내되, 파일마다 들던 파이썬 쪽 비용을 뺐다.
예전에는 폴더마다 `abspath` · `normcase` · `relpath` · `Path` 를 만들었는데, 비교 보고서 폴더가 하루 100개 넘게 늘면서
(12-18 실측: 폴더 418개 · 사진 항목 783개) 이 비용이 셸 명령 앞뒤 훅 시간의 대부분이 됐다.

`os.walk`(Python 3.12, 위에서 아래로 · 링크 따라가지 않음)와 글자 그대로 같게 지키는 것:
- 폴더를 못 열거나 읽다 멈추면 그 폴더는 통째로 건너뛴다(파일도 아래 폴더도).
- 항목이 폴더인지는 `DirEntry.is_dir()` 로 가르고, 묻다 실패하면 파일로 친다.
- 아래 폴더는 거꾸로 쌓아 목록 순서대로 내려가고, 링크인 폴더(`os.path.islink`)로는 내려가지 않는다.
- 크기 · 고친 시각은 `DirEntry.stat()` 이 아니라 `os.stat` 으로 잰다 — 폴더 목록에 담긴 값은 늦게 바뀔 수 있다(NTFS).
"""
from __future__ import annotations

import os
from typing import Callable

#: 내려가지 않는 폴더 — Bash 앞 · 뒤 기록(창마다 바뀌어 감시할 것이 아니다).
SKIP_DIRS = ("bash_pre", "bash_post")


def snapshot(root: str, watched: Callable[[str], bool], image_ext: tuple[str, ...]) -> dict[str, list[int]]:
    """`root` 아래 `watched(<root 기준 / 경로>)` 인 파일의 `[크기, 고친 시각 ns]`. 이름이 `compare` 인 폴더 바로 아래
    사진(`image_ext`)은 뺀다. 열쇠 순서도 `os.walk` 를 돈 순서와 같다."""
    snap: dict[str, list[int]] = {}
    stack = [(root, "", os.path.basename(root) == "compare")]
    while stack:
        path, prefix, in_compare = stack.pop()
        try:
            with os.scandir(path) as it:
                entries = list(it)
        except OSError:
            continue
        subs: list[str] = []
        for entry in entries:
            try:
                is_dir = entry.is_dir()
            except OSError:
                is_dir = False
            name = entry.name
            if is_dir:
                if name not in SKIP_DIRS:
                    subs.append(name)
                continue
            if in_compare and name.lower().endswith(image_ext):
                continue
            rel = prefix + name
            if not watched(rel):
                continue
            try:
                st = os.stat(os.path.join(path, name))
            except OSError:
                continue
            snap[rel] = [st.st_size, st.st_mtime_ns]
        for name in reversed(subs):
            sub = os.path.join(path, name)
            if not os.path.islink(sub):
                stack.append((sub, prefix + name + "/", name == "compare"))
    return snap
