import ast,subprocess,sys
def bare(s):
    t=ast.parse(s)
    for n in ast.walk(t):
        if isinstance(n,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.body and isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str): n.body[0].value.value=''
    return ast.dump(t)
for f in sys.argv[1:]:
    old=subprocess.run(['git','show','HEAD:'+f],capture_output=True,text=True,check=True).stdout
    print(f,'코드 그대로' if bare(old)==bare(open(f,encoding='utf8').read()) else '코드가 바뀌었다! 되돌릴 것')
