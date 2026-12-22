"""멈춘 rebase 를 되돌리기 전에 뜨는 사본 — rebase_keep 이 부른다.

지키는 것 하나: 한 번 뜬 사본은 덮지 않는다. 같은 파일의 글이 달라져 있으면 다음 판 자리에 따로 뜬다.
첫 판은 사본 폴더 바로 아래에, 다음 판은 그 안의 `_v2/` · `_v3/` … 에 놓인다. `git add` 해 둔 판은 `_staged/` 아래에
같은 식으로 놓인다. 되돌리는 명령이 반쯤 되다 말면 git 이 써 놓은 처음 커밋의 글이 폴더에 섞이는데, 그것을 다시 떠서
남의 글이 든 앞 판을 갈아치우는 일이 없게 하려는 것이다.
"""
from __future__ import annotations

import contextlib
import os
import shutil

import rebase_keep as rk


def slot(base: str, name: str, version: int = 1) -> str:
    """`name` 의 사본이 놓일 자리. 첫 판은 `base` 바로 아래, 다음 판은 그 안의 `_v2/` · `_v3/` … 아래다."""
    return rk._long(os.path.join(base, *([] if version == 1 else [f"{rk.VERSION_DIR}{version}"]), name))


def _put(source: str, base: str, name: str) -> int:
    """사본 하나를 뜬다. 앞서 뜬 판은 덮지 않는다. 새로 뜬 판의 번호를 돌려주고, 같은 글의 판이 이미 있으면 0 이다."""
    why: OSError | None = None
    for version in range(1, rk.MAX_VERSIONS + 1):
        target = slot(base, name, version)
        if os.path.lexists(target):
            if (os.path.islink(target) or not os.path.isdir(target)) and rk._same(source, target):
                return 0
            continue
        try:
            os.makedirs(os.path.dirname(target), exist_ok=True)
        except OSError as exc:  # 윗폴더 자리에 앞 판의 파일이 있으면 다음 판 자리로 간다
            why = exc
            continue
        try:
            shutil.copy2(source, target, follow_symlinks=False)
        except OSError:
            with contextlib.suppress(OSError):
                os.remove(target)  # 뜨다 만 조각이 한 판처럼 남지 않게 한다. 방금 만든 것만 지운다
            raise
        return version
    raise rk.KeepError(f"사본을 놓을 자리가 없습니다: {name}{f' ({why})' if why else ''}")


def _raise(exc: OSError) -> None:
    raise exc


def _put_tree(source: str, base: str, name: str) -> int:
    """폴더를 통째로 뜬다. 안의 파일마다 `_put` 을 탄다. 새로 뜬 판 가운데 가장 큰 번호를 돌려준다."""
    newest, name = 0, name.rstrip("/")
    for folder, dirs, files in os.walk(source, onerror=_raise):
        inner = os.path.relpath(folder, source).replace(os.sep, "/")
        here = name if inner == "." else f"{name}/{inner}"
        links = [one for one in dirs if os.path.islink(os.path.join(folder, one))]
        with contextlib.suppress(OSError):
            os.makedirs(slot(base, here), exist_ok=True)  # 빈 폴더도 남긴다
        for one in (*files, *links):
            newest = max(newest, _put(os.path.join(folder, one), base, f"{here}/{one}"))
    return newest


def _put_staged(git: rk.Git, kept: rk.Kept, start: rk.Start, codes: dict[str, str]) -> list[str]:
    """`git add` 한 뒤 또 고친 파일의 `git add` 한 판을 `_staged/` 에 따로 뜬다. 뜬 이름을 돌려준다."""
    names = [n for n, code in codes.items() if code[0] in "MAT" and code[1] != " " and code not in rk._CONFLICT_CODES]
    if names and kept.began:  # 실패한 명령이 index 에 써 둔 처음 커밋의 글을 `git add` 한 판이라고 하지 않는다
        added = git(kept.top, "diff", "--cached", "--name-only", "--no-renames", "-z", start.commit)
        names = [n for n in names if added.returncode != 0 or n in rk._names(added.stdout or "")]
    if not names:
        return []
    fresh = f"{kept.folder}.staged"  # 여기에 꺼낸 뒤 판 자리로 옮긴다. 앞서 뜬 판을 git 이 덮지 못하게 한다
    try:
        for some in rk._chunks(names):
            rk._out(git, kept.top, "checkout-index", "-f", f"--prefix={fresh}/", "--", *some)
        for name in names:
            source = rk._long(os.path.join(kept.top, fresh, name))
            if not os.path.lexists(source):
                continue
            if _put(source, os.path.join(kept.top, kept.folder, rk.STAGED_DIR), name) > 1 and name not in kept.many:
                kept.many.append(name)
    finally:
        shutil.rmtree(rk._long(os.path.join(kept.top, fresh)), ignore_errors=True)
    return names


def take_copy(git: rk.Git, kept: rk.Kept, start: rk.Start, session_id: str | None) -> None:
    """되돌리면 바뀔 수 있는 파일의 사본을 뜬다. 하나라도 못 뜨면 OSError 를 낸다.

    파일을 바꾸는 명령을 부를 때마다 바로 앞에서 부른다. 처음에는 위험한 파일을 모두 뜨고, 세었을 때와 상태가 달라진
    파일을 그 사이 다른 창이 고친 것으로 친다. 다시 부를 때(`kept.began`)는 처음 커밋과 글이 같은 파일을 건너뛴다.
    실패한 명령이 써 놓은 글이기 때문이다. 그때 새 판이 생기거나 새로 없어진 파일은 되돌리는 도중에 다른 창이 고친 것이다.
    """
    codes = rk._at_risk(git, kept.top, start.commit)
    if kept.began:
        ours = rk._as_start(git, kept.top, start.commit, codes)
        codes = {name: code for name, code in codes.items() if name not in ours}
    if not codes:
        return
    kept.folder = kept.folder or rk._new_folder(kept.top, session_id)
    base = os.path.join(kept.top, kept.folder)
    touched = [] if kept.began else [name for name, code in codes.items() if kept.codes.get(name) != code]
    deleted, late, many = [], [], []
    for name in codes:
        source = rk._long(os.path.join(kept.top, name))
        if not os.path.lexists(source):
            new = name not in kept.deleted
            deleted.append(name)
        else:  # 추적하지 않는 폴더가 통째로 다른 git 저장소면 폴더 이름만 나온다
            whole = name.endswith("/") or (os.path.isdir(source) and not os.path.islink(source))
            version = (_put_tree if whole else _put)(source, base, name)
            new = bool(version)
            kept.copies[name] = max(kept.copies.get(name, 0), version, 1)
            many += [name] * (version > 1)
        if kept.began and new:
            late.append(name)
    staged = _put_staged(git, kept, start, codes)
    kept.codes |= codes
    pairs = ((kept.others, touched + late), (kept.deleted, deleted), (kept.staged, staged), (kept.late, late), (kept.many, many))
    for names, new_names in pairs:
        names += [name for name in dict.fromkeys(new_names) if name not in names]


def recheck(git: rk.Git, kept: rk.Kept) -> None:
    """세고 나서 첫 사본을 뜨기까지의 틈에 고쳐진 파일을 찾아 `others` 에 더한다.

    상태 글자가 그대로면 글을 견줘야 알 수 있다. 사본은 덮이지 않으니 되돌린 뒤에 천천히 견준다.
    """
    names = [n for n in kept.copies if n not in kept.late and n not in kept.others and not n.endswith("/")]
    blobs = rk._blobs(git, kept.top, kept.tree, names) if kept.tree and names else None
    for name in names if blobs is not None else []:
        copy = slot(os.path.join(kept.top, kept.folder), name)
        try:
            if name in kept.conflicts:
                edited = rk._conflict_edited(git, kept.top, kept.tree, name, copy)
            elif blobs.get(name, ["", ""])[1] != "blob" or os.path.islink(copy) or not os.path.isfile(copy):
                continue
            else:
                hashed = git(kept.top, "hash-object", f"--path={name}", "--", f"{kept.folder}/{name}")
                edited = hashed.returncode == 0 and (hashed.stdout or "").strip() != blobs[name][2]
        except OSError:
            continue
        if edited:
            kept.others.append(name)
