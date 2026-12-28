"""실제 화면을 떠서 새 '내 일정' 코드를 얹은 한 파일짜리 시안을 만든다."""
import sys,json,re,base64,mimetypes,io,os,requests
sys.path.insert(0,'../kit'); import ui
from urllib.parse import urljoin
S=requests.Session(); cache={}
def get(u):
    if u not in cache:
        r=S.get(u,timeout=30); cache[u]=r.content if r.ok else b''
    return cache[u]
def css_of(u,seen=()):
    t=get(u).decode('utf-8','replace'); return inline(t,u,seen+(u,))
def inline(t,base,seen=()):
    def imp(m):
        u=urljoin(base,m[1]); return '' if u in seen else css_of(u,seen)
    t=re.sub(r'@import\s+(?:url\()?["\']?([^"\')\s;]+)["\']?\)?[^;]*;',imp,t)
    def res(m):
        u=m[1].strip('\'" ')
        if u.startswith(('data:','#')): return m[0]
        full=urljoin(base,u); path=full.split('?')[0].split('#')[0]
        if re.search(r'\.(ttf|eot|woff|svg)$',path) : return 'url("data:,")'
        body=get(full)
        if len(body)>2600000 or not body: return 'url("data:,")'
        used.append((len(body),path)); return 'url("data:%s;base64,%s")'%(mimetypes.guess_type(path)[0] or 'font/woff2',base64.b64encode(body).decode())
    return re.sub(r'url\(([^)]*)\)',res,t)
used=[]
def capture(kind):
    with ui.screen(kind,dist=None,board='board') as s:
        p=s.page; p.evaluate("()=>window.scrollTo(0,0)")
        base=p.url
        for c in p.context.cookies(): S.cookies.set(c['name'],c['value'])
        d=p.evaluate("""()=>({html:document.documentElement.outerHTML,links:[...document.querySelectorAll('link[rel=stylesheet]')].map(l=>l.href),
          boot:[...document.scripts].map(x=>x.src).filter(x=>/bootstrap/.test(x))})""")
    h=d['html']
    from bs4 import BeautifulSoup
    soup=BeautifulSoup(h,'html.parser')
    order=[l['href'] for l in soup.select('link[rel=stylesheet]')]
    for l in soup.select('link[rel=stylesheet]'):
        u=urljoin(base,l['href'])
        if '/dist/my-tasks' in u: l.decompose(); continue
        st=soup.new_tag('style'); st.string=css_of(u); l.replace_with(st)
    for x in soup.find_all(['script','noscript','iframe']): x.decompose()
    for x in soup.select('link,meta[name*=csrf],base'): x.decompose()
    for st in soup.find_all('style'):
        if st.string: st.string=st.string
    root=soup.find(id='mytask-root')
    if root is not None: root.clear()
    for im in soup.find_all('img'):
        u=im.get('src') or ''
        if u and not u.startswith('data:'):
            body=get(urljoin(base,u)); im['src']='data:%s;base64,%s'%(mimetypes.guess_type(u.split('?')[0])[0] or 'image/png',base64.b64encode(body).decode()) if body and len(body)<300000 else 'data:,'
    boot=''.join(get(b).decode() for b in d['boot'][:1])
    print(kind,'root',root is not None,'boot',d['boot'],len(str(soup)))
    return str(soup),boot
board=json.load(open('board.json',encoding='utf-8'))
def img(n): 
    from PIL import Image
    im=Image.open('../kit/img/'+n).convert('RGB'); im.thumbnail((900,900)); o=io.BytesIO(); im.save(o,'JPEG',quality=72); return 'data:image/jpeg;base64,'+base64.b64encode(o.getvalue()).decode()
imgs={}
for g in ('as_drawings','confirms'):
    for r in board[g]:
        for f in r['files']:
            n=f['thumb'].rsplit('/',1)[1]; imgs.setdefault(n,img(n))
js=open('dist/my-tasks.js',encoding='utf-8').read(); css=open('dist/my-tasks.css',encoding='utf-8').read()
stub=open('stub.js',encoding='utf-8').read()
parts={}
for k in ('phone','desk'):
    h,boot=capture(k)
    parts[k]=h.replace('</head>','<style>'+css+'</style></head>',1)
parts.update(boot=boot,js=js,stub=stub,board=board,imgs=imgs)
def safe(o): return json.dumps(o,ensure_ascii=False).replace('<','\\u003c')
page=open('outer.html',encoding='utf-8').read().replace('/*PARTS*/',safe(parts))
open('mockup.html','w',encoding='utf-8').write(page); print(len(page)//1024,'KB'); print(sorted(set(used))[-6:])
