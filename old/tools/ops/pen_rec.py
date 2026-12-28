"""태블릿 펜 점 단위 녹화(앱 0.4.2) 읽기 도구 — 내려받기 · 시간 줄 · 끊긴 순간 · 차례별 획 수.

설계서 ``docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md`` 5번. 줄 모양의 정본은 앱의
``android/foms-tablet/app/src/main/kotlin/kr/foms/tablet/rec/RecFormat.kt`` 맨 위 주석이다(H · E · P · M 칸).

하위 명령
* ``fetch --date YYYY-MM-DD [--sid X] --out DIR`` : R2 ``diag/pen-rec/<날짜>/<계정>-<sid>/<번호>.csv.gz`` 를 내려받는다.
  환경변수 ``R2_*`` 를 서버와 같은 이름으로 읽는다(값은 어디에도 찍지 않는다).
* ``load DIR`` : 조각을 번호 순으로 이어 풀고 줄 수 · 길이 · 판단 줄 수를 요약한다.
* ``timeline DIR [--from ms --to ms]`` : 표본 한 줄씩(상대 ms · 동작 · 포인터 · 좌표 · 필압 · 거리 · 기울기) + 판단 줄을 끼워 찍는다.
* ``gaps DIR [--win 200]`` : 펜 UP 뒤 150ms 안에 펜 DOWN 이 온 틈과 앱이 펜을 댄 채 끊은 자리(M cut)의 ±win ms 를 찍는다.
* ``steps DIR [--truth 10,10]`` : 띠의 [다음] 표시(M step)로 나눠 차례마다 펜 획 수를 센다.

읽는 일(:func:`parse_recording` 등)은 순수 함수라 R2 없이 시험한다. 출력은 UTF-8.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

try:
    from tools.ops.pen_rec_parse import (  # noqa: F401 — 시험 · 다른 도구가 pen_rec 이름으로 쓴다
        E_NAMES,
        P_NAMES,
        M_NAMES,
        RAW_NONE,
        A_DOWN,
        A_UP,
        A_CANCEL,
        A_POINTER_DOWN,
        A_POINTER_UP,
        A_HOVER_MOVE,
        A_HOVER_ENTER,
        A_HOVER_EXIT,
        MK_CUT,
        MK_SAVE,
        MK_DROP,
        MK_CANCEL,
        MK_STEP,
        ACTION_NAMES,
        TOOL_NAMES,
        PEN_TOOLS,
        HOVER_ACTIONS,
        MARK_NAMES,
        _LINE_RE,
        DEFAULT_GAP_MS,
        DEFAULT_WIN_MS,
        RecError,
        Sample,
        Event,
        Mark,
        Recording,
        float_from_bits,
        _ints,
        parse_recording,
        _SEQ_RE,
        chunk_files,
        concat_chunks,
        find_sessions,
        load_session,
        _fmt_sample,
        _fmt_mark,
        timeline_lines,
        Gap,
        _pen_events,
        find_gaps,
        _dist,
        describe_gap,
        gap_report,
        StepCount,
        count_steps,
        steps_report,
        summary_lines,
    )
except ImportError:  # 스크립트로 바로 돌릴 때
    from pen_rec_parse import (  # type: ignore[no-redef]  # noqa: F401
        E_NAMES,
        P_NAMES,
        M_NAMES,
        RAW_NONE,
        A_DOWN,
        A_UP,
        A_CANCEL,
        A_POINTER_DOWN,
        A_POINTER_UP,
        A_HOVER_MOVE,
        A_HOVER_ENTER,
        A_HOVER_EXIT,
        MK_CUT,
        MK_SAVE,
        MK_DROP,
        MK_CANCEL,
        MK_STEP,
        ACTION_NAMES,
        TOOL_NAMES,
        PEN_TOOLS,
        HOVER_ACTIONS,
        MARK_NAMES,
        _LINE_RE,
        DEFAULT_GAP_MS,
        DEFAULT_WIN_MS,
        RecError,
        Sample,
        Event,
        Mark,
        Recording,
        float_from_bits,
        _ints,
        parse_recording,
        _SEQ_RE,
        chunk_files,
        concat_chunks,
        find_sessions,
        load_session,
        _fmt_sample,
        _fmt_mark,
        timeline_lines,
        Gap,
        _pen_events,
        find_gaps,
        _dist,
        describe_gap,
        gap_report,
        StepCount,
        count_steps,
        steps_report,
        summary_lines,
    )

# ── R2 내려받기 ────────────────────────────────────────────────────────────


def r2_client_from_env(env: dict[str, str] | None = None):
    """서버(foms/services/storage.py)와 같은 이름의 환경변수로 R2 클라이언트와 버킷 이름을 만든다."""
    env = os.environ if env is None else env
    endpoint = env.get("R2_ENDPOINT")
    account = env.get("R2_ACCOUNT_ID")
    if not endpoint and account:
        endpoint = f"https://{account}.r2.cloudflarestorage.com"
    key, secret, bucket = env.get("R2_ACCESS_KEY_ID"), env.get("R2_SECRET_ACCESS_KEY"), env.get("R2_BUCKET_NAME")
    missing = [
        name for name, v in (
            ("R2_ENDPOINT 또는 R2_ACCOUNT_ID", endpoint), ("R2_ACCESS_KEY_ID", key),
            ("R2_SECRET_ACCESS_KEY", secret), ("R2_BUCKET_NAME", bucket),
        ) if not v
    ]
    if missing:
        raise RecError("R2 환경변수가 비었다: " + ", ".join(missing))
    import boto3  # 늦게 불러온다(읽기 명령은 boto3 가 없어도 돈다)

    client = boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id=key, aws_secret_access_key=secret, region_name="auto"
    )
    return client, bucket


def plan_downloads(keys: list[str], date: str, sid: str | None) -> list[tuple[str, str]]:
    """R2 키 목록에서 받을 것만 골라 (키, 내려받을 상대 경로 ``<계정>-<sid>/<번호>.csv.gz``) 로."""
    pat = re.compile(rf"^diag/pen-rec/{re.escape(date)}/([0-9]+-[a-z0-9]{{12}})/([0-9]{{3}}\.csv\.gz)$")
    out: list[tuple[str, str]] = []
    for key in keys:
        m = pat.match(key)
        if not m:
            continue
        if sid and not m.group(1).endswith("-" + sid):
            continue
        out.append((key, f"{m.group(1)}/{m.group(2)}"))
    return sorted(out, key=lambda kv: kv[1])


def cmd_fetch(args: argparse.Namespace) -> int:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        print("--date 는 YYYY-MM-DD", file=sys.stderr)
        return 2
    client, bucket = r2_client_from_env()
    prefix = f"diag/pen-rec/{args.date}/"
    keys: list[str] = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        keys += [o["Key"] for o in page.get("Contents", [])]
    plan = plan_downloads(keys, args.date, args.sid)
    if not plan:
        print(f"{prefix} 아래에 받을 조각이 없다" + (f" (sid={args.sid})" if args.sid else ""))
        return 1
    out = Path(args.out)
    for key, rel in plan:
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(client.get_object(Bucket=bucket, Key=key)["Body"].read())
        print(f"받음 {rel}")
    print(f"조각 {len(plan)}개를 {out} 에 저장")
    return 0


# ── 명령줄 ─────────────────────────────────────────────────────────────────


def _load(args: argparse.Namespace) -> Recording:
    return load_session(Path(args.dir), getattr(args, "sid", None))


def cmd_load(args: argparse.Namespace) -> int:
    print("\n".join(summary_lines(_load(args))))
    return 0


def cmd_timeline(args: argparse.Namespace) -> int:
    print("\n".join(timeline_lines(_load(args), args.t_from, args.t_to)))
    return 0


def cmd_gaps(args: argparse.Namespace) -> int:
    print("\n".join(gap_report(_load(args), args.win, args.max_gap)))
    return 0


def cmd_steps(args: argparse.Namespace) -> int:
    truth = [int(x) for x in args.truth.split(",")] if args.truth else None
    print("\n".join(steps_report(_load(args), truth)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="펜 녹화 읽기 도구(설계서 2026-12-20-tablet-pen-raw-recording)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="R2 에서 그날 조각을 내려받는다")
    f.add_argument("--date", required=True, help="KST 날짜 YYYY-MM-DD")
    f.add_argument("--sid", help="녹화 번호 12자(없으면 그날 전부)")
    f.add_argument("--out", required=True)
    f.set_defaults(func=cmd_fetch)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("dir", help="조각 폴더(또는 그 위 폴더)")
        p.add_argument("--sid", help="폴더 안에 녹화가 여럿일 때 고르는 글자")

    ld = sub.add_parser("load", help="조각을 이어 풀고 요약")
    common(ld)
    ld.set_defaults(func=cmd_load)

    tl = sub.add_parser("timeline", help="표본 · 판단을 시간 줄로")
    common(tl)
    tl.add_argument("--from", dest="t_from", type=int, help="상대 ms 부터")
    tl.add_argument("--to", dest="t_to", type=int, help="상대 ms 까지")
    tl.set_defaults(func=cmd_timeline)

    gp = sub.add_parser("gaps", help="펜 UP→DOWN 짧은 틈과 앱 끊김 주변")
    common(gp)
    gp.add_argument("--win", type=int, default=DEFAULT_WIN_MS, help="앞뒤로 보는 ms(기본 200)")
    gp.add_argument("--max-gap", type=int, default=DEFAULT_GAP_MS, help="UP 뒤 DOWN 까지 ms 상한(기본 150)")
    gp.set_defaults(func=cmd_gaps)

    st = sub.add_parser("steps", help="[다음] 표시로 나눠 차례마다 획 수")
    common(st)
    st.add_argument("--truth", help="정답 획 수를 차례 순으로(예 10,10)")
    st.set_defaults(func=cmd_steps)
    return ap


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except RecError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
