"""Validate a single-asset archive and extract only the checker input directory."""
import re, shutil, stat, zipfile
from pathlib import Path, PurePosixPath
from .errors import SubmissionError
from .image_validation import validate_images


def inspect_archive(z):
 infos=z.infolist();names=set()
 if len(infos)>5000 or sum(i.file_size for i in infos)>2*1024**3:raise SubmissionError('ZIP超过5000文件或2GiB解压上限')
 for i in infos:
  p=PurePosixPath(i.filename);mode=i.external_attr>>16
  if not i.filename.rstrip('/') or any(v in ('','.','..') for v in i.filename.rstrip('/').split('/')) or p.is_absolute() or '..' in p.parts or '\\' in i.filename or '\x00' in i.filename or ':' in i.filename or any(v.startswith('.') or v=='__MACOSX' for v in p.parts):raise SubmissionError('ZIP包含不安全路径')
  if stat.S_IFMT(mode) not in (0,stat.S_IFREG,stat.S_IFDIR) or i.flag_bits&1:raise SubmissionError('ZIP包含链接、特殊文件或加密条目')
  if str(p) in names:raise SubmissionError('ZIP包含重复路径')
  names.add(str(p))
 for name in names:
  if re.fullmatch(r'(?:delivery/)?(?:generator\.py|parameters\.json|mesh/[^/]+|renders/[^/]+|video/turntable\.mp4)',name):
   raise SubmissionError('不支持资产内容平铺 ZIP；请在 ZIP 中保留 asset_<id>/ 目录（可位于 delivery/ 下）','unsupported_submission_layout',422)
 roots=set()
 for i in infos:
  if i.is_dir():continue
  match=re.fullmatch(r'(?P<root>(?:delivery/)?asset_[A-Za-z0-9_-]+/)(?:generator\.py|parameters\.json|mesh/[^/]+|renders/[^/]+|video/turntable\.mp4)',i.filename)
  if match:roots.add(PurePosixPath(match['root'] or '.'))
 if len(roots)>1:raise SubmissionError('交付目录不唯一，拒绝混合多个资产')
 if not roots:
  # A named asset envelope can still report missing core files.
  for name in names:
   match=re.match(r'(?P<root>(?:delivery/)?asset_[A-Za-z0-9_-]+)/',name)
   if match:roots.add(PurePosixPath(match['root']))
 if len(roots)!=1:raise SubmissionError('无法唯一定位资产目录；ZIP 必须保留一个 asset_<id>/ 目录（可位于 delivery/ 下），不支持平铺','unsupported_submission_layout',422)
 root=next(iter(roots))
 for name,limit in [('generator.py',2*1024**2),('parameters.json',8*1024**2)]:
  member=str(root/name)
  if member in names and z.getinfo(member).file_size>limit:
   raise SubmissionError('文件超过安全大小上限：'+name)
 return root


def extract_input(archive, destination, collection='complete-3d-asset'):
 """Destination must be fresh. Do not build model ZIPs or scoring evidence."""
 destination=Path(destination)
 with zipfile.ZipFile(archive) as z:
  root=inspect_archive(z)
  problem=None
  try:validate_images(z,root,collection)
  except SubmissionError as exc:
   if exc.code=='submitted_image_capacity':raise
   problem=str(exc)
  destination.mkdir()
  for info in z.infolist():
   p=PurePosixPath(info.filename)
   if info.is_dir() or not p.is_relative_to(root):continue
   target=destination/p.relative_to(root)
   target.parent.mkdir(parents=True,exist_ok=True)
   with z.open(info) as inp,target.open('xb') as out:shutil.copyfileobj(inp,out)
 return {'delivery_root':str(root),'validation_error':problem}
