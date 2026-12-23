"""``asset_pin_codemod.py`` 의 1 · 2 단계 — 묶음 CSS 의 ``@import`` 와 진입 JS 의 ``CHAIN`` 을 템플릿 조각으로 옮긴다.

조각 안의 설명글과 진입 JS 에 넣는 코드는 승인받은 설계서(``docs/specs/2026-12-23-asset-url-auto_SPEC.md``)
2.2 · 2.3 절 그대로다. 여기 글자를 바꾸면 이미 바꾼 창과 결과가 어긋난다.
"""
from __future__ import annotations

import pathlib
import re

from tools.qa.asset_pin_files import (
    CSS_BUNDLE_DIR, JS_CHAIN_DIR, PIN, Q, RE_ASSET_CALL, RE_CSS_COMMENT, SKIP_STATIC, SQ,
    Tree, asset_call, include_tag, link_tag, sub_outside_comments,
)

RE_IMPORT_LINE = re.compile(r"^[ \t]*@import\s+(?:url\(\s*)?" + Q + r"?(?P<u>[^\x27\x22)\s;]+)" + Q + r"?\s*\)?\s*;[ \t]*\r?\n?", re.M)
RE_CHAIN = re.compile(r"(?P<head>^[ \t]*var CHAIN = )\[\r?\n(?P<body>.*?)^[ \t]*\];", re.S | re.M)
RE_CHAIN_ENTRY = re.compile(r"^\s*\x27/static/(?P<p>[^\x27?]+)(?:\?v=[^\x27]*)?\x27(?:\s*\+\s*\w+)?\s*,?\s*(?://\s*(?P<c>.*))?$")
RE_JS_VERSION_VAR = re.compile(r"^[ \t]*var (?P<name>[A-Z_]+_JS_V) = \x27[^\x27]*\x27;[ \t]*\r?\n", re.M)


# --- 1. 묶음 CSS -----------------------------------------------------------------------------------

def _move_one_bundle(tree: Tree, path: pathlib.Path, rel: str) -> tuple[str, str] | None:
    """``@import`` 가 있는 CSS 하나를 조각으로 옮긴다. (부모 static 상대 경로, 조각 경로) 또는 None."""
    text = tree.read(rel) or ""
    masked = RE_CSS_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    imports = list(RE_IMPORT_LINE.finditer(masked))
    if not imports:
        return None
    parent_static = rel.split("static/", 1)[1]
    static_root = (tree.root / "static").resolve()
    children = []
    for m in imports:
        child = (path.parent / m.group("u").split("?", 1)[0]).resolve()
        child_rel = child.relative_to(static_root).as_posix()
        if not child.is_file():
            tree.notes.append("없는 자식 CSS: %s → %s" % (rel, child_rel))
        children.append(child_rel)
        tree.count["CSS @import 줄을 조각으로 옮김"] += 1
    partial = "%s/%s.html" % (CSS_BUNDLE_DIR, pathlib.PurePosixPath(rel).stem)
    # @import 줄만 걷어 낸다(주석 속 글자는 그대로).
    pieces, last = [], 0
    for m in imports:
        pieces.append(text[last:m.start()])
        last = m.end()
    pieces.append(text[last:])
    stripped = "".join(pieces)
    has_rules = bool(RE_CSS_COMMENT.sub("", stripped).strip())
    _write_bundle_partial(tree, partial, parent_static, children, has_rules)
    if has_rules:
        tree.put(rel, stripped)
    else:
        tree.put(rel, None)
        tree.count["규칙 없이 목록뿐이라 지운 묶음 CSS"] += 1
    return parent_static, partial


def _write_bundle_partial(tree: Tree, partial: str, parent_static: str, children: list[str], has_rules: bool) -> None:
    existing = tree.read(partial)
    order = [m.group("p") for m in RE_ASSET_CALL.finditer(existing)] if existing else []
    order = [p for p in order if p != parent_static]
    for child in children:
        if child not in order:
            if existing:
                tree.notes.append("묶음에 새 자식을 맨 끝에 더함(차례를 사람이 볼 것): %s ← %s" % (partial, child))
            order.append(child)
    lines = ["{#- 묶음 CSS 목록(정본) — static/%s 가 @import 로 부르던 파일들이다." % parent_static,
             "    위에서 아래 차례가 곧 CSS 우선순위다. 차례를 바꾸지 않는다. 파일을 더하거나 빼려면 이 목록만 고친다.",
             "    주소의 버전은 asset_url 이 파일 내용에서 만든다. -#}"]
    lines += [link_tag(p) for p in order]
    if has_rules:
        lines.append(link_tag(parent_static))
    tree.put(partial, "\n".join(lines) + "\n")


def move_css_bundles(tree: Tree) -> dict[str, str]:
    """``@import`` 를 가진 CSS 를 찾아 조각으로 옮긴다. {부모 static 상대 경로: 조각 경로} 를 돌려준다."""
    parents: dict[str, str] = {}
    for path in sorted((tree.root / "static").rglob("*.css")):
        rel = path.relative_to(tree.root).as_posix()
        if rel.startswith(SKIP_STATIC):
            continue
        moved = _move_one_bundle(tree, path, rel)
        if moved:
            parents[moved[0]] = moved[1]
    # 이미 옮긴 묶음(조각만 남은 것)도 link 바꾸기 대상에 넣는다.
    bundle_dir = tree.root / CSS_BUNDLE_DIR
    known = set(parents.values())
    done = {p.relative_to(tree.root).as_posix() for p in bundle_dir.glob("*.html")} if bundle_dir.is_dir() else set()
    for rel in sorted(done - known):
        m = re.search(r"static/(?P<p>\S+\.css) 가 @import", tree.read(rel) or "")
        if m:
            parents[m.group("p")] = rel
    return parents


def replace_bundle_links(tree: Tree, parents: dict[str, str]) -> None:
    """묶음 CSS 를 부르던 ``<link>`` 를 조각 include 로 바꾼다."""
    for parent_static, partial in parents.items():
        esc = re.escape(parent_static)
        pat = re.compile(
            r"<link\s+rel=\"stylesheet\"\s+href=\"\{\{\s*(?:url_for\(\s*" + Q + "static" + Q + r"\s*,\s*filename\s*=\s*" + Q + esc + Q
            + r"\s*\)\s*\}\}(?:\?v=" + PIN + r")?|asset_url\(\s*" + Q + esc + Q + r"\s*\)\s*\}\})\"\s*/?>")
        inc = include_tag(partial)
        for rel in tree.templates():
            if rel.startswith(CSS_BUNDLE_DIR + "/"):
                continue
            new, n = sub_outside_comments(pat, lambda m: inc, tree.read(rel) or "")
            if n:
                tree.count["묶음 CSS link 를 조각 include 로"] += n
                tree.put(rel, new)


# --- 2. 진입 JS ------------------------------------------------------------------------------------

def _parse_chain(tree: Tree, rel: str, body: str) -> list[tuple[str, str]] | None:
    """CHAIN 배열의 (static 상대 경로, 그 줄 위·옆의 설명) 목록. 모르는 꼴의 줄이 있으면 None."""
    entries: list[tuple[str, str]] = []
    pending_comment: list[str] = []
    for line in body.splitlines():
        if not line.strip():
            continue
        if line.strip().startswith("//"):
            pending_comment.append(line.strip()[2:].strip())
            continue
        em = RE_CHAIN_ENTRY.match(line)
        if not em:
            tree.notes.append("모르는 꼴의 CHAIN 줄 — 사람이 볼 것: %s: %s" % (rel, line.strip()[:80]))
            return None
        comment = " ".join(pending_comment + ([em.group("c")] if em.group("c") else []))
        pending_comment = []
        entries.append((em.group("p"), comment))
    return entries


def _write_chain_partial(tree: Tree, partial: str, rel: str, holder_id: str, entries: list[tuple[str, str]]) -> None:
    existing = tree.read(partial)
    listed = {p for p, _ in entries}
    if existing:
        for old in RE_ASSET_CALL.finditer(existing):
            if old.group("p") not in listed:
                tree.notes.append("조각에만 있던 파일을 맨 끝에 둠(차례를 사람이 볼 것): %s ← %s" % (partial, old.group("p")))
                entries.append((old.group("p"), ""))
    lines = ["{#- %s 가 차례대로 싣는 파일 목록(정본). 위에서 아래가 실행 차례다." % rel,
             "    파일을 더하거나 빼려면 이 목록만 고친다. 주소의 버전은 asset_url 이 파일 내용에서 만든다. -#}",
             "<span hidden id=\"%s\" data-urls=\"" % holder_id]
    for p, comment in entries:
        if comment:
            lines.append("{# %s #}" % comment.replace("#}", "# }"))
        lines.append("{{ " + asset_call(p) + " }}")
    lines.append("\"></span>")
    tree.put(partial, "\n".join(lines) + "\n")


def _move_one_chain(tree: Tree, rel: str) -> None:
    text = tree.read(rel) or ""
    m = RE_CHAIN.search(text)
    if not m:
        return
    entries = _parse_chain(tree, rel, m.group("body"))
    if not entries:
        return
    stem = pathlib.PurePosixPath(rel).stem
    holder_id = "foms-chain-" + stem
    partial = "%s/%s.html" % (JS_CHAIN_DIR, stem)
    _write_chain_partial(tree, partial, rel, holder_id, entries)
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
    tree.count["진입 JS 의 CHAIN 주소를 조각으로 옮김"] += len(entries)
    tree.put(rel, new)


def _include_chain_partials(tree: Tree) -> None:
    """조각을 진입 스크립트 태그 앞에 끼운다(이미 있으면 건너뛴다)."""
    chain_dir = tree.root / JS_CHAIN_DIR
    partials = {p.relative_to(tree.root).as_posix() for p in chain_dir.glob("*.html")} if chain_dir.is_dir() else set()
    partials |= {r for r, t in tree.pending.items() if r.startswith(JS_CHAIN_DIR + "/") and t is not None}
    for partial in sorted(partials):
        stem = pathlib.PurePosixPath(partial).stem
        inc = include_tag(partial)
        tag = re.compile(r"<script\b[^>]*\bsrc=\"\{\{[^}]*/" + re.escape(stem) + r"\.js" + Q + r"[^}]*\}\}[^\"]*\"[^>]*>\s*</script>")
        for rel in tree.templates():
            if rel.startswith(JS_CHAIN_DIR + "/"):
                continue
            text = tree.read(rel) or ""
            if inc in text:
                continue
            new, n = sub_outside_comments(tag, lambda m: inc + m.group(0), text)
            if n:
                tree.count["진입 스크립트 앞에 목록 조각 include"] += n
                tree.put(rel, new)


def move_js_chains(tree: Tree) -> None:
    for path in sorted((tree.root / "static" / "js").rglob("*.js")):
        _move_one_chain(tree, path.relative_to(tree.root).as_posix())
    _include_chain_partials(tree)
