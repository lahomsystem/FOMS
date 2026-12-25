"""밤 배우기가 상담 글뿐 아니라 사진도 직접 보도록, 이번에 읽을 상담의 사진을 골라 받아서 AI 에게 보낼 꼴로 만든다.

- 고르기: 손님이 보낸 글과 직원이 손님에게 보낸 글에 붙은 파일만 모은다. 내부 메모와 봇 글의 파일은 읽지 않는다.
- 얼굴이 있어 버렸거나 건너뛴 손님 사진은 다시 받지 않는다. 그림 읽기 때와 내용이 달라진 사진(지문이 다름)도 싣지 않는다.
- 상한: 상담마다 손님 · 직원 장수, 묶음 전체 장수, 받는 시간, 토큰 어림 합을 넘으면 뺀다. 손님 사진과 새 사진이 먼저다.
- 번호: 사진 번호는 묶음 전체에서 하나로 이어진다. 같은 그림은 한 번만 싣고 같은 번호로 가리킨다.
- 표시 줄: 실은 사진은 '사진 그 자체를 같이 봄'이라고 적는다. 싣지 못한 손님 사진은 설명이 있을 때만 설명 줄로 남긴다.
- 보내기(BatchPhotos.pick): 보낼 사례 글에 번호가 실제로 나온 사진만 보낸다. 가림 검사로 빠진 사례의 사진은 나가지 않는다.
- 그림 읽기나 전체 대화 읽기가 꺼져 있거나, 환경변수(ENV)가 0 이거나, 상담 글을 읽을 도구가 없으면 사진을 받지 않는다.
- 사진 하나가 실패하면 그 사진만 뺀다. 다른 예외가 나도 설명 줄만으로 배우기를 이어 간다.

사진은 저장하지 않는다. 사진 내용 · 파일 주소 · 글은 로그에 남기지 않고 수와 코드만 적는다.
"""

from __future__ import annotations

import base64
import logging
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Optional, Sequence

from sqlalchemy import select

from foms.areas.assistant.schemas.ai.media import image_tokens, pdf_tokens
from foms.areas.assistant.schemas.image.files import FileRef
from foms.areas.assistant.service.full_conversation import _pages, message_cap, talk_on
from foms.areas.assistant.service.image.fetch import FetchError, fetch_bytes
from foms.areas.assistant.service.image.prep import (
    SKIP_FACE,
    SKIP_FACE_CHECK,
    SKIP_SIZE,
    Prepared,
    precheck,
    prepare,
)
from foms.areas.assistant.service.image.settings import MODE_OFF, image_mode
from foms.areas.assistant.service.image.store import DISCARDED, SKIPPED
from foms.areas.assistant.service.image.summaries import row_summary
from foms.core.settings import env_text
from models import CsAgentImageRead

logger = logging.getLogger("foms.services.cs_agent.handoff_learning_photos")

__all__ = [
    "BATCH_CAP", "CUSTOMER_CAP", "ENV", "FACE_SKIPS", "LONG_EDGE", "MEDIA_TOKEN_BUDGET", "SEEN", "STAFF_CAP", "SUMMARY_CHARS", "BatchPhotos",
    "batch_photos", "photos_on",
]

#: 급히 끌 때(WORKER env) — ``0`` 이면 사진을 받지 않는다(설명 줄만 — 예전 그대로).
ENV = "FOMS_CS_LEARN_PHOTOS"

#: 상담마다 손님 사진 · 직원 그림, 묶음마다('지금 바로 늘리기' — 20장 상한으로 못 실은 사진이 실은 사진보다 많았다).
#: 한 요청에 그림이 20장을 넘으면 장마다 한 변 3,000px 아래여야 한다(공식 vision 문서 — 요청당 600장 ·
#: 128MB). 긴 변 :data:`LONG_EDGE` 라 걸리지 않는다.
CUSTOMER_CAP, STAFF_CAP, BATCH_CAP = 12, 8, 40

#: 그림 긴 변(낮 그림 읽기는 :data:`image.prep.LONG_EDGE` 그대로 — 밤 배우기는 사진이 많아 작게).
LONG_EDGE = 1568

#: 밤 배우기 사진 줄 설명 자 수(직원 화면 줄 :data:`image.summaries.LINE_LIMIT` 은 그대로).
SUMMARY_CHARS = 240

#: 묶음 하나 받기 시간 상한 · 파일 하나 받기 시간 상한(초).
FETCH_BUDGET_S, FETCH_TIMEOUT_S = 120.0, 20.0

#: 묶음 하나에 싣는 사진 · PDF 의 토큰 어림 합 상한(돈 예약과 같은 셈 — :mod:`ai.media`). 넘는 것은 싣지 않는다 — 사진이
#: 한 번 부르기의 최악 어림을 하루 상한 가까이 키워 그 묶음에서 밤이 멈추지 않게.
MEDIA_TOKEN_BUDGET = 150_000
SEEN = "사진 그 자체를 같이 봄"

#: 손님 사진을 다시 받지 않는 그림 읽기 표 건너뜀 까닭(얼굴).
FACE_SKIPS = frozenset({SKIP_FACE, SKIP_FACE_CHECK})
_CUSTOMER, _STAFF = "손님", "직원"
_SHOWN = re.compile(rf"▶ 사진 (\d+) \((?:{_CUSTOMER}|{_STAFF}) · {SEEN}\)")


def photos_on(cfg: Any) -> bool:
    """사진을 같이 보내나 — 패널 '그림 읽기'가 끔이 아니고 env :data:`ENV` 가 ``0`` 이 아님."""
    return image_mode(cfg) != MODE_OFF and env_text(ENV) != "0"


class _Memo:
    """읽기 도우미 겉옷 — 이 부르기 동안 같은 글 목록 쪽은 한 번만 읽는다(사진 고르기와 전체 대화가 같은 쪽을 본다). 파일 서명
    주소는 그대로 넘긴다. 읽은 글은 이 부르기 메모리에만 있고 repr 에 없다."""

    def __init__(self, reader: Any) -> None:
        self._reader = reader
        self._seen: dict[tuple[str, str, tuple[tuple[str, str], ...]], Any] = {}

    def __repr__(self) -> str:
        return f"_Memo(pages={len(self._seen)})"

    def __getattr__(self, name: str) -> Any:
        return getattr(self._reader, name)

    def _get(self, brand: str, path: str, params: Mapping[str, Any], bucket: str) -> Any:
        if not path.endswith("/messages"):
            return self._reader._get(brand, path, params, bucket)  # noqa: SLF001 — 같은 패키지 읽기 도우미
        key = (brand, path, tuple(sorted((str(k), str(v)) for k, v in params.items())))
        if key not in self._seen:
            self._seen[key] = self._reader._get(brand, path, params, bucket)  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
        return self._seen[key]


@dataclass
class _Pic:
    """사진 하나 — 상담 · 파일 정보 · 직원 그림인가 · 시간 순서 열쇠 · 표 줄(손님만) · 준비 결과 · 지문."""

    chat: str
    ref: FileRef = field(repr=False)
    staff: bool
    key: tuple[Any, str, int] = field(repr=False)
    row: Any = field(default=None, repr=False)
    ready: Optional[Prepared] = field(default=None, repr=False)
    sha: str = field(default="", repr=False)


@dataclass
class BatchPhotos:
    """한 묶음의 사진 — 상담 → (메시지 id → 표시 줄), 전체 대화를 읽을 읽기 도우미(같은 쪽 한 번만), 번호 → 실은 사진, 뺀 수
    (까닭 코드별). 바이트는 repr 에 없다."""

    marks: Mapping[str, Mapping[str, Sequence[str]]] = field(repr=False)
    reader: Any = field(default=None, repr=False)
    items: dict[int, Prepared] = field(default_factory=dict, repr=False)
    skipped: dict[str, int] = field(default_factory=dict)

    def pick(self, blocks: Sequence[Sequence[str]]) -> tuple[list[dict[str, Any]], int, dict[str, int]]:
        """보낼 사례 줄에 든 ``▶ 사진 N (… · 사진 그 자체를 같이 봄)`` 번호의 사진만 — (그림 블록, 보낸 수, 뺀 수). 실었지만
        사례 글에 안 들어간 사진(가림으로 빠진 사례 · 앞뒤 창 밖)은 ``not_shown`` 으로 센다."""
        if not self.items:
            return [], 0, dict(self.skipped)
        shown = {int(n) for n in _SHOWN.findall("\n".join(line for block in blocks for line in block))}
        out: list[dict[str, Any]] = []
        for number in sorted(shown & set(self.items)):
            item = self.items[number]
            out.append({"type": "text", "text": f"사진 {number}"})
            out.append({"type": item.kind, "source": {"type": "base64", "media_type": item.media_type,
                                                      "data": base64.standard_b64encode(item.data).decode("ascii")}})
        sent = len(out) // 2
        skipped = Counter(self.skipped)
        if len(self.items) > sent:
            skipped["not_shown"] += len(self.items) - sent
        return out, sent, dict(sorted(skipped.items()))


def _rows(session: Any, brand: str, chats: Sequence[str]) -> dict[tuple[str, str, int], Any]:
    """그 상담들의 그림 읽기 표 줄 — (상담, 메시지 id, 파일 차례) → 줄(상태 · 건너뜀 · 지문 · 결과 · 메시지 id)."""
    t = CsAgentImageRead
    stmt = (select(t.chat_id, t.message_id, t.file_index, t.state, t.skip_code, t.sha256, t.result)
            .where(t.brand == brand, t.chat_id.in_(list(chats))).order_by(t.id))
    return {(str(r.chat_id), str(r.message_id), int(r.file_index)): r for r in session.execute(stmt)}


def _face(row: Any) -> bool:
    """표 줄이 얼굴로 버린 줄 · 얼굴 탓 건너뜀인가."""
    return row is not None and (row.state == DISCARDED or (row.state == SKIPPED and row.skip_code in FACE_SKIPS))


def _gather(reader: Any, brand: str, chats: Sequence[str], cfg: Any,
            rows: Mapping[tuple[str, str, int], Any]) -> dict[str, list[_Pic]]:
    """상담마다 손님 공개 글 · 공개 직원 글의 파일(시간 순 · 글 안 차례). 글을 못 읽은 상담은 빈 목록."""
    out: dict[str, list[_Pic]] = {}
    for chat in chats:
        got = _pages(reader, brand, chat, message_cap(cfg), None, staff_files=True)
        pics: list[_Pic] = []
        for line in sorted(got[0] if got else (), key=lambda one: one.key):
            staff = line.meta.is_answer
            if not (staff or line.meta.is_customer_signal):
                continue
            for ref in line.files:
                row = None if staff else rows.get((chat, ref.message_id, ref.file_index))
                pics.append(_Pic(chat, ref, staff, (*line.key, ref.file_index), row))
        out[chat] = pics
    return out


def _tokens(item: Prepared) -> int:
    """준비된 사진 · PDF 하나의 토큰 어림(돈 예약과 같은 셈)."""
    return pdf_tokens(item.pages) if item.kind == "document" else image_tokens(item.width, item.height)


class _Loader:
    """받기 · 준비 한 묶음 — 상한 · 시간 · 같은 지문을 센다."""

    def __init__(self, reader: Any, brand: str, cfg: Any, transport: Optional[Callable[..., Any]],
                 clock: Callable[[], float]) -> None:
        self.reader, self.brand, self.transport, self.clock = reader, brand, transport, clock
        self.page_cap = int(cfg.get("image_pdf_pages"))
        self.pdf_bytes = int(cfg.get("image_pdf_max_mb")) * 1024 * 1024
        self.deadline = clock() + FETCH_BUDGET_S
        self.skipped: Counter[str] = Counter()
        self.per_chat: Counter[tuple[str, bool]] = Counter()
        self.loaded = 0
        self.tokens = 0
        self.shas: set[str] = set()

    def _code(self, pic: _Pic) -> Optional[str]:
        """받기 전에 뺄 까닭(얼굴 줄 · 상한 · 시간) — 없으면 ``None``."""
        if not pic.staff and _face(pic.row):
            return "face"
        if self.per_chat[(pic.chat, pic.staff)] >= (STAFF_CAP if pic.staff else CUSTOMER_CAP):
            return "staff_cap" if pic.staff else "customer_cap"
        if self.loaded >= BATCH_CAP:
            return "batch_cap"
        return "no_time" if self.clock() >= self.deadline else precheck(pic.ref, pdf_max_bytes=self.pdf_bytes)

    def _fetch(self, pic: _Pic) -> Prepared | str:
        """받기 → 준비. 실패면 까닭 코드."""
        try:
            data = fetch_bytes(self.reader, self.brand, pic.chat, pic.ref, transport=self.transport,
                               timeout=max(1.0, min(FETCH_TIMEOUT_S, self.deadline - self.clock())))
        except FetchError as exc:
            return SKIP_SIZE if exc.args == ("too_big",) else "fetch_failed"
        ready = prepare(pic.ref, data, page_cap=self.page_cap, pdf_max_bytes=self.pdf_bytes, long_edge=LONG_EDGE)
        del data
        return ready

    def load(self, pic: _Pic) -> None:
        """사진 하나를 싣거나(``ready`` · ``sha``) 까닭을 센다. 예외는 그 사진만 뺀다(종류 이름만 센다)."""
        code = self._code(pic)
        if code is None:
            try:
                got = self._fetch(pic)
            except Exception as exc:  # noqa: BLE001 — 사진 하나 실패가 배우기를 멈추지 않는다(글 · 바이트는 남기지 않는다)
                got = f"error_{type(exc).__name__}"[:32]
                logger.warning("[CS 넘김 학습] 사진 하나 받기 · 준비 실패 — 그 사진만 뺀다 error=%s", type(exc).__name__)
            if isinstance(got, str):
                code = got
            elif pic.row is not None and pic.row.sha256 and pic.row.sha256 != got.sha256:
                code = "sha_mismatch"
            elif got.sha256 in self.shas:  # 같은 그림 — 한 번만 싣고 표시 줄이 같은 번호를 가리킨다
                pic.sha = got.sha256
                return
            elif self.tokens + _tokens(got) > MEDIA_TOKEN_BUDGET:
                code = "media_budget"
            else:
                self.tokens += _tokens(got)
                pic.ready, pic.sha = got, got.sha256
                self.shas.add(got.sha256)
                self.per_chat[(pic.chat, pic.staff)] += 1
                self.loaded += 1
                return
        self.skipped[code] += 1


@dataclass
class _Numbers:
    """묶음 전체에서 하나로 이어지는 사진 번호 — 같은 그림은 같은 번호를 쓴다."""

    last: int = 0
    by_sha: dict[str, int] = field(default_factory=dict)

    def take(self) -> int:
        """다음 번호."""
        self.last += 1
        return self.last

    def of(self, sha: str) -> int:
        """그 그림의 번호(처음 보는 그림이면 다음 번호)."""
        if sha not in self.by_sha:
            self.by_sha[sha] = self.take()
        return self.by_sha[sha]


def _pic_line(pic: _Pic, numbers: _Numbers, items: dict[int, Prepared]) -> Optional[str]:
    """사진 하나의 표시 줄 — 실은 사진은 ``items`` 에 번호로 넣는다. 싣지도 않았고 설명도 없으면 ``None``."""
    line = row_summary(pic.row, SUMMARY_CHARS) if pic.row is not None else None
    about = f" {line.text}" if line is not None else ""
    if pic.sha:
        number = numbers.of(pic.sha)
        if pic.ready is not None:
            items[number] = pic.ready
        return f"▶ 사진 {number} ({_STAFF if pic.staff else _CUSTOMER} · {SEEN}){about}"
    return f"▶ 사진 {numbers.take()} ({_CUSTOMER}){about}" if about else None


def _number(by_chat: Mapping[str, list[_Pic]], rows: Mapping[tuple[str, str, int], Any],
            ) -> tuple[dict[str, dict[str, list[str]]], dict[int, Prepared]]:
    """번호 매기기(묶음 전체에서 하나 — 상담 차례 · 대화 순서) → (표시 줄, 번호 → 실은 사진). 대화에 없는 표 줄의 설명은 그
    메시지 id 로 둔다(전체 대화 펴기가 질문 뒤 · 끝에 놓는다)."""
    marks: dict[str, dict[str, list[str]]] = {}
    items: dict[int, Prepared] = {}
    numbers = _Numbers()
    for chat, pics in by_chat.items():
        mine = marks.setdefault(chat, {})
        seen: set[tuple[str, int]] = set()
        for pic in pics:
            seen.add((pic.ref.message_id, pic.ref.file_index))
            text = _pic_line(pic, numbers, items)
            if text is not None:
                mine.setdefault(pic.ref.message_id, []).append(text)
        for (row_chat, message, index), row in rows.items():
            line = row_summary(row, SUMMARY_CHARS) if row_chat == chat and (message, index) not in seen else None
            if line is not None:
                mine.setdefault(message, []).append(f"▶ 사진 {numbers.take()} ({_CUSTOMER}) {line.text}")
    return {chat: lines for chat, lines in marks.items() if lines}, items


def batch_photos(session: Any, reader: Any, cfg: Any, cases: Sequence[Mapping[str, Any]],
                 base: Mapping[str, Mapping[str, Sequence[str]]], *, brand: str,
                 transport: Optional[Callable[..., Any]] = None,
                 clock: Callable[[], float] = time.monotonic) -> BatchPhotos:
    """이번 묶음 상담들의 사진(모듈 설명). 끔 · 읽기 도우미 없음 · 뜻밖의 예외면 ``base``(예전 표시 줄 —
    :func:`handoff_learning.run._photo_marks`) 그대로 · 받기 없음. 커밋한다(채널톡 읽기 동안 읽기 트랜잭션을 열어 두지 않는다)."""
    chats = [chat for chat in dict.fromkeys(str(case.get("chat_id") or "") for case in cases) if chat]
    if reader is None or not chats or not talk_on(cfg) or not photos_on(cfg):
        return BatchPhotos(marks=base, reader=reader)
    try:
        rows = _rows(session, brand, chats)
        session.commit()
        memo = _Memo(reader)
        by_chat = _gather(memo, brand, chats, cfg, rows)
        loader = _Loader(memo, brand, cfg, transport, clock)
        firsts = [pic for pics in by_chat.values() for pic in pics]
        for staff in (False, True):  # 손님 사진 먼저 · 새 사진부터
            for pic in sorted((p for p in firsts if p.staff == staff), key=lambda p: p.key, reverse=True):
                loader.load(pic)
        marks, items = _number(by_chat, rows)
    except Exception as exc:  # noqa: BLE001 — 사진이 배우기를 멈추지 않는다(예외 종류만 남긴다)
        session.rollback()
        logger.warning("[CS 넘김 학습] 사진 고르기 실패 — 설명 줄만 error=%s", type(exc).__name__)
        return BatchPhotos(marks=base, reader=reader, skipped={"error": 1})
    logger.info("[CS 넘김 학습] 사진 chats=%d loaded=%d skipped=%s", len(chats), len(items), dict(loader.skipped))
    return BatchPhotos(marks=marks, reader=memo, items=items, skipped=dict(loader.skipped))
