"""python see.py 누구 크기 주소 [선택자 ...] : 열고 차례로 누르며 보이는 단추·칸을 적고 그림을 남긴다. '=값' 붙이면 글 넣기, '!js' 는 스크립트."""
import sys; sys.path.insert(0, "/tmp/order-p1f")
from playwright.sync_api import sync_playwright
from tools.qa.before_after import compare_server, FixtureServer
from tools.qa.fixture_browser import open_context, still_page
from tools.qa.page_steps import press_nth
CLOCK="2026-12-16T14:00:00+09:00"
JS="""()=>[...document.querySelectorAll('button,a[href],input,select,textarea,summary,[role=button],[data-action]')].filter(e=>e.offsetParent&&!e.closest('nav,header.navbar,.sidebar')).map(e=>e.tagName+' '+[...e.attributes].filter(a=>/^(id|name|type|data-|href|onclick|aria-label)/.test(a.name)).map(a=>a.name+'='+a.value.slice(0,45)).join(' ')+' .'+String(e.className).slice(0,50)+' | '+(e.innerText||'').trim().replace(/\\s+/g,' ').slice(0,30)+(e.disabled?' 막힘':''))"""
who,size,path,*acts=sys.argv[1:]
s=FixtureServer("orders",tree="/tmp/order-p1f",env={compare_server.CLOCK_ENV:CLOCK}); s.start()
try:
    with sync_playwright() as pw:
        c=open_context(pw,s,who,size); p=still_page(c,CLOCK)
        p.on("request",lambda r: r.resource_type in("fetch","xhr","document") and print("   req",r.method,r.url.replace(s.base_url,"")[:140],(r.post_data or "")[:200] if r.method!="GET" else ""))
        p.on("dialog",lambda d:(print("   dialog",d.type,d.message),d.accept()))
        p.on("pageerror",lambda e:print("   ERR",str(e)[:200]))
        p.goto(s.base_url+path); p.wait_for_timeout(1500)
        seen=set()
        def dump(n,tag):
            print("###",tag,p.url.replace(s.base_url,""))
            for l in p.evaluate(JS):
                if l not in seen: seen.add(l); print(l[:230])
            p.screenshot(path=f"/tmp/order-p1f-probe/see{n}.png",full_page=False)
        dump(0,path)
        for n,a in enumerate(acts,1):
            if a.startswith("!"): print("JS",a[:60],p.evaluate(a[1:]))
            elif "::=" in a:
                t,v=a.split("::=",1); p.locator(t).locator("visible=true").first.fill(v)
            else: print("press",a,press_nth(p,a) or "ok")
            p.wait_for_timeout(1500); dump(n,a)
        c.browser.close()
finally: s.stop()
