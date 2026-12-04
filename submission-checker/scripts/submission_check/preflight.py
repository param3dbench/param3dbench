"""Check native self-check dependencies without executing an asset."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from submission_check.local_runtime import resolve_blender


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--blender',help='Blender executable path or command name')
    group.add_argument('--blender-root',type=Path,help='Compatibility option: directory containing Blender')
    args=parser.parse_args(argv)
    checks={'python_3_10_to_3_13':(3,10)<=sys.version_info[:2]<=(3,13),
            'pillow':importlib.util.find_spec('PIL') is not None,
            'ffprobe':bool(shutil.which('ffprobe'))}
    details={}
    try:
        binary=resolve_blender(args.blender,args.blender_root)
        proc=subprocess.run([str(binary),'--version'],capture_output=True,timeout=30)
        checks['blender_executable']=proc.returncode==0 and proc.stdout.startswith(b'Blender ')
        details['blender_version']=proc.stdout.decode('utf-8',errors='replace').splitlines()[:1]
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        checks['blender_executable']=False;details['blender_error']=str(exc)
    ready=all(checks.values())
    print(json.dumps({'status':'pass' if ready else 'fail','ready':ready,'checks':checks,'details':details,
                      'scope':'本机工具预检；不运行生成器，不要求 Linux 或 namespace'},ensure_ascii=False,indent=2))
    return 0 if ready else 1

if __name__=='__main__':raise SystemExit(main())
