"""Strict parameter contract regressions, including unsupported and nested inputs."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).parent))
from submission_check.report import Report
from submission_check.parameter_policy import parameters,equal,semantic_key
from submission_check.parameter_rebuild import make_plan

class ParameterPolicyTests(unittest.TestCase):
    def test_non_hex_color_strings_fail_in_defaults_and_choices(self):
        for color in ('red', 'rgb(1,0,0)', '#12', '#12345', '#gggggg', ' #123', '#123456789'):
            with self.subTest(color=color):
                self.check(color, {'type':'color','choices':[color]}, '不通过')
                self.check('#123', {'type':'color','choices':['#123',color]}, '不通过')
        for color in ('#abc','#ABCD','#aB01fF','#AB01ff80'):
            self.check(color, {'type':'color','choices':[color]})
    def test_vector_outer_bounds_and_real_plan(self):
        for kind, value in [('vector',[0,1]),('vector2',[0,1]),('vector3',[0,1,.5]),('vector4',[0,1,.5,.2])]:
            definition={'type':kind,'default':value,'min':0,'max':1}
            self.check(value,definition)
            plan=make_plan({'values':{'x':value},'spec':{'x':definition},'constraints':[]})
            self.assertFalse(plan['errors']+plan['unknown'],plan)
            self.assertEqual(len(plan['variants']),5)
            self.assertTrue(all(0<=x<=1 for v in plan['variants'] for x in v['values']['x']))
            self.check([2]*len(value),dict(definition,default=[2]*len(value)),'不通过')
    def test_vector_bounds_intersect_items_and_item_range(self):
        for extra in ({'items':'float'}, {'items':'float','item_range':[-10,10]}, {'items':{'type':'float','min':-10,'max':10}}):
            self.check([.2,.8], {'type':'vector2','min':0,'max':1,**extra})
            self.check([.2,2], {'type':'vector2','min':0,'max':1,**extra},'不通过')
        self.check([.2,.8],{'type':'vector2','min':0,'max':1,'items':{'type':'float','min':.3,'max':.7}},'不通过')
        self.check([.2,.8],{'type':'vector2','min':0,'max':1,'items':'float','item_range':[2,3]},'不通过')
        self.check([.2,.8],{'type':'vector2','min':0,'max':1,'items':{'type':'float','min':'bad','max':1}},'不通过')
    def test_nested_vector_and_color_constraints(self):
        self.check([[0,.5,1]],{'type':'array','items':{'type':'vector3','min':0,'max':1}})
        self.check([[0,2,1]],{'type':'array','items':{'type':'vector3','min':0,'max':1}},'不通过')
        self.check({'shade':'red'},{'type':'object','properties':{'shade':{'type':'color','choices':['red']}}},'不通过')
        self.check([.1,.2,.3],{'type':'rgb','items':{'type':'float'}})
        self.check([.1,2,.3],{'type':'rgb','items':{'type':'float'}},'不通过')
    def check(self,value,definition,expected='通过',**extra):
        definition=copy.deepcopy(definition);definition.setdefault('default',copy.deepcopy(value))
        doc=dict(values={'x':value},spec={'x':definition},constraints=[],**extra)
        before=copy.deepcopy(doc);r=Report();parameters(doc,r)
        self.assertEqual(r.result(),expected,r.items);self.assertEqual(doc,before)
        return r
    def test_documentation_optional_and_non_export_roles_are_modeling_parameters(self):
        for extra in ({},{'role':'geometry'},{'role':'material'},{'notes':'metadata'}):
            self.check(2,{'type':'int','min':1,'max':9,**extra})

    def test_export_parameters_require_effect_note_and_are_not_sampled(self):
        d={'values':{'width':2.0,'format':'glb'},'spec':{
            'width':{'type':'float','default':2.0,'min':1.0,'max':3.0},
            'format':{'type':'string','default':'glb','choices':['glb','fbx'],'role':'export',
                      'effect_note':'Selects which interchange format is written; does not alter geometry.'}},
            'constraints':[]}
        plan=make_plan(d)
        self.assertFalse(plan['errors']+plan['unknown'],plan)
        self.assertEqual(plan['modeling_parameters'],['width'])
        self.assertEqual(plan['export_parameters'],['format'])
        self.assertEqual(plan['sampled_parameters'],['width'])
        self.assertEqual(len(plan['variants']),5)
        self.assertTrue(all(v['values']['format']=='glb' for v in plan['variants']))
        self.assertEqual({v['values']['width'] for v in plan['variants']},
                         {v['values']['width'] for v in make_plan({**d,'spec':{'width':d['spec']['width']},'values':{'width':2.0}})['variants']})

    def test_export_cardinality_does_not_satisfy_modeling_variants(self):
        d={'values':{'fixed':2,'format':'glb'},'spec':{
            'fixed':{'type':'int','default':2,'min':2,'max':2},
            'format':{'type':'string','default':'glb','choices':['glb','fbx','obj','stl','dae'],
                      'role':'export','effect_note':'Chooses the output file format.'}},'constraints':[]}
        plan=make_plan(d)
        self.assertTrue(plan['errors'])
        self.assertFalse(plan['variants'])

    def test_export_metadata_must_be_consistent(self):
        for extra in ({'role':'export'}, {'role':'export','effect_note':'   '}):
            self.check(2,{'type':'int','min':1,'max':9,**extra},'不通过')
    def test_modeling_effect_note_is_optional_metadata(self):
        for extra in ({'effect_note':'Changes width.'},{'role':'geometry','effect_note':'Changes width.'}):
            self.check(2,{'type':'int','min':1,'max':9,**extra})
            doc={'values':{'x':2},'spec':{'x':{'type':'int','default':2,'min':1,'max':9,**extra}},'constraints':[]}
            plan=make_plan(doc)
            self.assertFalse(plan['errors']+plan['unknown'])
            self.assertEqual(plan['sampled_parameters'],['x'])
            self.assertEqual(len(plan['variants']),5)

    def test_provenance_is_optional_metadata_and_preserved_in_variants(self):
        original={'values':{'x':2},'spec':{'x':{'type':'int','default':2,'min':1,'max':9}},'constraints':[]}
        baseline=make_plan(original)
        for provenance in ('Estimated from reference proportions', {'source':'reference','note':'estimate'}):
            doc=copy.deepcopy(original);doc['spec']['x']['provenance']=provenance
            before=copy.deepcopy(doc)
            r=Report();parameters(doc,r);self.assertEqual(r.result(),'通过',r.items)
            plan=make_plan(doc)
            self.assertFalse(plan['errors']+plan['unknown'],plan)
            self.assertEqual(len(plan['variants']),5)
            self.assertEqual([v['values'] for v in plan['variants']], [v['values'] for v in baseline['variants']])
            for variant in plan['variants']:
                self.assertEqual(variant['spec'],doc['spec'])
            self.assertEqual(doc,before)
            doc['spec']=[dict(doc['spec']['x'],name='x')]
            r=Report();parameters(doc,r);self.assertEqual(r.result(),'通过',r.items)

    def test_provenance_in_nested_definitions_does_not_bypass_validation(self):
        child={'type':'int','min':1,'max':9,'provenance':'Estimated from reference'}
        self.check([2],{'type':'array','items':child,'provenance':'Array source'})
        self.check({'width':2},{'type':'object','properties':{'width':child}})
        self.check(10,child,'不通过')
        self.check(2,dict(child,unsupported_constraint=True),'不通过')
        self.check(2,dict(child,pattern='.*'),'不通过')
        doc={'values':{'x':2},'spec':{'x':dict(child,default=2)},'constraints':['x < 0']}
        plan=make_plan(doc);self.assertTrue(plan['errors'])

    def test_default_and_values_must_match_recursively(self):
        self.check(2,{'type':'int','min':1,'max':9,'default':3},'不通过')
        self.check([True],{'type':'array','items':{'type':'bool'},'default':[1]},'不通过')
    def test_all_required_document_fields(self):
        for key in ('values','spec','constraints'):
            d={'values':{'x':1},'spec':{'x':{'type':'int','default':1,'min':1,'max':9}},'constraints':[]};del d[key]
            r=Report();parameters(d,r);self.assertEqual(r.result(),'不通过')
        for key in ('type','default'):
            d={'values':{'x':1},'spec':{'x':{'type':'int','default':1,'min':1,'max':9}},'constraints':[]};del d['spec']['x'][key]
            r=Report();parameters(d,r);self.assertEqual(r.result(),'不通过')
    def test_partial_values_not_filled(self):
        d={'values':{'x':1},'spec':{'x':{'type':'int','default':1,'min':1,'max':9},'y':{'type':'bool','default':True}},'constraints':[]}
        before=copy.deepcopy(d);r=Report();parameters(d,r);self.assertEqual(r.result(),'不通过');self.assertEqual(d,before)
    def test_integer_needs_no_step_but_actual_integer_required(self):
        self.check(2,{'type':'integer','min':1,'max':9})
        for value in (2.0,2.5,True):self.check(value,{'type':'integer','min':1,'max':9},'不通过')
    def test_float_semantic_equality_and_boolean_distinction(self):
        self.assertEqual(semantic_key({'x':[1.0]}),semantic_key({'x':[1]}))
        self.assertNotEqual(semantic_key([True]),semantic_key([1]))
        self.check(1,{'type':'float','default':1.0,'min':0,'max':2})
    def test_boolean_domain_is_implicit(self):
        self.check(True,{'type':'boolean'})
        self.check(1,{'type':'boolean'},'不通过')
    def test_numeric_domain_required(self):
        self.check(1,{'type':'float'},'不通过')
        self.check(1,{'type':'float','min':0},'不通过')
        self.check(1,{'type':'float','choices':[1,2]})
    def test_all_choices_checked_and_intersect_constraints(self):
        for opts in ([1,'bad'],[1,20],[1,True],[1,1.0],[]):
            self.check(1,{'type':'float','min':0,'max':9,'choices':opts},'不通过')
        self.check(2,{'type':'int','choices':[2,3],'multipleOf':2},'不通过')
    def test_invalid_declarations_fail(self):
        for meta in ({'min':3,'max':1},{'min':'a','max':2},{'step':0},{'step':None},{'multipleOf':-1}):
            self.check(1,{'type':'float','min':0,'max':2,**meta},'不通过')
        self.check(1,{'type':'int','min':0,'max':3,'step':.5},'不通过')
    def test_string_enum_and_color(self):
        self.check('red',{'type':'enum','choices':['red','blue']})
        self.check('fixed',{'type':'string','choices':['fixed']})
        self.check('free',{'type':'string'},'不通过')
        self.check('#ffaa00',{'type':'color','choices':['#ffaa00','#000000']})
        self.check([.1,.2,1],{'type':'rgb'})
        self.check([255,20,0],{'type':'rgb','items':'float','item_range':[0,255]})
        self.check([255,20,0],{'type':'rgb'},'不通过')
        self.check([0,0,0,1],{'type':'rgb'},'不通过')
    def test_nested_arrays_and_count_shorthand(self):
        d={'type':'array','length':2,'items':{'type':'float','count':2,'min':0,'max':1}}
        self.check([[.1,.2],[.3,.4]],d)
        for value in ([[1]],[[.1,.2],[.3,2]],[[True,0],[0,0]]):self.check(value,d,'不通过')
        self.check([],{'type':'array','items':{'type':'float','min':0,'max':1}})
        self.check([1],{'type':'array'},'不通过')
    def test_object_fields_complete_and_recursive(self):
        d={'type':'object','properties':{'count':{'type':'int','min':1,'max':9}}}
        self.check({'count':2},d)
        for val in ({},{'count':2,'extra':1},{'count':99}):self.check(val,d,'不通过')
    def test_unknown_constraints_are_not_ignored(self):
        self.check(1,{'type':'float','min':0,'max':2,'futureConstraint':3},'不通过')
        self.check('a',{'type':'string','choices':['a'],'pattern':'(a+)+$'},'不通过')
    def test_constraints_applied_and_short_circuit_does_not_hide_unknown(self):
        d={'values':{'x':1},'spec':{'x':{'type':'int','default':1,'min':1,'max':9}},'constraints':['x>2']}
        r=Report();parameters(d,r);self.assertEqual(r.result(),'不通过')
        d['constraints']=['True or missing > 2'];self.assertTrue(make_plan(d)['unknown'])
    def test_nonfinite_and_duplicate_spec_rejected(self):
        for value in (float('inf'),float('nan')):
            r=Report();parameters({'values':{'x':value}},r);self.assertEqual(r.result(),'不通过')
        d={'values':{'x':1},'spec':[{'name':'x'},{'name':'x'}],'constraints':[]}
        r=Report();parameters(d,r);self.assertEqual(r.result(),'不通过')

if __name__=='__main__':unittest.main(verbosity=2)
