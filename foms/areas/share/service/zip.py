"""도면을 한 묶음(zip)으로 줄 때의 한도와 파일 이름."""

from __future__ import annotations

from typing import Any

from foms.areas.share.service.drawing_files import _UNSAFE_NAME_CHARS

#: 도면 일괄 저장(ZIP) 을 허용하는 공유 종류. estimate 는 도면이 없으므로 제외(404).
_ZIP_KINDS = ('drawing', 'bundle')

#: ZIP 에 담을 원본 총 바이트 상한. 넘으면 503 + 로그 1건(무한 메모리·무한 대기 금지).
#: 도면 1장이 보통 1~5MB 라 200MB 는 40~200장에 해당한다 — 실사용 상한을 크게 웃돈다.
_ZIP_MAX_TOTAL_BYTES = 200 * 1024 * 1024

#: 스풀이 메모리에 머무는 상한. 넘으면 SpooledTemporaryFile 이 디스크로 롤오버한다.
_ZIP_SPOOL_MAX_BYTES = 16 * 1024 * 1024

#: 응답 스트리밍 청크 크기.
_ZIP_CHUNK_BYTES = 64 * 1024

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
    base = _UNSAFE_NAME_CHARS.sub('', base).strip().strip('.')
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
