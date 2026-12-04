"""Binary admission report and strict JSON parsing; no legacy audit entrypoint."""
import json
import math

PASS, FAIL = "通过", "不通过"

class Report:
    def __init__(self):
        self.items = []
    def add(self, rule, status, detail, **metadata):
        self.items.append(dict(rule=rule, status=PASS if status == PASS else FAIL,
                               detail=str(detail), **metadata))
    def check(self, rule, problems, success):
        self.add(rule, FAIL if problems else PASS, '；'.join(map(str, problems)) if problems else success)
    def missing(self, rule, detail):
        self.add(rule, FAIL, detail, execution_status='incomplete', reason_code='check_incomplete')
    def result(self):
        states = [r['status'] for r in self.items]
        return PASS if states and all(s == PASS for s in states) else FAIL

def read_json(path):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out: raise ValueError(f'重复 JSON 键 {k}')
            out[k]=v
        return out
    def invalid(value): raise ValueError('无效 JSON 数值 '+value)
    def finite_float(value):
        result=float(value)
        if not math.isfinite(result):invalid(value)
        return result
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=pairs, parse_constant=invalid, parse_float=finite_float)
