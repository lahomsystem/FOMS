"""패치된 하위 프로세스에서 ``run_cpu`` 가 무거운 계산 중에도 다른 그린렛을 멈추지 않는다.

설계서 docs/specs/2026-12-19-image-work-off-web_SPEC.md 13절. 5ms 마다 깨어나는 똑딱이의 가장 긴 멈춤이
200ms(PC 가 바빠 일이 오래 걸리면 걸린 시간의 절반) 아래여야 한다. 대조로 그 자리 실행은 같은 일에서 길게 멈춘다.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

_CHILD = r"""
from gevent import monkey
monkey.patch_all()

import json, sys, time, traceback
import gevent

from foms.services.files.cpu_offload import run_cpu

MODE = sys.argv[1]


def heavy(size):
    from PIL import Image
    import io
    import os

    img = Image.frombytes("RGB", (size, size), os.urandom(size * size * 3))
    out = io.BytesIO()
    img.save(out, "PNG", compress_level=6)
    return len(out.getvalue())


def ticker(state):
    last = time.monotonic()
    while not state["stop"]:
        gevent.sleep(0.005)
        now = time.monotonic()
        state["max_gap"] = max(state["max_gap"], now - last)
        last = now


state = {"stop": False, "max_gap": 0.0}
t = gevent.spawn(ticker, state)
gevent.sleep(0.05)
state["max_gap"] = 0.0

start = time.monotonic()
if MODE == "offload":
    result = run_cpu(heavy, 2500)
elif MODE == "inplace":
    result = heavy(2500)
else:
    raised = KeyError("올라와야 함")

    def boom():
        raise raised
    same_object = has_traceback = False
    try:
        run_cpu(boom)
        result = "no-error"
    except KeyError as exc:
        result = "KeyError:" + str(exc.args[0])
        same_object = exc is raised
        has_traceback = "in boom" in "".join(traceback.format_tb(exc.__traceback__))  # 스레드 안 호출 자리가 남아 있다
elapsed = time.monotonic() - start
state["stop"] = True
gevent.sleep(0.02)
print(json.dumps({"max_gap_ms": state["max_gap"] * 1000, "elapsed_ms": elapsed * 1000, "result": result,
                  "same_object": MODE == "error" and same_object, "has_traceback": MODE == "error" and has_traceback}))
"""


def _run(mode: str, **env) -> dict:
    import os

    full_env = {**os.environ, "PYTHONPATH": str(ROOT), **env}
    full_env.pop("FOMS_CPU_OFFLOAD", None) if "FOMS_CPU_OFFLOAD" not in env else None
    proc = subprocess.run(
        [sys.executable, "-c", _CHILD, mode],
        cwd=ROOT,
        env=full_env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    return {**json.loads(proc.stdout.strip().splitlines()[-1]), "stderr": proc.stderr}


def test_run_cpu_keeps_other_greenlets_running():
    out = _run("offload")
    assert out["elapsed_ms"] > 100, f"일이 너무 가벼워 시험이 무의미: {out}"
    # PC 가 바쁘면 일도 똑딱이도 함께 느려진다. 일 하나를 통째로 멈춘 것과 가르려고 걸린 시간의 절반까지 봐준다.
    assert out["max_gap_ms"] < max(200, out["elapsed_ms"] / 2), out


def test_in_place_baseline_stalls_and_switch_off_matches_it():
    off = _run("offload", FOMS_CPU_OFFLOAD="off")
    # 스위치를 끄면 그 자리에서 돌아 똑딱이가 멈춘다(= 예전과 같음).
    assert off["max_gap_ms"] > 200, off


def test_exception_propagates_from_pool_thread():
    out = _run("error")
    assert out["result"] == "KeyError:올라와야 함"
    assert out["same_object"] and out["has_traceback"], out
    assert "failed with" not in out["stderr"], out["stderr"]  # gevent 가 평범한 거절을 오류처럼 찍지 않는다
