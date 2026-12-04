"""Portable checks of the local command's output tree; not an OS sandbox."""
import os
from pathlib import Path
import stat
from .errors import OutputBoundaryError


def audit_output(root, directory, files, require_files=False):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():
        raise OutputBoundaryError('输出根目录不是普通目录')
    problems=[];seen=set();pending=[(root,'',0)]
    while pending:
        parent,prefix,depth=pending.pop()
        if depth>64:raise OutputBoundaryError('输出目录超过 64 层')
        with os.scandir(parent) as entries:
            for entry in entries:
                name=prefix+entry.name;seen.add(name)
                if len(seen)>20000:raise OutputBoundaryError('输出目录超过 20000 条目')
                info=entry.stat(follow_symlinks=False);kind=stat.S_IFMT(info.st_mode)
                # Windows junctions/reparse points are not ordinary output directories.
                linked=kind==stat.S_IFLNK or bool(getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0))
                if linked:
                    problems.append('生成输出包含符号链接：/output/'+name);continue
                if kind not in (stat.S_IFREG,stat.S_IFDIR):
                    problems.append('生成输出包含特殊文件：/output/'+name);continue
                if kind==stat.S_IFDIR:pending.append((Path(entry.path),name+'/',depth+1))
                if directory and (name==directory or name.startswith(directory+'/')):continue
                if name in files and kind==stat.S_IFREG:
                    expected=files[name]
                    if expected is not None:
                        raw=expected.encode('utf-8')
                        with open(entry.path,'rb') as stream:actual=stream.read(len(raw)+1)
                        if actual!=raw:problems.append('检查器文件被修改：/output/'+name)
                    continue
                problems.append('指定输出目录之外的新文件或目录：/output/'+name)
    if require_files:
        problems.extend('检查器文件被删除：/output/'+name for name in files if name not in seen)
    return problems


def snapshot_job(root):
    """Fingerprint the entire command directory except generated output and log bytes.

    Called by the parent before/after Blender. Directory entries, permissions and
    file hashes are compared; links/reparse points and special files are rejected.
    This is a post-run integrity check, not protection from concurrent hostile code.
    """
    import hashlib
    root=Path(root);records={};pending=[(root,'',0)]
    while pending:
        path,name,depth=pending.pop()
        if depth>64:raise OutputBoundaryError('任务目录超过 64 层')
        info=path.lstat();kind=stat.S_IFMT(info.st_mode)
        linked=kind==stat.S_IFLNK or bool(getattr(info,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0))
        if linked:raise OutputBoundaryError('任务目录包含符号链接：'+(name or '.'))
        if kind not in (stat.S_IFREG,stat.S_IFDIR):raise OutputBoundaryError('任务目录包含特殊文件：'+(name or '.'))
        record=[kind,stat.S_IMODE(info.st_mode),info.st_dev,info.st_ino]
        if kind==stat.S_IFREG and name!='command.log':
            digest=hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda:stream.read(1024**2),b''):digest.update(chunk)
            record.extend([info.st_size,info.st_mtime_ns,digest.hexdigest()])
        records[name]=record
        if len(records)>20000:raise OutputBoundaryError('任务目录超过 20000 条目')
        # The output directory itself must remain intact; its contents have their
        # own designated subtree and mandatory checker-file contract.
        if kind==stat.S_IFDIR and name!='output':
            with os.scandir(path) as entries:
                for entry in entries:
                    pending.append((Path(entry.path),(name+'/' if name else '')+entry.name,depth+1))
    return records


def audit_job(root, before, directory, files):
    after=snapshot_job(root)
    problems=['指定输出目录之外的任务文件变更：'+(name or '.')
              for name in sorted(before.keys() | after.keys()) if before.get(name)!=after.get(name)]
    problems.extend(audit_output(Path(root)/'output',directory,files,require_files=True))
    return problems
