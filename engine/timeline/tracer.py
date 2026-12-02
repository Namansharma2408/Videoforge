from __future__ import annotations
import ast, math

_ALLOWED_MATH={name:getattr(math,name) for name in ("sin","cos","tan","sqrt","log","exp","fabs")}

def _eval(node, env, output):
    if isinstance(node,ast.Constant): return node.value
    if isinstance(node,ast.Name):
        if node.id in env: return env[node.id]
        if node.id in {"True","False","None"}: return {"True":True,"False":False,"None":None}[node.id]
        raise ValueError(f"unknown variable {node.id}")
    if isinstance(node,ast.BinOp):
        a=_eval(node.left,env,output); b=_eval(node.right,env,output)
        ops={ast.Add:lambda:a+b,ast.Sub:lambda:a-b,ast.Mult:lambda:a*b,ast.Div:lambda:a/b,ast.FloorDiv:lambda:a//b,ast.Mod:lambda:a%b,ast.Pow:lambda:a**b}
        fn=ops.get(type(node.op))
        if fn is None: raise ValueError("operator is not allowed")
        if isinstance(node.op,ast.Pow) and abs(float(b))>12: raise ValueError("power too large")
        return fn()
    if isinstance(node,ast.UnaryOp):
        value=_eval(node.operand,env,output)
        if isinstance(node.op,ast.USub): return -value
        if isinstance(node.op,ast.UAdd): return +value
        if isinstance(node.op,ast.Not): return not value
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
        name=node.func.id; args=[_eval(x,env,output) for x in node.args]
        if name=="print": output.append(" ".join(str(x) for x in args)); return None
        if name in _ALLOWED_MATH: return _ALLOWED_MATH[name](*args)
    if isinstance(node,(ast.List,ast.Tuple)): return [_eval(x,env,output) for x in node.elts]
    if isinstance(node,ast.Compare):
        left=_eval(node.left,env,output)
        for op,right_node in zip(node.ops,node.comparators):
            right=_eval(right_node,env,output)
            fn={ast.Eq:lambda:left==right,ast.NotEq:lambda:left!=right,ast.Lt:lambda:left<right,ast.LtE:lambda:left<=right,ast.Gt:lambda:left>right,ast.GtE:lambda:left>=right}.get(type(op))
            if fn is None or not fn(): return False
            left=right
        return True
    raise ValueError(f"unsupported Python syntax: {type(node).__name__}")

def trace_python(code: list[str] | str, max_steps: int=500) -> list[dict]:
    source="\n".join(code) if isinstance(code,list) else str(code)
    tree=ast.parse(source); env={}; steps=[]
    for node in tree.body:
        if len(steps)>=max_steps: raise ValueError("E603: automatic tracer exceeded step limit")
        output=[]
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            env[node.targets[0].id]=_eval(node.value,env,output)
        elif isinstance(node,ast.AugAssign) and isinstance(node.target,ast.Name):
            current=env.get(node.target.id,0); rhs=_eval(node.value,env,output)
            env[node.target.id]=_eval(ast.BinOp(left=ast.Constant(current),op=node.op,right=ast.Constant(rhs)),env,output)
        elif isinstance(node,ast.Expr): _eval(node.value,env,output)
        else: raise ValueError(f"E601: automatic tracer supports assignments and expressions, not {type(node).__name__}")
        steps.append({"line":node.lineno,"set":{k:str(v) for k,v in env.items()},"output":" ".join(output) if output else None})
    return steps

def algorithm_steps(algorithm: str, values: list[int], target=None) -> list[dict]:
    a=list(values); steps=[]
    def record(line, output=None): steps.append({"line":line,"values":list(a),"output":output})
    if algorithm=="bubble_sort":
        for end in range(len(a)-1,0,-1):
            for j in range(end):
                if a[j]>a[j+1]: a[j],a[j+1]=a[j+1],a[j]
                record(j+1)
    elif algorithm=="selection_sort":
        for i in range(len(a)):
            m=min(range(i,len(a)),key=a.__getitem__); a[i],a[m]=a[m],a[i]; record(i+1)
    elif algorithm=="insertion_sort":
        for i in range(1,len(a)):
            value=a[i]; j=i-1
            while j>=0 and a[j]>value: a[j+1]=a[j]; j-=1
            a[j+1]=value; record(i+1)
    elif algorithm=="linear_search":
        for i,value in enumerate(a):
            record(i+1,"found" if value==target else None)
            if value==target: break
    elif algorithm=="binary_search":
        a.sort(); lo,hi=0,len(a)-1
        while lo<=hi:
            mid=(lo+hi)//2; record(mid+1,"found" if a[mid]==target else None)
            if a[mid]==target: break
            if a[mid]<target: lo=mid+1
            else: hi=mid-1
    else: raise ValueError(f"unsupported algorithm {algorithm}")
    return steps

def expand_content(template: str, content: dict) -> dict:
    result=dict(content)
    if template=="code_trace" and content.get("trace")=="auto": result["trace"]=trace_python(content.get("code",[]))
    if template=="algorithm_sort_search": result["generated_steps"]=algorithm_steps(content.get("algorithm"),content.get("values",[]),content.get("target"))
    return result
