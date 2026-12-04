"""Package the platform's admission code, without caches, secrets or model clients."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

PROJECT=Path(__file__).resolve().parents[1]


def build(destination):
    destination=Path(destination).resolve()
    destination.mkdir(parents=True,exist_ok=False)
    bundle=destination/'param3dbench-programmatic-checker'
    bundle.mkdir()
    sources=[
        *['scripts/submission_check/'+n for n in ('__init__.py','cli.py','checks.py','runtime.py','local_runtime.py','local_output.py','parameter_policy.py','primary.py','probe.py','worker.py','parameter_rebuild.py','preflight.py','README.md','report.py','code_checks.py','errors.py','intake.py','image_policy.py','image_validation.py','media_checks.py')],
        'scripts/build_submission_checker.py','scripts/test_submission_release.py','scripts/test_parameter_policy.py','scripts/test_submission_boundaries.py','scripts/test_submission_local.py',
    ]
    for name in sources:
        target=bundle/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(PROJECT/name,target)
    (bundle/'check_submission.py').write_text(
        "#!/usr/bin/env python3\nfrom pathlib import Path\nimport sys\nsys.path.insert(0,str(Path(__file__).resolve().parent/'scripts'))\nfrom submission_check.cli import main\nif __name__=='__main__':\n    raise SystemExit(main())\n",encoding='utf-8')
    (bundle/'requirements.txt').write_text('Pillow==11.3.0\n',encoding='utf-8')
    shutil.copyfile(PROJECT/'scripts/submission_check/README.md',bundle/'README.md')
    files={p.relative_to(bundle).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(bundle.rglob('*')) if p.is_file()}
    manifest={'release':'20261204-v11','name':'Param3DBench 程序化检查器',
              'policy':'submission-admission-v9','parameter_policy':'parameter-values-v9',
              'shared_platform_files':sources,'files':files}
    (bundle/'SOURCE-MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    archive=destination/'param3dbench-programmatic-checker-20261204-v11.zip'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(bundle.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(bundle).as_posix())
    return archive


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True)
    print(build(parser.parse_args().out))
