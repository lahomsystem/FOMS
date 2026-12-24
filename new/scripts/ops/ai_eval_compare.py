"""AI 시험 흔들림 셈 — 결과 줄을 읽어 폭 비교 · 하나 빼고 견주기 · 문제별 세 풀이를 찍는다(읽기만 한다).

설계서 docs/specs/2026-12-14-ai-eval-noise-fixes_SPEC.md 2.5. 셈은 foms/services/ai_staff/evals_band.py 한 곳이고 화면 구절과 같다.

    python scripts/ops/ai_eval_compare.py                      # 가장 새 시험을 지난 시험들과 견준다
    python scripts/ops/ai_eval_compare.py --run 66 --base 61,63,64,65
    python scripts/ops/ai_eval_compare.py --leave-one-out      # 기준선을 하나씩 새 결과로 놓고 거짓 좋아짐 · 나빠짐 수
    python scripts/ops/ai_eval_compare.py --cases --run 66     # (마이그레이션 aistaff_01 뒤에만) 채점 표에서 문제마다 세 풀이의 코드 · 표 · 까닭(가린 글)
    python scripts/ops/ai_eval_compare.py --file runs.json     # DB 대신 결과 줄 파일(합성 · 내려받은 것)

주의: --base 를 주지 않으면 기준선은 같은 지문 · 판 · 되풀이 수의 지난 시험 모두다. 고친 뒤 시험이 섞여 있으면 기준선에도
섞여 들어가 흔들림 폭이 잘못 잡힌다 — 고치기 전 시험 번호를 --base 로 꼭 준다.

DB 에서 읽을 때는 환경변수 DATABASE_URL 이 가리키는 곳을 읽기 전용 거래로만 열고 아무것도 쓰지 않는다. 운영은 총괄이 읽기
전용으로만 돌린다. 찍힌 글은 저장소에 넣지 않는다.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Mapping, Optional, Sequence

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from foms.services.ai_staff import evals_band as band_calc  # noqa: E402  (경로를 먼저 잡아야 한다)


def _runs_from_file(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    runs = data.get("runs") if isinstance(data, dict) else data
    return [run for run in runs or [] if isinstance(run, dict)]


def _runs_from_db() -> list[dict[str, Any]]:
    from db import db_session
    from sqlalchemy import text

    from foms.services.ai_staff import evals

    session = db_session()
    try:
        session.execute(text("SET TRANSACTION READ ONLY"))  # 읽기 전용 거래 — 쓰기는 서버가 막는다
        return evals.latest_results(session)
    finally:
        session.rollback()
        session.close()


def _by_id(runs: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """번호가 있는 시험만, 새 것부터."""
    return sorted((run for run in runs if isinstance(run.get("id"), int)), key=lambda run: -run["id"])


def _pick(runs: Sequence[Mapping[str, Any]], run_id: Optional[int]) -> Optional[Mapping[str, Any]]:
    """견줄 새 결과 — 번호를 주면 그 시험, 아니면 통과 횟수 칸이 있는 가장 새 시험."""
    if run_id is not None:
        return next((run for run in runs if run["id"] == run_id), None)
    return next((run for run in runs if band_calc.marks_of(run) is not None), None)


def _line(run: Mapping[str, Any], common: Sequence[str]) -> str:
    marks = band_calc.marks_of(run) or {}
    times = band_calc.repeats_of(run)
    total = sum(marks[turn] for turn in common)
    majority = sum(band_calc.wins(marks[turn], times) for turn in common)
    return f"  시험 {run['id']}: 총점 {total}/{len(common) * times}  다수결 {majority}/{len(common)}"


def _common(runs: Sequence[Mapping[str, Any]]) -> list[str]:
    tables = [band_calc.marks_of(run) or {} for run in runs]
    dropped = frozenset().union(*(band_calc.excluded_of(run) for run in runs))
    return sorted(set.intersection(*(set(t) for t in tables)) - dropped, key=lambda turn: (len(turn), turn)) if tables else []


def _print_compare(new: Mapping[str, Any], base: Sequence[Mapping[str, Any]], threshold: Optional[int],
                   has_base: bool = True) -> int:
    band = band_calc.compare(new, base)
    if not has_base:
        print("주의: --base 를 안 주어서 고친 뒤 시험도 기준선에 섞였을 수 있습니다.")
    print(f"새 결과: 시험 {new['id']}(고정 지문 {new.get('set_key')} · 판정 판 {new.get('judge')} · 되풀이 {band_calc.repeats_of(new)})")
    print(f"기준선: {', '.join(str(run['id']) for run in base) or '없음'}")
    if band is None:
        print(f"기준선이 {band_calc.MIN_BASE}번 미만이라 폭을 세울 수 없습니다.")
        return 1
    common = _common([*base, new])
    for run in (*base, new):
        print(_line(run, common))
    print(f"센 문제 {band.common}개, 뺀 문제 {len(band.dropped)}개{' ' + ','.join(band.dropped) if band.dropped else ''}")
    print(f"기준선 총점 평균 {band.total_base:.1f}, 표준 편차 {band.base_sd:.2f}, 새 결과 {band.total_new}"
          f" -> 차이 {band.diff:+.1f}{'(흔들림 안)' if band.within_noise else '(흔들림 밖)'}")
    print(f"다수결: 새 결과 {band.majority_new}문제, 기준선 {', '.join(str(n) for n in band.majority_base)}")
    print(f"확실히 좋아짐 {len(band.better)}개 {','.join(band.better)} / 확실히 나빠짐 {len(band.worse)}개 {','.join(band.worse)}")
    if threshold is None:
        print("효과 판정: 문턱 미정(--threshold N 으로 줄 수 있다)")
    else:
        print(f"효과 판정(문턱 {threshold}): {'효과 있음' if band_calc.effect(band, threshold) else '효과 없음'}")
    print(f"화면 구절: {band_calc.phrase(band)}")
    return 0


def _print_leave_one_out(base: Sequence[Mapping[str, Any]]) -> int:
    print(f"하나 빼고 견주기: 기준선 {len(base)}번 {', '.join(str(run['id']) for run in base)}")
    results = band_calc.leave_one_out(base)
    if len(base) < band_calc.MIN_BASE + 1:
        print(f"기준선이 {band_calc.MIN_BASE + 1}번 미만이라 하나를 빼면 폭을 세울 수 없습니다.")
        return 1
    worst = 0
    for run_id, band in results:
        if band is None:
            print(f"  시험 {run_id}: 견줄 수 없음(통과 횟수 칸 없음)")
            continue
        print(f"  시험 {run_id}: 거짓 좋아짐 {len(band.better)} {','.join(band.better)} / 거짓 나빠짐 {len(band.worse)} {','.join(band.worse)}")
        worst = max(worst, len(band.better), len(band.worse))
    print(f"가장 많이 저절로 나온 수: {worst}")
    return 0


def _print_cases(run_id: int) -> int:
    """채점 표에서 문제마다 세 풀이의 코드 · 표 · 까닭. 새 칸(judge_why · judge_votes · tries)은 마이그레이션 뒤에만 있다."""
    from db import db_session
    from sqlalchemy import text

    from foms.persistence.graft.models import AiStaffEvalMark as Mark

    session = db_session()
    try:
        session.execute(text("SET TRANSACTION READ ONLY"))
        rows = session.query(Mark.turn_id, Mark.judge_code, Mark.judge_votes, Mark.judge_why, Mark.tries).filter(
            Mark.run_id == run_id).order_by(Mark.turn_id).all()
        print(f"시험 {run_id} 채점 표 {len(rows)}줄")
        for row in rows:
            votes, why = getattr(row, "judge_votes", None) or "", getattr(row, "judge_why", None) or ""
            print(f"  차례 {row.turn_id}: 첫 풀이 코드 {row.judge_code} 표 [{votes}] 까닭 {why}")
            tries = getattr(row, "tries", None)
            for number, item in enumerate(tries if isinstance(tries, list) else [], start=2):
                item = item if isinstance(item, dict) else {}
                print(f"    {number}번째 풀이: 코드 {item.get('code') or ''} 표 [{item.get('votes') or ''}] 까닭 {item.get('why') or ''}")
        return 0
    finally:
        session.rollback()
        session.close()


def _ids(text: str) -> list[int]:
    return [int(part) for part in text.split(",") if part.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # PS-ENC-01 — 한글 출력은 UTF-8
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--run", type=int, help="견줄 새 결과의 시험 번호(없으면 가장 새 시험)")
    parser.add_argument("--base", type=_ids, help="기준선 시험 번호들(쉼표) — 없으면 같은 지문 · 판 · 되풀이 수의 지난 시험 모두(주의: 고친 뒤 시험도 기준선에 섞인다)")
    parser.add_argument("--file", help="결과 줄 JSON 파일(DB 대신)")
    parser.add_argument("--leave-one-out", action="store_true", help="기준선을 하나씩 새 결과로 놓고 거짓 좋아짐 · 나빠짐 수")
    parser.add_argument("--cases", action="store_true", help="--run 시험의 채점 표 문제마다 세 풀이(DB 만 · 마이그레이션 aistaff_01 뒤에만)")
    parser.add_argument("--threshold", type=int, help="효과 있음 문턱(좋아짐 − 나빠짐)")
    args = parser.parse_args(argv)
    if args.cases:
        if args.run is None:
            parser.error("--cases 는 --run 이 필요합니다")
        return _print_cases(args.run)
    runs = _by_id(_runs_from_file(args.file) if args.file else _runs_from_db())
    new = _pick(runs, args.run)
    if new is None:
        print("견줄 시험이 없습니다.")
        return 1
    older = [run for run in runs if run["id"] < new["id"]]
    if args.base is not None:
        base = [run for run in runs if run["id"] in args.base and run["id"] != new["id"]]
    else:
        base = band_calc.baseline_of(new, older)
    if args.leave_one_out:
        return _print_leave_one_out(base)
    return _print_compare(new, base, args.threshold, args.base is not None)


if __name__ == "__main__":
    sys.exit(main())
