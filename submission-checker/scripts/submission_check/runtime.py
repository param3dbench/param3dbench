"""Shared parameter rebuild and Blender result checks, independent of execution backend."""
import errno,json,subprocess,time
from pathlib import Path
from .primary import select_build_primary,AmbiguousPrimary
from .errors import OutputBoundaryError
from .local_output import audit_output
from .parameter_rebuild import make_plan,VARIANT_COUNT

def mesh_key(result):
 return sorted(tuple(row[1:]) for row in result['mesh'] if row[2]>0)

PARAMETER_REBUILD_ENABLED=True
RESOURCE_ERRNOS={getattr(errno,name) for name in ('ENOMEM','ENOSPC','EMFILE','ENFILE','EFBIG','EDQUOT','EAGAIN') if hasattr(errno,name)}
def resource_failure(failure):
 return failure.get('type') in ('MemoryError','RecursionError') or failure.get('errno') in RESOURCE_ERRNOS

class Runtime:
 backend = 'unspecified'
 audit_output = staticmethod(audit_output)
 def __init__(self,project,work):
  self.project=Path(project);self.work=Path(work);self.work.mkdir(parents=True,exist_ok=True)
  self.started=time.monotonic();self.serial=0
 def output_mesh(self,label,out,report):
  paths=[]
  for p in out.rglob('*'):
   if p.is_symlink():raise ValueError('生成输出包含链接')
   if p.suffix=='.blend':paths.append(p)
  if not paths:raise ValueError('生成输出没有主blend')
  selected=select_build_primary(out,paths,getattr(self,'asset_stem',''))
  if selected is None:raise AmbiguousPrimary('多个blend中无法定位主工程；请使用规定主名，附加工程允许保留')
  if not selected.is_file() or not selected.stat().st_size:raise ValueError('选中的主blend为空或不是普通文件：'+str(selected.relative_to(out)))
  return self.probe(label,out,str(selected.relative_to(out)),'blend',report)
 def check(self,asset,config,model,report):
  self.asset_stem=getattr(report,'asset_stem',asset.name)
  if not isinstance(config,dict):report.missing('BUILD.DEFAULT','参数文件无法读取，默认及变体重建未执行');return
  plan=getattr(report,'parameter_plan',None) or make_plan(config)
  self.work.mkdir(parents=True,exist_ok=True)
  (self.work/'parameter-plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
  if plan['errors'] or plan['unknown'] or len(plan['variants'])!=VARIANT_COUNT:
   report.add('PARAM.REBUILD_READY','不通过','；'.join(plan['errors']+plan['unknown']))
   report.missing('BUILD.FIVE','参数准备未通过，六次重建均未执行；见 parameter-plan.json');return
  if model is None:report.missing('MODEL.RUNTIME','无法定位主GLB；仍检查生成器')
  else:
   try:
    geometry=self.probe('delivered-glb',asset,str(model.relative_to(asset)),'glb',report)
    report.check('MODEL.RUNTIME',[] if mesh_key(geometry) else ['主GLB没有非空网格'],'主GLB可导入且网格坐标有限')
   except (OSError,subprocess.TimeoutExpired,TimeoutError) as exc:report.missing('MODEL.RUNTIME',str(exc))
   except ValueError as exc:report.add('MODEL.RUNTIME','不通过',str(exc))
   except Exception as exc:report.missing('MODEL.RUNTIME','探针异常：'+type(exc).__name__+': '+str(exc))
  # The probe and standard CLI are independent. Even a probe failure must not
  # hide an unambiguous exception from a normal generator invocation.
  try:
   imported=self.probe('generator-import',asset,'generator.py','import',report)
   if imported.get('submission_error'):
    resource_error=resource_failure(imported.get('failure',{})) or imported['submission_error'].startswith(('MemoryError:','RecursionError:'))
    report.add('CODE.IMPORT','不通过',('资源限制：' if resource_error else '生成器异常：')+imported['submission_error']+'；见 generator-import/command.log 和 probe.json')
   else:report.check('CODE.IMPORT',[] if imported.get('same') else ['导入改变场景物体或几何/变换/UV'],'在资产目录导入无观测到的场景副作用；函数名不限')
  except OutputBoundaryError as exc:report.add('CODE.IMPORT','不通过',str(exc),reason_code='output_boundary_violation')
  except (OSError,ValueError,subprocess.TimeoutExpired,TimeoutError) as exc:report.missing('CODE.IMPORT','导入探针未完成；仍执行标准命令：'+str(exc))
  except Exception as exc:report.missing('CODE.IMPORT','探针结果异常；仍执行标准命令：'+type(exc).__name__+': '+str(exc))

  def build(label,doc,rule):
   try:
    status,out=self.generate(label,asset,'geometry',doc,report)
    log=out.parent/'command.log'
    if status:
     detail=log.read_text(errors='replace',encoding='utf-8')[-5000:] if log.exists() else ''
     error_file=out/'generator-error.json';failure={}
     if error_file.is_file() and not error_file.is_symlink() and error_file.stat().st_size<65536:
      try:failure=json.loads(error_file.read_text(encoding='utf-8'))
      except (ValueError,OSError):pass
     if not isinstance(failure,dict):failure={}
     limited=status<0 or status in {137,143,152,153} or resource_failure(failure)
     report.add(rule,'不通过',('资源/执行限制；' if limited else '生成器执行失败；')+'退出码 '+str(status)+'；异常 '+json.dumps(failure,ensure_ascii=False)+'；日志 '+str(log)+'\n'+detail)
     return None
    problems=self.audit_output(out,'generated-'+label,{'runtime-started':'','parameters.json':json.dumps(doc,ensure_ascii=False)},require_files=True)
    if problems:
     report.add(rule,'不通过','；'.join(problems));return None
    target=out/('generated-'+label)
    if target.is_symlink() or not target.is_dir():
     report.add(rule,'不通过','未在 --output 指定目录生成工程：'+str(target));return None
    try:snap=self.output_mesh(label+'-probe',target,report)
    except AmbiguousPrimary as exc:report.missing(rule,str(exc));return None
    except ValueError as exc:report.add(rule,'不通过',str(exc));return None
    if not mesh_key(snap):report.add(rule,'不通过','输出没有非空有限网格');return None
    (self.work/(label+'-geometry.json')).write_text(json.dumps(snap),encoding='utf-8')
    report.add(rule,'通过','指定输出目录内的新工程可独立打开，网格非空且坐标有限；日志 '+str(log))
    # UV changes alone do not prove a geometry parameter was consumed.
    return sorted(tuple(row[1:4]) for row in snap['mesh'] if row[2]>0)
   except OutputBoundaryError as exc:report.add(rule,'不通过',str(exc),reason_code='output_boundary_violation');return None
   except (OSError,subprocess.TimeoutExpired,TimeoutError) as exc:report.missing(rule,'环境/时限：'+str(exc));return None
   except Exception as exc:report.missing(rule,'检查器/探针异常：'+type(exc).__name__+': '+str(exc));return None

  (self.work/'default-parameters.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
  baseline=build('default-geometry',config,'BUILD.DEFAULT')
  if baseline is None:
   report.missing('BUILD.FIVE','默认构建未成功，五组合法参数重建未执行');return
  successes=0
  observed=[]
  for i,variant in enumerate(plan['variants'],1):
   label='variant-'+str(i);rule='BUILD.VARIANT.'+str(i)
   (self.work/(label+'-parameters.json')).write_text(json.dumps(variant,ensure_ascii=False,indent=2),encoding='utf-8')
   shape=build(label,variant,rule)
   if shape is None:continue
   successes+=1
   observed.append({'variant':i,'geometry_differs_from_default':shape!=baseline,
                    'scope':'仅记录网格/变换差异，不证明参数生效、变化语义或确定性'})
  (self.work/'geometry-observations.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2),encoding='utf-8')
  report.add('BUILD.FIVE','通过' if successes==VARIANT_COUNT else '不通过',str(successes)+'/'+str(VARIANT_COUNT)+' 组完成建模参数变体构建；导出参数固定为默认值；不以几何差异判定参数语义；所有输入、工程与日志保留')
