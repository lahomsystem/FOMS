import ast,importlib,pathlib,types,sys
import app
for p in pathlib.Path(sys.argv[1]).rglob('*.py'):
    if p.name=='__init__.py': continue
    m=importlib.import_module('.'.join(p.with_suffix('').parts))
    for n in ast.walk(ast.parse(p.read_text('utf-8'))):
        if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name):
            v=getattr(m,n.value.id,None)
            if isinstance(v,types.ModuleType) and not hasattr(v,n.attr): print('없음',p,n.lineno,n.value.id,n.attr)
