"""Check a stored archive without platform evidence preparation or model clients."""
import hashlib,json
from pathlib import PurePosixPath
from .checks import run
from .intake import extract_input
from .image_policy import LEGACY

def execute(project,folder,work,collection='complete-3d-asset',runtime=None,process_registry=None):
 temp=work/'input'
 source=extract_input(folder/'submission.zip',temp,collection)
 root=PurePosixPath(source['delivery_root'])
 if runtime is None and process_registry is not None and collection!=LEGACY:
  from .platform_runtime import NamespaceRuntime
  runtime=NamespaceRuntime(project,work/'runtime',process_registry=process_registry)
 report=folder/'programmatic-result.json'
 result=run(temp,project,work/'runtime',report,runtime=runtime,initial_problem=source['validation_error'],collection=collection,asset_stem=root.name)
 result['input_sha256']={name:hashlib.sha256(path.read_bytes()).hexdigest() for name,path in (
  ('submission.zip',folder/'submission.zip'),('generator.py',temp/'generator.py'),('parameters.json',temp/'parameters.json')) if path.is_file()}
 report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 return result
