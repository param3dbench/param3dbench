# Param3DBench Programmatic Checker

**English** | [简体中文](README_zh-CN.md)

[Project README](../README.md) · [Asset-generation specification](../requirement.md) · [Checker entry point](check_submission.py) · [Dependencies](requirements.txt)

This package shares its implementation with the full asset evaluation platform. It does not call models or produce numerical scores. The requirement document for asset-generation agents is supplied separately by the user and is not included in the checker package. This README describes usage, coverage, and environmental limitations. No fixed internal function names are required.

Use this tool to check your own assets locally. It launches your local Blender directly and supports native execution on Windows, macOS, and Linux without requiring Linux namespaces, `unshare`, `mount`, or administrator mount privileges. Run only your own generators; a copy of the working directory is not an operating-system sandbox.

Dependencies: Python 3.10–3.13, a local Blender installation, Pillow 11.3.0, and `ffprobe` on PATH. Prefer the Blender version used to create the asset. This release was tested on Linux with Python 3.10 and 3.13 and Blender 5.2.5. Python 3.11/3.12 were not individually tested, and Windows/macOS have not been tested on actual machines. Image signature checks no longer import `imghdr`, which was removed in Python 3.13.

```bash
python -m pip install -r requirements.txt
python scripts/submission_check/preflight.py --blender /path/to/blender
python check_submission.py /path/to/submission.zip --out /new/report --blender /path/to/blender
```

Windows PowerShell example (replace paths with your actual locations):

```powershell
py -3.12 -X utf8 check_submission.py "C:\assets\submission.zip" --out "C:\reports\new-report" --blender "C:\Program Files\Blender Foundation\Blender\blender.exe"
```

On macOS, you can use `--blender /Applications/Blender.app/Contents/MacOS/Blender`. For compatibility, `--blender-root` still accepts a directory containing `blender` or `blender.exe`; choose either this option or `--blender`. Preflight checks only verify dependencies and that Blender starts; they do not execute the asset.

Without a Blender argument, only static checks run. The overall result is fail/1 because rebuild checks have not been executed:

```bash
python check_submission.py /path/to/submission.zip --out /new/report-static
```

Submit one asset at a time. The ZIP must retain an `asset_<id>/` directory, optionally under `delivery/`. Asset contents placed directly at the ZIP root or directly under `delivery/` are rejected before extraction and execution. You may also pass an `asset_<id>` directory or a delivery directory containing one asset. The report directory must be outside the input directory and must not already exist.

Each Blender command uses its own input copy and output directory, passing a separate parameter file through the generator's original CLI. The user's original input is not modified. Local execution provides no network isolation, read-only mounting of system files, or sandbox resource limits. Input-copy integrity is checked through before/after content hashes and directory records; modified, deleted, or newly added files cause failure.

Parameters must supply complete `values`, `type`/`default`, a sampleable legal domain, and machine-verifiable `constraints`. Submitted `values` must equal the defaults; missing values are not filled in. Parameter-definition `provenance` is optional source metadata and does not participate in constraint validation or sampling. Modeling parameters may have an optional `effect_note`; this note does not change their sampling category. A parameter marked `role: "export"` must have a non-empty string `effect_note`. Export parameters do not count as modeling parameters and are excluded from geometry-variant sampling and variant-domain capacity calculations. All top-level parameters not marked as export are treated as modeling parameters. Five legal, distinct, complete configurations are sampled from modeling-parameter domains only. Export parameters remain at their defaults and still participate in joint-constraint checks. The checker then runs the default and five geometry variants, for six rebuilds in total. Each run reads a separate parameter file outside the package, preserves `spec.default`, and replaces only modeling-parameter `values`. A failed build is not replaced with another sample. Geometry changes are not used to judge parameter semantics.

This role rule determines only sampling eligibility and which export parameters remain fixed in variants. Static and dynamic checks do not prove that the generator reads each modeling parameter or that it affects the claimed result, and do not certify the truth of `effect_note`. Parameter semantics and effects require separate review and evidence.

Sampling sorts parameters by name, uses the fixed seed `20261130`, and attempts at most 1000 candidates. Unless complete arrays are provided in `choices`, array sampling preserves the default shape. Each candidate is checked against individual and joint constraints; the default configuration and semantically duplicate configurations are excluded. Failure to select five variants within the budget causes failure; it does not prove that the legal domain is empty. Each joint constraint may have at most 128 syntax-tree nodes. Step and multiple validation allow the lattice quotient to differ from the nearest integer by at most `1e-7`. These implementation details are documented only in the tool documentation.

`report.json` includes version information and a specification hash: if `requirement-unified.md` exists in the checker source directory, its hash is recorded; otherwise the value is null. The distributed package excludes the requirement document and does not depend on it for normal operation. The report also includes stable `rule_id` values, coverage, and unexecuted checks. `work/runtime` retains the parameter plan, per-configuration parameters, projects, geometry snapshots, and command logs. Exit codes are 0=pass and 1=fail; only a pass permits subsequent scoring. Format errors, resource shortages, unknown constraints, incomplete checks, and input-processing errors all fail, with reasons and execution status retained in the report. Invalid command-line usage returns 2; this is not a third check verdict.

## Check coverage

| Automated check | Coverage |
| --- | --- |
| DELIVERY.FILES | Non-empty generator, parameters, primary GLB, eight standard PNGs, detail_feature, and turntable.mp4. |
| PARAM.PARSE / VALUES / REBUILD_READY | Strict JSON, complete defaults, recursive types and legal domains, joint constraints, and five legal configurations that vary only modeling parameters. |
| CODE.SYNTAX / DEPENDENCY / IMPORT | Syntax, mandatory top-level assetlib dependencies, exceptions during independent Blender import, and object/mesh/transform/UV side effects; internal function names are unrestricted. |
| MODEL.PRIMARY / STRUCTURE / RUNTIME | Prefer the prescribed primary filename; if absent, allow fallback only to an unambiguous candidate. Check the GLB 2.0 header and JSON chunk, Blender import, and non-empty meshes with finite values. Failure to locate the primary model causes failure. |
| MEDIA.PNG / VIDEO | Signature, dimensions, and full decoding of each PNG; video container, codec, dimensions, and duration. Additional .PNG files are also decoded; other render-image formats fail. |
| BUILD.DEFAULT / VARIANT.1–5 / FIVE | Default plus five geometry rebuilds through the original CLI. New projects under the specified output must open independently and contain non-empty geometry with finite values. Check the entire command job directory for files left outside the permitted output, input changes, symbolic links, special files, and required checker files. |

An automated pass does not replace dedicated or manual acceptance of the full directory layout, descriptive materials, source-project editability, materials, webpage, visual quality, parameter effects, invalid-input rejection, correctness across the entire legal domain, `full` media output, MANIFEST/token limits, historical equivalence, redundant code, or task duration.

The generation specification requires both `full` and `geometry` to write the single primary project to `<output>/source/blender/asset_<id>.blend`, without duplicate primary projects for the same configuration. The following selection and fallback rules support existing products; acceptance of a layout does not recommend that agents generate it. Additional GLB/blend files may be accepted, but cannot substitute for an empty primary file.

For a geometry rebuild, the primary project is selected in this order: first `--output/source/blender/asset_<id>.blend`, then `--output/asset_<id>.blend`. If neither exists, accept a uniquely named matching project anywhere within the output directory; if no matching name exists, accept only a single `.blend` candidate. Additional projects and same-named copies in other directories are allowed. If the primary project selected by this priority is empty, corrupt, or lacks non-empty geometry with finite values, the check fails without falling back to another project. Ambiguous selection also fails.

## Environment and input limits

- The default configuration and five legal variants run only `geometry`; the checker does not run `full`, a browser, or model services.
- Each Blender command has a maximum of 7200 seconds; the complete run group for one asset has a maximum of 21000 seconds. A timed-out command is interrupted. No sandbox quotas are imposed on memory, individual file size, temporary space, or file handles. The checker does not certify containment of escaping or persistent background processes.
- An input ZIP may contain at most 5000 entries and 2 GiB uncompressed. `generator.py` is limited to 2 MiB and `parameters.json` to 8 MiB.
- Path traversal, hidden paths, symbolic links, special files, duplicate paths, and encrypted entries are forbidden. Remove development caches before submission. Generated output must not contain symbolic links either.
- Outside the eight standard views, at most 16 images are allowed, including detail_feature. Each image is limited to 50 MiB and all images together to 256 MiB.
- Parameter documents are limited to 64 levels and 20000 nodes; the GLB JSON chunk is limited to 32 MiB. Exceeding a limit or triggering image pixel-count protection prevents a pass.

## Generated-output boundary

Local self-checks audit the entire `job/` directory before and after each Blender command: the input copy, `tmp/`, HOME, caches, Blender configuration directories, and job root. Input files are compared by SHA-256 content hash, size, permissions, modification time, and file identity. Added, deleted, or changed files/directories outside the output location cause failure. Normal temporary files must be removed before the command ends. Python bytecode writes are explicitly disabled at startup, and Blender's automatic thumbnail/extension cache locations are disabled to prevent the checker's own normal imports and saves from leaving files behind. Writable cache directories are not exempt.

Only the product subdirectory passed to `--output` and the current checker's files may exist within `job/output/`. `runtime-started` and `parameters.json` must exist with unchanged contents, and a successful probe must have its result file. Output links, special files, deletion of the output root, or replacement of log files also fail. Blender may write log contents, but file identity and type are still checked. Scans are bounded to 64 levels and 20000 entries; scan errors are reported as failures.

The audit runs in the parent process, and evidence is written next to the job directory as `<job-name>-output-boundary.json`. The report's `execution` section records `backend: local`, `os_sandbox: false`, and `output_audit_scope: command-job-tree`. The audit checks the state at command completion; it does not record files created and subsequently deleted. It does not scan the entire computer outside the job directory or defend against malicious concurrent tampering or detached background processes. This tool is for your own trusted code and is not an operating-system sandbox.

Platform upload checks and the local tool share static rules, parameter sampling, probes, and rebuild decisions. The platform additionally uses a Linux isolation adapter, so its environment and output-boundary restrictions are stronger. A local pass does not guarantee a pass in the platform's isolated environment.

## Regression tests and repackaging

These commands require neither platform services nor databases:

```bash
python3 -m unittest discover -s scripts -p test_submission_release.py -v
python3 -m unittest discover -s scripts -p test_parameter_policy.py -v
python3 scripts/build_submission_checker.py --out /new/release-directory
```

## Module boundaries

Rules, sampling, and rebuild decisions in `scripts/submission_check` are shared by the platform and CLI. The distributed package includes the `local_runtime.py` local executor and `local_output.py` output-directory checks. It excludes the platform's `platform_runtime.py`, sandbox, process guard, and root-filesystem audit modules. Platform dataset directories, scoring stages, scoring evidence, and model-input package preparation are also excluded.

v11 (20261204) raises the number of legal non-default variants from four to five and runs the default plus five variants, for six geometry rebuilds. A legal domain with only four non-default configurations fails. Reports use BUILD.VARIANT.1–5 and BUILD.FIVE; the check policy is submission-admission-v9, while the parameter-definition policy remains parameter-values-v9. The distributed package still excludes the requirement document. It retains v10's job-directory boundary audit and imghdr compatibility fixes, as well as the earlier rejection of flattened input packages and effect_note fix. No new checks are added for previously undetected issues such as camera movement, unknown child types in empty arrays, or extra BMP files. Checks for `full`, webpages, MANIFEST/token limits, invalid-parameter cases, or a fixed `build` function name are not reinstated. The coverage table in this README defines the scope.

`SOURCE-MANIFEST.json` lists shared source files and their SHA-256 hashes. Do not maintain a separate set of checking rules manually.
