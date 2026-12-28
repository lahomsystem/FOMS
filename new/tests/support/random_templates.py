"""작은 템플릿을 마구 만들어, 도구가 떼어도 된다고 한 것이 실제로 그려도 같은지 견준다."""
from __future__ import annotations

import random

from jinja2 import DictLoader, Environment

from tools.qa.code_tree import Tree
from tools.qa.move_template import Mover
from tools.qa.template_table import Cut, TemplateTable, lines_of

NAMES = ("a", "b", "c")
OLD, NEW, PART = "templates/old.html", "templates/new/page.html", "templates/new/part.html"
KINDS = ("text", "read", "set", "if", "for", "macro", "with", "setblock", "call", "include", "block", "loop", "import", "filter", "trim")
WEIGHTS = (3, 6, 6, 4, 4, 2, 1, 1, 2, 1, 1, 2, 1, 1, 1)
CONTEXTS = ({}, {"a": "A", "b": "B", "c": ""}, {"a": "", "c": "C", "xs": [1, 2]}, {"b": "1", "xs": [3]})


class Maker:
    """무작위 템플릿 하나를 줄마다 만든다."""

    def __init__(self, seed: int) -> None:
        self.dice = random.Random(seed)
        self.blocks = 0

    def body(self, depth: int = 0) -> list[str]:
        return [line for _ in range(self.dice.randint(1, 5 if depth == 0 else 3)) for line in self.piece(depth)]

    def piece(self, depth: int) -> list[str]:
        kind = self.dice.choices(KINDS, WEIGHTS)[0]
        name, other = self.dice.choice(NAMES), self.dice.choice(NAMES)
        flat = {"text": [f"  <p>{self.dice.randint(0, 9)}</p>"], "read": [f"[{{{{ {name} }}}}]"], "loop": ["<{{ loop.index }}>"],
                "set": [f"{{% set {name} = '{self.dice.randint(0, 9)}' ~ {other} %}}"], "include": ["{% include 'shared.html' %}"],
                "import": [f"{{% from 'macros.html' import m as {name} with context %}}"], "call": [f"{{{{ {name}() if {name} is callable }}}}"],
                "trim": [f"  {{%- if {name} -%}}", "  y", "  {%- endif -%}", "   "]}
        if kind in flat or depth > 2:
            return flat.get(kind, ["-"])
        inner = self.body(depth + 1)
        if kind == "if":
            return [f"{{% if {name} %}}", *inner, *(["{% else %}", *self.body(depth + 1)] if self.dice.random() < .4 else []), "{% endif %}"]
        if kind == "block":
            self.blocks += 1
            return [f"{{% block k{self.blocks} %}}", *inner, "{% endblock %}"] if depth == 0 else inner
        opened, closed = {"for": (f"for {name} in xs or [7, 8]", "endfor"), "macro": (f"macro {name}({other}='z')", "endmacro"),
                          "with": (f"with {name} = {other}", "endwith"), "setblock": (f"set {name}", "endset"),
                          "filter": ("filter upper", "endfilter")}[kind]
        return [f"{{% {opened} %}}", *inner, f"{{% {closed} %}}"]


SHARED = {"templates/shared.html": "({{ a }}{{ c }})\n", "templates/macros.html": "{% macro m() %}m{{ b }}{% endmacro %}\n"}


def drawn(files: dict[str, str], name: str) -> list[str]:
    """여러 자료로 그린 결과. 그리다 멈추면 그 오류의 이름."""
    env = Environment(loader=DictLoader({path.removeprefix("templates/"): text for path, text in files.items()}))
    out = []
    for context in CONTEXTS:
        try:
            out.append(env.get_template(name).render(context))
        except Exception as err:  # noqa: BLE001 - 어떤 오류든 이름으로 견준다
            out.append(type(err).__name__)
    return out


def trial(seed: int, tree: Tree) -> tuple[bool, str]:
    """하나 만들어 떼어 본다. (도구가 받아 주었는가, 그려서 다르면 그 글)"""
    maker = Maker(seed)
    old = "\n".join(maker.body()) + "\n"
    count = len(lines_of(old))
    first = maker.dice.randint(1, count)
    cuts = (Cut(NEW, OLD), Cut(PART, OLD, first, maker.dice.randint(first, count), "떼어 낸 것."))
    files = {**SHARED, OLD: old}
    for path, text in files.items():
        (tree.root / path).parent.mkdir(parents=True, exist_ok=True)
        (tree.root / path).write_text(text, encoding="utf-8", newline="\n")
    mover = Mover(TemplateTable(cuts, {"old.html": "new/page.html"}, {}), tree)
    try:
        made = mover.build()
    except ValueError:
        return False, ""
    if any(new.wrong for new in made):
        return False, ""
    files |= {new.cut.new: new.text for new in made}
    if drawn(files, "old.html") == drawn(files, "new/page.html"):
        return True, ""
    return True, f"seed {seed}\n{old}--- {cuts[1].place}\n" + "\n".join(f"== {new.cut.new}\n{new.text}" for new in made)
