"""조각(outer · new.css · app.js)을 한 파일 시안으로 묶는다. 껍데기와 글꼴은 '내 할 일' 시안 것을 그대로 쓴다."""
import json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE.parent / "2026-12-24-sales-my-tasks-mockup.html").read_text(encoding="utf-8")
parts = json.loads(re.search(r'id="parts">(.*?)</script>', src, re.S).group(1))
read = lambda n: (HERE / n).read_text(encoding="utf-8").strip("\n")


def build(outer: str, name: str, more: dict | None = None) -> None:
    data = json.dumps({**{k: parts[k] for k in ("css", "face", "m", "pc")}, **(more or {})}, ensure_ascii=False).replace("</", "<\\/")
    out = read(outer).replace("@@PARTS@@", data)
    for tag, piece in (("CSS3", "v3.css"), ("APP3", "app-v3.js"), ("CSS2", "v2.css"), ("APP2", "app-v2.js"), ("CSS", "new.css"), ("APP", "app.js")):
        out = out.replace(f"@@{tag}@@", read(piece))
    out = out.replace("  /* @@ORDERS3@@ */", read("app-v3-orders.js"))  # v3 의 연습용 주문
    # README 규칙: 스크립트가 만드는 요소에 완성 파일의 줄 번호를 단다.
    out = "\n".join(l.replace("@L@", str(i)) for i, l in enumerate(out.split("\n"), 1)) + "\n"
    (HERE.parent / name).write_text(out, encoding="utf-8", newline="\n")


build("outer.html", "2026-12-29-order-hold-mockup.html")
build("outer-v2.html", "2026-12-29-order-hold-v2-mockup.html",
      {"pp": json.loads(read("partner-shell.json"))})
build("outer-v3.html", "2026-12-29-order-hold-v3-mockup.html",
      {"pp": json.loads(read("partner-shell.json"))})


def build_order(name: str) -> None:
    """주문 화면 시안. 창과 규칙은 v3 것을 쓰고, 목록을 그리는 두 자리와 장면만 app-order.js 로 바꾼다."""
    app = read("app-v3.js").replace("  /* @@ORDERS3@@ */", read("app-v3-orders.js"))
    for old, new in (("  function draw() { PP ? drawPP() : PC ? drawPc() : drawM(); }", read("app-order.js") + "\n  function draw() { drawOrder(); }"),
                     ("if (e.data && e.data.hd) scene(e.data.hd);", "if (e.data && e.data.hd) sceneOrder(e.data.hd);"),
                     ("  scene('list');", "  sceneOrder('list');")):
        assert app.count(old) == 1, old
        app = app.replace(old, new)
    start = app.index("  if (PP) { document.body.classList.add('is-pp')")
    app = app[:start] + "  setupOrder();\n" + app[app.index("  if (WHO === 'free') setupFree();"):]
    shell = json.dumps(json.loads(read("order-shell.json")), ensure_ascii=False).replace("</", "<\\/")
    out = read("outer-order.html")
    for tag, piece in (("SHELL", shell), ("FACE", parts["face"]), ("CSS3", read("v3.css")), ("CSSO", read("order.css")), ("APPO", app)):
        out = out.replace(f"@@{tag}@@", piece)
    out = "\n".join(l.replace("@L@", str(i)) for i, l in enumerate(out.split("\n"), 1)) + "\n"
    (HERE.parent / name).write_text(out, encoding="utf-8", newline="\n")


build_order("2026-12-29-order-hold-order-screen-mockup.html")
