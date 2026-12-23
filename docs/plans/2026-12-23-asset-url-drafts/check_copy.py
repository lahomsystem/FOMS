"""복사본 점검: 조각을 실제로 그려서 차례가 원래와 같은지 본다. 인자: <원래 저장소> <바꾼 복사본>"""
import hashlib, pathlib, re, sys
import jinja2

orig, copy = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
static = copy / "static"

def asset_url(path):
    data = (static / path).read_bytes()
    return "/static/%s?v=%s" % (path, hashlib.sha256(data).hexdigest()[:12])

env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(copy / "templates")), autoescape=True)
env.globals["asset_url"] = asset_url
ok = True
imp = re.compile(r"^\s*@import\s+url\(\x22([^\x22?]+)", re.M)
for partial in sorted((copy / "templates/partials/shared/css_bundles").glob("*.html")):
    html = env.get_template("partials/shared/css_bundles/" + partial.name).render()
    got = re.findall(r"href=\x22/static/([^?\x22]+)\?v=[0-9a-f]{12}\x22", html)
    parent = re.search(r"static/(\S+\.css) 이 @import", partial.read_text(encoding="utf-8")).group(1)
    src = (orig / "static" / parent)
    text = re.sub(r"/\*.*?\*/", "", src.read_text(encoding="utf-8"), flags=re.S)
    want = [(src.parent / u).resolve().relative_to((orig / "static").resolve()).as_posix() for u in imp.findall(text)]
    if re.sub(r"@import[^;]*;", "", text).strip():
        want.append(parent)
    same = got == want
    ok &= same
    print("%-28s link %2d개 · 원래 @import 차례와 %s" % (partial.name, len(got), "같음" if same else "다름!"))
for partial in sorted((copy / "templates/partials/shared/js_chains").glob("*.html")):
    html = env.get_template("partials/shared/js_chains/" + partial.name).render()
    raw = re.search(r"data-urls=\x22([^\x22]*)\x22", html).group(1)
    got = [re.sub(r"\?v=[0-9a-f]{12}$", "", u) for u in raw.split()]
    src = next((orig / "static/js").rglob(partial.stem + ".js"))
    body = re.search(r"var CHAIN = \[(.*?)\];", src.read_text(encoding="utf-8"), re.S).group(1)
    want = re.findall(r"^\s*\x27(/static/[^\x27?]+)", body, re.M)
    same = got == want
    ok &= same
    print("%-28s 주소 %2d개 · 원래 CHAIN 차례와 %s · 버전 붙은 것 %d" % (partial.name, len(got), "같음" if same else "다름!", len(re.findall(r"\?v=[0-9a-f]{12}", raw))))
print("모두 같음" if ok else "다른 것이 있음")
