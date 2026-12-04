"""Platform policy over the supplied participant checker; no numerical score."""
import hashlib,json,struct,sys,re
from pathlib import Path
from .report import Report,read_json
from .code_checks import check_generator
from .parameter_policy import parameters, VERSION as PARAMETER_POLICY
from .parameter_rebuild import make_plan
from .primary import select_primary
from .media_checks import check_media

from .image_policy import image_policy,LEGACY
VERSION='submission-check-platform-v1'
POLICY_VERSION='submission-admission-v9'
REQUIREMENT=Path(__file__).with_name('requirement-unified.md')
LABELS={'pass':'通过','fail':'不通过'}
VIEWS=('front','back','left','right','top','hero_45','fr_low','bl_low')
EXCLUDED=['重建与交付一致性','贴图与材质','网页','全文/token','MANIFEST及全文件哈希验收','人工复核','默认full媒体构建','交付源blend验收','非法参数拒绝穷举','无用代码与历史等价性','生成任务原始用时','全部参数语义与全域保证']


# Every enabled rule is listed before any observed result is aggregated.
REQUIRED_RULES=('DELIVERY.FILES','PARAM.PARSE','PARAM.VALUES','PARAM.REBUILD_READY',
 'CODE.SYNTAX','CODE.DEPENDENCY','CODE.IMPORT','MODEL.PRIMARY','MODEL.STRUCTURE',
 'MODEL.RUNTIME','MEDIA.VIDEO','BUILD.DEFAULT','BUILD.VARIANT.1','BUILD.VARIANT.2',
 'BUILD.VARIANT.3','BUILD.VARIANT.4','BUILD.VARIANT.5','BUILD.FIVE')

def coverage(report,items):
 legacy=getattr(report,'collection',None)==LEGACY
 expected=['DELIVERY.FILES'] if legacy else list(REQUIRED_RULES)
 paths=[] if legacy else getattr(report,'expected_media',['renders/'+v+'.png' for v in (*VIEWS,'detail_feature')])
 def entry(rule,path=None):
  matches=[i for i in items if i['rule_id']==rule and (path is None or i.get('asset_path')==path)]
  status='通过' if matches and all(i['status']=='通过' for i in matches) else '不通过'
  execution='not_run' if not matches else 'incomplete' if any(i.get('execution_status')=='incomplete' for i in matches) else 'completed'
  return dict(rule_id=rule,enabled=True,status=status,execution_status=execution,**({'asset_path':path} if path else {}),
              reason='；'.join(str(i['detail']) for i in matches) if matches else '未产生执行结果；见参数准备、已有失败或运行环境记录')
 rules=[entry(rule) for rule in expected]+[entry('MEDIA.PNG',path) for path in paths]
 groups=[]
 for group in ('DELIVERY','PARAM','CODE','MODEL','MEDIA','BUILD'):
  children=[r for r in rules if r['rule_id'].split('.')[0]==group]
  if not children:continue
  states=[r['status'] for r in children]
  status='通过' if all(s=='通过' for s in states) else '不通过'
  groups.append(dict(rule_id=group,enabled=True,status=status,
                     completed=sum(r['execution_status']=='completed' for r in children),required=len(states),
                     pending=[dict(rule_id=r['rule_id'],**({'asset_path':r['asset_path']} if 'asset_path' in r else {})) for r in children if r['status']!='通过']))
 return rules,groups

def rule_id(label):
 prefix=label.split(' · ')[0]
 if re.fullmatch(r'[A-Z]+(?:\.[A-Z0-9_]+)+',prefix):return prefix
 if label.startswith('L83/144'):return 'CODE.SYNTAX'
 if label.startswith('L83/198'):return 'CODE.DEPENDENCY'
 if label.startswith('L118'):return 'MEDIA.VIDEO'
 if label.startswith('交付文件'):return 'DELIVERY.FILES'
 if label.startswith('主GLB'):return 'MODEL.PRIMARY'
 if label.startswith('GLB'):return 'MODEL.STRUCTURE'
 if label.startswith('参数'):return 'PARAM.PARSE'
 if label.startswith('媒体') or label.startswith('提交渲染'):return 'MEDIA.CHECK'
 if label.startswith('生成器'):return 'CODE.STATIC'
 return 'CHECK.INCOMPLETE'

def document(report):
 policy=image_policy(getattr(report,'collection','complete-3d-asset'))
 items=[dict(item,rule_id=rule_id(item['rule']),enabled=True,basis='README.md#检查范围') for item in report.items]
 rules,groups=coverage(report,items)
 status='pass' if report.result()=='通过' and all(r['status']=='通过' for r in rules) else 'fail'
 result=LABELS[status]
 result_doc={'version':VERSION,'status':status,'result':result,'checks':items,
         'execution_backend':getattr(report,'execution_backend','not-run'),'image_policy':policy,'continues':status!='fail','numeric_score':False,'excluded':EXCLUDED,
         'policy':'仅通过继续；不通过停止后续评分，整件产品记0。检查未完成也为不通过，具体原因见报告',
         'spec_sha256':hashlib.sha256(REQUIREMENT.read_bytes()).hexdigest() if REQUIREMENT.is_file() else None,
         'adaptations':['仅五类交付文件','按数据集检查'+str(len(policy['required_views']))+'视图及特写','完整交付值等于默认值；role=export 参数须有 effect_note 且保持默认值，五组合法参数仅从建模参数抽样并执行geometry重建','默认full构建暂不执行；保留交付文件静态检查','全文/token和MANIFEST禁用','不要求固定build函数名；导入和CLI分别复验，产物必须写入指定output']}
 if getattr(report,'collection',None)==LEGACY:
  result_doc.update(check_scope='files-only',check_policy='legacy20-files-only-v1',
   excluded=EXCLUDED+['参数定义','生成器代码与build接口','GLB结构与几何','图片分辨率','视频编码、分辨率与时长','默认构建与参数化重建'],
   adaptations=['仅检查五类交付文件存在且非空；GLB至少一个','六视图及detail_feature.png特写；不执行提交代码或Blender','上传路径、文件指纹及VLM图片基本格式边界保留'])
 else:result_doc.update(check_scope='static-and-runtime',check_policy=POLICY_VERSION,parameter_policy=PARAMETER_POLICY)
 result_doc['rule_coverage'],result_doc['coverage']=rules,groups
 result_doc['disabled_checks']=[{'name':name,'enabled':False,'reason':'不属于本版程序化检查范围；不认证为通过'} for name in result_doc['excluded']]
 result_doc['parameter_rebuild_ready']=status=='pass' and all(r['status']=='通过' for r in result_doc['rule_coverage']) and any(i['rule_id']=='BUILD.FIVE' and i['status']=='通过' for i in items)
 return result_doc

def run_files_only(asset,report,collection):
 """Legacy reference scoring needs delivery presence, not generator compliance."""
 policy=image_policy(collection);report.collection=collection;asset=Path(asset)
 required=['generator.py','parameters.json','video/turntable.mp4','renders/detail_feature.png']
 present=lambda p:p.is_file() and p.stat().st_size>0
 errors=[name+' 缺失或为空' for name in required if not present(asset/name)]
 for view in policy['required_views']:
  if not any(p.stem.lower()==view and p.suffix.lower() in ('.png','.jpg','.jpeg','.webp') and present(p) for p in (asset/'renders').glob('*')):
   errors.append('renders/'+view+' 图片缺失或为空')
 if not any(p.suffix.lower()=='.glb' and present(p) for p in (asset/'mesh').glob('*')):
  errors.append('mesh/下缺少非空GLB')
 report.check('交付文件完整性：代码、参数、GLB、六视图及特写、视频',errors,'五类文件齐全且非空；不检查内容规格，不运行生成器')

def run_static(asset,report,collection='complete-3d-asset'):
 if collection==LEGACY:
  run_files_only(asset,report,collection);return None,None
 policy=image_policy(collection);report.collection=collection;views=policy['required_views']
 asset=Path(asset);files={p.relative_to(asset).as_posix():p for p in asset.rglob('*') if p.is_file()}
 required=['generator.py','parameters.json','video/turntable.mp4']+['renders/'+v+'.png' for v in (*views,'detail_feature')]
 errors=[name+' 缺失或为空' for name in required if name not in files or not files[name].stat().st_size]
 models=[p for name,p in files.items() if Path(name).parent==Path('mesh') and name.lower().endswith('.glb')]
 nonempty=[p for p in models if p.stat().st_size]
 if not nonempty:errors.append('mesh/下缺少非空GLB')
 model=select_primary(models,getattr(report,'asset_stem',asset.name))
 if model is not None and not model.stat().st_size:errors.append('主GLB为空：'+model.name)
 if nonempty and model is None:report.missing('主GLB定位','存在多个GLB但无法定位规定主名；请明确主模型文件，附加文件允许保留')
 report.check('交付文件：代码、参数、GLB、'+str(len(views))+'视图及特写、视频',errors,'五类交付齐全；其他文件不验收')
 if model is not None:report.add('MODEL.PRIMARY','通过','已定位主模型：'+model.relative_to(asset).as_posix())
 elif not nonempty:report.add('MODEL.PRIMARY','不通过','没有可定位的主GLB')
 config=None
 if 'parameters.json' in files:
  try:
   config=read_json(files['parameters.json'])
   report.add('PARAM.PARSE','通过','parameters.json 为有效 JSON，无重复键或非有限数值')
   plan=make_plan(config);report.parameter_plan=plan
   parameters(config,report)
   report.add('PARAM.REBUILD_READY','不通过' if plan['errors'] or plan['unknown'] else '通过',
              '；'.join(plan['errors']+plan['unknown']) or '显式默认值与本次值合法，已选出五组合法且不同的完整参数配置；待隔离重建')
  except (RecursionError,MemoryError) as e:report.missing('参数定义','JSON超出解析深度/内存能力：'+type(e).__name__);config=None
  except (ValueError,UnicodeError,OSError) as e:report.add('参数定义','不通过',str(e))
  except Exception as e:report.missing('参数定义','检查器异常：'+type(e).__name__+': '+str(e));config=None
 try:check_generator(files,report)
 except Exception as e:report.missing('生成器静态检查','检查器异常：'+type(e).__name__+': '+str(e))
 if model is not None:
  try:
   with model.open('rb') as f:
    magic,version,length=struct.unpack('<4sII',f.read(12));size,kind=struct.unpack('<I4s',f.read(8))
    if magic!=b'glTF' or version!=2 or length!=model.stat().st_size or kind!=b'JSON' or not 0<size<=length-20:raise ValueError('GLB文件头、版本、长度或JSON块无效')
    if size>32*1024**2:raise MemoryError('GLB JSON 块超过32MiB检查能力')
    meta=json.loads(f.read(size))
    if not isinstance(meta,dict) or not meta.get('meshes'):raise ValueError('GLB没有mesh')
   report.add('GLB结构','通过',str(len(meta['meshes']))+' 个mesh定义；不检查贴图')
  except (ValueError,TypeError,struct.error,OSError) as e:report.add('GLB结构','不通过',str(e))
  except Exception as e:report.missing('GLB结构','检查器异常：'+type(e).__name__+': '+str(e))
 # Only submitted render images and video belong to media admission.
 media={n:p for n,p in files.items() if n.startswith('renders/') or n=='video/turntable.mp4'}
 # Every accepted image has a path-specific result, including uppercase PNG.
 report.expected_media=sorted(set(['renders/'+v+'.png' for v in (*views,'detail_feature')]+[
  n for n in media if n.startswith('renders/') and Path(n).suffix.lower() in ('.png','.jpg','.jpeg','.webp')]))
 for name,path in media.items():
  start=len(report.items)
  try:
   if name.startswith('renders/') and Path(name).suffix.lower() in ('.jpg','.jpeg','.webp'):
    report.add('MEDIA.PNG','不通过',name+'：渲染图必须为 PNG，不能将其他格式作为已检查图像')
   else:check_media(asset,{name:path},report)
  except Exception as e:
   report.missing('MEDIA.PNG' if name.startswith('renders/') else 'MEDIA.VIDEO',name+' 检查器能力/异常：'+type(e).__name__+': '+str(e))
  for item in report.items[start:]:item['asset_path']=name

 return config,model

class ProgressReport(Report):
 def __init__(self,path):
  super().__init__();self.path=Path(path)
 def add(self,*args,**kwargs):
  super().add(*args,**kwargs);self.flush()
 def flush(self):
  p=self.path.with_suffix('.tmp');p.write_text(json.dumps(document(self),ensure_ascii=False,indent=2),encoding='utf-8');p.replace(self.path)

def run(asset,project,work,report_path,runtime=None,initial_problem=None,collection='complete-3d-asset',asset_stem=None):
 sys.path.insert(0,str(Path(project)/'runtime/dependencies/submission-check-pillow-11.3.0'))
 report=ProgressReport(report_path);report.collection=collection;report.asset_stem=asset_stem or Path(asset).name
 try:
  if initial_problem:report.add('提交渲染证据','不通过',initial_problem)
  config,model=run_static(asset,report,collection)
  if collection==LEGACY:
   # Presence and the intake evidence boundary are the entire legacy gate.
   # Never construct Runtime, probe geometry, import or execute submitted code.
   pass
  elif report.result()=='通过':
   if runtime is None:
    from .platform_runtime import NamespaceRuntime
    runtime=NamespaceRuntime(project,work)
   report.execution_backend=getattr(runtime,'backend','not-run')
   if not isinstance(report.execution_backend,str):report.execution_backend='unspecified'
   runtime.check(Path(asset),config,model,report)
  else:report.missing('运行复验','已有不通过项，停止额外构建；请修复报告中的问题后重试')
 except Exception as e:
  report.missing('检查未完成',type(e).__name__+'：'+str(e))
 report.flush();return document(report)
