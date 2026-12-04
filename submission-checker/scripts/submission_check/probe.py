"""Trusted probe in a fresh Blender namespace; no comparison with delivered blend."""
import hashlib,importlib.util,json,math,struct,sys,os,traceback
from pathlib import Path
import bpy

def snapshot():
 deps=bpy.context.evaluated_depsgraph_get();parts=[]
 for ob in bpy.context.scene.objects:
  if ob.type!='MESH':continue
  eo=ob.evaluated_get(deps);me=eo.to_mesh(preserve_all_data_layers=True,depsgraph=deps)
  try:
   h=hashlib.sha256()
   for v in me.vertices:
    if not all(math.isfinite(x) for x in v.co):raise ValueError('非有限坐标')
    h.update(struct.pack('<3f',*v.co))
   for poly in me.polygons:
    h.update(struct.pack('<I',len(poly.vertices)))
    for i in poly.vertices:h.update(struct.pack('<I',i))
   for row in eo.matrix_world:
    if not all(math.isfinite(x) for x in row):raise ValueError('非有限变换')
    h.update(struct.pack('<4f',*row))
   uv=hashlib.sha256()
   for layer in me.uv_layers:
    uv.update(layer.name.encode())
    for item in layer.data:uv.update(struct.pack('<2f',*item.uv))
   parts.append((ob.name,len(me.vertices),len(me.polygons),h.hexdigest(),uv.hexdigest()))
  finally:eo.to_mesh_clear()
 return sorted(parts)

arguments=sys.argv[sys.argv.index('--')+1:]
mode,target=arguments[:2]
result_path=Path(arguments[2]) if len(arguments)>2 else Path('/output/probe.json')
if mode=='import':
 source=str(Path(target).resolve().parent)
 os.chdir(source);sys.path.insert(0,source)
 before=snapshot();objects=sorted((o.name,o.type) for o in bpy.data.objects)
 spec=importlib.util.spec_from_file_location('submitted_asset_generator',target)
 module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
 try:
  spec.loader.exec_module(module)
 except BaseException as exc:
  result={'submission_error':type(exc).__name__+': '+str(exc),'traceback':traceback.format_exc(),'failure':{'type':type(exc).__name__,'errno':getattr(exc,'errno',None)}}
 else:
  result={'callable':callable(getattr(module,'build',None)),'same':before==snapshot() and objects==sorted((o.name,o.type) for o in bpy.data.objects)}
else:
 if mode=='glb':
  bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=target)
 elif mode=='blend':bpy.ops.wm.open_mainfile(filepath=target)
 else:raise ValueError('Invalid probe mode')
 result={'mesh':snapshot()}
result_path.write_text(json.dumps(result),encoding='utf-8')
