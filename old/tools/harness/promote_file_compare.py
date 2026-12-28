"""승격 대상 파일의 production 바탕 비교 (same / pin_only / differs).

``promote_completeness`` 가 patch-id 대신 파일 내용으로 "이미 들어감"을 판정할 때 쓴다.

화면 파일 버전 전환(2026-12-24)이 deploy 에만 있는 동안에는 템플릿 · 시험 수백 개가 운영과 글자가 다르다.
내용이 다른 것이 아니라 화면 파일을 부르는 방법만 다르므로 pin_only 로 본다(``_only_switched``).
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import tempfile


def _run(cwd: str, *args: str) -> subprocess.CompletedProcess[str]:
    """git 서브프로세스 실행."""
    return subprocess.run(
        list(args),
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


# 자산 핀: ``?v=<토큰>`` (템플릿·테스트 단언 공통). 토큰은 날짜+접미사라 사전순 최대가 최신.
PIN_RE = re.compile(r"\?v=([A-Za-z0-9_.-]+)")

FILE_SAME = "same"
FILE_PIN_ONLY = "pin_only"
FILE_DIFFERS = "differs"

# 버전 전환(커밋 열셋)의 바로 앞과 끝. 전환이 운영에 올라가면 두 쪽 글이 같아져 쓰이지 않는다.
SWITCH_BEFORE = "c4f20b2138d59668d9632efe607ca2e86c81b90f"
SWITCH_AFTER = "a04cd130f17a60d322d0daeb61e1b210a48d1a62"

_URL_FOR = re.compile(r"""url_for\(\s*['"]static['"]\s*,\s*filename\s*=\s*['"]([^'"]+)['"]"""
                      r"""(?:\s*,\s*v\s*=\s*['"][^'"]*['"])?\s*\)""")
_ASSET_URL = re.compile(r"""asset_url\(\s*['"]([^'"]+)['"]\s*\)""")
_PRINTED = re.compile(r"\{\{-?\s*(asset_url\('[^']+'\))\s*-?\}\}(?:\?v=(?:\{\{\s*\w+\s*\}\}|[A-Za-z0-9_.-]+))?")
_RAW_ADDRESS = re.compile(r"/static/([A-Za-z0-9_./-]+)\?v=[A-Za-z0-9_.-]+")
# 번호와, 시험이 번호 옆에 적는 내용 지문. 승격 때 도구가 올리므로 견줄 때는 지운다.
_NUMBERS = re.compile(r"""\b20\d{6}[a-z][a-z0-9]{0,4}\b|(?<=['"])[0-9a-f]{12}(?=['"])""")


def _blob_id(project_root: str, ref: str, path: str) -> str | None:
    """``ref:path`` blob 해시. 없으면 None."""
    proc = _run(
        project_root, "git", "rev-parse", "--verify", "--quiet", f"{ref}:{path}"
    )
    if proc.returncode != 0:
        return None
    return (proc.stdout or "").strip() or None


def _blob_text(project_root: str, ref: str, path: str) -> str | None:
    """``ref:path`` 내용. 없으면 None."""
    proc = _run(project_root, "git", "show", f"{ref}:{path}")
    if proc.returncode != 0:
        return None
    return proc.stdout


def normalize_pins(text: str) -> str:
    """자산 핀 토큰을 지운 문자열(핀만 다른 줄 비교용)."""
    return PIN_RE.sub("?v=", text)


def is_pin_only_diff(a: str, b: str) -> bool:
    """두 텍스트가 다르되 다른 줄이 모두 핀 토큰 차이뿐인가."""
    if a == b:
        return False
    la = a.splitlines()
    lb = b.splitlines()
    if len(la) != len(lb):
        return False
    for x, y in zip(la, lb):
        if x != y and normalize_pins(x) != normalize_pins(y):
            return False
    return True


def normalize_calls(text: str) -> str:
    """화면 파일을 부르는 네 가지 글(``url_for`` · 번호 · ``/static/…`` · ``asset_url``)을 하나로 맞춘다."""
    text = _URL_FOR.sub(r"asset_url('\1')", text)
    text = _ASSET_URL.sub(r"asset_url('\1')", text)
    text = _PRINTED.sub(r"{{ \1 }}", text)
    return _RAW_ADDRESS.sub(r"{{ asset_url('\1') }}", text)


def comparable(text: str) -> str:
    """버전 숫자를 지우고 부르는 글을 맞춘 글. 이것이 같으면 화면 파일을 부르는 방법만 다르다."""
    return _NUMBERS.sub("", normalize_calls(PIN_RE.sub("?v=0", text)))


def _merge_texts(ours: str, base: str, theirs: str) -> str | None:
    """세 글을 합친다. 부딪히면 None."""
    with tempfile.TemporaryDirectory(prefix="foms-promote-") as folder:
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            pathlib.Path(folder, name).write_bytes(text.encode("utf-8"))
        proc = _run(folder, "git", "merge-file", "-p", "ours", "base", "theirs")
    return proc.stdout if proc.returncode == 0 else None


def switch_shas(project_root: str) -> frozenset[str]:
    """버전 전환 커밋들. 운영에 없어도 '빠진 의존' 이 아니다(따로 승격할 일이라 함께 올리면 안 된다)."""
    proc = _run(project_root, "git", "rev-list", f"{SWITCH_BEFORE}..{SWITCH_AFTER}")
    return frozenset(proc.stdout.split()) if proc.returncode == 0 else frozenset()


def _only_switched(project_root: str, path: str, production: str | None, deploy: str | None) -> bool:
    """두 글의 차이가 버전 전환뿐인가 — 운영 글에 전환을 되풀이해 deploy 글이 나오는지 본다."""
    before, after = (_blob_text(project_root, ref, path) for ref in (SWITCH_BEFORE, SWITCH_AFTER))
    if before == after:
        return False
    if None in (production, deploy, before, after):
        return production == before and deploy == after  # 전환이 새로 만들었거나 지운 파일
    now, was, then, want = (comparable(t) for t in (production, before, after, deploy))
    return now == want or _merge_texts(now, was, then) == want


def classify_file(project_root: str, base_ref: str, bottom: str, path: str) -> str:
    """``base_ref:path`` 와 ``bottom:path`` 를 비교해 same/pin_only/differs."""
    a_id = _blob_id(project_root, base_ref, path)
    b_id = _blob_id(project_root, bottom, path)
    if a_id is None and b_id is None:
        return FILE_SAME
    if a_id == b_id:
        return FILE_SAME
    a = _blob_text(project_root, base_ref, path)
    b = _blob_text(project_root, bottom, path)
    if a is not None and b is not None and is_pin_only_diff(a, b):
        return FILE_PIN_ONLY
    return FILE_PIN_ONLY if _only_switched(project_root, path, a, b) else FILE_DIFFERS
