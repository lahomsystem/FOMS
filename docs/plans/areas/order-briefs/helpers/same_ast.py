"""설명글 · 주석만 바뀌었는지: same_ast.py <앞 커밋> <폴더…> — 설명글을 뺀 코드가 같으면 0."""
import ast,subprocess,sys
def bare(src):
    t=ast.parse(src)
    for n in ast.walk(t):
        if isinstance(n,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.body and isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str):
            n.body=n.body[1:]
    return ast.dump(t)
ref=sys.argv[1]; bad=0
fs=subprocess.run(['git','diff','--name-only',ref,'--',*sys.argv[2:]],capture_output=True,text=True).stdout.split()
for f in fs:
    if not f.endswith('.py'): print('파이썬 아님',f); continue
    old=subprocess.run(['git','show',f'{ref}:{f}'],capture_output=True,text=True).stdout
    if bare(old)!=bare(open(f,encoding='utf-8').read()): bad+=1; print('코드가 다름',f)
print(len(fs),'개 견줌, 다름',bad); sys.exit(bool(bad))
