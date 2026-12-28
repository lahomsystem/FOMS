"""도면 여러 개를 묶음 파일(zip) 하나로 싼다."""

from __future__ import annotations

import logging
import tempfile
import zipfile
from typing import IO, Any, Optional

from foms.areas.share.service.customer_target import MSG_UNAVAILABLE
from foms.areas.share.service.drawing_files import UNSAFE_NAME_CHARS

logger = logging.getLogger("foms.api.share")

#: 도면 일괄 저장(ZIP) 을 허용하는 공유 종류. estimate 는 도면이 없으므로 제외(404).
ZIP_KINDS = ('drawing', 'bundle')

#: ZIP 에 담을 원본 총 바이트 상한. 넘으면 503 + 로그 1건(무한 메모리·무한 대기 금지).
#: 도면 1장이 보통 1~5MB 라 200MB 는 40~200장에 해당한다 — 실사용 상한을 크게 웃돈다.
ZIP_MAX_TOTAL_BYTES = 200 * 1024 * 1024

#: 스풀이 메모리에 머무는 상한. 넘으면 SpooledTemporaryFile 이 디스크로 롤오버한다.
_ZIP_SPOOL_MAX_BYTES = 16 * 1024 * 1024

_MSG_ZIP_TOO_LARGE = ('도면 용량이 너무 커서 한 번에 저장할 수 없습니다. '
                      '아래 목록에서 하나씩 저장해 주세요.')

#: 일부만 담긴 zip 을 내보내지 않는다 — 고객이 전부 받았다고 오해한다.
_MSG_ZIP_PARTIAL = ('일부 도면을 불러오지 못해 한 번에 저장할 수 없습니다. '
                    '이전 화면에서 하나씩 저장해 주세요.')


def _zip_entry_name(filename: Any, index: int, used: set[str]) -> str:
    """zip 내부 항목명 — 살균 + 중복 시 ``이름 (2).png`` 번호 부여.

    항목명에 경로가 남으면 압축 해제 시 디렉토리가 생기거나(zip slip 계열) 뷰어가
    깨진다. basename 만 남기고 예약문자를 지운다.

    Args:
        filename: 원본 파일명(또는 storage key 꼬리).
        index: 살균 후 이름이 통째로 비었을 때 쓸 순번.
        used: 이미 담은 항목명 집합(호출자가 유지, 이 함수가 갱신한다).

    Returns:
        이 zip 안에서 유일한 항목명.
    """
    base = str(filename or '').rsplit('/', 1)[-1].rsplit('\\', 1)[-1]
    base = UNSAFE_NAME_CHARS.sub('', base).strip().strip('.')
    if not base:
        base = f'도면-{index}'
    stem, dot, ext = base.rpartition('.')
    candidate = base
    counter = 2
    while candidate in used:
        candidate = f'{stem} ({counter}).{ext}' if dot else f'{base} ({counter})'
        counter += 1
    used.add(candidate)
    return candidate


def pack_drawings(storage: Any, files: list[dict[str, str]],
                  share_id: int) -> tuple[Optional[IO[bytes]], Optional[str]]:
    """도면을 모두 읽어 묶음 파일 하나로 싼다. 하나라도 못 읽으면 내주지 않는다.

    도면은 이미 압축된 사진이라 다시 압축하지 않는다. 큰 묶음은 메모리 대신 디스크에 쌓는다.

    Args:
        storage: 버킷 저장소.
        files: ``{key, filename}`` 목록.
        share_id: 로그에 적을 공유 번호.

    Returns:
        ``(다 쓴 자리에 서 있는 임시 파일, None)``. 부르는 쪽이 닫는다. 못 쌌으면 ``(None, 고객 안내 글)``.
    """
    spool = tempfile.SpooledTemporaryFile(max_size=_ZIP_SPOOL_MAX_BYTES)
    # 묶음은 닫힐 때 목록을 임시 파일에 쓰므로 임시 파일은 이 블록을 나온 뒤에 닫는다.
    with zipfile.ZipFile(spool, 'w', zipfile.ZIP_STORED) as archive:
        packed = _write_drawings(archive, storage, files, share_id)
    if packed == len(files):
        return spool, None
    spool.close()
    if packed is None:
        return None, _MSG_ZIP_TOO_LARGE
    logger.error('공유 ZIP 일부 누락: share_id=%s packed=%d/%d', share_id, packed, len(files))
    return None, _MSG_ZIP_PARTIAL if packed else MSG_UNAVAILABLE


def _write_drawings(archive: zipfile.ZipFile, storage: Any, files: list[dict[str, str]],
                    share_id: int) -> Optional[int]:
    """묶음에 넣은 도면 수. 원본을 합쳐 한도를 넘으면 멈추고 ``None`` 을 준다."""
    used_names: set[str] = set()
    total_bytes = packed = 0
    for index, entry in enumerate(files, start=1):
        blob = storage.read_file_bytes(entry['key'])
        if blob is None:
            logger.warning('공유 ZIP 원본 읽기 실패: share_id=%s key=%s', share_id, entry['key'])
            continue
        total_bytes += len(blob)
        if total_bytes > ZIP_MAX_TOTAL_BYTES:
            logger.error('공유 ZIP 용량 초과: share_id=%s bytes=%s limit=%s files=%s',
                         share_id, total_bytes, ZIP_MAX_TOTAL_BYTES, len(files))
            return None
        archive.writestr(_zip_entry_name(entry['filename'], index, used_names), blob)
        packed += 1
    return packed
