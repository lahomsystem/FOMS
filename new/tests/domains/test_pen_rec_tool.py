"""``tools/ops/pen_rec.py`` — 펜 녹화 읽기 도구(R2 없이, 손으로 만든 녹화로).

줄 모양 정본: ``android/foms-tablet/.../rec/RecFormat.kt``. 여기서는 같은 모양의 글을 시험 안에서 만든다.
"""

from __future__ import annotations

import gzip
import struct
from pathlib import Path

import pytest

from tools.ops import pen_rec as pr

RAW_NONE = -(2**31)


def bits(v: float) -> int:
    """Kotlin Float.floatToRawIntBits 와 같은 부호 있는 32비트 정수."""
    return struct.unpack("<i", struct.pack("<f", v))[0]


class Rec:
    """줄을 쌓아 녹화 글을 만든다."""

    def __init__(self) -> None:
        self.lines = ["H,1,15,1766000000,1920,1200,2000"]
        self.seq = 0

    def event(self, layer, t, action, x, y, p, *, tool=2, dist=0, tilt=0, flags=0, hist=None):
        """사건 하나(+ 현재 표본 하나). hist 는 [(t, x, y, p), ...] 과거 표본."""
        self.seq += 1
        hist = hist or []
        self.lines.append(f"E,{self.seq},{layer},{t},{t},{t - 5},{action},0,1,{len(hist)},{flags},16386,7,0,0")
        for i, (ht, hx, hy, hp) in enumerate(hist):
            self.lines.append(f"P,{self.seq},{i},{ht},0,{tool},{bits(hx)},{bits(hy)},{bits(hp)},100,0,0,0,0,0,{dist},{tilt},{RAW_NONE},{RAW_NONE}")
        self.lines.append(
            f"P,{self.seq},{len(hist)},{t},0,{tool},{bits(x)},{bits(y)},{bits(p)},100,5300,4100,6000,5000,-1571,{dist},{tilt},{int(x * 1000)},{int(y * 1000)}"
        )

    def mark(self, t, code, a=0, b=0):
        self.lines.append(f"M,{t},{self.seq},{code},{a},{b}")

    def stroke(self, t0, t1, x0, y0, p=0.5):
        self.event(0, t0, 0, x0, y0, p)
        self.event(0, (t0 + t1) // 2, 2, x0 + 10, y0, p)
        self.event(0, t1, 1, x0 + 20, y0, p)

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


def build() -> Rec:
    """차례 1: 획 A(0~100) 뒤 30ms 만에 획 B(130~200, 틈 사이 뜬 표본 둘) + 앱 끊김 한 번.
    차례 2: 획 C(500~600) 와 획 D(1000~1100, 앞 획과 틈 400ms)."""
    r = Rec()
    r.mark(0, 20, 1, 0)
    r.stroke(0, 100, 100.0, 50.0)
    r.event(1, 100, 9, 120.0, 50.0, 0.0, dist=0)          # UP 순간 HOVER_ENTER
    r.event(1, 112, 7, 122.5, 50.0, 0.0, dist=40)
    r.event(1, 124, 7, 125.0, 50.0, 0.0, dist=20)
    r.event(1, 130, 10, 126.0, 50.0, 0.0, dist=10)       # DOWN 순간 HOVER_EXIT
    r.event(0, 130, 0, 126.0, 50.0, 0.4)
    r.mark(130, 5, 3, 700)                                # M cut
    r.event(0, 200, 1, 150.0, 50.0, 0.4)
    r.mark(450, 20, 2, 0)
    r.stroke(500, 600, 100.0, 80.0)
    r.stroke(1000, 1100, 100.0, 110.0)
    r.mark(1100, 6, 5, 1)
    r.mark(1100, 6, 5, 1)
    return r


def test_float_from_bits_부호_있는_정수와_없는_정수를_모두_되돌린다():
    assert pr.float_from_bits(bits(-20.25)) == -20.25
    assert pr.float_from_bits(bits(0.43)) == pytest.approx(0.43, abs=1e-6)
    assert pr.float_from_bits(bits(-20.25) & 0xFFFFFFFF) == -20.25
    assert pr.float_from_bits(0x3F800000) == 1.0


def test_parse_머리_사건_표본_판단을_읽는다():
    rec = pr.parse_recording(build().text())
    assert rec.header["start_epoch_s"] == 1766000000
    assert rec.header["screen_w"] == 1920
    assert len(rec.events) == 15  # 획 A 3 · 뜬 표본 4 · 획 B 2 · 획 C 3 · 획 D 3
    first = rec.events[0]
    assert (first.action_name, first.layer, first.seq) == ("DOWN", 0, 1)
    s = first.samples[0]
    assert (s.x, s.y) == (100.0, 50.0)
    assert s.p == 0.5 and s.tool == 2 and s.pid == 0
    assert s.raw is not None  # 현재 표본에는 raw 가 있다
    hover = next(e for e in rec.events if e.action == pr.A_HOVER_MOVE)
    assert hover.samples[0].dist == 0.04 and hover.layer == 1
    assert [m.name for m in rec.marks][:2] == ["step", "cut"]


def test_parse_과거_표본과_raw_없음을_읽는다():
    r = Rec()
    r.event(0, 20, 2, 5.0, 6.0, 0.3, hist=[(10, 1.0, 2.0, 0.1), (15, 3.0, 4.0, 0.2)])
    rec = pr.parse_recording(r.text())
    ev = rec.events[0]
    assert ev.hist == 2 and len(ev.samples) == 3
    assert [s.raw is None for s in ev.samples] == [True, True, False]
    assert [s.t for s in ev.samples] == [10, 15, 20]
    assert [s.x for s in ev.current()] == [5.0]


def test_parse_약속을_어긴_줄은_거절한다():
    for bad in ("E,1.5,0", "e,1,2", "E,1,x", "H,1,15", "Z,1,2", "P,9,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0"):
        with pytest.raises(pr.RecError):
            pr.parse_recording(bad + "\n")
    # strict 가 아니면 건너뛴다
    rec = pr.parse_recording("E,1.5,0\nM,1,0,20,1,0\n", strict=False)
    assert len(rec.marks) == 1


def test_조각_번호_순으로_이어_푼다(tmp_path: Path):
    text = build().text()
    lines = text.splitlines(keepends=True)
    cut = len(lines) // 2
    folder = tmp_path / "38-abcdefghij12"
    folder.mkdir()
    # 번호 순서와 파일 만든 순서를 일부러 어긋나게 둔다
    (folder / "001.csv.gz").write_bytes(gzip.compress("".join(lines[cut:]).encode("ascii")))
    (folder / "000.csv.gz").write_bytes(gzip.compress("".join(lines[:cut]).encode("ascii")))
    whole = pr.load_session(tmp_path)  # 위 폴더에서도 찾는다
    assert len(whole.events) == len(pr.parse_recording(text).events)
    assert pr.load_session(folder).marks[0].name == "step"
    (folder / "003.csv.gz").write_bytes(b"")
    with pytest.raises(pr.RecError):
        pr.load_session(folder)  # 002 가 빠짐


def test_timeline_표본과_판단이_차례대로_끼고_구간을_자른다():
    rec = pr.parse_recording(build().text())
    lines = pr.timeline_lines(rec)
    assert "step" in lines[0] and "a=1" in lines[0]
    assert any("HOVER_ENTER" in ln and "dist= 0.000" in ln for ln in lines)
    # 같은 130ms 에서 HOVER_EXIT → DOWN → cut 순서 그대로
    idx = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("130")]
    assert ["HOVER_EXIT" in lines[idx[0]], "DOWN" in lines[idx[1]], " cut " in lines[idx[2]]] == [True] * 3
    cut = pr.timeline_lines(rec, 100, 130)
    assert all(100 <= int(ln.split()[0]) <= 130 for ln in cut) and len(cut) == 7


def test_gaps_150ms_안_UP_DOWN_쌍과_뜬_표본을_찾는다():
    rec = pr.parse_recording(build().text())
    gaps = pr.find_gaps(rec)
    assert len(gaps) == 1  # 100→130 만. 200→500(300ms) · 600→1000(400ms) 은 빠진다
    g = gaps[0]
    assert (g.up.et, g.down.et, g.gap_ms) == (100, 130, 30)
    assert g.jump_px == pytest.approx(pr._dist(g.up_sample, g.down_sample))
    assert [s.dist for s in g.hover] == [0.0, 0.04, 0.02, 0.01]
    assert pr.find_gaps(rec, max_gap_ms=20) == []
    assert len(pr.find_gaps(rec, max_gap_ms=500)) == 3  # 100→130, 200→500, 600→1000
    text = "\n".join(pr.gap_report(rec, win_ms=20))
    assert "틈 30ms" in text and "표본 사이 최대 걸음" in text and "거리 축 0.000~0.040" in text
    assert "M cut" in text and "끊김 1/1" in text
    # ±20ms 창: 80~150 안의 줄만 있고 300ms 쪽 획은 안 나온다
    assert "UP" in text and "x=   100.00 y=    80.00" not in text


def test_gaps_손가락_UP_은_펜_틈으로_세지_않는다():
    r = Rec()
    r.event(0, 0, 0, 1.0, 1.0, 0.5, tool=1)
    r.event(0, 10, 1, 1.0, 1.0, 0.5, tool=1)
    r.event(0, 20, 0, 1.0, 1.0, 0.5, tool=2)
    assert pr.find_gaps(pr.parse_recording(r.text())) == []


def test_steps_차례_표시로_나눠_펜_획_수를_센다():
    r = Rec()
    r.mark(0, 20, 1, 0)
    for i in range(10):
        r.stroke(1000 * i, 1000 * i + 100, 10.0, 10.0 * i)
        r.mark(1000 * i + 100, 6, 5, 1)
    r.mark(20000, 20, 2, 0)
    for i in range(12):  # 사람은 10획 썼는데 기기가 12번 끊었다
        r.stroke(21000 + 1000 * i, 21000 + 1000 * i + 100, 10.0, 10.0 * i)
        r.mark(21000 + 1000 * i + 100, 6, 5, 1)
    r.event(1, 50, 9, 1.0, 1.0, 0.0)  # 층 1(뜬 표본)은 획이 아니다
    counts = pr.count_steps(pr.parse_recording(r.text()))
    assert [(c.step, c.pen_down, c.pen_up, c.save) for c in counts] == [(1, 10, 10, 10), (2, 12, 12, 12)]
    rows = pr.steps_report(pr.parse_recording(r.text()), truth=[10, 10])
    assert rows[1].rstrip().endswith("맞음") and rows[2].rstrip().endswith("다름")


def test_steps_첫_표시_앞_사건은_0번_차례다():
    r = Rec()
    r.stroke(0, 10, 1.0, 1.0)
    r.mark(20, 20, 1, 0)
    r.stroke(30, 40, 1.0, 1.0)
    assert [(c.step, c.pen_down) for c in pr.count_steps(pr.parse_recording(r.text()))] == [(0, 1), (1, 1)]


def test_내려받기_계획은_날짜와_sid_로_걸러_번호_순으로_정한다():
    keys = [
        "diag/pen-rec/2026-12-20/38-aaaaaaaaaaaa/001.csv.gz",
        "diag/pen-rec/2026-12-20/38-aaaaaaaaaaaa/000.csv.gz",
        "diag/pen-rec/2026-12-20/38-bbbbbbbbbbbb/000.csv.gz",
        "diag/pen-rec/2026-12-19/38-aaaaaaaaaaaa/000.csv.gz",
        "diag/pen-rec/2026-12-20/38-aaaaaaaaaaaa/notes.txt",
    ]
    assert pr.plan_downloads(keys, "2026-12-20", None) == [
        ("diag/pen-rec/2026-12-20/38-aaaaaaaaaaaa/000.csv.gz", "38-aaaaaaaaaaaa/000.csv.gz"),
        ("diag/pen-rec/2026-12-20/38-aaaaaaaaaaaa/001.csv.gz", "38-aaaaaaaaaaaa/001.csv.gz"),
        ("diag/pen-rec/2026-12-20/38-bbbbbbbbbbbb/000.csv.gz", "38-bbbbbbbbbbbb/000.csv.gz"),
    ]
    assert [rel for _k, rel in pr.plan_downloads(keys, "2026-12-20", "bbbbbbbbbbbb")] == ["38-bbbbbbbbbbbb/000.csv.gz"]


def test_R2_환경변수가_비면_빠진_이름만_알리고_값은_찍지_않는다():
    with pytest.raises(pr.RecError) as exc:
        pr.r2_client_from_env({"R2_ACCESS_KEY_ID": "SECRETKEY123"})
    msg = str(exc.value)
    assert "R2_SECRET_ACCESS_KEY" in msg and "R2_BUCKET_NAME" in msg and "SECRETKEY123" not in msg


def test_명령줄_load_timeline_gaps_steps(tmp_path: Path, capsys):
    folder = tmp_path / "38-abcdefghij12"
    folder.mkdir()
    (folder / "000.csv.gz").write_bytes(gzip.compress(build().text().encode("ascii")))
    assert pr.main(["load", str(tmp_path)]) == 0
    assert "판단 줄: " in capsys.readouterr().out
    assert pr.main(["timeline", str(folder), "--from", "100", "--to", "130"]) == 0
    assert "HOVER_MOVE" in capsys.readouterr().out
    assert pr.main(["gaps", str(folder), "--win", "50"]) == 0
    assert "틈 1/1" in capsys.readouterr().out
    assert pr.main(["steps", str(folder), "--truth", "2,2"]) == 0
    out = capsys.readouterr().out
    assert "차례" in out
    assert pr.main(["load", str(tmp_path / "없는폴더")]) == 2
