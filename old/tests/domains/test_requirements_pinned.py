"""의존성은 정확한 버전으로 고정한다 (SPEC 2026-10-20-dependency-pins).

범위 핀(``>=``)은 빌드할 때마다 그날의 최신판을 받아 와서, 같은 커밋이 언제 빌드됐느냐에
따라 다른 코드가 돌았다. 버전 올리기는 Dependabot PR(deploy 대상)로만 한다.
"""

import re
import subprocess
import tomllib
from importlib.metadata import packages_distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_PIN = re.compile(r"^(?P<name>[a-z0-9-]+)(\[[^\]]+\])?==(?P<ver>[0-9][^\s;]*)$")
# 우리 코드가 이름을 부르지 않지만 서버에 꼭 있어야 하는 것: 웹 서버를 켜는 것(start.sh)과 시간대 자료(ZoneInfo).
_NEEDED_WITHOUT_IMPORT = {"gunicorn", "tzdata"}


def _load(name):
    return tomllib.loads((ROOT / name).read_text(encoding="utf-8"))


def _requirements():
    project = _load("pyproject.toml")
    return project["project"]["dependencies"] + project["dependency-groups"]["dev"]


def test_every_requirement_is_exactly_pinned():
    assert len(_requirements()) > 30
    loose = [req for req in _requirements() if not _PIN.match(req)]
    assert not loose, "정확한 버전(==)이 아닌 의존성:\n" + "\n".join(loose)


def test_lock_holds_the_pinned_versions():
    """pyproject.toml 만 고치고 ``uv lock`` 을 빠뜨리면 여기서 걸린다(CI · 이미지 빌드는 ``--locked`` 로 멈춘다)."""
    locked = {pkg["name"]: pkg["version"] for pkg in _load("uv.lock")["package"]}
    pins = [_PIN.match(req) for req in _requirements()]
    stale = {m["name"]: (m["ver"], locked.get(m["name"])) for m in pins if locked.get(m["name"]) != m["ver"]}
    assert not stale, f"uv.lock 이 낡았다 — `uv lock` 을 돌린다: {stale}"


def test_server_list_holds_only_what_our_code_calls():
    """딸려 오는 것까지 목록에 적으면, 안 쓰게 된 뒤에도 서버에 계속 깔린다. 그런 것은 uv.lock 이 고정한다."""
    listing = subprocess.run(["git", "ls-files", "*.py", ":!tests"], cwd=ROOT, capture_output=True, text=True, check=True)
    files = [ROOT / name for name in listing.stdout.splitlines() if (ROOT / name).is_file()]
    code = "\n".join(file.read_text(encoding="utf-8-sig") for file in files)
    owners = packages_distributions()
    called = {re.sub(r"[-_.]+", "-", owner).lower()
              for module in set(re.findall(r"^\s*(?:from|import) (\w+)", code, re.M)) for owner in owners.get(module, ())}
    listed = {_PIN.match(req)["name"] for req in _load("pyproject.toml")["project"]["dependencies"]}
    unused = listed - called - _NEEDED_WITHOUT_IMPORT
    assert not unused, f"우리 코드가 부르지 않는 패키지가 서버 목록에 있다: {sorted(unused)}"


def test_pillow_is_patched():
    locked = {pkg["name"]: pkg["version"] for pkg in _load("uv.lock")["package"]}
    major, minor = (int(x) for x in locked["pillow"].split(".")[:2])
    assert (major, minor) >= (12, 3), locked["pillow"]


def test_dependabot_targets_deploy_branch():
    text = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
    ecosystems = re.findall(r'package-ecosystem:\s*"([^"]+)"', text)
    assert {"uv", "github-actions"} <= set(ecosystems)
    assert text.count('target-branch: "deploy"') == len(ecosystems)
