"""Focused, portable admission regressions; no database or submitted execution."""
import copy
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock,patch
import zipfile
import zlib

PROJECT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(PROJECT/'scripts'),str(PROJECT/'runtime/dependencies/submission-check-pillow-11.3.0')]
from submission_check import checks
from submission_check.cli import archive_directory
from submission_check.intake import extract_input as prepare
from submission_check.image_validation import validate_images
from submission_check.errors import SubmissionError as BenchError
from submission_check.parameter_policy import parameters
from submission_check.parameter_rebuild import make_plan,constraint_value
from build_submission_checker import build as build_checker
from submission_check.runtime import Runtime


def doc():
    return {'values':{'width':2.0},'spec':{'width':{'type':'float','default':2.0,'min':1.0,'max':3.0}},'constraints':[]}


def png(width=2048,height=1):
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    ihdr=struct.pack('>IIBBBBB',width,height,8,2,0,0,0)
    # Oversized header is deliberate; do not allocate its pixels.
    pixels=b'\0'+b'\xff\0\0'*width if height==1 else b'\0'
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',ihdr)+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')


def fixture(root):
    root.mkdir(parents=True)
    (root/'generator.py').write_text('def construct(p):\n return p\n')
    (root/'parameters.json').write_text(json.dumps(doc()))
    (root/'mesh').mkdir();meta=json.dumps({'asset':{'version':'2.0'},'meshes':[{}]}).encode();meta+=b' '*(-len(meta)%4)
    (root/'mesh'/('asset_demo.glb')).write_bytes(b'glTF'+struct.pack('<II',2,20+len(meta))+struct.pack('<I',len(meta))+b'JSON'+meta)
    (root/'renders').mkdir()
    for name in (*checks.VIEWS,'detail_feature'):(root/'renders'/(name+'.png')).write_bytes(png())
    (root/'video').mkdir();(root/'video/turntable.mp4').write_bytes(b'fixture-video')
    return root


class PlanTests(unittest.TestCase):
    def test_exactly_four_nondefault_configs_fail_five_succeed(self):
        for capacity in (5,6):
            with self.subTest(capacity=capacity):
                d={'values':{'x':0},'spec':{'x':{'type':'int','default':0,'choices':list(range(capacity))}},'constraints':[]}
                plan=make_plan(d)
                if capacity==5:
                    self.assertTrue(plan['errors']);self.assertFalse(plan['variants'])
                else:
                    self.assertFalse(plan['errors']+plan['unknown'])
                    self.assertEqual({v['values']['x'] for v in plan['variants']},set(range(1,6)))
                    self.assertTrue(all(v['spec']['x']['default']==0 for v in plan['variants']))
    def test_nested_domain_capacity_includes_default_plus_five(self):
        definition={'type':'object','default':{'x':0,'flag':False},'properties':{
            'x':{'type':'int','min':0,'max':2},'flag':{'type':'bool'}}}
        d={'values':{'shape':definition['default']},'spec':{'shape':definition},'constraints':[]}
        plan=make_plan(d)
        self.assertFalse(plan['errors']+plan['unknown']);self.assertEqual(len(plan['variants']),5)
    def test_constraints_cannot_leave_only_four_nondefault_configs(self):
        d={'values':{'x':0},'spec':{'x':{'type':'int','default':0,'min':0,'max':5}},'constraints':['x < 5']}
        plan=make_plan(d)
        self.assertEqual(len(plan['variants']),4);self.assertTrue(plan['unknown'])
    def test_five_legal_distinct_reproducible_no_mutation(self):
        d=doc();d['constraints']=['1.2 <= width <= 1.8'];d['values']['width']=1.5;d['spec']['width']['default']=1.5
        before=copy.deepcopy(d);a=make_plan(d);b=make_plan(d)
        self.assertFalse(a['errors']+a['unknown']);self.assertEqual(a,b);self.assertEqual(d,before)
        values=[v['values']['width'] for v in a['variants']];self.assertEqual(len(set(values)),5)
        self.assertTrue(all(1.2<=v<=1.8 and v!=1.5 for v in values))
    def test_missing_or_changed_values_rejected(self):
        for values in ({},{'width':2.1}):
            d=doc();d['values']=values;p=make_plan(d)
            self.assertTrue(p['errors']);self.assertFalse(p['variants'])
    def test_role_not_required_default_type_and_constraints_required(self):
        self.assertEqual(len(make_plan(doc())['variants']),5)
        for key in ['default','type']:
            d=doc();del d['spec']['width'][key];self.assertTrue(make_plan(d)['errors'])
        d=doc();del d['constraints'];self.assertTrue(make_plan(d)['errors'])
    def test_unsupported_constraints_never_certified(self):
        for expression in ['width should be wide','width.__class__','__import__("os")','0 < width, width < 3']:
            d=doc();d['constraints']=[expression];p=make_plan(d);self.assertTrue(p['unknown']);self.assertFalse(p['variants'])
    def test_provably_inadequate_domain_fails(self):
        d=doc();d['spec']['width'].update(type='int',default=2,min=1,max=3);d['values']['width']=2;p=make_plan(d)
        self.assertLess(len(p['variants']),5);self.assertTrue(p['errors'])
    def test_nested_arrays_and_objects(self):
        for definition,value in [({'type':'array','items':{'type':'array','length':2,'items':{'type':'float','min':0,'max':1}}},[[.2,.3],[.4,.5]]),({'type':'object','properties':{'x':{'type':'float','min':0,'max':1}}},{'x':.5})]:
            definition.update(default=value);d={'spec':{'shape':definition},'values':{'shape':value},'constraints':[]};p=make_plan(d)
            self.assertFalse(p['errors']+p['unknown']);self.assertEqual(len(p['variants']),5)
    def test_even_numbers_and_step_are_respected(self):
        d=doc();d['spec']['width'].update(type='int',default=4,min=2,max=20,step=2,multipleOf=2);d['values']['width']=4
        p=make_plan(d);self.assertFalse(p['errors']+p['unknown']);self.assertTrue(all(v['values']['width']%2==0 for v in p['variants']))
    def test_false_defaults_fail(self):
        d=doc();d['constraints']=['width > 2.5'];self.assertTrue(make_plan(d)['errors'])
    def test_numeric_semantic_dedup_excludes_float_default(self):
        d=doc();d['values']['width']=1.0;d['spec']['width'].update(default=1.0,min=1,max=6,step=1)
        p=make_plan(d);self.assertFalse(p['errors']+p['unknown'])
        values=[v['values']['width'] for v in p['variants']]
        self.assertNotIn(1,values);self.assertEqual(len(set(values)),5)
    def test_material_boolean_and_fixed_parameters_sampled_without_role(self):
        d=doc();d['spec']['width']['role']='material'
        d['spec']['flag']={'type':'boolean','default':True};d['values']['flag']=True
        d['spec']['fixed']={'type':'string','default':'constant','choices':['constant']};d['values']['fixed']='constant'
        p=make_plan(d);self.assertEqual(p['sampled_parameters'],['flag','width'])
        self.assertTrue(all(v['values']['fixed']=='constant' for v in p['variants']))

    def test_export_parameters_are_fixed_and_model_domain_drives_sampling(self):
        d=doc();d['spec']['format']={'type':'string','default':'glb','choices':['glb','fbx'],
                                    'role':'export','effect_note':'Selects output format only.'}
        d['values']['format']='glb'
        plan=make_plan(d)
        self.assertFalse(plan['errors']+plan['unknown'],plan)
        self.assertEqual(plan['modeling_parameters'],['width'])
        self.assertEqual(plan['export_parameters'],['format'])
        self.assertEqual(plan['sampled_parameters'],['width'])
        self.assertEqual(len(plan['variants']),5)
        self.assertTrue(all(v['values']['format']=='glb' for v in plan['variants']))

    def test_export_only_domain_does_not_provide_geometry_variants(self):
        d={'values':{'format':'glb'},'spec':{'format':{
            'type':'string','default':'glb','choices':['glb','fbx','obj','stl','dae'],
            'role':'export','effect_note':'Selects output format only.'}},'constraints':[]}
        plan=make_plan(d)
        self.assertTrue(plan['errors'])
        self.assertFalse(plan['variants'])

    def test_export_role_requires_effect_note(self):
        d=doc();d['spec']['width']['role']='export';d['spec']['width']['effect_note']='  '
        plan=make_plan(d)
        self.assertTrue(plan['errors'])


class IntakeAndStaticTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.asset=fixture(self.root/'delivery/asset_demo')
    def static(self,bad_video=False):
        report=checks.Report()
        video={'format':{'format_name':'mp4'},'streams':[{'codec_name':'h264','width':1920,'height':1080,'duration':'12'}]}
        reply=Mock(returncode=1 if bad_video else 0,stdout=json.dumps(video).encode())
        with patch('submission_check.media_checks.shutil.which',return_value='/usr/bin/ffprobe'),patch('submission_check.media_checks.subprocess.run',return_value=reply):
            config,model=checks.run_static(self.asset,report)
        return report,model
    def test_complete_static_and_runtime_coverage_can_certify(self):
        r,_=self.static()
        for rule in ('CODE.IMPORT','MODEL.RUNTIME','BUILD.DEFAULT','BUILD.VARIANT.1','BUILD.VARIANT.2','BUILD.VARIANT.3','BUILD.VARIANT.4','BUILD.VARIANT.5','BUILD.FIVE'):
            r.add(rule,'通过','fixture executed')
        result=checks.document(r)
        self.assertTrue(result['parameter_rebuild_ready'],result['rule_coverage'])
        self.assertTrue(all(c['status']=='通过' for c in result['rule_coverage']))
    def test_missing_fifth_variant_never_certifies(self):
        r,_=self.static()
        for rule in ('CODE.IMPORT','MODEL.RUNTIME','BUILD.DEFAULT','BUILD.VARIANT.1','BUILD.VARIANT.2','BUILD.VARIANT.3','BUILD.VARIANT.4','BUILD.FIVE'):
            r.add(rule,'通过','fixture executed')
        result=checks.document(r)
        self.assertEqual(result['status'],'fail');self.assertFalse(result['parameter_rebuild_ready'])
        fifth=next(x for x in result['rule_coverage'] if x['rule_id']=='BUILD.VARIANT.5')
        self.assertEqual(fifth['execution_status'],'not_run')
    def test_directory_and_zip_envelopes(self):
        for index,prefix in enumerate(['asset_demo/','delivery/asset_demo/']):
            archive=self.root/(str(index)+'.zip')
            with zipfile.ZipFile(archive,'w') as z:
                for f in self.asset.rglob('*'):
                    if f.is_file():z.write(f,prefix+f.relative_to(self.asset).as_posix())
            out=self.root/('prepared'+str(index));r=prepare(archive,out)
            self.assertEqual(r['delivery_root'],prefix.rstrip('/') or '.')
        archive=self.root/'directory.zip';archive_directory(self.asset.parent,archive)
        out=self.root/'prepared-directory';self.assertEqual(prepare(archive,out)['delivery_root'],'asset_demo')
    def test_unknown_wrapper_is_intake_error(self):
        archive=self.root/'unsupported.zip'
        with zipfile.ZipFile(archive,'w') as z:z.writestr('unknown/generator.py','pass')
        with self.assertRaises(BenchError):prepare(archive,self.root)
    def test_numeric_exponent_overflow_is_parse_failure(self):
        (self.asset/'parameters.json').write_text('{"values":{"x":1e999}}')
        r,_=self.static()
        self.assertTrue(any(checks.rule_id(i['rule'])=='PARAM.PARSE' and i['status']=='不通过' for i in r.items))
    def test_empty_primary_is_not_replaced(self):
        main=self.asset/'mesh/asset_demo.glb';(main.parent/'extra.glb').write_bytes(main.read_bytes());main.write_bytes(b'')
        r,selected=self.static();self.assertEqual(selected,main);self.assertEqual(r.result(),'不通过')
    def test_deep_json_does_not_mask_bad_video(self):
        (self.asset/'parameters.json').write_text('['*2000+'0'+']'*2000)
        r,_=self.static(True);self.assertEqual(r.result(),'不通过')
        self.assertTrue(any('视频' in i['rule'] and i['status']=='不通过' for i in r.items))
        self.assertTrue(any('参数' in i['rule'] and i['status']=='不通过' for i in r.items))
    def test_oversized_png_does_not_mask_bad_video(self):
        (self.asset/'renders/front.png').write_bytes(png(20000,20000))
        r,_=self.static(True);self.assertEqual(r.result(),'不通过')
        self.assertTrue(any('视频' in i['rule'] and i['status']=='不通过' for i in r.items))
    def test_uppercase_corrupt_png_rejected_with_path(self):
        (self.asset/'renders/detail_extra.PNG').write_bytes(png()[:40])
        r,_=self.static();self.assertEqual(r.result(),'不通过')
        self.assertTrue(any(i.get('asset_path')=='renders/detail_extra.PNG' and i['status']=='不通过' for i in checks.document(r)['checks']))
    def test_static_coverage_cannot_claim_import_or_model_runtime(self):
        r,_=self.static();d=checks.document(r)
        self.assertEqual(d['status'],'fail');self.assertFalse(d['continues'])
        self.assertFalse(d['parameter_rebuild_ready'])
        for group in ('CODE','MODEL'):
            self.assertEqual(next(c for c in d['coverage'] if c['rule_id']==group)['status'],'不通过')
        for rule in ('CODE.IMPORT','MODEL.RUNTIME','BUILD.DEFAULT'):
            self.assertEqual(next(c for c in d['rule_coverage'] if c['rule_id']==rule)['status'],'不通过')
            self.assertEqual(next(c for c in d['rule_coverage'] if c['rule_id']==rule)['execution_status'],'not_run')
        self.assertEqual(len([c for c in d['rule_coverage'] if c['rule_id']=='MEDIA.PNG']),9)

    def test_report_does_not_require_requirement_file(self):
        with patch.object(checks,'REQUIREMENT',self.root/'requirement-unavailable.md'):
            result=checks.document(checks.Report())
        self.assertIsNone(result['spec_sha256'])

    def test_release_package_uses_param3dbench_name_and_omits_requirement(self):
        archive=build_checker(self.root/'release')
        with zipfile.ZipFile(archive) as bundle:
            names=bundle.namelist()
            self.assertNotIn('requirement-unified.md',names)
            self.assertTrue(all(not name.endswith('/requirement-unified.md') for name in names))
            readme=bundle.read('README.md').decode('utf-8')
            manifest=json.loads(bundle.read('SOURCE-MANIFEST.json'))
        self.assertIn('# Param3DBench 程序化检查器',readme)
        self.assertIn('name',manifest)
        self.assertEqual(manifest['name'],'Param3DBench 程序化检查器')
        self.assertEqual(manifest['release'],'20261204-v11')
        self.assertEqual(manifest['policy'],'submission-admission-v9')
        self.assertNotIn('requirement_sha256',manifest)
        self.assertFalse(any('requirement-unified.md' in name for name in manifest['files']))
    def test_extra_images_are_capacity_error(self):
        for i in range(16):(self.asset/'renders'/('detail_extra'+str(i)+'.png')).write_bytes(png())
        archive=self.root/'capacity.zip';archive_directory(self.asset,archive)
        with self.assertRaises(BenchError) as caught:prepare(archive,self.root)
        self.assertEqual(caught.exception.code,'submitted_image_capacity')
    def test_image_byte_capacity_codes(self):
        for sizes in [[51*1024**2]+[1]*8,[40*1024**2]*9]:
            infos=[]
            for name,size in zip((*checks.VIEWS,'detail_feature'),sizes):
                info=zipfile.ZipInfo('renders/'+name+'.png');info.file_size=size;infos.append(info)
            archive=Mock();archive.infolist.return_value=infos
            with self.assertRaises(BenchError) as caught:validate_images(archive,Path('.'))
            self.assertEqual(caught.exception.code,'submitted_image_capacity');archive.read.assert_not_called()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.asset=self.root/'asset_demo';self.asset.mkdir()
        self.runtime=Runtime(PROJECT,self.root/'runtime');self.calls=[];self.report=checks.Report()
        self.runtime.probe=Mock(side_effect=lambda label,*args: {'same':True} if label=='generator-import' else self.snap('delivered'))
        self.runtime.generate=Mock(side_effect=self.generate)
        self.runtime.output_mesh=Mock(side_effect=lambda label,*args:self.snap(label))
    def snap(self,label):return {'mesh':[['mesh',8,12,label,'uv']]}
    def generate(self,label,asset,mode,config,report):
        self.calls.append(label);out=self.root/label;out.mkdir();(out/('generated-'+label)).mkdir();(out/'runtime-started').touch();(out/'parameters.json').write_text(json.dumps(config,ensure_ascii=False),encoding='utf-8');return 0,out
    def check(self):self.runtime.check(self.asset,doc(),self.asset/'main.glb',self.report)
    def test_default_plus_exactly_five_legal_builds(self):
        self.check();self.assertEqual(self.report.result(),'通过');self.assertEqual(len(self.calls),6)
        self.assertEqual(len([i for i in self.report.items if i['rule']=='BUILD.FIVE' and i['status']=='通过']),1)
        self.assertEqual(self.calls,['default-geometry']+['variant-'+str(i) for i in range(1,6)])
    def test_fifth_variant_failure_fails_aggregate_without_resampling(self):
        original=self.generate
        self.runtime.generate.side_effect=lambda label,*args:(1,self.root) if label=='variant-5' else original(label,*args)
        self.check()
        rows={row['rule']:row for row in self.report.items}
        self.assertEqual(rows['BUILD.VARIANT.5']['status'],'不通过')
        self.assertEqual(rows['BUILD.FIVE']['status'],'不通过')
        self.assertEqual(self.runtime.generate.call_count,6)
    def test_incomplete_or_different_values_stop_before_execution(self):
        for values in ({},{'width':2.1}):
            d=doc();d['values']=values;self.runtime.check(self.asset,d,self.asset/'main.glb',self.report)
            self.assertEqual(self.report.result(),'不通过');self.assertFalse(self.calls)
    def test_import_exception_does_not_suppress_cli(self):
        self.runtime.probe.side_effect=lambda label,*args: {'submission_error':'RuntimeError: broken'} if label=='generator-import' else self.snap('delivered')
        self.check();self.assertEqual(self.report.result(),'不通过');self.assertIn('default-geometry',self.calls)
    def test_import_probe_failure_does_not_suppress_cli(self):
        def probe(label,*args):
            if label=='generator-import':raise ValueError('probe failure')
            return self.snap('delivered')
        self.runtime.probe.side_effect=probe;self.check();self.assertEqual(self.report.result(),'不通过');self.assertIn('default-geometry',self.calls)
    def test_malformed_import_probe_still_runs_cli(self):
        self.runtime.probe.side_effect=lambda label,*args: [] if label=='generator-import' else self.snap('delivered')
        self.check();self.assertEqual(self.report.result(),'不通过');self.assertIn('default-geometry',self.calls)
    def test_printing_memory_error_does_not_hide_runtime_error(self):
        out=self.root/'failed';out.mkdir();(self.root/'command.log').write_text('MemoryError printed before an actual RuntimeError')
        (out/'generator-error.json').write_text(json.dumps({'type':'RuntimeError','message':'MemoryError text'}))
        self.runtime.generate.side_effect=lambda *args:(1,out)
        self.check();self.assertEqual(self.report.result(),'不通过')
    def test_actual_memory_error_fails_with_resource_reason(self):
        out=self.root/'failed';out.mkdir();(out/'generator-error.json').write_text(json.dumps({'type':'MemoryError','message':''}))
        self.runtime.generate.side_effect=lambda *args:(1,out)
        self.check();self.assertEqual(self.report.result(),'不通过')
    def test_resource_errnos_fail(self):
        for code in (12,24,23,28,27,122,11):
            out=self.root/('failed-'+str(code));out.mkdir()
            (out/'generator-error.json').write_text(json.dumps({'type':'OSError','errno':code}))
            self.runtime.generate.side_effect=lambda *args:(1,out)
            r=checks.Report();self.runtime.check(self.asset,doc(),self.asset/'main.glb',r)
            self.assertEqual(r.result(),'不通过',r.items)
    def test_wrong_output_fails(self):
        def wrong(label,*args):
            out=self.root/label;out.mkdir();(out/'wrong').mkdir();return 0,out
        self.runtime.generate.side_effect=wrong;self.check();self.assertEqual(self.report.result(),'不通过');self.runtime.output_mesh.assert_not_called()
    def test_valid_default_with_outside_file_stops_before_mesh_probe(self):
        original=self.generate
        def outside(*args):
            status,out=original(*args);(out/'stray.txt').write_text('outside')
            return status,out
        self.runtime.generate.side_effect=outside;self.check()
        self.assertEqual(self.report.result(),'不通过')
        self.assertEqual(self.calls,['default-geometry']);self.runtime.output_mesh.assert_not_called()
        self.assertTrue(any('/output/stray.txt' in row['detail'] for row in self.report.items))
    def test_only_one_variant_with_outside_symlink_fails_aggregate(self):
        original=self.generate
        def linked(label,*args):
            status,out=original(label,*args)
            if label=='variant-2':(out/'dangling').symlink_to(out/'missing')
            return status,out
        self.runtime.generate.side_effect=linked;self.check()
        self.assertEqual(len(self.calls),6)
        rows={row['rule']:row for row in self.report.items}
        self.assertEqual(rows['BUILD.DEFAULT']['status'],'通过')
        self.assertEqual(rows['BUILD.VARIANT.2']['status'],'不通过')
        self.assertEqual(rows['BUILD.FIVE']['status'],'不通过')
    def test_same_geometry_is_not_failure_or_proof_of_effect(self):
        self.runtime.output_mesh.return_value=self.snap('unchanged');self.runtime.output_mesh.side_effect=None;self.check();self.assertEqual(self.report.result(),'通过')
    def test_valid_variant_crash_fails_without_resampling(self):
        original=self.generate
        self.runtime.generate.side_effect=lambda label,*args: (1,self.root) if label=='variant-1' else original(label,*args)
        self.check();self.assertEqual(self.report.result(),'不通过');self.assertEqual(self.runtime.generate.call_count,6)
    def test_geometry_only_no_fixed_build_function(self):
        self.check();self.assertTrue(all(call.args[2]=='geometry' for call in self.runtime.generate.call_args_list))
    def test_parameter_and_output_paths_are_per_run(self):
        from submission_check.local_runtime import LocalRuntime
        (self.asset/'generator.py').write_text('pass',encoding='utf-8')
        runtime=LocalRuntime(PROJECT,self.root/'capture',blender=sys.executable)
        with patch.object(runtime,'invoke',return_value=0) as invoke:
            runtime.generate('variant-2',self.asset,'geometry',doc(),checks.Report())
        argv=invoke.call_args.args[2]
        params=Path(argv[argv.index('--params')+1]);output=Path(argv[argv.index('--output')+1])
        self.assertEqual(json.loads(params.read_text()),doc())
        self.assertFalse(params.is_relative_to(invoke.call_args.args[1]))
        self.assertEqual(output.name,'generated-variant-2')


class BuildPrimaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.out=self.root/'output';self.out.mkdir()
        self.runtime=Runtime(PROJECT,self.root/'runtime');self.runtime.asset_stem='asset_demo'
        self.runtime.probe=Mock(return_value={'mesh':[['mesh',8,12,'hash','uv']]})
    def file(self,name,raw=b'blend fixture'):
        p=self.out/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);return p
    def selected(self):
        self.runtime.output_mesh('build-probe',self.out,checks.Report())
        return self.runtime.probe.call_args.args[2]
    def test_canonical_nested_primary_wins_over_root_and_other_names(self):
        for name in ('asset_demo.blend','source/blender/asset_demo.blend','extra/asset_demo.blend','extra/other.blend'):self.file(name)
        self.assertEqual(self.selected(),'source/blender/asset_demo.blend')
        self.runtime.probe.assert_called_once()
    def test_root_primary_wins_when_nested_absent(self):
        self.file('asset_demo.blend');self.file('extra/asset_demo.blend')
        self.assertEqual(self.selected(),'asset_demo.blend')
    def test_empty_or_non_file_nested_primary_does_not_fall_back(self):
        self.file('asset_demo.blend');primary=self.file('source/blender/asset_demo.blend',b'')
        with self.assertRaisesRegex(ValueError,'主blend为空'):self.selected()
        primary.unlink();primary.mkdir()
        with self.assertRaisesRegex(ValueError,'不是普通文件'):self.selected()
        self.runtime.probe.assert_not_called()
    def test_corrupt_primary_does_not_retry_another_file(self):
        self.file('asset_demo.blend');self.file('source/blender/asset_demo.blend',b'corrupt')
        self.runtime.probe.side_effect=ValueError('Blender could not open selected file')
        with self.assertRaisesRegex(ValueError,'could not open'):self.selected()
        self.runtime.probe.assert_called_once()
        self.assertEqual(self.runtime.probe.call_args.args[2],'source/blender/asset_demo.blend')
    def test_empty_geometry_is_not_replaced_by_additional_file(self):
        self.file('asset_demo.blend');self.file('source/blender/asset_demo.blend')
        self.runtime.probe.return_value={'mesh':[]}
        self.assertEqual(self.runtime.output_mesh('probe',self.out,checks.Report()),{'mesh':[]})
        self.runtime.probe.assert_called_once()
    def test_legacy_unique_named_and_single_fallback_are_preserved(self):
        only=self.file('elsewhere/custom.blend');self.assertEqual(self.selected(),'elsewhere/custom.blend')
        self.file('other/asset_demo.blend');self.assertEqual(self.selected(),'other/asset_demo.blend')
        self.file('elsewhere/asset_demo.blend')
        with self.assertRaisesRegex(ValueError,'多个blend'):self.selected()
    def test_links_are_still_rejected_even_with_valid_primary(self):
        self.file('source/blender/asset_demo.blend');(self.out/'extra.blend').symlink_to('/missing')
        with self.assertRaisesRegex(ValueError,'链接'):self.selected()
        self.runtime.probe.assert_not_called()


if __name__=='__main__':unittest.main(verbosity=2)
