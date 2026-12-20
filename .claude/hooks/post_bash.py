"""Claude Code PostToolUse(Bash) 디스패처: stdin 1회 읽어 훅 로직을 순차 실행.

기존에 Bash 1회당 python 프로세스 2개(record_commit_ledger + post_push_watch)가
뜨던 것을 1개로 합친다(~70ms 절약). 각 모듈 로직은 무변경 — `process(payload)` 를
그대로 호출한다. stdin 은 여기서만 읽고(이중 읽기 금지) 파싱 결과를 인자로 넘긴다.
stdout JSON 은 post_push_watch 만 내보낸다(push 성공 시 CI-GATE 주입).

2026-12-12 일 지키기(설계서 docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md [W]):
원장 기록 바로 다음 차례에 `order_hook` 의 `bash_post`(이번 Bash 가 만든 커밋 옮기기 → 고친 파일 장부 →
운영 올리기 감시)를 부른다. 그 장치가 낼 것이 있을 때만 CI-GATE 출력과 한 JSON 으로 합치고, 없으면
CI-GATE 출력이 글자 하나 바뀌지 않고 그대로 나간다.

한쪽 실패가 다른 쪽을 막지 않도록 호출마다 try/except + hook_log(fail-open, exit 0).
"""
import io
import json
import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)
#: 읽기 명령 빠른 길(`bash_fast.early`)이 읽어 둔 훅 입력. 명령줄로 돌 때만 찬다.
_EARLY: dict | None = None
#: `git status` 미리 띄우기를 이미 했는가(아래 처리기 불러오기 앞에서 한 번만 한다).
_PREFETCHED = False


def _orderkeep_prefetch(payload: dict) -> None:
    """일 지키기 뒤 처리가 쓸 `git status` 를 커밋 장부 적기 앞에서 먼저 띄운다(12-14 훅 빠르게,
    `orderkeep.status.early_prefetch`). 처리기 모듈을 불러오기 전에 부른다 — 불러오는 동안 git 이 돈다(12-16).
    깨져도 처리는 그대로 간다."""
    global _PREFETCHED
    _PREFETCHED = True
    try:
        import order_hook  # type: ignore[import-not-found]

        order_hook.prefetch("bash_post", payload)
    except BaseException as exc:  # noqa: BLE001 - fail-open
        from shared_utils import hook_log  # type: ignore[import-not-found]

        hook_log(f"post_bash 미리 띄우기 건너뜀: {type(exc).__name__}: {exc}", tag="post_bash")


if __name__ == "__main__":
    os.environ.setdefault("FOMS_ORDER_DEFER", "1")  # 훅으로 돌 때만 셸 뒤 git 을 미룬다(`orderkeep/status.py`)
    try:
        import bash_fast  # type: ignore[import-not-found]

        _EARLY = bash_fast.early("bash_post")
        if _EARLY is None:  # 읽기 명령 — 시간만 적고 끝(2026-12-15 사장님 결정)
            sys.exit(0)
    except Exception:  # noqa: BLE001 — 빠른 길이 깨지면 예전 길로(stdin 을 아직 안 읽었으면 main 이 읽는다)
        pass
    if isinstance(_EARLY, dict):
        try:
            _orderkeep_prefetch(_EARLY)
        except BaseException:  # noqa: BLE001 — 기록마저 깨지면 `main` 이 예전 자리에서 다시 한다
            _PREFETCHED = False
from post_push_watch import process as process_push  # type: ignore[import-not-found]  # noqa: E402
from record_commit_ledger import process as process_commit  # type: ignore[import-not-found]  # noqa: E402
from shared_utils import hook_log, read_stdin_json  # type: ignore[import-not-found]  # noqa: E402

#: 일 지키기 장치가 낸 출력(한 번의 Bash 뒤에 많아야 하나).
_ORDER_OUT: list = []


def process_orderkeep(payload: dict) -> None:
    """일 지키기 Bash 뒤 장치를 부른다. 불러오기 실패도 여기서 예외로 올라가 `main` 이 기록하고 넘어간다."""
    import order_hook  # type: ignore[import-not-found]

    out = order_hook.run("bash_post", payload)
    if isinstance(out, dict) and out:
        _ORDER_OUT.append(out)


# (태그, 처리 함수) — 순서 = 실행 순서. ledger 기록이 먼저, 일 지키기 커밋 옮기기가 바로 다음, CI-GATE 주입이 나중.
_HANDLERS = (
    ("commit_ledger", process_commit),
    ("orderkeep", process_orderkeep),
    ("post_push_watch", process_push),
)


def _write(data: bytes) -> None:
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(data)
        buffer.flush()
    else:
        sys.stdout.write(data.decode("utf-8"))


def _emit(captured: bytes) -> None:
    """처리기들이 낸 stdout 을 내보낸다. 일 지키기 출력이 있으면 한 JSON 으로 합친다."""
    if not _ORDER_OUT:
        if captured:
            _write(captured)
        return
    outputs: list = list(_ORDER_OUT)
    if captured.strip():
        try:
            outputs.insert(0, json.loads(captured.decode("utf-8")))
        except ValueError as exc:  # 합칠 수 없으면 기존 출력만 낸다
            hook_log(f"post_bash 출력 합치기 실패: {exc}", tag="post_bash")
            _write(captured)
            return
    import order_hook  # type: ignore[import-not-found]

    merged = order_hook.merge(outputs)
    if isinstance(merged, dict) and merged:
        _write(json.dumps(merged, ensure_ascii=False).encode("utf-8"))


def main(preloaded: dict | None = None) -> None:
    """PostToolUse(Bash) 페이로드를 읽어 등록된 처리기를 순차 호출한다(`preloaded` = 빠른 길이 이미 읽은 입력)."""
    payload = read_stdin_json() if preloaded is None else preloaded
    if not (_PREFETCHED and preloaded is not None):
        _orderkeep_prefetch(payload)
    real = sys.stdout
    sink = io.BytesIO()
    sys.stdout = io.TextIOWrapper(sink, encoding="utf-8")
    try:
        for tag, handler in _HANDLERS:
            try:
                handler(payload)
            except Exception as exc:  # noqa: BLE001 - 한쪽 실패가 다른 쪽을 막지 않도록
                hook_log(
                    f"post_bash {tag} fail-open: {type(exc).__name__}: {exc}",
                    tag="post_bash",
                )
    finally:
        sys.stdout.flush()
        sys.stdout.detach()
        sys.stdout = real
    try:
        _emit(sink.getvalue())
    except Exception as exc:  # noqa: BLE001 - fail-open
        hook_log(f"post_bash 출력 실패: {type(exc).__name__}: {exc}", tag="post_bash")
    sys.exit(0)


if __name__ == "__main__":
    main(_EARLY)
