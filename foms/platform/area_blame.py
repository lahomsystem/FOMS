"""오류가 우리 코드 탓인지, 옛 코드로 돌아가도 똑같이 실패할 바깥 탓이나 넣은 값 탓인지 가린다."""
from __future__ import annotations

import errno
import http.client
import re
import socket
import ssl
from urllib.error import URLError

from sqlalchemy.exc import DBAPIError, PendingRollbackError
from sqlalchemy.exc import TimeoutError as PoolTimeout

from foms.services.db_url_resolver import pg_error_code

__all__ = ["chain", "is_outside"]

#: 바깥과 이야기하는 꾸러미. 여기서 나온 오류는 바깥 탓이다.
_PACKAGES = frozenset({
    "anthropic", "boto3", "botocore", "httpcore", "httpcore2", "httpx", "httpx2", "openai", "pywebpush", "redis", "requests", "s3transfer", "urllib3",
})
#: 위의 꾸러미가 내지만 우리가 잘못 부른 것. 이름이 똑같을 때만 그렇다. 물려받은 이름은 바깥 탓일 수 있다.
_OUR_MISTAKES = frozenset({
    ("botocore", "ParamValidationError"), ("redis", "DataError"), ("redis", "ResponseError"),
    ("requests", "InvalidSchema"), ("requests", "InvalidURL"), ("requests", "MissingSchema"),
})
#: 바깥이 실패했다는 뜻으로 우리가 만든 오류. 옛 코드와 새 코드에 같은 이름이 있다.
_OUR_NAMES = frozenset({
    "AlimtalkDeliveryError", "BrainError", "ChannelReadError", "EmbedUnavailable", "FetchError", "NaverCommerceError",
    "SettleSyncQuotaAborted", "StorageDeleteError",
})
#: 이름이 곧 연결이 끊겼거나 멈췄다는 뜻인 것. ``OSError`` 전체를 넣으면 파일이나 템플릿이 없는 것까지 바깥 탓이 된다.
_KINDS = (ConnectionError, TimeoutError, socket.gaierror, socket.herror, ssl.SSLError, URLError, http.client.HTTPException, PoolTimeout)
#: 길이 끊긴 것과, 서버의 디스크나 열 수 있는 파일 수가 바닥난 것.
_MACHINE_TROUBLE = frozenset({errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENOSPC, errno.EMFILE, errno.ENFILE})

_DATABASE = frozenset({"psycopg", "sqlalchemy"})
_DATABASE_TROUBLE = frozenset({"InterfaceError", "OperationalError"})
#: 너무 오래 걸려 멈춘 것과 서로 기다리다 물린 것. 둘 다 우리가 쓴 SQL 탓일 수 있다.
_OUR_SQL = frozenset({"57014", "40P01"})
#: 연결이 끊긴 뒤 되돌리지 않고 더 썼다는 SQLAlchemy 의 번호. 앞선 오류 탓이면 다른 번호다.
_LOST_CONNECTION = "8s2b"
#: 저장하다 실패한 세션을 되돌리지 않고 더 쓰면, 처음 까닭은 글에만 남는다.
_LOST_BEFORE = re.compile(r"Original exception was: \([\w.]*\b(?:OperationalError|InterfaceError)\)")

#: DB 가 담지 못하거나 서명과 견줄 수 없는 글자와 수. 사람이 넣은 값이라 어느 코드로 가도 실패한다.
_BAD_INPUT = frozenset({"22003", "22021", "22P05"})
#: 번호가 없거나, 번호만으로는 우리 잘못과 가릴 수 없는 것. 차례로 NUL, 반쪽 글자, 서명 자리에 온 영문 아닌 글자.
_BAD_INPUT_WORDS = re.compile(
    r"cannot contain NUL \(0x00\)|surrogates not allowed|surrogate must (?:not )?follow|comparing strings with non-ASCII")

#: 사진을 여는 꾸러미가 깨진 사진을 만났을 때 내는 오류.
_BROKEN_PICTURE = {
    "PIL": frozenset({"DecompressionBombError", "OSError", "SyntaxError", "UnidentifiedImageError"}),
    "pillow_heif": frozenset({"IndexError", "RuntimeError", "ValueError"}),
}

_LONGEST_CHAIN = 10


def chain(error: BaseException) -> list[BaseException]:
    """이 오류와, 그 까닭이 된 오류들. ``from None`` 으로 가린 것은 보지 않는다."""
    links: list[BaseException] = []
    link: BaseException | None = error
    while link is not None and link not in links and len(links) < _LONGEST_CHAIN:
        links.append(link)
        link = link.__cause__ if link.__cause__ is not None or link.__suppress_context__ else link.__context__
    return links


def is_outside(error: BaseException) -> bool:
    """바깥 서비스나 인터넷이 끊기거나 멈춘 탓, 또는 다루지 못할 값을 넣은 탓인가. 까닭이 된 오류까지 본다."""
    for link in chain(error):
        if (type(link).__module__.partition(".")[0], type(link).__name__) in _OUR_MISTAKES:
            return False
        if _is_bad_input(link) or _is_broken_picture(link) or _is_outside(link):
            return True
    return False


def _is_bad_input(error: BaseException) -> bool:
    return isinstance(error, (TypeError, ValueError, DBAPIError)) and (
        pg_error_code(error) in _BAD_INPUT or bool(_BAD_INPUT_WORDS.search(str(getattr(error, "orig", error)))))


def _is_broken_picture(error: BaseException) -> bool:
    """사진을 여는 꾸러미 안에서 났는가. 우리가 저장할 꼴을 잘못 골라 쓰지 못한 것(``cannot write …``)은 아니다."""
    step = error.__traceback__
    while step is not None and step.tb_next is not None:
        step = step.tb_next
    package = step.tb_frame.f_globals.get("__name__", "").partition(".")[0] if step is not None else ""
    return type(error).__name__ in _BROKEN_PICTURE.get(package, ()) and "writ" not in str(error)


def _is_outside(error: BaseException) -> bool:
    kinds = {(kind.__module__.partition(".")[0], kind.__name__) for kind in type(error).__mro__}
    if any(package in _DATABASE and name in _DATABASE_TROUBLE for package, name in kinds):
        return pg_error_code(error) not in _OUR_SQL
    if isinstance(error, DBAPIError):
        return error.connection_invalidated
    if isinstance(error, PendingRollbackError):
        return error.code == _LOST_CONNECTION or bool(_LOST_BEFORE.search(str(error)))
    return (isinstance(error, _KINDS) or getattr(error, "errno", None) in _MACHINE_TROUBLE
            or any(package in _PACKAGES or (package == "foms" and name in _OUR_NAMES) for package, name in kinds))
