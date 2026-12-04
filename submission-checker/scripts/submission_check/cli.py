"""Native self-check of owned assets using shared admission rules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
# Support both module execution and this direct source entrypoint.
sys.path.insert(0,str(PROJECT/'scripts'))
from submission_check.errors import SubmissionError
from submission_check.worker import execute
from submission_check.local_runtime import LocalRuntime,resolve_blender


class StaticOnly:
    def check(self, asset, config, model, report):
        report.missing('运行复验未执行', '未指定 --blender；静态检查不能认证导入、默认及五组合法参数重建')


def archive_directory(source, target):
    # Same accepted transport envelopes as the platform, with one asset per ZIP.
    prefix = Path('delivery')/source.name if source.name.startswith('asset_') else Path('.')
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as z:
        for parent, dirs, names in os.walk(source, followlinks=False):
            for name in dirs+names:
                p = Path(parent)/name
                if p.is_symlink():
                    raise SubmissionError('资产目录包含链接：'+str(p.relative_to(source)))
            for name in names:
                p = Path(parent)/name
                if not p.is_file():
                    raise SubmissionError('资产目录包含特殊文件')
                z.write(p, (prefix/p.relative_to(source)).as_posix())


def main(argv=None):
    ap = argparse.ArgumentParser(description='Param3DBench 程序化检查器：自有资产本机自检；共享平台检查规则，不评分、不调用模型')
    ap.add_argument('submission', type=Path, help='单资产ZIP、资产目录或单资产delivery目录')
    ap.add_argument('--out', required=True, type=Path, help='新的包外报告目录')
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--blender', help='本机 Blender 可执行文件路径或命令名；仅运行自有资产')
    group.add_argument('--blender-root', type=Path, help='兼容旧选项：含 blender 或 blender.exe 的目录')
    args = ap.parse_args(argv)
    source = args.submission.resolve()
    out = args.out.resolve()
    if not source.exists() or args.submission.is_symlink():
        ap.error('输入不存在或是符号链接')
    if out.exists() or source.is_dir() and out.is_relative_to(source):
        ap.error('--out 必须是包外尚不存在的目录')
    requested=bool(args.blender or args.blender_root)
    blender=None
    if requested:
        try:blender=resolve_blender(args.blender,args.blender_root)
        except ValueError as exc:ap.error(str(exc))
    out.mkdir(parents=True)
    folder = out/'submission'
    folder.mkdir()
    work = out/'work'
    work.mkdir()
    try:
        if source.is_dir():
            archive_directory(source, folder/'submission.zip')
        else:
            shutil.copyfile(source, folder/'submission.zip')
        runtime = (LocalRuntime(PROJECT, work/'runtime', blender=blender)
                   if requested else StaticOnly())
        result = execute(PROJECT, folder, work, runtime=runtime)
        result['execution'] = {'runtime_requested': requested,
                               'blender': str(blender) if blender else None,'backend':'local' if requested else 'static-only',
                               'output_audit_scope':'command-job-tree','os_sandbox':False,
                               'report_scope': 'programmatic-admission-only', 'logs': str(work/'runtime')}
    except (SubmissionError, OSError, zipfile.BadZipFile) as exc:
        result = {'status': 'fail', 'continues': False, 'result': '不通过',
                  'failure_kind': 'intake_error', 'reason_code': getattr(exc, 'code', type(exc).__name__),
                  'error': str(exc), 'checks': [], 'numeric_score': False}
    report = out/'report.json'
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2),encoding='utf-8')
    print(result['result']+'：'+str(report))
    for item in result.get('checks', []):
        print(f"[{item['status']}] {item['rule']}：{item['detail']}")
    return {'pass': 0, 'fail': 1}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
