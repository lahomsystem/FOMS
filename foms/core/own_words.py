"""실패한 까닭 가운데 화면에 보여도 되는 글만 고른다."""

from __future__ import annotations

import re

from sqlalchemy.exc import SQLAlchemyError

__all__ = ["SpokenError", "own_words"]


class SpokenError(RuntimeError):
    """화면에 보일 글을 종류마다 정해 두는 오류.

    이 오류를 받은 주소는 ``str(오류)`` 를 직원 화면에 그대로 내보낸다. ``words`` 를 정한 종류는 늘 그 글을
    보여 주고, 던질 때 적은 자세한 글은 기록(스택)에만 남긴다.
    """

    words = ""

    def __init__(self, text: str = "") -> None:
        super().__init__(self.words or text)
        if self.words and text:
            self.add_note(text)


_KOREAN = re.compile("[가-힣]")

#: 사람에게 보이려고 쓴 글은 한글로 시작한다. 앞에 붙는 숫자 · 괄호, 따옴표로 묶은 이름, 영어 낱말 하나(AS · HEIC)까지는
#: 봐준다. 컴퓨터가 쓴 글은 이름 뒤에도 영어가 이어진다("'홍길동' is not in list").
_STARTS_KOREAN = re.compile(r"""(?:[\s\[\](<>#\d.,:·~-]|'[^']*'|"[^"]*"|“[^”]*”|‘[^’]*’|「[^」]*」)*(?:[A-Za-z][\w.-]*?)?\s*[가-힣]""")

#: 한글이 섞여 있어도 사람에게 보이려고 쓴 글이 아니다. 앞의 것에는 SQL 과 손님 정보가, 뒤의 것에는 없는 열쇠 이름이 실린다.
_NEVER_OURS = (SQLAlchemyError, KeyError)


def own_words(error: BaseException, otherwise: str) -> str:
    """우리가 쓴 글이면 그 글을, 컴퓨터가 만든 글이면 ``otherwise`` 를 돌려준다.

    Args:
        error: 잡은 오류.
        otherwise: 컴퓨터가 만든 글일 때 대신 보여 줄 글.
    """
    text = str(error)
    if isinstance(error, _NEVER_OURS):
        return otherwise
    our_kind = type(error).__module__.startswith("foms.")  # 우리가 만든 오류는 이름부터 나오는 글도 우리 글이다
    return text if _STARTS_KOREAN.match(text) or (our_kind and _KOREAN.search(text)) else otherwise
