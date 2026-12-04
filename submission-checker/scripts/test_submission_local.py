"""Native runner contract tests; no platform, namespaces or real Blender required."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from submission_check.cli import main,archive_directory
from submission_check.intake import extract_input
from submission_check.errors import SubmissionError
from submission_check.local_runtime import LocalRuntime
from submission_check.preflight import main as preflight
from test_submission_release import fixture,doc
from submission_check.report import Report

class LocalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='self check 中文 ');self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.asset=fixture(self.root/'asset_demo')

    def zip(self,prefix):
        path=self.root/'submission.zip'
        with zipfile.ZipFile(path,'w') as z:
            for p in self.asset.rglob('*'):
                if p.is_file():z.write(p,prefix+p.relative_to(self.asset).as_posix())
        return path

    def test_flat_zip_fails_before_extraction_or_runtime(self):
        for i,prefix in enumerate(('', 'delivery/')):
            archive=self.zip(prefix);out=self.root/('report'+str(i))
            with patch('submission_check.local_runtime.LocalRuntime.check') as runtime,contextlib.redirect_stdout(io.StringIO()):
                result=main([str(archive),'--out',str(out),'--blender',sys.executable])
            self.assertEqual(result,1)
            result=json.loads((out/'report.json').read_text(encoding='utf-8'))
            self.assertEqual(result['reason_code'],'unsupported_submission_layout')
            self.assertFalse((out/'work/input').exists());runtime.assert_not_called()

    def test_wrapped_assets_preserve_name_in_both_supported_layouts(self):
        for i,prefix in enumerate(('asset_demo/','delivery/asset_demo/')):
            result=extract_input(self.zip(prefix),self.root/('extract'+str(i)))
            self.assertEqual(Path(result['delivery_root']).name,'asset_demo')

    def test_wrapped_plus_flat_is_rejected(self):
        archive=self.zip('asset_demo/')
        with zipfile.ZipFile(archive,'a') as z:z.writestr('generator.py','pass')
        with self.assertRaises(SubmissionError):extract_input(archive,self.root/'extract')

    def test_native_argv_external_params_and_fresh_input_for_each_build(self):
        runtime=LocalRuntime(ROOT,self.root/'runtime',blender=sys.executable)
        invocations=[]
        def invoke(job,source,argv,**kwargs):
            invocations.append((job,source,argv))
            self.assertEqual((source/'generator.py').read_bytes(),(self.asset/'generator.py').read_bytes())
            self.assertEqual(argv[:2],['--python',str(source/'generator.py')])
            self.assertEqual(argv[2],'--')
            params=Path(argv[argv.index('--params')+1]);target=Path(argv[argv.index('--output')+1])
            self.assertFalse(params.is_relative_to(source))
            self.assertEqual(json.loads(params.read_text(encoding='utf-8'))['values'],doc()['values'])
            target.mkdir();(target/'asset_demo.blend').write_bytes(b'fixture')
            (source/'generator.py').write_text('mutated copy',encoding='utf-8')
            return 0
        original=(self.asset/'generator.py').read_bytes()
        with patch.object(runtime,'invoke',side_effect=invoke):
            runtime.generate('default',self.asset,'geometry',doc(),Report())
            runtime.generate('variant',self.asset,'geometry',doc(),Report())
        self.assertNotEqual(invocations[0][1],invocations[1][1])
        self.assertEqual((self.asset/'generator.py').read_bytes(),original)

    def test_command_is_native_and_timeout_is_bounded(self):
        runtime=LocalRuntime(ROOT,self.root/'runtime',blender=sys.executable)
        job,source,out=runtime.job('test',self.asset)
        child=Mock();child.wait.return_value=0
        with patch('submission_check.local_runtime.subprocess.Popen',return_value=child) as popen:
            self.assertEqual(runtime.invoke(job,source,['--version']),0)
        argv=popen.call_args.args[0]
        self.assertEqual(argv[0],str(Path(sys.executable).resolve()))
        self.assertNotIn('unshare',argv);self.assertFalse(any('sandbox.py' in a for a in argv))
        self.assertEqual(popen.call_args.kwargs['cwd'],source)
        self.assertLessEqual(child.wait.call_args.kwargs['timeout'],7200)

    def test_preflight_does_not_require_linux_or_namespace_commands(self):
        def which(name):return None if name in ('unshare','mount') else sys.executable
        with patch('submission_check.preflight.shutil.which',side_effect=which),patch('submission_check.preflight.importlib.util.find_spec',return_value=object()),patch('submission_check.preflight.subprocess.run',return_value=Mock(returncode=0,stdout=b'Blender 5.2.5\n')),contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(preflight(['--blender',sys.executable]),0)
        checks=json.loads(output.getvalue())['checks']
        self.assertNotIn('linux_x86_64',checks);self.assertNotIn('namespace_creation',checks)

    def test_local_import_graph_has_no_linux_or_platform_dependencies(self):
        code="""import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname in ('imghdr','resource','submission_check.platform_runtime','submission_check.output_boundary') or fullname.startswith(('full_evaluation','html_bench')):
   raise AssertionError('Unexpected local dependency: '+fullname)
sys.meta_path.insert(0,Block())
from submission_check import cli,local_runtime,preflight
"""
        process=subprocess.run([sys.executable,'-c',code],env={**os.environ,'PYTHONPATH':str(ROOT/'scripts')},capture_output=True,text=True)
        self.assertEqual(process.returncode,0,process.stderr)

    def run_command_mutation(self,mutate):
        runtime=LocalRuntime(ROOT,self.root/('runtime-'+str(len(list(self.root.glob('runtime-*'))))),blender=sys.executable)
        job,source,out=runtime.job('test',self.asset)
        params=json.dumps(doc(),ensure_ascii=False);(out/'parameters.json').write_text(params,encoding='utf-8')
        target=out/'generated-test';target.mkdir();(target/'asset_demo.blend').write_bytes(b'fixture')
        child=Mock()
        def wait(**kwargs):mutate(job,source,out);return 0
        child.wait.side_effect=wait
        with patch('submission_check.local_runtime.subprocess.Popen',return_value=child):
            runtime.invoke(job,source,[],output_contract={'directory':'generated-test','files':{'runtime-started':'','parameters.json':params}})
        return job

    def test_job_root_tmp_cache_and_input_residuals_fail(self):
        from submission_check.errors import OutputBoundaryError
        for name in ['stray.txt','tmp/stray.txt','cache/stray.txt','home/stray.txt','empty-config/stray.txt','input/stray.txt']:
            with self.subTest(name=name),self.assertRaises(OutputBoundaryError):
                self.run_command_mutation(lambda job,source,out:(job/name).write_text('outside',encoding='utf-8'))
        with self.assertRaises(OutputBoundaryError):
            self.run_command_mutation(lambda job,source,out:(job/'tmp/empty').mkdir())

    def test_same_size_input_edit_with_restored_mtime_fails(self):
        from submission_check.errors import OutputBoundaryError
        def mutate(job,source,out):
            p=source/'generator.py';info=p.stat();p.write_bytes(b'x'*info.st_size)
            os.utime(p,ns=(info.st_atime_ns,info.st_mtime_ns))
        with self.assertRaises(OutputBoundaryError):self.run_command_mutation(mutate)

    def test_input_deletion_and_rename_fail(self):
        from submission_check.errors import OutputBoundaryError
        for mutate in [lambda j,s,o:(s/'generator.py').unlink(),lambda j,s,o:(s/'generator.py').rename(s/'renamed.py')]:
            with self.assertRaises(OutputBoundaryError):self.run_command_mutation(mutate)

    def test_checker_markers_and_parameters_are_mandatory_and_unchanged(self):
        from submission_check.errors import OutputBoundaryError
        for name in ['runtime-started','parameters.json']:
            for operation in ['delete','modify']:
                def mutate(job,source,out):
                    if operation=='delete':(out/name).unlink()
                    else:(out/name).write_text('changed',encoding='utf-8')
                with self.subTest(name=name,operation=operation),self.assertRaises(OutputBoundaryError):self.run_command_mutation(mutate)

    def test_job_links_are_rejected_without_following(self):
        from submission_check.errors import OutputBoundaryError
        def mutate(job,source,out):
            try:(job/'tmp/dangling').symlink_to(job/'missing')
            except OSError as exc:self.skipTest('symlink creation unavailable: '+str(exc))
        with self.assertRaises(OutputBoundaryError):self.run_command_mutation(mutate)

    def test_cleaned_temporary_file_and_designated_output_pass(self):
        def mutate(job,source,out):
            temp=job/'tmp/temporary';temp.write_text('temporary',encoding='utf-8');temp.unlink()
            (out/'generated-test/new.txt').write_text('output',encoding='utf-8')
        job=self.run_command_mutation(mutate)
        evidence=json.loads((job.parent/(job.name+'-output-boundary.json')).read_text(encoding='utf-8'))
        self.assertEqual(evidence['status'],'pass');self.assertEqual(evidence['scope'],'command-job-tree')

    def test_log_replacement_and_output_root_removal_fail(self):
        from submission_check.errors import OutputBoundaryError
        import shutil
        def replace_log(job,source,out):
            (job/'command.log').rename(job/'old.log');(job/'command.log').touch()
        for mutate in [replace_log,lambda j,s,o:shutil.rmtree(o)]:
            with self.assertRaises(OutputBoundaryError):self.run_command_mutation(mutate)

    def test_image_signatures_without_imghdr(self):
        from submission_check.image_validation import read_image
        samples={'.png':b'\x89PNG\r\n\x1a\n'+b'0'*24,'.jpg':b'\xff\xd8\xff\xe0'+b'0'*24,
                 '.jpeg':b'\xff\xd8\xff\xe1'+b'0'*24,'.webp':b'RIFF'+b'0'*4+b'WEBP'+b'0'*16}
        for suffix,raw in samples.items():
            archive=self.root/('image'+suffix+'.zip')
            with zipfile.ZipFile(archive,'w') as z:z.writestr('image'+suffix,raw)
            with zipfile.ZipFile(archive) as z:self.assertEqual(read_image(z,z.infolist()[0]),raw)
        for raw in [b'not a PNG',b'\x89PNG',samples['.jpg']]:
            archive=self.root/'invalid.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('image.png',raw)
            with zipfile.ZipFile(archive) as z,self.assertRaises(SubmissionError):read_image(z,z.infolist()[0])

    def test_timeout_cleans_launched_process(self):
        runtime=LocalRuntime(ROOT,self.root/'runtime',blender=sys.executable,command_timeout=.1)
        job,source,out=runtime.job('timeout',self.asset)
        child=Mock(pid=99999999);child.wait.side_effect=[subprocess.TimeoutExpired('test',.1),-9]
        with patch('submission_check.local_runtime.subprocess.Popen',return_value=child):
            if sys.platform=='win32':
                with patch('submission_check.local_runtime.subprocess.run') as kill:
                    with self.assertRaises(subprocess.TimeoutExpired):runtime.invoke(job,source,[])
                    self.assertIn('/T',kill.call_args.args[0])
            else:
                with patch('submission_check.local_runtime.os.killpg') as kill:
                    with self.assertRaises(subprocess.TimeoutExpired):runtime.invoke(job,source,[])
                    kill.assert_called_once()

if __name__=='__main__':unittest.main(verbosity=2)
