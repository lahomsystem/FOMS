# smoke-select: repo-guard
"""새로 쓴 구역은 '깨끗하다'의 기준을 예외 없이 지킨다. 기준은 tools/qa/clean_area.py 가 정한다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.qa import clean_area

GOOD = {
    "foms/areas/sample/routes.py": 'from flask import Blueprint\n\nfrom foms.areas.sample import service\n\nbp = Blueprint("sample", __name__)\n\n\n'
                                   '@bp.get("/sample")\ndef page() -> str:\n    """견본 화면."""\n    return service.total([1, 2])\n',
    "foms/areas/sample/service.py": 'from foms.core.money import won\n\n\ndef total(prices: list[int]) -> str:\n    """합계."""\n    return won(sum(prices))\n',
    "foms/core/money.py": 'def won(amount: int) -> str:\n    """1,000원 꼴."""\n    return f"{amount:,}원"\n',
    "templates/sample/page.html": '<p class="sample-total">{{ total }}</p>\n<script type="module" src="/x.js"></script>\n',
    "frontend/sample/page.css": ".sample-total { color: red; }\n",
    "frontend/sample/page.ts": "export const go = (): void => {};\n",
}
SERVICE = "foms/areas/sample/service.py"
SAME = "".join(f"    total_{i} = sum(prices) + {i} * 2\n" for i in range(9))


def build(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def found(root: Path) -> list[str]:
    return clean_area.problems(root, clean_area.names_of(root))


def test_our_new_code_is_clean() -> None:
    assert not found(clean_area.ROOT)


def test_good_and_empty_areas_pass(tmp_path: Path) -> None:
    assert not found(tmp_path)
    (tmp_path / "foms/areas/empty").mkdir(parents=True)
    assert not found(build(tmp_path, GOOD))


BAD = {
    "긴 함수": (SERVICE, "def total(prices):\n" + "    prices = prices\n" * 50 + "    return 1\n", "함수 total"),
    "복잡한 함수": (SERVICE, "def total(prices):\n" + "".join(f"    if prices == {i}:\n        return {i}\n" for i in range(11)), "C901"),
    "깊은 들여쓰기": (SERVICE, "def total(prices):\n    for a in prices:\n        for b in a:\n            for c in b:\n                if c:\n                    return c\n", "PLR1702"),
    "긴 파일": (SERVICE, GOOD[SERVICE] + "\nX = 1\n" * 260, "파일이"),
    "넓은 except": (SERVICE, "def total(prices):\n    try:\n        return 1\n    except Exception:\n        return 2\n", "BLE001"),
    "함수 안 import": (SERVICE, "def total(prices):\n    import json\n    return json.dumps(prices)\n", "PLC0415"),
    "까닭 없는 예외": (SERVICE, "def total(prices):\n    import json  # noqa: PLC0415\n    return json.dumps(prices)\n", "까닭이 없다"),
    "막아 둔 코드": (SERVICE, GOOD[SERVICE] + "\n# total = sum(prices)\n", "ERA001"),
    "안 쓰는 import": (SERVICE, "import json\n" + GOOD[SERVICE], "F401"),
    "안 쓰는 함수": (SERVICE, GOOD[SERVICE] + "\n\ndef nobody_calls() -> None:\n    pass\n", "아무도 부르지 않는 nobody_calls"),
    "이력을 적은 설명글": (SERVICE, GOOD[SERVICE].replace("합계.", "합계(2026-12-23 바꿈)."), "날짜 · 정한 사람"),
    "옛 작업 번호를 적은 설명글": (SERVICE, GOOD[SERVICE].replace("합계.", "합계(REV-00)."), "옛 작업 번호"),
    "service 에서 flask": (SERVICE, "from flask import request\n" + GOOD[SERVICE] + "\nX = request\n", "routes 밖에서 flask"),
    "거꾸로 부르기": (SERVICE, "from foms.areas.sample import routes\n" + GOOD[SERVICE] + "\nX = routes\n", "아래 계층이 위 계층을"),
    "옛 화면 부르기": (SERVICE, "from foms.web.admin import x\n" + GOOD[SERVICE] + "\nX = x\n", "아래 계층이 위 계층을"),
    "바탕이 구역 부르기": ("foms/core/money.py", "from foms.areas.sample import service\n" + GOOD["foms/core/money.py"] + "\nX = service\n", "서로 물고 도는"),
    "다른 구역의 속 부르기": ("foms/areas/other/service.py", "from foms.areas.sample.queries import x\n\nX = x\n", "service 만 부른다"),
    "같은 코드": ("foms/areas/sample/queries.py", f"def total(prices):\n{SAME}    return 1\n\n\ndef page(prices):\n{SAME}    return 2\n", "와 같은 코드다"),
    "화면 안 script": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + "<script>go()</script>\n", "화면 안에 적은 script"),
    "화면 안 style": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + '<style>p {}</style>\n', "화면 안에 적은 style"),
    "style=": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + '<p style="color: red"></p>\n', "style= 로"),
    "onclick": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + '<p onclick="go()"></p>\n', "on…= 으로"),
    "버전 번호": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + '<link href="/a.css?v=3">\n', "버전 번호"),
    "!important": ("frontend/sample/page.css", ".sample-total { color: red !important; }\n", "!important"),
    "까닭 없는 !important": ("frontend/sample/page.css", ".sample-total { color: red !important; /* noqa: FOMS1 — */ }\n", "까닭이 없다"),
    "안 쓰는 CSS": ("frontend/sample/page.css", GOOD["frontend/sample/page.css"] + ".nobody { color: red; }\n", "쓰는 화면이 없는 .nobody"),
    "빈 catch": ("frontend/sample/page.ts", "try { go(); } catch (e) {}\n", "빈 catch"),
    "전역 이름": ("frontend/sample/page.ts", "window.go = 1;\n", "window 에 매단"),
    "옛 크롬에 없는 함수": ("frontend/sample/page.ts", "box.replaceChildren(row);\n", "크롬 86 앞 판에 없는"),
    "옛 사파리에 없는 함수": ("frontend/sample/page.ts", "const again = structuredClone(row);\n", "사파리 15.4 앞 판에 없는"),
    "떼어지지 않는 듣기": ("frontend/sample/page.ts", "row.addEventListener('click', open, { signal });\n", "듣기가 떼어지지 않는다"),
    "회사 칸": (SERVICE, GOOD[SERVICE].replace("sum(prices)", "sum(p.company_id for p in prices)"), "회사 칸을 다룬다"),
    "환경변수": (SERVICE, "import os\n\n" + GOOD[SERVICE] + '\nKEY = os.environ["KEY"]\n', "환경변수를 읽는다"),
    "남의 화면 코드 부르기": ("frontend/sample/page.ts", "import { won } from '../other/lib/won';\n\nexport const go = (): string => won(1);\n", "다른 구역의 화면 코드"),
    "공용 조각이 구역 부르기": ("frontend/shell/start.ts", "import { won } from '../sample/page';\n\nexport const go = (): string => won(1);\n", "다른 구역의 화면 코드"),
    "바탕을 건너뛴 DB": (SERVICE, "from db import db_session\n" + GOOD[SERVICE] + "\nX = db_session\n", "foms/core 를 거치지"),
    "글자로 쓴 SQL": (SERVICE, "from sqlalchemy import text\n" + GOOD[SERVICE] + '\nX = text("select 1")\n', "foms/core 를 거치지"),
    "직접 지은 캐시 이름": (SERVICE, GOOD[SERVICE] + '\nKEY = "foms:sample"\n', "이름을 직접 지었다"),
    "밑줄로 이은 캐시 이름": (SERVICE, GOOD[SERVICE] + '\nKEY = "foms_sample:list"\n', "이름을 직접 지었다"),
    "값을 끼운 방 이름": (SERVICE, GOOD[SERVICE] + '\nKEY = f"foms_sample_{total}"\n', "이름을 직접 지었다"),
    "전역에 담은 자료": (SERVICE, GOOD[SERVICE] + "\nSEEN: dict[int, str] = {}\n", "전역에 자료를"),
    "함수에 붙인 기억": (SERVICE, "from functools import lru_cache\n" + GOOD[SERVICE] + "\nX = lru_cache\n", "전역에 자료를"),
    "global": (SERVICE, "TOTAL = 0\n\n\ndef total(prices):\n    global TOTAL\n    TOTAL = sum(prices)\n    return TOTAL\n", "PLW0603"),
    "글자로 적은 전화": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + "<p>02-000-0000</p>\n", "글자로 적었다"),
    "글자로 적은 회사 이름": ("frontend/sample/page.ts", 'export const go = (): string => "라홈";\n', "글자로 적었다"),
    "설명글 아닌 여러 줄 글자": (SERVICE, GOOD[SERVICE] + '''\nHELLO = str(\n    """라홈 안내""")\n''', "글자로 적었다"),
    "주석 같은 글자": (SERVICE, GOOD[SERVICE] + '\nHELLO = "# 라홈"\n', "글자로 적었다"),
    "설명글 옆 글자": (SERVICE, 'def total(prices):\n    """합계."""; return "라홈"\n', "글자로 적었다"),
    "주석 뒤 줄의 글자": ("frontend/sample/page.ts", '// 인사\nexport const go = (): string => "라홈";\n', "글자로 적었다"),
    "주석 같은 화면 글자": ("frontend/sample/page.ts", 'export const go = (): string => "// 라홈 /* 라홈 */";\n', "글자로 적었다"),
    "화면 틀의 주석 뒤 글자": ("templates/sample/page.html", GOOD["templates/sample/page.html"] + "{# 인사 #}<p>라홈</p><!-- 끝 -->\n", "글자로 적었다"),
    "타입 끄기": ("frontend/sample/page.ts", "const x: any = 1;\n", "타입 검사를 끈"),
}


@pytest.mark.parametrize("path, text, says", BAD.values(), ids=BAD.keys())
def test_each_rule_catches_its_example(tmp_path: Path, path: str, text: str, says: str) -> None:
    lines = found(build(tmp_path, {**GOOD, path: text}))
    assert any(says in line for line in lines), lines


def test_a_column_name_is_not_taken_for_a_cache_name(tmp_path: Path) -> None:
    assert not found(build(tmp_path, {**GOOD, SERVICE: GOOD[SERVICE] + '\nKEY = "foms_order_id"\n'}))


def test_core_and_queries_may_do_what_areas_may_not(tmp_path: Path) -> None:
    core = "import os\n\nfrom db import db_session\n\nKEY = os.environ.get('KEY')\nSESSION = db_session\nCACHE: dict[str, str] = {}\n"
    query = 'from sqlalchemy import text\n\nALL = text("select 1")\nNAMES = {1: "가"}\n'
    assert not found(build(tmp_path, {**GOOD, "foms/core/settings.py": core, "foms/areas/sample/queries.py": query}))


@pytest.mark.parametrize("line, loan, says", [
    ("from foms.web.admin import x", {"foms.web.admin.x": "관리자 구역이 옮기면 그 service 로 바꾼다"}, None),
    ("from foms.web.admin import x", {"foms.web.admin.x": ""}, "까닭이 없다"),
    ("from foms.web.admin import x", {"foms.web.admin.y": "다른 이름"}, "아래 계층이 위 계층을"),
    ("from foms.core.money import won as x", {"foms.web.admin.x": "이제 안 쓴다"}, "빌린다고 적었는데"),
    ("from db import x", {"db.x": "빌릴 수 없는 것"}, "foms/core 를 거치지"),
])
def test_a_function_that_has_not_moved_yet_may_be_borrowed(tmp_path: Path, line: str, loan: dict[str, str], says: str | None) -> None:
    loans = {"tools/qa/moves/sample/borrowed.json": json.dumps(loan)}
    lines = found(build(tmp_path, {**GOOD, **loans, SERVICE: f"{line}\n{GOOD[SERVICE]}\nX = x\n"}))
    assert any(says in line for line in lines) if says else not lines, lines


@pytest.mark.parametrize("word", ["REV-00", "MULTI-MGR-01", "HB-S1", "T11", "T14-B", "P1-2", "R7-4", "D105", "w5-08"])
def test_ticket_numbers_are_history(word: str) -> None:
    assert clean_area.HISTORY.search(f"고친 까닭({word}).")


@pytest.mark.parametrize("word", ["UTF-8", "SHA-256", "ISO-8601", "T00:00", "A4", "R2", "2027-01-W1", "KST"])
def test_words_that_only_look_like_ticket_numbers_pass(word: str) -> None:
    assert not clean_area.HISTORY.search(f"{word} 로 적는다.")


def test_an_exception_with_a_reason_passes(tmp_path: Path) -> None:
    text = 'def total(prices):\n    import json  # noqa: PLC0415 — 처음 부를 때만 필요하고 무겁다\n    return json.dumps(prices)\n'
    assert not found(build(tmp_path, {**GOOD, SERVICE: text, "foms/core/money.py": ""}))


@pytest.mark.parametrize("path, text", [
    (SERVICE, '"""라홈 화면."""\n' + GOOD[SERVICE] + "\n# 라홈에서 쓰는 값\nLIMIT = 1  # lahom · 02-000-0000\n"),
    (SERVICE, GOOD[SERVICE] + '\n\nclass Box:\n    """라홈 상자."""\n\n    def 값(self) -> int:\n        """라홈."""\n        return 1\n\n\nX = Box\n'),
    ("frontend/sample/page.ts", "// 라홈 화면\n/* 라홈\n   lahom */\nexport const go = (): void => {}; // 라홈\n"),
    ("templates/sample/page.html", GOOD["templates/sample/page.html"] + "{# 라홈 #}\n<!-- 라홈\n  lahom -->\n"),
])
def test_a_company_name_in_a_note_is_not_counted(tmp_path: Path, path: str, text: str) -> None:
    assert not found(build(tmp_path, {**GOOD, path: text}))


@pytest.mark.parametrize("path, text", [
    (SERVICE, GOOD[SERVICE] + "\nSEEN: dict[int, str] = {}  # noqa: FOMS1 — 시작할 때 한 번 채우는 표다\n"),
    (SERVICE, GOOD[SERVICE] + '\nKEY = "lahom"  # noqa: FOMS1 — 화면이 읽는 답의 이름이다\n'),
    ("frontend/sample/page.css", ".sample-total { color: red !important; } /* noqa: FOMS1 — Bootstrap 이 강제한다 */\n"),
    ("frontend/sample/page.ts", 'export const go = (): string => "lahom"; // noqa: FOMS1 — 서버가 주는 이름이다\n'),
])
def test_a_forbidden_word_with_a_reason_passes(tmp_path: Path, path: str, text: str) -> None:
    assert not found(build(tmp_path, {**GOOD, path: text}))


CSS, TS = "frontend/sample/page.css", "frontend/sample/page.ts"
UNUSED = {
    "이어 붙여 만드는 이름": (".sample-tone-warm { color: red; }", 'export const tone = (x: string): string => `sample-tone-${x}`;', False),
    "주석 속 이름": ("/* .sample-old { } 는 .gone-* 자리를\n   채운다 */ .sample-total { color: red; }", "", False),
    ":not() 안의 이름": (".sample-total:not(.nobody):not(:has(.nothing)) { color: red; }", "", False),
    "까닭을 적은 바깥 이름": (".lib-day { color: red; } /* noqa: FOMS1 — 달력 라이브러리가 붙인다 */", "", False),
    "아무도 안 쓰는 이름": (".nobody { color: red; }", "", True),
    "주석 뒤의 이름": ("/* 줄 */ .nobody { color: red; }", "", True),
    ":not() 밖의 이름": (".nobody:not(.sample-total) { color: red; }", "", True),
    "한 줄에만 까닭을 적은 이름": (".nobody { color: red; } /* noqa: FOMS1 — 까닭 */\n.nobody b { color: red; }", "", True),
    "앞말이 다른 이름": (".nobody-warm { color: red; }", 'export const tone = (x: string): string => `sample-tone-${x}`;', True),
}


@pytest.mark.parametrize("css, script, caught", UNUSED.values(), ids=UNUSED.keys())
def test_only_a_css_name_that_no_screen_can_make_is_unused(tmp_path: Path, css: str, script: str, caught: bool) -> None:
    lines = found(build(tmp_path, {**GOOD, CSS: f"{css}\n", TS: GOOD[TS] + script}))
    assert ["쓰는 화면이 없는 .nobody" in line for line in lines] == [True] * caught, lines


def test_a_name_that_only_an_old_script_uses_is_used(tmp_path: Path) -> None:
    old = {"static/js/old.js": "row.classList.add('sample-late');\n", CSS: ".sample-late { color: red; }\n"}
    assert not found(build(tmp_path, {**GOOD, **old}))
