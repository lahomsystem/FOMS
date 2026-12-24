"""바꾸기 앞뒤 견주기(초안). 쓰는 법: python compare_before_after.py <원래 저장소> <바꾼 복사본> [--render]

1) 원문 견주기: 템플릿마다 자산 주소를 같은 표시로 바꿔 놓고 줄 단위로 견준다.
   버전 말고 달라진 줄만 남는다(묶음 include, 목록 include, 번호 변수 줄).
2) --render: 앱을 띄워 같은 화면을 원래 템플릿과 바꾼 템플릿으로 그려 버전만 지우고 견준다.
"""
import hashlib, os, pathlib, re, sys, time

repo = pathlib.Path(sys.argv[1]).resolve()
copy = pathlib.Path(sys.argv[2]).resolve()
Q = r"[\x27\"]"
UF = r"\{\{\s*url_for\(\s*" + Q + "static" + Q + r"\s*,\s*filename\s*=\s*" + Q + r"([^\x27\"]+)" + Q
RE_A = re.compile(UF + r"\s*\)\s*\}\}\?v=(?:[A-Za-z0-9._-]+|\{\{\s*\w+\s*\}\})")
RE_D = re.compile(UF + r"\s*,\s*v\s*=\s*" + Q + r"[^\x27\"]+" + Q + r"\s*\)\s*\}\}")
RE_E = re.compile(r"/static/([\w./-]+\.(?:css|js))\?v=[A-Za-z0-9._-]+")
RE_N = re.compile(r"\{\{\s*asset_url\(\s*" + Q + r"([^\x27\"]+)" + Q + r"\s*\)\s*\}\}")


def norm(text):
    text = RE_A.sub(lambda m: "@@A(" + m.group(1) + ")@@", text)
    text = RE_D.sub(lambda m: m.group(0) if "manifest" in m.group(1) else "@@A(" + m.group(1) + ")@@", text)
    text = RE_E.sub(lambda m: "@@A(" + m.group(1) + ")@@", text)
    text = RE_N.sub(lambda m: "@@A(" + m.group(1) + ")@@", text)
    return text


def source_compare():
    kinds = {"같음": 0, "묶음 include": 0, "목록 include": 0, "번호 변수 줄 지움": 0, "그 밖": 0}
    files_changed = 0
    odd = []
    new_files = 0
    for p in sorted((copy / "templates").rglob("*.html")):
        rel = p.relative_to(copy)
        o = repo / rel
        if not o.is_file():
            new_files += 1
            continue
        a = o.read_text(encoding="utf-8")
        b = p.read_text(encoding="utf-8")
        if a == b:
            continue
        files_changed += 1
        la, lb = norm(a).splitlines(), norm(b).splitlines()
        sa, sb = set(la), set(lb)
        for line in [x for x in lb if x not in sa]:
            if "css_bundles/" in line:
                kinds["묶음 include"] += 1
            elif "js_chains/" in line:
                kinds["목록 include"] += 1
            else:
                kinds["그 밖"] += 1
                odd.append("+ " + str(rel) + ": " + line.strip()[:150])
        for line in [x for x in la if x not in sb]:
            if re.search(r"\{%-?\s*set\s+\w+\s*=", line):
                kinds["번호 변수 줄 지움"] += 1
            elif "stylesheet" in line and "@@A(" in line:
                pass  # 묶음 link 가 include 로 바뀐 짝
            else:
                kinds["그 밖"] += 1
                odd.append("- " + str(rel) + ": " + line.strip()[:150])
    print("원문 견주기: 바뀐 템플릿", files_changed, "· 새 조각", new_files, "· 버전 말고 달라진 줄", {k: v for k, v in kinds.items() if k != "같음"})
    for line in odd[:15]:
        print("   ", line)


def render_compare():
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    t0 = time.time()
    import app as appmod
    from jinja2 import FileSystemLoader
    a = appmod.app
    print("APP_OK", round(time.time() - t0, 1), "초 · debug", a.debug, "· testing", a.testing)
    uid = None
    try:
        from models import User
        with a.app_context():
            u = User.query.order_by(User.id).first()
            uid = getattr(u, "id", None)
    except Exception as exc:  # noqa: BLE001
        print("사용자 찾기 실패:", type(exc).__name__, str(exc)[:120])
    want = sys.argv[4].split(",") if len(sys.argv) > 4 else ["/login"]

    def grab():
        out = {}
        for path in want:
            c = a.test_client()
            if uid and path != "/login":
                with c.session_transaction() as s:
                    s["user_id"] = uid
            try:
                r = c.get(path)
                out[path] = (r.status_code, r.get_data(as_text=True))
            except Exception as exc:  # noqa: BLE001
                out[path] = (-1, type(exc).__name__ + ": " + str(exc)[:200])
        return out

    before = grab()
    a.__dict__["jinja_loader"] = FileSystemLoader(str(copy / "templates"))
    if a.jinja_env.cache is not None:
        a.jinja_env.cache.clear()
    a.static_folder = str(copy / "static")
    after = grab()
    strip = re.compile(r"\?v=[A-Za-z0-9._-]+")
    noise = re.compile(r"csrf|nonce|token", re.I)
    for path in want:
        (sa, ha), (sb, hb) = before[path], after[path]
        la = [strip.sub("?v=", x) for x in ha.splitlines()]
        lb = [strip.sub("?v=", x) for x in hb.splitlines()]
        only_a = [x for x in la if x not in set(lb) and not noise.search(x)]
        only_b = [x for x in lb if x not in set(la) and not noise.search(x)]
        urls = re.findall(r"/static/([^\"\x27?\s>]+)\?v=([A-Za-z0-9._-]+)", hb)
        bad = 0
        for rel_path, ver in urls:
            f = copy / "static" / rel_path
            if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()[:12] != ver:
                bad += 1
                print("    지문 안 맞음:", rel_path, ver, "(파일 있음)" if f.is_file() else "(파일 없음)")
        print(path, "· 상태", sa, "→", sb, "· 글자 수", len(ha), "→", len(hb), "· 버전 말고 다른 줄: 앞", len(only_a), "뒤", len(only_b),
              "· 버전 붙은 주소", len(urls), "(앞", len(re.findall(r"/static/[^\"\x27?\s>]+\?v=", ha)), ") · 지문 안 맞는 주소", bad)
        for x in only_a[:4]:
            print("    - ", x.strip()[:170])
        for x in only_b[:4]:
            print("    + ", x.strip()[:170])


source_compare()
if "--render" in sys.argv:
    render_compare()
