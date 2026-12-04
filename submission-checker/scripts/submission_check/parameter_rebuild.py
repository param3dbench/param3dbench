"""Bounded legal sampling for admission; no submitted expression execution."""
import ast,copy,hashlib,json,math,operator,random
from .parameter_policy import validate_value,number,equal,array_item_spec,ARRAYS,expanded_array,semantic_key,validate_parameters,bounded_document,definitions

BIN={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod}
CMP={ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge,ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.In:lambda a,b:a in b,ast.NotIn:lambda a,b:a not in b}
FUNCS={'abs':abs,'min':min,'max':max,'len':len,'round':round,'int':int,'float':float,'sqrt':math.sqrt,'cos':math.cos,'sin':math.sin,'radians':math.radians}


def constraint_value(expression,values):
    if not isinstance(expression,str) or len(expression)>2000:raise ValueError('not a bounded expression')
    tree=ast.parse(expression,mode='eval')
    if len(list(ast.walk(tree)))>128:raise ValueError('expression too complex')
    allowed=(ast.Expression,ast.Constant,ast.Name,ast.Load,ast.List,ast.Tuple,ast.Subscript,
             ast.BinOp,ast.UnaryOp,ast.BoolOp,ast.Compare,ast.Call,ast.And,ast.Or,ast.Not,
             ast.USub,ast.UAdd,*BIN,*CMP)
    for node in ast.walk(tree):
        if not isinstance(node,allowed):raise ValueError('unsupported syntax')
        if isinstance(node,ast.Name) and node.id not in values and node.id not in FUNCS:raise ValueError('unknown parameter')
        if isinstance(node,ast.Call) and (not isinstance(node.func,ast.Name) or node.func.id not in FUNCS or node.keywords):raise ValueError('unsupported function')
    def ev(n):
        if isinstance(n,ast.Expression):return ev(n.body)
        if isinstance(n,ast.Constant) and type(n.value) in (int,float,str,bool):return n.value
        if isinstance(n,ast.Name):return values[n.id]
        if isinstance(n,(ast.List,ast.Tuple)) and len(n.elts)<100:return [ev(x) for x in n.elts]
        if isinstance(n,ast.Subscript):return ev(n.value)[ev(n.slice)]
        if isinstance(n,ast.BinOp) and type(n.op) in BIN:
            a,b=ev(n.left),ev(n.right)
            if type(a) not in (int,float) or type(b) not in (int,float) or max(abs(a),abs(b))>1e12:raise ValueError('numeric operands required')
            return BIN[type(n.op)](a,b)
        if isinstance(n,ast.UnaryOp):
            v=ev(n.operand)
            if isinstance(n.op,ast.Not):return not v
            if isinstance(n.op,ast.USub):return -v
            if isinstance(n.op,ast.UAdd):return +v
        if isinstance(n,ast.BoolOp):
            return all(ev(x) for x in n.values) if isinstance(n.op,ast.And) else any(ev(x) for x in n.values)
        if isinstance(n,ast.Compare):
            a=ev(n.left)
            for op,bnode in zip(n.ops,n.comparators):
                b=ev(bnode)
                if not CMP[type(op)](a,b):return False
                a=b
            return True
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and not n.keywords:
            return FUNCS[n.func.id](*[ev(x) for x in n.args])
        raise ValueError('unsupported syntax')
    result = ev(tree)
    # "0 <= a, b < n" is a tuple in Python, not a conjunction. Do not
    # incorrectly report prose-like comma expressions as verified true.
    if type(result) is not bool:
        raise ValueError('constraint must evaluate to a boolean')
    return result


MAX_PROPOSALS = 1000
SEED = 20261130
VARIANT_COUNT = 5
TOTAL_CONFIGURATIONS = 1 + VARIANT_COUNT


def evaluate_constraints(items,values):
    errors=[];unknown=[]
    for item in items:
        expression=item.get('expression',item.get('rule')) if isinstance(item,dict) else item
        try:
            if not constraint_value(expression,values):errors.append(str(expression))
        except (ValueError,TypeError,KeyError,IndexError,SyntaxError,ZeroDivisionError,OverflowError,RecursionError) as exc:
            unknown.append(str(expression)+': '+type(exc).__name__)
    return errors,unknown


def value_domain(spec,value):
    if isinstance(spec.get('choices'),list):return len(spec['choices'])>1
    kind=spec.get('type','').lower().strip()
    if kind in ('boolean','bool'):return type(value) is bool
    if number(value):return all(number(spec.get(k)) for k in ('min','max')) and spec['min']<spec['max']
    if isinstance(value,list):
        child=array_item_spec(expanded_array(spec,value),'array',[])
        return bool(child) and any(value_domain(child,v) for v in value)
    if isinstance(value,dict) and isinstance(spec.get('properties'),dict):
        return any(value_domain(spec['properties'].get(k,{}),v) for k,v in value.items())
    return False


def is_export_parameter(definition):
    """Only explicitly marked export parameters stay fixed in geometry variants."""
    return isinstance(definition, dict) and definition.get('role') == 'export'


def sample_value(spec,value,rng):
    if isinstance(spec.get('choices'),list):return copy.deepcopy(rng.choice(spec['choices']))
    kind=spec.get('type','').lower().strip()
    if kind in ('boolean','bool'):return bool(rng.randrange(2))
    if number(value) and value_domain(spec,value):
        lo,hi=spec['min'],spec['max'];step=spec.get('step',spec.get('multipleOf'))
        if step is not None:
            origin=lo if 'step' in spec else 0
            low=math.ceil((lo-origin)/step-1e-9);high=math.floor((hi-origin)/step+1e-9)
            answer=origin+rng.randint(low,high)*step
        elif kind in ('int','integer'):return rng.randint(math.ceil(lo),math.floor(hi))
        else:return rng.uniform(lo,hi)
        if kind in ('int','integer') and math.isclose(answer,round(answer),abs_tol=1e-8):return int(round(answer))
        return answer
    if isinstance(value,list):
        child=array_item_spec(expanded_array(spec,value),'array',[])
        return [sample_value(child,x,rng) for x in value] if child else copy.deepcopy(value)
    if isinstance(value,dict) and isinstance(spec.get('properties'),dict):
        return {k:sample_value(spec['properties'].get(k,{}),v,rng) for k,v in value.items()}
    return copy.deepcopy(value)




def domain_capacity(spec,value):
    """Upper bound capped at default plus five variants; never infer scarcity from random sampling."""
    if isinstance(spec.get('choices'),list):return min(TOTAL_CONFIGURATIONS,len(spec['choices']))
    kind=spec.get('type','').lower().strip()
    if kind in ('boolean','bool'):return 2
    if number(value):
        lo,hi=spec['min'],spec['max']
        if lo==hi:return 1
        step=spec.get('step',spec.get('multipleOf',1 if kind in ('int','integer') else None))
        if step is None:return TOTAL_CONFIGURATIONS
        origin=lo if 'step' in spec else 0
        return max(0,min(TOTAL_CONFIGURATIONS,math.floor((hi-origin)/step+1e-9)-math.ceil((lo-origin)/step-1e-9)+1))
    if isinstance(value,list):
        child=array_item_spec(expanded_array(spec,value),'array',[])
        capacities=[domain_capacity(child,x) for x in value]
    elif isinstance(value,dict):capacities=[domain_capacity(spec['properties'][k],v) for k,v in value.items()]
    else:return 1
    total=1
    for n in capacities:total=min(TOTAL_CONFIGURATIONS,total*n)
    return total

def make_plan(doc):
    plan={'version':'legal-model-five-v4','seed':SEED,'proposal_limit':MAX_PROPOSALS,'variant_count':VARIANT_COUNT,
          'errors':[],'unknown':[],'variants':[],'candidates':[],'sampled_parameters':[]}
    spec,values,errors,unknown=validate_parameters(doc)
    plan['errors']=errors;plan['unknown']=unknown
    if errors or unknown:return plan
    defaults={k:copy.deepcopy(v['default']) for k,v in spec.items()}
    plan['export_parameters'] = sorted(k for k, definition in spec.items()
                                       if is_export_parameter(definition))
    plan['modeling_parameters'] = sorted(k for k, definition in spec.items()
                                         if not is_export_parameter(definition))
    plan['defaults']=dict(copy.deepcopy(doc),values=defaults)
    plan['current']=copy.deepcopy(doc)
    bad,pending=evaluate_constraints(doc['constraints'],values)
    errors.extend('默认参数违反约束 '+x for x in bad)
    unknown.extend('约束无法验证 '+x for x in pending)
    if errors or unknown:return plan
    plan['sampled_parameters']=[key for key in sorted(spec)
                                if not is_export_parameter(spec[key])
                                and value_domain(spec[key],defaults[key])]
    if not plan['sampled_parameters']:
        errors.append('声明域只有默认配置，无法提供五组不同的合法参数');return plan
    try:
        capacity=1
        for key in plan['modeling_parameters']:
            capacity=min(TOTAL_CONFIGURATIONS,capacity*domain_capacity(spec[key],defaults[key]))
        if capacity<TOTAL_CONFIGURATIONS:
            errors.append('声明域最多包含 '+str(capacity)+' 组不同配置，不足默认加五组变体');return plan
    except (ValueError,OverflowError,TypeError):
        unknown.append('声明域容量超出计算能力');return plan
    rng=random.Random(SEED)
    seen={semantic_key(defaults)}
    for draw in range(1,MAX_PROPOSALS+1):
        candidate=copy.deepcopy(defaults)
        try:
            for key in plan['sampled_parameters']:candidate[key]=sample_value(spec[key],defaults[key],rng)
        except (ValueError,OverflowError,TypeError) as exc:
            unknown.append('抽样能力不足：'+type(exc).__name__+': '+str(exc));return plan
        signature=json.dumps(candidate,sort_keys=True)
        evidence={'draw':draw,'values_sha256':hashlib.sha256(signature.encode()).hexdigest()}
        plan['candidates'].append(evidence)
        key=semantic_key(candidate)
        if key in seen:evidence['status']='duplicate';continue
        seen.add(key)
        bad=[];uncertain=[]
        for name,value in candidate.items():validate_value(value,spec[name],name,bad,uncertain)
        cb,cu=evaluate_constraints(doc['constraints'],candidate);bad+=cb;uncertain+=cu
        if uncertain:
            evidence.update(status='unknown',reasons=uncertain);unknown.extend(uncertain);return plan
        if bad:evidence.update(status='constraint_rejected',reasons=bad);continue
        evidence['status']='selected'
        plan['variants'].append(dict(copy.deepcopy(doc),values=candidate))
        if len(plan['variants'])==VARIANT_COUNT:break
    if len(plan['variants'])<VARIANT_COUNT:unknown.append('1000次候选内未取得五组合法且不同的参数；未证明不存在合法组合，不能认证通过')
    return plan
