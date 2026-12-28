"""서비스가 켜질 때 부르는 파일이 정말 읽히는지, 배포를 바꾸기 전에 본다.

WORKER · SIDEFX · 밤 작업은 상태 확인(health check)이 없다. import 가 끊어진 코드가 올라가도 배포는 성공으로 끝나고,
일꾼이 계속 죽거나 밤 작업이 멈춘 뒤에야 안다(2026-12-14 밤 작업이 순환 import 로 멈췄다). 그래서 predeploy.sh 가
스키마를 기다린 뒤 이 파일을 부른다. 여기서 막히면 Railway 는 이전 배포를 그대로 돌린다.

    python tools/ops/start_check.py <worker|sidefx|cron>

파일을 읽어 들이고 함수 안 import 까지 해 볼 뿐, 일(main)은 하지 않는다.
종료 코드: 0 이상 없음 · 1 코드가 끊어짐. 환경 문제나 시간 초과는 알리기만 하고 막지 않는다(환경변수는 preflight_env.py 가 본다).
"""
from __future__ import annotations

import concurrent.futures
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
# 서비스마다 (처음 켜는 파일, 그 안에 적힌 파일도 켜는 것).
STARTS = {
    "web": (("app.py",), ("start.sh", "predeploy.sh")),
    "worker": (("tools/ops/worker_supervisor.py",), ("tools/ops/worker_supervisor.py",)),
    "sidefx": (("tools/ops/run_domain_side_effect_outbox.py",), ()),
    "cron": (("tools/cron/nightly.py",), ("tools/cron/nightly.py",)),
}
# 이름을 글자로 받아 다른 프로세스가 부르는 모듈. 새 프로세스에서 맨 먼저 불려도 깨지지 않아야 한다.
CALLED_BY_TEXT = ("foms.services.jobs.tasks", "foms.services.notifications.push_sender", "foms.services.ai_staff.evals_run")
# 배포를 막는 오류. 코드가 끊어졌을 때만 나는 것들이다.
CODE_ERRORS = ("ImportError", "ModuleNotFoundError", "AttributeError", "NameError", "SyntaxError", "IndentationError")

# 새 프로세스에서 도는 토막: 파일을 읽어 들이고(main 은 돌리지 않는다), 함수 안 import 를 적힌 차례대로 해 본다.
ENTRY = """
import ast, importlib, importlib.util, os, sys
root, target = sys.argv[1:3]
os.chdir(root); sys.path.insert(0, root)
if target.endswith('.py'):
    sys.path.insert(1, os.path.dirname(os.path.join(root, target)))
    spec = importlib.util.spec_from_file_location('entry_under_check', target)
    module = importlib.util.module_from_spec(spec); sys.modules['entry_under_check'] = module
    spec.loader.exec_module(module); path = target
else:
    module = importlib.import_module(target); path = module.__file__
tree = ast.parse(open(path, encoding='utf-8').read())
nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) and n.col_offset]
for node in sorted(nodes, key=lambda n: n.lineno):
    names = {'__package__': getattr(module, '__package__', None) or '', '__name__': module.__name__}
    exec(compile(ast.Module([node], []), f'{path}:{node.lineno}', 'exec'), names)
areas, holder = sys.modules.get('foms.platform.new_areas'), sys.modules.get('app', module)
for name, why in (areas.failures(holder.app) if areas and hasattr(holder, 'app') else {}).items():
    print('NEW_AREA_FAILED', name, why.partition(':')[0], file=sys.stderr, flush=True)
os._exit(0)  # 다 읽었으면 여기서 끝낸다. 윈도우에서는 바깥 라이브러리가 정리하다 죽는 일이 가끔 있다.
"""


def entry_points(root: Path, services: tuple[str, ...] = tuple(STARTS)) -> list[str]:
    """그 서비스가 켜질 때 부르는 파일과, 글자로 불리는 모듈."""
    listed: list[str] = []
    for service in services:
        first, texts = STARTS[service]
        listed += first
        for name in texts:
            code = "\n".join(line.split("#")[0] for line in (root / name).read_text(encoding="utf-8").splitlines())
            listed += re.findall(r"(?:tools|scripts)/[\w/]+\.py", code)
    return [*dict.fromkeys(listed), *(CALLED_BY_TEXT if "worker" in services else ())]


def start_one(root: Path, target: str, failed_areas: list[tuple[str, str]] | None = None) -> tuple[str, str] | None:
    """진입점 하나를 새 프로세스에서 읽어 들인다. 깨지면 (오류 이름, 설명)을 돌려준다.

    Args:
        failed_areas: 주면, 앱은 켜졌지만 새 코드를 달지 못한 구역의 (이름, 오류 이름)을 여기에 보탠다.
    """
    for _ in range(3):  # 윈도우에서 가끔 아무 말 없이 죽는다. 그때만 다시 켠다(진짜 고장은 늘 말을 남긴다)
        try:
            done = subprocess.run([sys.executable, "-X", "utf8", "-c", ENTRY, str(root), target], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=180, cwd=root)
        except subprocess.TimeoutExpired:
            return "Timeout", f"{target}: 3분 안에 켜지지 않았습니다"
        if done.returncode == 0:
            if failed_areas is not None:
                failed_areas += re.findall(r"^NEW_AREA_FAILED (\S+) (\S+)$", done.stderr, re.M)
            return None
        if done.stderr.strip():
            break
    said = done.stderr.strip().splitlines() or [f"아무 말 없이 멈췄습니다(종료 코드 {done.returncode})"]
    where = [line.strip() for line in said if line.strip().startswith('File "')]
    errors = [line for line in said if re.match(r"[\w.]*(Error|Exception|Exit)\b", line)]
    message = (errors or said)[-1]
    return message.split(":")[0].split(".")[-1], f"{target}: {message}  ← {where[-1] if where else ''}"


def main(service: str) -> int:
    """서비스 하나의 진입점을 모두 켜 본다."""
    targets = entry_points(REPO_ROOT, (service,))
    failed_areas: list[tuple[str, str]] = []
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda target: start_one(REPO_ROOT, target, failed_areas), targets))
    broken = 0
    for target, found in zip(targets, results):
        if found and found[0] in CODE_ERRORS:
            broken += 1
            print(f"[start-check] 코드가 끊어졌습니다 — {found[1]}", file=sys.stderr)
        elif found:  # 접속 주소가 섞여 나올 수 있어 오류 이름만 적는다
            print(f"[start-check] 알림: {target} 이(가) 켜지지 않았습니다({found[0]}). 배포는 막지 않습니다.", file=sys.stderr)
    for area, error in sorted(set(failed_areas)):  # 진입점 여럿이 같은 앱을 켜니 한 번만 적는다
        print(f"[start-check] 알림: 새 구역 {area} 을(를) 달지 못해 옛 코드로만 돕니다({error}). 배포는 막지 않습니다.", file=sys.stderr)
    print(f"[start-check] {service}: {len(targets)}개를 켜 봤고 {broken}개가 끊어졌습니다.")
    return 1 if broken else 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in STARTS:
        sys.exit(f"사용법: python tools/ops/start_check.py <{'|'.join(STARTS)}>")
    sys.exit(main(sys.argv[1]))
