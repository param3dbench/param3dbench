"""Run the owner's generator with native Blender. No namespace or platform service."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from .runtime import Runtime
from .errors import OutputBoundaryError
from .local_output import audit_output,snapshot_job,audit_job


def resolve_blender(executable=None, root=None):
    if executable:
        found=shutil.which(str(executable))
    elif root:
        name='blender.exe' if sys.platform=='win32' else 'blender'
        found=shutil.which(str(Path(root).expanduser()/name))
    else:
        found=shutil.which('blender')
    if not found:raise ValueError('未找到 Blender；请用 --blender 指定可执行文件路径')
    return Path(found).resolve()


class LocalRuntime(Runtime):
    backend='local'

    def __init__(self, project, work, blender=None, blender_root=None, command_timeout=7200, total_timeout=21000):
        super().__init__(project,work)
        self.blender=resolve_blender(blender,blender_root)
        self.command_timeout=command_timeout;self.total_timeout=total_timeout

    def job(self,label,source):
        if time.monotonic()-self.started>=self.total_timeout:raise TimeoutError('程序化运行复验达到总时限')
        self.serial+=1;job=self.work/(str(self.serial)+'-'+label);job.mkdir()
        # Every invocation starts with its own copy of the delivered bytes.
        source_copy=job/'input';shutil.copytree(source,source_copy)
        output=job/'output';output.mkdir();(output/'runtime-started').touch()
        return job,source_copy,output

    def invoke(self,job,source,arguments,*,output_contract=None):
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME') and not k.startswith('BLENDER_USER_')}
        for kind in ('CONFIG','SCRIPTS','DATAFILES'):
            folder=job/('empty-'+kind.lower());folder.mkdir()
            env['BLENDER_USER_'+kind]=str(folder)
        env['PYTHONDONTWRITEBYTECODE']='1'
        temporary=job/'tmp';temporary.mkdir();env.update(TMPDIR=str(temporary),TEMP=str(temporary),TMP=str(temporary))
        for key,name in [('HOME','home'),('XDG_CACHE_HOME','cache'),('XDG_CONFIG_HOME','config')]:
            folder=job/name;folder.mkdir()
            # A non-directory cache target prevents Blender's automatic thumbnail/
            # extension caches without exempting writable paths from the audit.
            disabled=folder/'disabled';disabled.touch();env[key]=str(disabled)
        contract=output_contract or {'directory':None,'files':{'runtime-started':''}}
        command=[str(self.blender),'--background','--factory-startup','--disable-autoexec','-t','4','--python-exit-code','1','--python-expr','import sys; sys.dont_write_bytecode = True',*arguments]
        options={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform=='win32' else {'start_new_session':True}
        with (job/'command.log').open('wb') as log:
            before=snapshot_job(job)
            child=subprocess.Popen(command,cwd=source,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,**options)
            try:
                status=child.wait(timeout=min(self.command_timeout,max(.01,self.total_timeout-(time.monotonic()-self.started))))
            except BaseException:
                if sys.platform=='win32':
                    # Native Windows process-tree cleanup on timeout/interruption.
                    try:subprocess.run(['taskkill','/PID',str(child.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
                    except (OSError,subprocess.TimeoutExpired):pass
                    if child.poll() is None:child.kill()
                else:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                child.wait();raise
            finally:
                try:
                    problems=audit_job(job,before,contract['directory'],contract['files'])
                except (OSError,ValueError) as exc:
                    problems=['任务边界审计未完成：'+str(exc)]
                evidence={'status':'fail' if problems else 'pass','scope':'command-job-tree',
                          'violations':problems[:100],'violation_count':len(problems)}
                (job.parent/(job.name+'-output-boundary.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
                if problems:raise OutputBoundaryError('；'.join(problems[:20]))
            return status

    def probe(self,label,source,relative,mode,report):
        job,copy,output=self.job(label,source)
        result=output/'probe.json'
        status=self.invoke(job,copy,['--python',str(Path(__file__).with_name('probe.py').resolve()),'--',mode,str(copy/relative),str(result)],output_contract={'directory':None,'files':{'runtime-started':'','probe.json':None}})
        problems=audit_output(output,None,{'runtime-started':'','probe.json':None},require_files=True)
        if problems:raise OutputBoundaryError('；'.join(problems))
        if status or not result.is_file() or result.stat().st_size>16*1024**2:
            raise ValueError('独立探针失败：'+label+'；退出码 '+str(status)+'；日志 '+str(job/'command.log'))
        return json.loads(result.read_text(encoding='utf-8'))

    def generate(self,label,asset,mode,config,report):
        job,copy,output=self.job(label,asset)
        params=output/'parameters.json'
        params.write_text(json.dumps(config,ensure_ascii=False),encoding='utf-8')
        target=output/('generated-'+label)
        status=self.invoke(job,copy,['--python',str(copy/'generator.py'),'--','--params',str(params),'--output',str(target),'--mode',mode],output_contract={'directory':target.name,'files':{'runtime-started':'','parameters.json':json.dumps(config,ensure_ascii=False)}})
        return status,output
