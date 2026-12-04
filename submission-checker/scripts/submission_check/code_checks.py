"""Static syntax and unconditional dependency checks; never imports a submission."""
import ast
from .report import FAIL

def check_generator(files, r):
    p=files.get('generator.py')
    if not p:return
    try: tree=ast.parse(p.read_bytes(),filename='generator.py')
    except (SyntaxError,ValueError) as e:r.add('L83/144 · 生成器语法',FAIL,str(e));return
    r.add('CODE.SYNTAX','通过','generator.py 可解析为 Python 语法树')
    # Only unconditional top-level imports are definitive dependencies.
    imports=[]
    for n in tree.body:
        if isinstance(n,ast.Import):imports.extend(a.name for a in n.names)
        if isinstance(n,ast.ImportFrom):imports.append(n.module or '')
    issues=[s for s in imports if s.split('.')[0]=='assetlib']
    r.check('L83/198 · 项目级 assetlib 导入',issues,'无顶层强制导入；动态依赖另查')
