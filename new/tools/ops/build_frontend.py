"""화면 코드(frontend/)를 static/dist 로 빌드한다. 지난 빌드 뒤로 고친 것이 없으면 바로 끝난다.

개발 서버(run.py)와 푸시 전 시험(pre_push_smoke.ps1)이 부른다. 배포 이미지는 Dockerfile 이 따로 빌드한다.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = "frontend"
CONFIG_FILES = ("package.json", "package-lock.json", "tsconfig.json", "vite.config.mjs")
OUTPUT_DIR = "static/dist"
INSTALLED_LOCK = "node_modules/.package-lock.json"


def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


def needs_install(root: Path) -> bool:
    """설치한 패키지가 없거나 package-lock.json 보다 오래됐으면 True."""
    return _mtime(root / INSTALLED_LOCK) < _mtime(root / "package-lock.json")


def needs_build(root: Path) -> bool:
    """빌드 결과가 없거나, 소스 · 설정 가운데 하나라도 그보다 새것이면 True."""
    built = [_mtime(path) for path in (root / OUTPUT_DIR).glob("*.js")]
    sources = [path for path in (root / SOURCE_DIR).rglob("*") if path.is_file()]
    sources += [root / name for name in CONFIG_FILES]
    return not built or min(built) < max(_mtime(path) for path in sources)


def main() -> int:
    install, build = needs_install(ROOT), needs_build(ROOT)
    if not build:
        print("[화면 빌드] 고친 것이 없어 건너뜁니다.")
        return 0
    npm = shutil.which("npm")
    if npm is None:
        print("[화면 빌드] npm 이 없습니다. Node.js 24 를 설치한 뒤 다시 실행하세요.", file=sys.stderr)
        return 1
    # 받아 둔 패키지를 먼저 써서, 새 작업 폴더에서도 인터넷을 거의 타지 않는다.
    commands = [[npm, "ci", "--prefer-offline"]] if install else []
    commands.append([npm, "run", "build"])
    for command in commands:
        code = subprocess.run(command, cwd=ROOT).returncode
        if code != 0:
            print(f"[화면 빌드] 실패했습니다: npm {' '.join(command[1:])}", file=sys.stderr)
            return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
