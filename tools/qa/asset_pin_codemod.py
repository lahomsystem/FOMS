"""손으로 적은 화면 파일 번호(?v=날짜)를 자동 번호(asset_url)로 바꾼다.

    python tools/qa/asset_pin_codemod.py .                              # 무엇이 바뀔지 세어 보기만 한다
    python tools/qa/asset_pin_codemod.py . --write                      # 실제로 바꾼다
    python tools/qa/asset_pin_codemod.py . --check                      # 바꿀 것이 남았으면 실패(종료 코드 1)
    python tools/qa/asset_pin_codemod.py . --write --with-unversioned   # 번호 없이 부르던 css·js 까지 바꾼다
    python tools/qa/asset_pin_codemod.py . --bump-all --write           # 되돌린 뒤: 손 번호를 모두 새 값으로 올린다

맨 앞의 ``.`` 은 저장소 폴더다. 몇 번을 돌려도 결과가 같다. 다른 창과 부딪히면 그쪽 판을 그대로 받은 뒤 다시 돌리면 된다.

하는 일
  1. 묶음 CSS: @import 줄을 템플릿 조각(css_bundles/<이름>.html)의 <link> 목록으로 옮긴다.
  2. 진입 JS: CHAIN 목록을 템플릿 조각(js_chains/<이름>.html)으로 옮긴다.
  3. 템플릿: url_for(static)+?v=번호 · url_for(static, v=번호) · 글자로 적은 /static/…?v= 를 asset_url 로.
  4. 끝 점검: 남은 손 번호, 없는 파일을 부르는 asset_url, 바꾼 템플릿의 문법.

하지 않는 일: 채널톡 작은 창의 상대 주소, manifest 두 파일과 그것을 부르는 주소, CSS url() 그림 번호, 시험 파일,
진입 JS 에서 목록이 비었을 때의 처리(손으로 한다).

``--bump-all [값]`` 은 전환 커밋을 되돌렸을 때만 쓴다. 템플릿의 ?v= 와 v= 인자, CSS 의 @import 와 url(),
진입 JS 목록의 번호를 한 값으로 올린다. 값을 주지 않으면 오늘 날짜에 안 쓴 글자를 붙인다(예 20261224a).
manifest 두 파일 안의 번호와 시험 파일은 건드리지 않는다.

종료 코드: 0 끝남 · 1 --check 인데 바꿀 것이 남음 · 2 명령을 잘못 씀.
설계서: docs/specs/2026-12-23-asset-url-auto_SPEC.md
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from tools.qa import asset_pin_audit, asset_pin_bump  # noqa: E402
from tools.qa.asset_pin_bundles import move_css_bundles, move_js_chains, replace_bundle_links  # noqa: E402
from tools.qa.asset_pin_files import (  # noqa: E402
    PIN, Q, STATIC_ARG, Tree, asset_call, sub_outside_comments,
)

STEPS = ("css", "js", "templates")
#: url_for(static, v=…) 꼴이어도 그대로 두는 파일 — 설치된 앱이 보는 주소(설계서 2.5).
KEEP_KWARG_V = {"manifest.json", "manifest-partner.json"}
#: 번호 없이 불러야 하는 것 — 폴더 이름이 판이고, 주소가 달라지면 같은 모듈이 두 벌 실린다.
KEEP_UNVERSIONED_PREFIX = ("vendor/three-",)

RE_T1 = re.compile(r"\{\{-?\s*" + STATIC_ARG + r"\s*\)\s*-?\}\}\?v=(?:\{\{\s*\w+\s*\}\}|" + PIN + ")")
#: 번호 없이 부르던 것은 css · js 만이다(그림 · manifest 는 그대로 — 설계서 1절의 23곳).
RE_T3 = re.compile(r"\{\{-?\s*" + STATIC_ARG.replace(r"(?P<p>[^\x27\x22]+)", r"(?P<p>[^\x27\x22]+\.(?:css|js))")
                   + r"\s*\)\s*-?\}\}(?!\?v=)")
RE_RAW = re.compile(r"(?P<q>" + Q + r")/static/(?P<p>[A-Za-z0-9_./\-]+\.(?:css|js))\?v=" + PIN + r"(?P=q)")
RE_SET_PIN = re.compile(r"^[ \t]*\{%-?\s*set\s+(?P<name>\w+)\s*=\s*" + Q + r"20\d{6}[a-z0-9]{0,4}" + Q + r"\s*-?%\}[ \t]*\r?\n", re.M)


def _convert_template(tree: Tree, text: str, with_unversioned: bool) -> str:
    """템플릿 하나의 주소를 asset_url 로."""
    new, n = sub_outside_comments(RE_T1, lambda m: "{{ " + asset_call(m.group("p")) + " }}", text)
    tree.count["템플릿 url_for+?v=번호 → asset_url"] += n

    def kwarg(m: re.Match) -> str:
        if m.group("p") in KEEP_KWARG_V:
            tree.count["그대로 둠: manifest 를 부르는 주소(v= 인자)"] += 1
            return m.group(0)
        tree.count["템플릿 url_for(v=번호) → asset_url"] += 1
        return asset_call(m.group("p"))

    new, _ = sub_outside_comments(asset_pin_audit.RE_KWARG_V, kwarg, new)
    new, n = sub_outside_comments(
        RE_RAW, lambda m: m.group("q") + "{{ " + asset_call(m.group("p")) + " }}" + m.group("q"), new)
    tree.count["템플릿 속 글자 /static/…?v= → asset_url"] += n
    if with_unversioned:
        def bare(m: re.Match) -> str:
            if m.group("p").startswith(KEEP_UNVERSIONED_PREFIX):
                tree.count["그대로 둠: 번호 없이 불러야 하는 모듈"] += 1
                return m.group(0)
            tree.count["번호 없던 css·js → asset_url"] += 1
            return "{{ " + asset_call(m.group("p")) + " }}"
        new, _ = sub_outside_comments(RE_T3, bare, new)
    for sm in list(RE_SET_PIN.finditer(new)):
        if len(re.findall(r"\b" + sm.group("name") + r"\b", new)) == 1:
            new = new.replace(sm.group(0), "", 1)
            tree.count["쓰이지 않게 된 번호 변수 줄 지움"] += 1
    return new


def convert(tree: Tree, skip: set[str], with_unversioned: bool) -> None:
    if "css" not in skip:
        replace_bundle_links(tree, move_css_bundles(tree))
    if "js" not in skip:
        move_js_chains(tree)
    if "templates" not in skip:
        for rel in tree.templates():
            text = tree.read(rel) or ""
            new = _convert_template(tree, text, with_unversioned)
            if new != text:
                tree.put(rel, new)
    asset_pin_audit.audit(tree)


class _KoreanParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        message = message.replace("unrecognized arguments:", "모르는 선택지:").replace("expected one argument", "값이 하나 필요합니다")
        self.exit(2, "명령을 알아듣지 못했습니다. %s\n쓰는 법은 --help 로 보세요.\n" % message)


def _parser() -> argparse.ArgumentParser:
    ap = _KoreanParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                       usage=argparse.SUPPRESS, add_help=False, allow_abbrev=False)
    where = ap.add_argument_group("저장소")
    where.add_argument("root", nargs="?", metavar="저장소폴더", help="templates 와 static 이 있는 폴더(저장소 맨 위에서는 . )")
    opt = ap.add_argument_group("선택지")
    opt.add_argument("-h", "--help", action="help", help="이 설명을 본다")
    opt.add_argument("--write", action="store_true", help="실제로 파일을 바꾼다(없으면 세어 보기만)")
    opt.add_argument("--check", action="store_true", help="바꿀 것이 남았으면 종료 코드 1")
    opt.add_argument("--with-unversioned", action="store_true", help="번호 없이 부르던 css·js 도 asset_url 로")
    opt.add_argument("--skip", default="", metavar="단계", help="건너뛸 단계를 쉼표로: css, js, templates")
    opt.add_argument("--bump-all", nargs="?", const="", metavar="값",
                     help="되돌린 뒤에 손 번호를 모두 올린다. 값은 20261224a 꼴(안 주면 오늘 날짜로 만든다)")
    return ap


def _parse(argv: list[str] | None) -> argparse.Namespace:
    ap = _parser()
    args = ap.parse_args(argv)
    if not args.root:
        ap.error("저장소 폴더를 적어 주세요(저장소 맨 위에서는 . ).")
    args.root = pathlib.Path(args.root).resolve()
    if not (args.root / "templates").is_dir() or not (args.root / "static").is_dir():
        ap.error("templates 와 static 이 있는 저장소 폴더가 아닙니다: %s" % args.root)
    args.skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    if args.skip - set(STEPS):
        ap.error("--skip 에는 css, js, templates 만 쓸 수 있습니다: %s" % ", ".join(sorted(args.skip - set(STEPS))))
    if args.bump_all is not None:
        if args.check or args.skip or args.with_unversioned:
            ap.error("--bump-all 은 --write 하고만 함께 씁니다.")
        if args.bump_all and not asset_pin_bump.RE_VALUE.fullmatch(args.bump_all):
            ap.error("--bump-all 값은 날짜 여덟 자리에 글자를 붙인 꼴이어야 합니다(예 20261224a): %s" % args.bump_all)
    return args


def _print_counts(tree: Tree) -> None:
    print("== %s ==" % ("바꿈" if tree.write else "바꾸지 않고 세기만 함"))
    for key in sorted(tree.count):
        print("%5d  %s" % (tree.count[key], key))
    by_kind = collections.Counter(rel.split("/", 1)[0] + ("" if tree.pending[rel] is not None else " (지움)") for rel in tree.changed)
    print("바뀌는 파일 %d개: %s" % (len(tree.changed), dict(by_kind)))
    for note in tree.notes:
        print("  -", note)
    if tree.changed and not tree.write:
        print("아직 아무 파일도 바꾸지 않았습니다. 실제로 바꾸려면 --write 를 붙여 다시 돌리세요.")


def _run_bump(tree: Tree, value: str) -> int:
    value = value or asset_pin_bump.default_value(tree)
    per_file = asset_pin_bump.bump_all(tree, value)
    tree.notes += ["%s: %d곳" % (rel, per_file[rel]) for rel in sorted(per_file)]
    tree.flush()
    print("새 번호: %s · 번호를 %s 곳 %d곳" % (value, "올린" if tree.write else "올릴", sum(per_file.values())))
    _print_counts(tree)
    print("manifest.json · manifest-partner.json 안의 번호와 시험 파일은 건드리지 않습니다.")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = _parse(argv)
    tree = Tree(args.root, args.write)
    if args.bump_all is not None:
        return _run_bump(tree, args.bump_all)
    convert(tree, args.skip, args.with_unversioned)
    tree.flush()
    _print_counts(tree)
    return 1 if (args.check and tree.changed) else 0


if __name__ == "__main__":
    sys.exit(main())
