"""내용이 깨진 커밋 원장을 옆으로 옮겨 둔다(2026-12-22 다시 검토 다2-2).

원장이 한 번 깨지면 예전에는 사람이 손으로 고칠 때까지 모든 창의 기록이 멈췄다. 이제는 깨진 파일을 같은 폴더에
`<원장 이름>.broken-<날짜-시각>` 으로 남겨 두고 빈 원장에서 이어 적는다. 옮겨 둔 파일은 사람이 열어 보고 필요한
기록을 되살릴 수 있다. 끝없이 쌓이지 않게 가장 새 것 몇 개만 남긴다.

부르는 쪽(`session_commit_ledger._load_for_update`)은 원장 잠금을 쥔 채로, 그리고 파일이 열리기는 하는데 내용만
깨져 있을 때만 부른다. 파일을 열지 못하는 것(다른 프로그램이 쥐고 있음)은 깨진 것이 아니라서 옮기지 않는다.
"""
from __future__ import annotations

import os
from datetime import datetime

#: 옮겨 둔 파일 이름에 붙는 꼬리. 뒤에 `YYYYmmdd-HHMMSS` 가 온다.
SUFFIX = ".broken-"
#: 남겨 두는 개수. 이보다 오래된 것은 지운다.
KEEP = 5


def set_aside(path: str, now: datetime | None = None) -> str | None:
    """깨진 원장 `path` 를 같은 폴더에 다른 이름으로 옮긴다. 옮긴 파일 이름을 돌려주고, 못 옮겼으면 None.

    같은 초에 두 번 옮기면 뒤의 것에 `-2` · `-3` 을 붙인다. 옮긴 뒤 오래된 것을 치운다(못 치워도 그냥 둔다).
    """
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = f"{path}{SUFFIX}{stamp}"
    count = 1
    while os.path.exists(target):
        count += 1
        target = f"{path}{SUFFIX}{stamp}-{count}"
    try:
        os.replace(path, target)
    except OSError:
        return None
    _drop_old(path)
    return os.path.basename(target)


def _drop_old(path: str) -> None:
    """옮겨 둔 파일 가운데 가장 새 것 `KEEP` 개만 남긴다. 이름에 날짜와 시각이 있어 이름순이 곧 오래된 순이다."""
    folder, prefix = os.path.dirname(path), os.path.basename(path) + SUFFIX
    try:
        names = sorted(name for name in os.listdir(folder) if name.startswith(prefix))
    except OSError:
        return
    for name in names[:-KEEP]:
        try:
            os.unlink(os.path.join(folder, name))
        except OSError:
            pass
