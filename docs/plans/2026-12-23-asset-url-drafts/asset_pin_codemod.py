"""손으로 적은 버전 숫자(?v=날짜)를 자동 버전(asset_url)으로 바꾸는 도구 — 초안.

몇 번을 돌려도 결과가 같다. 다른 창과 부딪히면 그쪽 판을 그대로 받은 뒤 다시 돌리면 된다.

    python asset_pin_codemod.py <저장소 폴더>            # 무엇이 바뀔지 숫자만 본다
    python asset_pin_codemod.py <저장소 폴더> --write    # 실제로 바꾼다
    python asset_pin_codemod.py <저장소 폴더> --check    # 바꿀 것이 남았으면 종료 코드 1

하는 일(설계서 3장과 같은 차례)
  1. 묶음 CSS: @import 줄을 템플릿 조각(css_bundles/<이름>.html)의 <link> 목록으로 옮긴다.
  2. 진입 JS: CHAIN 목록을 템플릿 조각(js_chains/<이름>.html)으로 옮긴다.
  3. 템플릿: url_for(static)+?v=번호 · url_for(static, v=번호) · 글자로 적은 /static/…?v= 를 asset_url 로.
하지 않는 일: 채널톡 작은 창의 상대 주소(app.css?v=), manifest 두 파일, 시험 파일(따로 도구).
"""
from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

SQ = chr(39)
Q = "[\x27\x22]"
PIN = r"[A-Za-z0-9_.\-]+"
SKIP_STATIC = ("static/dist/", "static/vendor/")
#: url_for(static, v=…) 꼴이어도 그대로 두는 파일 — 설치된 앱이 보는 주소(설계서 3-6).
KEEP_KWARG_V = {"manifest.json", "manifest-partner.json"}
#: 번호 없이 불러야 하는 것 — 폴더 이름이 판이고, 주소가 달라지면 같은 모듈이 두 벌 실린다.
KEEP_UNVERSIONED_PREFIX = ("vendor/three-",)
CSS_BUNDLE_DIR = "templates/partials/shared/css_bundles"
JS_CHAIN_DIR = "templates/partials/shared/js_chains"

STATIC_ARG = r"url_for\(\s*" + Q + "static" + Q + r"\s*,\s*filename\s*=\s*" + Q + r"(?P<p>[^\x27\x22]+)" + Q
RE_T1 = re.compile(r"\{\{-?\s*" + STATIC_ARG + r"\s*\)\s*-?\}\}\?v=(?:\{\{\s*\w+\s*\}\}|" + PIN + ")")
RE_T2 = re.compile(STATIC_ARG + r"\s*,\s*v\s*=\s*" + Q + PIN + Q + r"\s*\)")
RE_T3 = re.compile(r"\{\{-?\s*" + STATIC_ARG.replace("(?P<p>[^\x27\x22]+)", r"(?P<p>[^\x27\x22]+\.(?:css|js))") + r"\s*\)\s*-?\}\}(?!\?v=)")
RE_RAW = re.compile(r"(?P<q>" + Q + r")/static/(?P<p>[A-Za-z0-9_./\-]+\.(?:css|js))\?v=" + PIN + r"(?P=q)")
RE_JCOMMENT = re.compile(r"(\{#.*?#\})", re.S)
RE_SET_PIN = re.compile(r"^[ \t]*\{%-?\s*set\s+(?P<name>\w+)\s*=\s*" + Q + r"20\d{6}[a-z0-9]{0,4}" + Q + r"\s*-?%\}[ \t]*\r?\n", re.M)
RE_IMPORT_LINE = re.compile(r"^[ \t]*@import\s+(?:url\(\s*)?" + Q + r"?(?P<u>[^\x27\x22)\s;]+)" + Q + r"?\s*\)?\s*;[ \t]*\r?\n?", re.M)
RE_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
RE_ASSET_CALL = re.compile(r"asset_url\(\s*" + Q + r"(?P<p>[^\x27\x22]+)" + Q + r"\s*\)")
RE_CHAIN = re.compile(r"(?P<head>^[ \t]*var CHAIN = )\[\r?\n(?P<body>.*?)^[ \t]*\];", re.S | re.M)
RE_CHAIN_ENTRY = re.compile(r"^\s*\x27/static/(?P<p>[^\x27?]+)(?:\?v=[^\x27]*)?\x27(?:\s*\+\s*\w+)?\s*,?\s*(?://\s*(?P<c>.*))?$")
RE_JS_VERSION_VAR = re.compile(r"^[ \t]*var (?P<name>[A-Z_]+_JS_V) = \x27[^\x27]*\x27;[ \t]*\r?\n", re.M)


def asset_call(path: str) -> str:
    return "asset_url(" + SQ + path + SQ + ")"


def link_tag(path: str) -> str:
    return "<link rel=\"stylesheet\" href=\"{{ " + asset_call(path) + " }}\">"


def include_tag(partial_rel: str) -> str:
    return "{% include " + SQ + partial_rel.split("templates/", 1)[1] + SQ + " %}"


class Run:
    def __init__(self, root: pathlib.Path, write: bool, with_unversioned: bool) -> None:
        self.root = root
        self.write = write
        self.with_unversioned = with_unversioned
        self.count: collections.Counter = collections.Counter()
        self.changed: set[str] = set()
        self.notes: list[str] = []
        self.pending: dict[str, str | None] = {}

    # --- 파일 읽고 쓰기(줄 끝 · 인코딩을 그대로 둔다) ---
    def read(self, rel: str) -> str | None:
        if rel in self.pending:
            return self.pending[rel]
        path = self.root / rel
        if not path.is_file():
            return None
        return path.read_bytes().decode("utf-8")

    def put(self, rel: str, text: str | None) -> None:
        if self.read(rel) == text:
            return
        self.pending[rel] = text
        self.changed.add(rel)

    def flush(self) -> None:
        if not self.write:
            return
        for rel, text in self.pending.items():
            path = self.root / rel
            if text is None:
                if path.exists():
                    path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def templates(self) -> list[str]:
        found = {p.relative_to(self.root).as_posix() for p in (self.root / "templates").rglob("*.html")}
        found |= {rel for rel, text in self.pending.items() if rel.startswith("templates/") and text is not None}
        return sorted(found)

    # --- 1. 묶음 CSS ---
    def css_bundles(self) -> dict[str, str]:
        """@import 를 가진 CSS 를 찾아 조각으로 옮긴다. {부모 static 상대 경로: 조각 경로} 를 돌려준다."""
        parents: dict[str, str] = {}
        for path in sorted((self.root / "static").rglob("*.css")):
            rel = path.relative_to(self.root).as_posix()
            if rel.startswith(SKIP_STATIC):
                continue
            text = self.read(rel) or ""
            masked = RE_CSS_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
            imports = list(RE_IMPORT_LINE.finditer(masked))
            if not imports:
                continue
            parent_static = rel.split("static/", 1)[1]
            children = []
            for m in imports:
                child = (path.parent / m.group("u").split("?", 1)[0]).resolve()
                child_rel = child.relative_to((self.root / "static").resolve()).as_posix()
                if not child.is_file():
                    self.notes.append("없는 자식 CSS: %s → %s" % (rel, child_rel))
                children.append(child_rel)
                self.count["CSS @import 줄을 조각으로 옮김"] += 1
            partial = "%s/%s.html" % (CSS_BUNDLE_DIR, pathlib.PurePosixPath(rel).stem)
            # @import 줄만 걷어 낸다(주석 속 글자는 그대로).
            pieces, last = [], 0
            for m in imports:
                pieces.append(text[last:m.start()])
                last = m.end()
            pieces.append(text[last:])
            stripped = "".join(pieces)
            has_rules = bool(RE_CSS_COMMENT.sub("", stripped).strip())
            existing = self.read(partial)
            order = [m.group("p") for m in RE_ASSET_CALL.finditer(existing)] if existing else []
            order = [p for p in order if p != parent_static]
            for child in children:
                if child not in order:
                    if existing:
                        self.notes.append("묶음에 새 자식을 맨 끝에 더함(차례를 사람이 볼 것): %s ← %s" % (partial, child))
                    order.append(child)
            lines = ["{#- 묶음 CSS 목록(정본) — static/%s 이 @import 로 부르던 파일들이다." % parent_static,
                     "    위에서 아래 차례가 곧 CSS 우선순위다. 차례를 바꾸지 않는다. 파일을 더하거나 빼려면 이 목록만 고친다.",
                     "    주소의 버전은 asset_url 이 파일 내용에서 만든다. -#}"]
            lines += [link_tag(p) for p in order]
            if has_rules:
                lines.append(link_tag(parent_static))
                self.put(rel, stripped)
            else:
                self.put(rel, None)
                self.count["규칙 없이 목록뿐이라 지운 묶음 CSS"] += 1
            self.put(partial, "\n".join(lines) + "\n")
            parents[parent_static] = partial
        # 이미 옮긴 묶음(조각만 남은 것)도 link 바꾸기 대상에 넣는다.
        bundle_dir = self.root / CSS_BUNDLE_DIR
        known = set(parents.values())
        for rel in sorted({p.relative_to(self.root).as_posix() for p in bundle_dir.glob("*.html")} if bundle_dir.is_dir() else set()):
            if rel in known:
                continue
            text = self.read(rel) or ""
            m = re.search(r"static/(?P<p>\S+\.css) 이 @import", text)
            if m:
                parents[m.group("p")] = rel
        return parents

    def replace_bundle_links(self, parents: dict[str, str]) -> None:
        for parent_static, partial in parents.items():
            esc = re.escape(parent_static)
            pat = re.compile(
                r"<link\s+rel=\"stylesheet\"\s+href=\"\{\{\s*(?:url_for\(\s*" + Q + "static" + Q + r"\s*,\s*filename\s*=\s*" + Q + esc + Q
                + r"\s*\)\s*\}\}(?:\?v=" + PIN + r")?|asset_url\(\s*" + Q + esc + Q + r"\s*\)\s*\}\})\"\s*/?>")
            for rel in self.templates():
                if rel.startswith(CSS_BUNDLE_DIR + "/"):
                    continue
                text = self.read(rel) or ""
                new, n = self._sub_outside_comments(pat, lambda m: include_tag(partial), text)
                if n:
                    self.count["묶음 CSS link 를 조각 include 로"] += n
                    self.put(rel, new)

    # --- 2. 진입 JS ---
    def js_chains(self) -> None:
        for path in sorted((self.root / "static" / "js").rglob("*.js")):
            rel = path.relative_to(self.root).as_posix()
            text = self.read(rel) or ""
            m = RE_CHAIN.search(text)
            if not m:
                continue
            entries: list[tuple[str, str]] = []
            pending_comment: list[str] = []
            ok = True
            for line in m.group("body").splitlines():
                if not line.strip():
                    continue
                if line.strip().startswith("//"):
                    pending_comment.append(line.strip()[2:].strip())
                    continue
                em = RE_CHAIN_ENTRY.match(line)
                if not em:
                    ok = False
                    self.notes.append("모르는 꼴의 CHAIN 줄 — 사람이 볼 것: %s: %s" % (rel, line.strip()[:80]))
                    break
                comment = " ".join(pending_comment + ([em.group("c")] if em.group("c") else []))
                pending_comment = []
                entries.append((em.group("p"), comment))
            if not ok or not entries:
                continue
            stem = pathlib.PurePosixPath(rel).stem
            holder_id = "foms-chain-" + stem
            partial = "%s/%s.html" % (JS_CHAIN_DIR, stem)
            existing = self.read(partial)
            listed = {p for p, _ in entries}
            if existing:
                for old in RE_ASSET_CALL.finditer(existing):
                    if old.group("p") not in listed:
                        self.notes.append("조각에만 있던 파일을 맨 끝에 둠(차례를 사람이 볼 것): %s ← %s" % (partial, old.group("p")))
                        entries.append((old.group("p"), ""))
            lines = ["{#- %s 가 차례대로 싣는 파일 목록(정본). 위에서 아래가 실행 차례다." % rel,
                     "    파일을 더하거나 빼려면 이 목록만 고친다. 주소의 버전은 asset_url 이 파일 내용에서 만든다. -#}",
                     "<span hidden id=\"%s\" data-urls=\"" % holder_id]
            for p, comment in entries:
                if comment:
                    lines.append("{# %s #}" % comment.replace("#}", "# }"))
                lines.append("{{ " + asset_call(p) + " }}")
            lines.append("\"></span>")
            self.put(partial, "\n".join(lines) + "\n")
            reader = (m.group("head") + "(function () {\n"
                      "    // 싣는 파일 목록의 정본은 " + partial + " 이다(주소는 서버가 파일 내용에서 만든다).\n"
                      "    var holder = document.getElementById(" + SQ + holder_id + SQ + ");\n"
                      "    var raw = holder ? (holder.getAttribute(" + SQ + "data-urls" + SQ + ") || " + SQ + SQ + ").trim() : " + SQ + SQ + ";\n"
                      "    return raw ? raw.split(/\\s+/) : [];\n"
                      "  })();")
            new = text[:m.start()] + reader + text[m.end():]
            for vm in list(RE_JS_VERSION_VAR.finditer(new)):
                if len(re.findall(r"\b" + vm.group("name") + r"\b", new)) == 1:
                    new = new.replace(vm.group(0), "", 1)
            self.count["진입 JS 의 CHAIN 주소를 조각으로 옮김"] += len(entries)
            self.put(rel, new)
        # 조각을 진입 스크립트 태그 앞에 끼운다(이미 있으면 건너뛴다).
        chain_dir = self.root / JS_CHAIN_DIR
        partials = {p.relative_to(self.root).as_posix() for p in chain_dir.glob("*.html")} if chain_dir.is_dir() else set()
        partials |= {r for r, t in self.pending.items() if r.startswith(JS_CHAIN_DIR + "/") and t is not None}
        for partial in sorted(partials):
            stem = pathlib.PurePosixPath(partial).stem
            inc = include_tag(partial)
            tag = re.compile(r"<script\b[^>]*\bsrc=\"\{\{[^}]*/" + re.escape(stem) + r"\.js" + Q + r"[^}]*\}\}[^\"]*\"[^>]*>\s*</script>")
            for rel in self.templates():
                if rel.startswith(JS_CHAIN_DIR + "/"):
                    continue
                text = self.read(rel) or ""
                if inc in text:
                    continue
                new, n = self._sub_outside_comments(tag, lambda m: inc + m.group(0), text)
                if n:
                    self.count["진입 스크립트 앞에 목록 조각 include"] += n
                    self.put(rel, new)

    # --- 3. 템플릿 ---
    def _sub_outside_comments(self, pattern: re.Pattern, repl, text: str) -> tuple[str, int]:
        parts = RE_JCOMMENT.split(text)
        total = 0
        for i in range(0, len(parts), 2):
            parts[i], n = pattern.subn(repl, parts[i])
            total += n
        return "".join(parts), total

    def templates_step(self) -> None:
        for rel in self.templates():
            text = self.read(rel) or ""
            new = text
            new, n1 = self._sub_outside_comments(RE_T1, lambda m: "{{ " + asset_call(m.group("p")) + " }}", new)
            self.count["템플릿 url_for+?v=번호 → asset_url"] += n1

            def kwarg(m: re.Match) -> str:
                if m.group("p") in KEEP_KWARG_V:
                    self.count["그대로 둠: manifest 를 부르는 주소(v= 인자)"] += 1
                    return m.group(0)
                self.count["템플릿 url_for(v=번호) → asset_url"] += 1
                return asset_call(m.group("p"))

            new, _ = self._sub_outside_comments(RE_T2, kwarg, new)
            new, n3 = self._sub_outside_comments(
                RE_RAW, lambda m: m.group("q") + "{{ " + asset_call(m.group("p")) + " }}" + m.group("q"), new)
            self.count["템플릿 속 글자 /static/…?v= → asset_url"] += n3
            if self.with_unversioned:
                def bare(m: re.Match) -> str:
                    if m.group("p").startswith(KEEP_UNVERSIONED_PREFIX):
                        self.count["그대로 둠: 번호 없이 불러야 하는 모듈"] += 1
                        return m.group(0)
                    self.count["번호 없던 css·js → asset_url"] += 1
                    return "{{ " + asset_call(m.group("p")) + " }}"
                new, _ = self._sub_outside_comments(RE_T3, bare, new)
            for sm in list(RE_SET_PIN.finditer(new)):
                if len(re.findall(r"\b" + sm.group("name") + r"\b", new)) == 1:
                    new = new.replace(sm.group(0), "", 1)
                    self.count["쓰이지 않게 된 번호 변수 줄 지움"] += 1
            if new != text:
                self.put(rel, new)

    # --- 끝난 뒤 살펴보기 ---
    def audit(self) -> None:
        static_root = self.root / "static"
        missing = set()
        left_tpl = left_css = left_js = 0
        for rel in self.templates():
            text = self.read(rel) or ""
            code = RE_JCOMMENT.sub("", text)
            for m in RE_ASSET_CALL.finditer(code):
                p = m.group("p")
                if not p.startswith("dist/") and not (static_root / p).is_file() and self.pending.get("static/" + p, "") is not None:
                    missing.add("%s ← %s" % (p, rel))
            hits = [h for h in re.findall(r"\?v=(?!\{\{\s*asset_version)[^\s\"\x27<]*", code)]
            hits += RE_T2.findall(code)
            if hits:
                left_tpl += len(hits)
                self.notes.append("남은 손 번호(템플릿) %s: %d곳" % (rel, len(hits)))
        for path in sorted(static_root.rglob("*")):
            rel = path.relative_to(self.root).as_posix()
            if rel.startswith(SKIP_STATIC) or path.suffix not in (".css", ".js", ".json") or not path.is_file():
                continue
            text = self.read(rel)
            if text is None:
                continue
            code = RE_CSS_COMMENT.sub("", text)
            code = re.sub(r"(?m)^\s*//.*$", "", code)
            n = len(re.findall(r"/static/[A-Za-z0-9_./\-]+\?v=|@import[^;]*\?v=", code))
            if n and path.suffix == ".css":
                left_css += n
            elif n:
                left_js += n
                self.notes.append("남은 손 번호(%s) %s: %d곳" % (path.suffix, rel, n))
        self.count["[남음] 템플릿 손 번호"] = left_tpl
        self.count["[남음] CSS 손 번호"] = left_css
        self.count["[남음] JS·JSON 손 번호"] = left_js
        for item in sorted(missing):
            self.notes.append("asset_url 이 가리키는 파일이 없다(시험에서 바로 오류): " + item)
        self.count["[점검] asset_url 이 가리키는 없는 파일"] = len(missing)
        try:
            import jinja2
            env = jinja2.Environment()
            bad = 0
            for rel in sorted(self.changed):
                text = self.pending.get(rel)
                if rel.startswith("templates/") and text is not None:
                    try:
                        env.parse(text)
                    except jinja2.TemplateSyntaxError as exc:
                        if "unknown tag" in str(exc).lower() or "encountered unknown tag" in str(exc).lower():
                            continue
                        bad += 1
                        self.notes.append("Jinja 문법 오류: %s: %s" % (rel, exc))
            self.count["[점검] 바꾼 템플릿의 Jinja 문법 오류"] = bad
        except ImportError:
            self.notes.append("jinja2 가 없어 문법 점검을 건너뜀")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--with-unversioned", action="store_true", help="번호 없이 부르던 css·js 도 asset_url 로(사장님 확인 뒤)")
    ap.add_argument("--skip", default="", help="건너뛸 단계: css,js,templates 를 쉼표로")
    args = ap.parse_args()
    run = Run(pathlib.Path(args.root).resolve(), args.write, args.with_unversioned)
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    if "css" not in skip:
        run.replace_bundle_links(run.css_bundles())
    if "js" not in skip:
        run.js_chains()
    if "templates" not in skip:
        run.templates_step()
    run.audit()
    run.flush()
    print("== %s ==" % ("바꿈" if args.write else "바꾸지 않고 세기만 함"))
    for key in sorted(run.count):
        print("%5d  %s" % (run.count[key], key))
    by_kind = collections.Counter(rel.split("/", 1)[0] + ("" if run.pending[rel] is not None else " (지움)") for rel in run.changed)
    print("바뀌는 파일 %d개: %s" % (len(run.changed), dict(by_kind)))
    for note in run.notes:
        print("  -", note)
    return 1 if (args.check and run.changed) else 0


if __name__ == "__main__":
    sys.exit(main())
