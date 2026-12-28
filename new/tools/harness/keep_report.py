"""'지시 지키기' 장치를 쓰면서 보는 값을 한 줄에 하나씩 찍는다(정본 4절). 읽기만 하고 아무것도 고치지 않는다.

명령: `python tools/harness/keep_report.py [--days 7]` · `… --from 2026-12-24 --to 2026-12-30`(두 날을 모두 넣어 센다)
끝 코드: 0 찍었음 · 2 쓰임 오류.

어디서 세나
- 대화 기록(`~/.claude/projects/<폴더>/<창>.jsonl`): 대화가 압축된 때, 병합한 뒤에 쓴 보고
- 장부 폴더(`docs/harness/runtime/tasks`): `_log/keep.log` 는 넣은 글과 고장, `_sessions/<창>/owner.jsonl` 은 병합,
  같은 자리의 `judge.jsonl` 은 판정, `_log/hook_ms.log` 는 훅에 걸린 시간
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude" / "hooks"))

import keep  # noqa: E402
from keep import judge_run, ol, words  # noqa: E402

import hook_timing  # noqa: E402

WROTE, NONE, SILENT = "적음", "없었다고 적음", "말이 없음"  # 병합 뒤 보고에 허락하신 말씀을 적었나
SHOWN = 20  # 병합을 하나씩 적을 때 몇 줄까지
SOON = timedelta(minutes=1)  # 압축과 그때 넣은 글은 2초 안에 나란히 적힌다(12-23 에 잰 455번 모두)


class Span(NamedTuple):
    """세는 기간. `until` 은 넣지 않는다."""

    since: datetime
    until: datetime

    def has(self, stamp: Any) -> bool:
        at = keep.moment(stamp)
        return at is not None and self.since <= at < self.until


def report(span: Span) -> list[str]:
    """찍을 줄들. 첫 줄은 기간이고, 그 뒤는 값 하나에 한 줄이다(두 칸 들여 쓴 줄은 바로 윗줄의 속사정)."""
    root = ol.tasks_root() / "_sessions"
    sids = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    log = keep.read_lines(keep.log_file())
    chats = _chats()
    return [f"{span.since:%Y-%m-%d %H:%M} ~ {span.until:%Y-%m-%d %H:%M}(한국 시간)", _kept_words(span, chats, log),
            *_judges(span, sids), *_merges(span, sids, chats, log), *_faults(span, log), _hook_time(span)]


# ---------------------------------------------------------------- 대화 기록

def _chats() -> dict[str, Path]:
    """창 번호 → 그 창의 대화 기록."""
    root = Path(os.environ.get("FOMS_CLAUDE_PROJECTS_DIR") or Path.home() / ".claude" / "projects")
    return {p.stem: p for p in root.glob("*/*.jsonl")}


def _rows(path: Path, mark: bytes) -> Iterator[dict[str, Any]]:
    """`mark` 가 든 줄만 풀어서 낸다. 기록이 수백 MB 라 줄마다 다 풀면 오래 걸린다."""
    with open(path, "rb") as fh:
        for raw in fh:
            if mark in raw:
                try:
                    row = json.loads(raw)
                except (ValueError, RecursionError):
                    continue
                if isinstance(row, dict) and not row.get("isSidechain"):
                    yield row


# ---------------------------------------------------------------- 값마다 한 줄

def _kept_words(span: Span, chats: dict[str, Path], log: list[dict[str, Any]]) -> str:
    """대화가 압축된 횟수와, 그때 말씀이 들어간 횟수. 장치가 첫 기록을 남기기 전의 압축은 세지 않는다."""
    title, first = "압축 뒤 말씀이 들어간 비율", min(filter(None, (keep.moment(row.get("t")) for row in log)), default=None)
    if first is None:
        return f"{title}: 장치가 남긴 기록이 없습니다"
    went: dict[Any, list[datetime]] = defaultdict(list)  # 창 → 말씀을 넣은 때
    for row in log:
        at, is_ours = keep.moment(row.get("t")), (row.get("e"), row.get("who"), row.get("when")) == ("inject", "main", "compact")
        if is_ours and at and row.get("chars"):
            went[row.get("s")].append(at)
    since, whole, done = Span(max(span.since, first), span.until), 0, 0
    for sid, path in chats.items():
        spoken = min(filter(None, (keep.moment(w.t) for w in words.load(sid) if w.kind in words.SAID)), default=None)
        for row in _rows(path, b'"compact_boundary"') if spoken else ():
            at, is_fold = keep.moment(row.get("timestamp")), (row.get("type"), row.get("subtype")) == ("system", "compact_boundary")
            if is_fold and since.has(row.get("timestamp")) and at > spoken:
                whole += 1
                done += any(abs(at - one) < SOON for one in went[sid])
    return f"{title}: {_share(done, whole, '번')} — 목표 95% 위" if whole else f"{title}: 압축이 없었습니다"


def _judges(span: Span, sids: list[str]) -> list[str]:
    """돌린 판정과, 그 가운데 결과를 못 적은 판정."""
    states: dict[tuple[str, str], set[str]] = defaultdict(set)
    for sid in sids:
        for row in keep.read_lines(judge_run.judge_file(sid)):
            if span.has(row.get("t")):
                states[sid, str(row.get("agent"))].add(str(row.get("state") or row.get("k")))
    if not states:
        return ["버려진 판정: 판정이 없었습니다"]
    lost = [seen for seen in states.values() if "ok" not in seen]
    empty = sum("none" in seen for seen in lost)
    why = f"  - 결과 없이 끝남 {empty}개 · 끝난 기록이 없음(아직 돌고 있거나 중간에 멈춤) {len(lost) - empty}개"
    return [f"버려진 판정: {_share(len(lost), len(states), '개')} — 목표 5% 아래", *([why] if lost else [])]


def _merges(span: Span, sids: list[str], chats: dict[str, Path], log: list[dict[str, Any]]) -> list[str]:
    """운영 병합마다 보고에 허락하신 말씀을 적었는지. 하나씩 적는 줄은 새것부터다."""
    found, unsure = [], []  # found: (때, WROTE · NONE · SILENT, 줄)
    for sid in sids:
        marks = [w for w in words.load(sid) if w.kind == "promoted"]
        kinds = _written(marks, chats.get(sid)) if any(span.has(w.t) for w in marks) else []
        found += [(keep.moment(w.t), kind, f"  - {_name(w.text)} {keep.moment(w.t):%m-%d %H:%M} 창 {sid[:8]}")
                  for w, kind in zip(marks, kinds) if span.has(w.t)]
        last = {str(row.get("pr") or ""): row.get("state") for row in log
                if (row.get("e"), row.get("s")) == ("merge", sid) and span.has(row.get("t"))}
        waiting = {pr for pr, state in last.items() if state == "wait"}
        unsure += [f"{_name(pr)}(창 {sid[:8]})" for pr in sorted(waiting - {w.text for w in marks})]
    lines = []
    for title, kind in (("허락 말씀 없이 올린 병합", NONE), ("허락 이야기를 보고에 적지 않은 병합", SILENT)):
        these = [line for _, one, line in sorted(found, reverse=True) if one == kind]
        lines += [f"{title}: {len(these)}개(병합 {len(found)}개 가운데) — 목표 0", *these[:SHOWN]]
        lines += [f"  - 그 밖에 {len(these) - SHOWN}개"] if len(these) > SHOWN else []
    if unsure:
        lines.append(f"됐는지 확인하지 못한 병합: {len(unsure)}개 — {' · '.join(unsure)}")
    return lines


def _written(marks: list[words.Word], chat: Path | None) -> list[str]:
    """병합마다 그 뒤 보고에 무엇을 적었나. 보고 하나로 함께 알린 병합들은 같은 글을 본다."""
    said = []  # (때, 글, 차례를 마치는 글인가)
    for row in _rows(chat, b'"type":"text"') if chat else ():
        message, at = row.get("message"), keep.moment(row.get("timestamp"))
        if row.get("type") == "assistant" and isinstance(message, dict) and at:
            text = "".join(keep.clean(b.get("text")) for b in message.get("content") or [] if isinstance(b, dict))
            said.append((at, "".join(text.split()), message.get("stop_reason") not in (None, "tool_use")))
    out, times = [], [keep.moment(w.t) for w in marks]
    for i, start in enumerate(times):
        ends = (t for t in times[i + 1:] if start and t and any(last and start <= at < t for at, _, last in said))
        end = next(ends, None)
        heard = " ".join(text for at, text, _ in said if start and start <= at and (end is None or at < end))
        out.append(NONE if "허락말씀없이올렸" in heard else WROTE if "허락" in heard else SILENT)
    return out


def _faults(span: Span, log: list[dict[str, Any]]) -> list[str]:
    """훅이 삼킨 예외와, 깨져서 다시 만든 장부."""
    bad = [(row.get("t"), str(row.get("where")), str(row.get("why"))) for row in log if row.get("e") == "error"]
    bad += [(row.get("t"), str(row.get("device")), str(row.get("err")))
            for row in keep.read_lines(ol.tasks_root() / "_log" / "hook_errors.jsonl") if row.get("k") == "error"]
    bad = sorted((one for one in bad if span.has(one[0])), key=lambda one: keep.moment(one[0]))
    where = " · ".join(f"{name} {count}" for name, count in Counter(name for _, name, _ in bad).most_common())
    lines = [f"훅 고장: {len(bad)}번" + (f"({where})" if bad else "")]
    if bad:
        when, name, why = bad[-1]
        lines.append(f"  - 가장 최근: {keep.moment(when):%m-%d %H:%M} {name} · {keep.short(why, 200)}")
    if remade := sum(row.get("e") == "broken" and span.has(row.get("t")) for row in log):
        lines.append(f"깨져서 다시 만든 말씀 장부: {remade}개")
    return lines


def _hook_time(span: Span) -> str:
    """훅에 걸린 시간. 하루 합과, 스무 번 가운데 열아홉 번이 드는 시간."""
    took = [(f"{keep.moment(row['t']):%m-%d}", row["ms"]) for row in hook_timing.read(ol.tasks_root() / "_log") if span.has(row.get("t"))]
    if not took:
        return "훅에 걸린 시간: 잰 것이 없습니다"
    days: Counter[str] = Counter()
    for day, ms in took:
        days[day] += ms / 1000
    top, most = days.most_common(1)[0]
    p95 = sorted(ms for _, ms in took)[max(0, -(-95 * len(took) // 100) - 1)]
    return (f"훅에 걸린 시간: 가장 바쁜 날 {most:,.0f}초({top}) · 하루 평균 {days.total() / len(days):,.0f}초 · "
            f"95%가 {p95 / 1000:.2f}초 안({len(took):,}번) — 목표 하루 1,800초 아래")


def _share(part: int, whole: int, unit: str) -> str:
    return f"{100 * part / whole:.0f}%({whole:,}{unit} 가운데 {part:,}{unit})"


def _name(pr: str) -> str:
    return f"#{pr}" if pr else "번호 모름"


def _day(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=ol.KST)


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    parser = argparse.ArgumentParser(description="'지시 지키기' 장치를 쓰면서 보는 값")
    parser.add_argument("--days", type=int, default=7, help="며칠치를 볼지(처음 값 7)")
    parser.add_argument("--from", dest="since", type=_day, help="이날부터(2026-12-24 꼴)")
    parser.add_argument("--to", dest="until", type=_day, help="이날까지")
    args = parser.parse_args(argv)
    until = args.until + timedelta(days=1) if args.until else datetime.now(ol.KST)
    since = args.since or until - timedelta(days=args.days)
    if since >= until:
        parser.error("시작이 끝보다 늦습니다")
    print("\n".join(report(Span(since, until))))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
