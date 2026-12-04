"""Strict, typed parameter contracts shared by participant and platform checks."""
import math
import re

VERSION = 'parameter-values-v9'
RULE = 'PARAM.VALUES · 参数定义与实际值'
NUMERIC = {'float', 'number', 'double', 'integer', 'int'}
ARRAYS = {'array', 'list', 'vector', 'vector2', 'vector3', 'vector4'}
COLORS = {'color', 'colour', 'rgb', 'rgba', 'color3', 'color4'}
HEX_COLOR = re.compile(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})')
FIELDS = {'name','key','type','description','unit','provenance','default','min','max','choices','step',
          'multipleOf','length','min_length','max_length','items','item_range','properties',
          'role','effect_note','affects','pattern','title','notes','comment','examples'}


def number(value):
    return type(value) in (int, float) and (type(value) is int or math.isfinite(value))


def equal(a, b):
    """JSON equality without treating true as numeric 1 (including nested values)."""
    if number(a) and number(b):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    return a == b


def finite_values(value, path, errors):
    if isinstance(value, float) and not math.isfinite(value):
        errors.append(path + ' 实际值含非有限数值')
    elif isinstance(value, dict):
        for key, child in value.items():
            finite_values(child, path + '.' + key, errors)
    elif isinstance(value, list):
        for i, child in enumerate(value):
            finite_values(child, f'{path}[{i}]', errors)


def array_length(value, declaration, path, errors, unknown):
    if type(declaration) is int and declaration >= 0:
        if len(value) != declaration:
            errors.append(f'{path} 实际数组长度 {len(value)}，要求 {declaration}')
        return
    if isinstance(declaration, dict) and declaration and set(declaration) <= {'min', 'max'}:
        if (all(type(v) is int and v >= 0 for v in declaration.values())
                and declaration.get('min', 0) <= declaration.get('max', float('inf'))):
            lo, hi = declaration.get('min', 0), declaration.get('max')
            if len(value) < lo or hi is not None and len(value) > hi:
                errors.append(f'{path} 实际数组长度 {len(value)}，要求 {lo}..{hi if hi is not None else "不限"}')
            return
    unknown.append(path + ' length 声明无效')


def array_item_spec(spec, path, unknown):
    item = spec.get('items')
    if isinstance(item, str):
        child = {'type': item}
    elif isinstance(item, dict):
        child = dict(item)
        # Compact tuple declaration: items={type:float,count:2,min:...,max:...}.
        if 'count' in child:
            count = child.pop('count')
            if type(count) is not int or count < 0:
                unknown.append(path + ' items.count 声明无效')
                return None
            child = {'type': 'array', 'length': count, 'items': child}
    else:
        unknown.append(path + ' items 声明无法解析')
        return None
    bounds = {k: spec[k] for k in ('min', 'max') if k in spec}
    if 'item_range' in spec:
        interval = spec['item_range']
        if (isinstance(item, str) and isinstance(interval, list) and len(interval) == 2
                and all(number(x) for x in interval) and interval[0] <= interval[1]):
            for key, limit, combine in [('min', interval[0], max), ('max', interval[1], min)]:
                bounds[key] = combine(bounds[key], limit) if number(bounds.get(key)) else limit
        else:
            unknown.append(path + ' item_range 必须与字符串 items 配合，且为有序有限数值对')
    # Outer numeric bounds constrain every immediate element, including vectors.
    # Intersect with explicit item bounds instead of silently overriding either.
    for key, limit in bounds.items():
        if key in child and not number(child[key]):
            unknown.append(path + '.items.' + key + ' 必须是有限数值')
        if key in child and number(child[key]) and number(limit):
            child[key] = (max if key == 'min' else min)(child[key], limit)
        else:
            child[key] = limit
    return child


def validate_array(value, spec, path, errors, unknown):
    # Compact point-list declaration: outer min_length/max_length, each point
    # has `length` scalar coordinates constrained by items/item_range.
    point_list = (isinstance(spec.get('items'), str) and 'length' in spec
                  and 'item_range' in spec and any(k in spec for k in ('min_length', 'max_length'))
                  and bool(value) and all(isinstance(x,list) for x in value))
    if point_list:
        unknown.append(path + ' 旧点列简写有歧义；请使用显式嵌套 items 或 items.count')
    bounds = {k: spec[name] for k, name in [('min', 'min_length'), ('max', 'max_length')] if name in spec}
    if bounds:
        array_length(value, bounds, path, errors, unknown)
    if point_list:
        # Do not certify or reject a guessed meaning of length/items. Only
        # explicit outer count bounds above are unambiguous for this legacy form.
        return
    if 'length' in spec and not point_list:
        array_length(value, spec['length'], path, errors, unknown)
    if 'items' not in spec:
        return
    child = array_item_spec(spec, path, unknown)
    if child is None:
        return
    for i, item in enumerate(value):
        validate_value(item, child, f'{path}[{i}]', errors, unknown)


def validate_value(value, spec, path, errors, unknown):
    if not isinstance(spec,dict):
        unknown.append(path + ' schema 不是对象');return
    for key in sorted(spec.keys()-FIELDS):
        unknown.append(path + ' 未识别 schema 字段 '+key)
    if isinstance(value, list):
        spec = expanded_array(spec, value)
    declared = spec.get('type')
    kind = declared.lower().strip() if isinstance(declared, str) else ''
    valid_type = True
    if kind in NUMERIC:
        valid_type = number(value) and (kind not in {'integer', 'int'} or type(value) is int)
    elif kind in {'bool', 'boolean'}:
        valid_type = type(value) is bool
    elif kind in {'str', 'string'}:
        valid_type = isinstance(value, str)
    elif kind in ARRAYS:
        valid_type = isinstance(value, list)
        if valid_type and kind.startswith('vector'):
            valid_type = all(number(x) for x in value)
            if kind[-1:] in {'2', '3', '4'}:
                valid_type = valid_type and len(value) == int(kind[-1])
    elif kind in COLORS:
        valid_type = (isinstance(value, str) and bool(value.strip())
                      or isinstance(value, list) and len(value) in (3, 4) and all(number(x) for x in value))
        if isinstance(value, str) and value.strip() and HEX_COLOR.fullmatch(value) is None:
            errors.append(path + ' 颜色字符串必须为 #RGB、#RGBA、#RRGGBB 或 #RRGGBBAA')
    elif kind in {'object', 'dict'}:
        valid_type = isinstance(value, dict)
    elif kind != 'enum':
        unknown.append(path + ' 类型缺失或未识别，仅核验可识别约束')
    if not valid_type:
        errors.append(path + ' 实际值不符合声明类型 ' + kind)
        return
    if not isinstance(value,list):
        for field in ('length','min_length','max_length','items','item_range'):
            if field in spec:unknown.append(path+' 非数组字段的 '+field+' 语义未支持')
    elif 'item_range' in spec and not isinstance(spec.get('items'),str):
        unknown.append(path+' item_range 仅支持字符串 items 简写；请将范围写入显式子 schema')
    if 'properties' in spec and not isinstance(value,dict):
        unknown.append(path+' 非对象字段的 properties 语义未支持')

    # Enumerations are complete domains: no step or numerical range is needed.
    if 'choices' in spec:
        choices = spec['choices']
        if not isinstance(choices, list) or not choices:
            unknown.append(path + ' choices 声明无效')
        elif not any(equal(value, choice) for choice in choices):
            errors.append(path + ' 实际值不在 choices 内')
    elif kind == 'enum':
        unknown.append(path + ' enum 未声明 choices，由生成器校验')
    if ('min' in spec or 'max' in spec) and not (isinstance(value, list) and 'items' in spec):
        bounds = {k: spec[k] for k in ('min', 'max') if k in spec}
        if not all(number(v) for v in bounds.values()):
            unknown.append(path + ' min/max 不是有限数值')
        elif 'min' in bounds and 'max' in bounds and bounds['min'] > bounds['max']:
            unknown.append(path + ' min 大于 max，范围声明无法使用')
        elif number(value):
            if 'min' in bounds and value < bounds['min'] or 'max' in bounds and value > bounds['max']:
                errors.append(path + ' 实际值超出声明范围')
        else:
            unknown.append(path + ' min/max 仅支持数值或数值数组元素')

    if isinstance(value, list):
        validate_array(value, expanded_array(spec, value), path, errors, unknown)
    if isinstance(value,dict) and 'properties' in spec:
        properties=spec['properties']
        if not isinstance(properties,dict):unknown.append(path+' properties 不是对象')
        else:
            for key,child in properties.items():
                if key not in value:unknown.append(path+'.'+key+' 对象子字段缺失')
                else:validate_value(value[key],child,path+'.'+key,errors,unknown)
            for key in value.keys()-properties.keys():unknown.append(path+'.'+key+' 没有子字段定义')
    for key in ('step','multipleOf'):
        if key not in spec:continue
        step=spec[key]
        if not number(step) or step<=0:unknown.append(path+' '+key+' 必须是正有限数值')
        elif number(value):
            origin=spec.get('min',spec.get('default',0)) if key=='step' else 0
            if not number(origin):unknown.append(path+' step 起点无法确定')
            else:
                quotient=(value-origin)/step
                if not math.isfinite(quotient) or not math.isclose(quotient,round(quotient),rel_tol=0,abs_tol=1e-7):
                    errors.append(path+' 实际值不满足 '+key+' 格点')
        else:unknown.append(path+' 非数值字段的 '+key+' 不支持')
    if 'pattern' in spec:
        # Arbitrary submitted regexes can hang the checker. Retain them as
        # generator-owned constraints, not as a reason to demand choices.
        unknown.append(path + ' pattern 保留，具体匹配由生成器验证')



def expanded_array(spec, value):
    """Explicit shorthand semantics for vectors and numerical colors."""
    spec = dict(spec)
    kind = str(spec.get('type', '')).lower().strip()
    if kind in COLORS:
        if kind in ('rgb', 'color3'): spec.setdefault('length', 3)
        if kind in ('rgba', 'color4'): spec.setdefault('length', 4)
        if 'items' not in spec:
            spec['items'] = 'float'
        if not any(k in spec for k in ('min', 'max', 'item_range')) and isinstance(spec['items'], str):
            spec['item_range'] = [0, 1]
        if (not any(k in spec for k in ('min', 'max', 'item_range'))
                and isinstance(spec['items'], dict)
                and not any(k in spec['items'] for k in ('min', 'max', 'choices'))):
            spec['items'] = dict(spec['items'], min=0, max=1)
    if kind.startswith('vector'):
        if kind[-1:] in ('2', '3', '4'): spec.setdefault('length', int(kind[-1]))
        if 'items' not in spec: spec['items'] = 'float'
    return spec


def semantic_key(value):
    """Numeric JSON equality, recursively; bool is never a number."""
    if number(value):
        n, d = value.as_integer_ratio() if isinstance(value, float) else (value, 1)
        return ('number', n, d)
    if isinstance(value, list): return ('array', tuple(semantic_key(x) for x in value))
    if isinstance(value, dict): return ('object', tuple((k, semantic_key(v)) for k, v in sorted(value.items())))
    return (type(value).__name__, value)


def definitions(doc):
    spec = doc.get('spec')
    if isinstance(spec, list):
        named = {}
        for item in spec:
            if not isinstance(item, dict): raise ValueError('spec 列表项必须是对象')
            key = item.get('name', item.get('key'))
            if not isinstance(key, str) or not key or key in named:
                raise ValueError('spec 参数名称缺失或重复')
            if 'name' in item and 'key' in item and item['name'] != item['key']:
                raise ValueError('spec name 与 key 冲突')
            named[key] = item
        spec = named
    if not isinstance(spec, dict) or not spec: raise ValueError('必须提供非空 spec')
    if any(not isinstance(k, str) or not k for k in spec): raise ValueError('参数名称必须是非空字符串')
    return spec


def bounded_document(doc):
    stack = [(doc, 0)]; count = 0
    while stack:
        value, depth = stack.pop(); count += 1
        if depth > 64 or count > 20000: raise ValueError('参数文档超过64层或20000节点检查能力')
        if isinstance(value, dict): stack.extend((x, depth + 1) for x in value.values())
        elif isinstance(value, list): stack.extend((x, depth + 1) for x in value)


def validate_schema(spec, value, path, errors, unknown):
    if not isinstance(spec, dict): errors.append(path + ' 定义必须是对象'); return
    kind = spec.get('type')
    if not isinstance(kind, str) or not kind.strip(): errors.append(path + ' 缺少 type'); return
    kind = kind.lower().strip()
    choices = spec.get('choices')
    has_choices = 'choices' in spec
    if has_choices:
        if not isinstance(choices, list) or not choices:
            errors.append(path + ' choices 必须是非空数组'); return
        if len({semantic_key(x) for x in choices}) != len(choices):
            errors.append(path + ' choices 含语义重复选项')
    for field in ('min', 'max', 'step', 'multipleOf'):
        if field not in spec: continue
        if not number(spec[field]) or field in ('step', 'multipleOf') and spec[field] <= 0:
            errors.append(path + ' ' + field + ' 必须为' + ('正' if field in ('step','multipleOf') else '') + '有限数值')
        elif kind in ('int', 'integer') and type(spec[field]) is not int:
            errors.append(path + ' 整数参数的 ' + field + ' 必须是 JSON 整数')
    if all(number(spec.get(k)) for k in ('min', 'max')) and spec['min'] > spec['max']:
        errors.append(path + ' min 大于 max')
    if kind in NUMERIC and not has_choices and not all(number(spec.get(k)) for k in ('min', 'max')):
        errors.append(path + ' 数值参数须提供有限 min/max 或 choices')
    if kind in ('str', 'string', 'enum') and not has_choices:
        errors.append(path + ' 字符串/枚举须提供 choices；固定值使用单元素 choices')
    if kind in COLORS and isinstance(value, str) and not has_choices:
        errors.append(path + ' 字符串颜色须提供 choices')
    if kind in ARRAYS or kind in COLORS and isinstance(value, list):
        expanded = expanded_array(spec, value)
        if 'items' not in expanded:
            errors.append(path + ' 数组必须定义 items'); return
        child = array_item_spec(expanded, path, unknown)
        if child:
            examples = value if isinstance(value, list) and value else [None]
            for index, example in enumerate(examples):
                validate_schema(child, example, path + '[' + str(index) + ']', errors, unknown)
        for field in ('length', 'min_length', 'max_length'):
            if field in spec:
                local = []; pending = []
                array_length(value if isinstance(value, list) else [], spec[field] if field == 'length' else {field[0:3]: spec[field]}, path, local, pending)
                errors.extend(pending)
        if all(type(spec.get(k)) is int for k in ('min_length', 'max_length')) and spec['min_length'] > spec['max_length']:
            errors.append(path + ' min_length 大于 max_length')
    if kind in ('object', 'dict'):
        props = spec.get('properties')
        if not isinstance(props, dict): errors.append(path + ' 对象必须提供 properties')
        else:
            for key, child in props.items():
                validate_schema(child, value.get(key) if isinstance(value,dict) else None, path + '.' + key, errors, unknown)
            if isinstance(value, dict) and props.keys() != value.keys():
                errors.append(path + ' 对象字段必须与 properties 完整对应')
    if has_choices:
        base = spec
        for index, option in enumerate(choices):
            finite_values(option, path + '.choices', errors)
            validate_value(option, base, path + '.choices[' + str(index) + ']', errors, unknown)


def validate_parameters(doc):
    errors, unknown = [], []
    try: bounded_document(doc)
    except ValueError as exc: return {}, {}, [ ], [str(exc)]
    if not isinstance(doc, dict): return {}, {}, ['参数文件应为 JSON 对象'], []
    finite_values(doc, 'parameters', errors)
    if errors: return {}, {}, errors, unknown
    try: spec = definitions(doc)
    except ValueError as exc: return {}, {}, errors + [str(exc)], unknown
    values = doc.get('values')
    if not isinstance(values, dict) or not values:
        errors.append('values 必须是完整的非空对象'); values = {} if not isinstance(values,dict) else values
    if spec.keys() != values.keys(): errors.append('spec 与 values 参数名必须完整对应，不补写缺省值')
    if not isinstance(doc.get('constraints'), list): errors.append('constraints 必须显式为数组；没有联合约束时填 []')
    for key, definition in spec.items():
        if not isinstance(definition, dict): errors.append(key + ' 定义必须是对象'); continue
        role = definition.get('role')
        effect_note = definition.get('effect_note')
        if role == 'export':
            if not isinstance(effect_note, str) or not effect_note.strip():
                errors.append(key + ' role=export 必须提供非空 effect_note')
        if 'default' not in definition: errors.append(key + ' 缺少明确 default'); continue
        default = definition['default']
        validate_schema(definition, default, 'spec.' + key, errors, unknown)
        validate_value(default, definition, 'default.' + key, errors, unknown)
        if key in values:
            validate_value(values[key], definition, 'values.' + key, errors, unknown)
            if not equal(default, values[key]): errors.append(key + ' 首次交付值与默认值不同')
    return spec, values, list(dict.fromkeys(errors)), list(dict.fromkeys(unknown))


def parameters(doc, report):
    spec, values, errors, unknown = validate_parameters(doc)
    # Both public entry points apply the same bounded joint constraints.
    if isinstance(doc,dict) and isinstance(doc.get('constraints'),list) and spec and not errors:
        from .parameter_rebuild import evaluate_constraints
        bad, pending = evaluate_constraints(doc['constraints'], values)
        errors.extend('默认参数违反约束 ' + x for x in bad)
        unknown.extend('约束无法验证 ' + x for x in pending)
    parts = [str(len(values)) + ' 个参数；完整默认值、递归类型、合法域及联合约束检查']
    if errors: parts.append('约束不满足：' + '；'.join(errors))
    if unknown: parts.append('无法完成校验：' + '；'.join(dict.fromkeys(unknown)))
    report.add(RULE, '不通过' if errors or unknown else '通过', '。'.join(parts))
