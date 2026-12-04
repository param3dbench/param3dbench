"""Portable tests for admission boundaries; no server, database or real Blender."""
import importlib.abc
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import warnings
import zipfile

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'scripts'))
from submission_check.errors import SubmissionError
from submission_check.intake import extract_input, inspect_archive
from submission_check.image_validation import validate_images
from submission_check.worker import execute
from submission_check.runtime import Runtime
from test_submission_release import fixture, png


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def archive(self, entries):
        path=self.root/'input.zip'
        with zipfile.ZipFile(path,'w') as z, warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            for name,raw in entries:z.writestr(name,raw)
        return path

    def test_unsafe_entries_fail_before_extraction(self):
        for name in ('../escape','/absolute','a/../escape','a//b','a/./b','a\\b','C:thing','.private','__MACOSX/file'):
            archive=self.archive([('generator.py',b'pass'),(name,b'bad')])
            with self.subTest(name=name),self.assertRaises(SubmissionError):
                extract_input(archive,self.root/'unpacked')
            self.assertFalse((self.root/'unpacked').exists())

    def test_links_duplicates_and_multiple_assets_are_rejected(self):
        link=zipfile.ZipInfo('linked');link.create_system=3;link.external_attr=(stat.S_IFLNK|0o777)<<16
        for entries in ([('generator.py',b'pass'),(link,b'/tmp/escape')],
                        [('generator.py',b'pass'),('generator.py',b'pass')],
                        [('asset_one/generator.py',b'pass'),('asset_two/generator.py',b'pass')]):
            with self.subTest(entries=str(entries)),self.assertRaises(SubmissionError):
                extract_input(self.archive(entries),self.root/'unpacked')
            self.assertFalse((self.root/'unpacked').exists())

    def test_archive_and_source_capacity_before_reads(self):
        for name,size in [('generator.py',2*1024**2+1),('parameters.json',8*1024**2+1),('huge',2*1024**3+1)]:
            info=zipfile.ZipInfo(name);info.file_size=size
            z=Mock();z.infolist.return_value=[info];z.getinfo.return_value=info
            with self.subTest(name=name),self.assertRaises(SubmissionError):inspect_archive(z)
            z.read.assert_not_called()
        z=Mock();z.infolist.return_value=[zipfile.ZipInfo(str(i)) for i in range(5001)]
        with self.assertRaises(SubmissionError):inspect_archive(z)

    def test_worker_has_no_evidence_staging_and_keeps_input_bytes(self):
        asset=fixture(self.root/'asset_demo');folder=self.root/'stored';folder.mkdir()
        from submission_check.cli import archive_directory
        archive_directory(asset,folder/'submission.zip')
        before={p.relative_to(asset):p.read_bytes() for p in asset.rglob('*') if p.is_file()}
        work=self.root/'work';work.mkdir()
        with patch('submission_check.worker.run',return_value={'status':'fail'}) as run:
            result=execute(PROJECT,folder,work,runtime=Mock())
        self.assertEqual({p.name for p in work.iterdir()},{'input'})
        self.assertEqual({p.relative_to(work/'input'):p.read_bytes() for p in (work/'input').rglob('*') if p.is_file()},before)
        self.assertEqual(set(result['input_sha256']),{'submission.zip','generator.py','parameters.json'})
        self.assertIsNone(run.call_args.kwargs['initial_problem'])
        for name in ('validated','source','model-input.zip','submitted-renders'):
            self.assertFalse((work/name).exists())

    def test_missing_and_invalid_images_remain_failures(self):
        for entries in ([('asset_demo/generator.py',b'pass')], [('asset_demo/generator.py',b'pass')]+[('asset_demo/renders/'+v+'.png',b'bad') for v in ('front','back','left','right','top','hero_45','fr_low','bl_low')]):
            destination=self.root/('input-'+str(len(entries)))
            result=extract_input(self.archive(entries),destination)
            self.assertTrue(result['validation_error'])

    def test_duplicate_views_and_nested_views_are_rejected(self):
        base=[('renders/'+v+'.png',png()) for v in ('front','back','left','right','top','hero_45','fr_low','bl_low')]
        for name in ('renders/FRONT.PNG','renders/nested/front.png'):
            with zipfile.ZipFile(self.archive(base+[(name,png())])) as z:
                with self.assertRaises(SubmissionError):validate_images(z,Path('.'))

    def test_import_graph_excludes_platform_web_and_legacy_code(self):
        code='''import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  if fullname.startswith(('full_evaluation','html_bench','render_gt_std8','runtime_checks','check_submission','playwright','http.server')):
   raise AssertionError('Forbidden dependency: '+fullname)
sys.meta_path.insert(0,Block())
from submission_check import cli,checks,runtime,worker
assert runtime.Runtime
'''
        import os
        env={**os.environ,'PYTHONPATH':str(PROJECT/'scripts'),'PYTHONDONTWRITEBYTECODE':'1'}
        p=subprocess.run([sys.executable,'-c',code],env=env,cwd=self.root,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)



class OutputBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.out=self.root/'output';self.out.mkdir()
        self.target=self.out/'generated-default';self.target.mkdir()
        (self.target/'asset_demo.blend').write_bytes(b'blend fixture')
        self.files={'runtime-started':'','parameters.json':'{"values":{"width":2}}'}
        for name,value in self.files.items():(self.out/name).write_text(value)
    def audit(self):
        from submission_check.local_output import audit_output
        return audit_output(self.out,'generated-default',self.files,require_files=True)
    def test_only_designated_subtree_and_unchanged_checker_files_pass(self):
        (self.target/'textures').mkdir();(self.target/'textures/image.png').write_bytes(b'image')
        self.assertEqual(self.audit(),[])
    def test_extra_file_and_empty_directory_outside_target_fail(self):
        (self.out/'stray.txt').write_text('stray');(self.out/'empty').mkdir()
        problems=self.audit()
        self.assertTrue(any('/output/stray.txt' in p for p in problems))
        self.assertTrue(any('/output/empty' in p for p in problems))
    def test_dangling_directory_and_nested_links_fail_without_following(self):
        other=self.root/'other';other.mkdir();(other/'unread').write_text('not visited')
        (self.out/'dangling').symlink_to(self.root/'missing')
        (self.out/'outside-dir').symlink_to(other,target_is_directory=True)
        (self.target/'nested-dir').symlink_to(other,target_is_directory=True)
        (self.target/'inside.blend').symlink_to(self.target/'asset_demo.blend')
        problems=self.audit()
        self.assertEqual(sum('符号链接' in p for p in problems),4)
        self.assertFalse(any('unread' in p for p in problems))
    def test_designated_directory_itself_cannot_be_a_link(self):
        import shutil
        shutil.rmtree(self.target);self.target.symlink_to(self.root/'missing')
        self.assertTrue(any('符号链接' in p for p in self.audit()))
    @unittest.skipUnless(hasattr(__import__('os'),'mkfifo'),'FIFO test requires POSIX')
    def test_special_files_fail_without_blocking(self):
        import os
        os.mkfifo(self.target/'pipe')
        self.assertTrue(any('特殊文件' in p for p in self.audit()))
    def test_checker_metadata_cannot_be_replaced_modified_or_deleted(self):
        params=self.out/'parameters.json';params.write_text('x'*len(self.files['parameters.json']))
        self.assertTrue(any('被修改' in p for p in self.audit()))
        params.unlink();self.assertTrue(any('被删除' in p for p in self.audit()))
        params.symlink_to(self.root/'missing');self.assertTrue(any('符号链接' in p for p in self.audit()))
    def test_scan_rejects_symlink_root(self):
        from submission_check.local_output import audit_output
        from submission_check.errors import OutputBoundaryError
        alias=self.root/'alias';alias.symlink_to(self.out,target_is_directory=True)
        with self.assertRaises(OutputBoundaryError):audit_output(alias,None,{})


if __name__=='__main__':unittest.main(verbosity=2)
