# Reference-Driven Procedural Blender Asset Specification

**English** | [简体中文](requirement_zh-CN.md)

[Project README](README.md) · [Reference images](references/references/) · [Public rubric examples](param3dbench-rubrics/rubrics/README.md) · [Submission checker](submission-checker/README.md)

## How to read this document

This document has three layers: an execution summary, normative requirements, and reference appendices. The summary helps with planning; the normative requirements and the referenced Appendices A and B define the full requirements. Appendix C gives an example parameter document. Requirement IDs are used for cross-references within this document.

## Layer 1: Execution Summary

### Objective and deliverables

Create an editable, parametrically rebuildable Blender asset from the reference image, then submit it after modeling, rendering, validation, and correction. Build and validate each asset independently. Each submission contains one asset ZIP.

| Deliverable | Core contents | Full requirements |
| --- | --- | --- |
| Generator and parameters | Single-file `generator.py`, parameter document, geometry rebuild, `full` and `geometry` interfaces | GEN-01 to GEN-06, PAR-01 to PAR-05 |
| Models, textures, and project | Primary GLB, at least one FBX/OBJ, actually used PBR PNGs, one editable primary project | PKG-02, ASSET-01, ASSET-02 |
| Description and presentation | English description, eight standard renders and at least one close-up, turntable video, Three.js webpage | ASSET-03, VIEW-01 to VIEW-04 |
| Validation and documentation | README, actually run parameter/command tests, evidence and logs, report, SHA-256 manifest | GEN-06, VAL-01 to VAL-06, REPORT-01, REPORT-02 |
| Submission ZIP | The corresponding `delivery/asset_<id>/` directory, within entry, size, and path limits | SUBMIT-01 |

See Appendix A for the complete tree. Conditional files are delivered only when the relevant condition applies.

### Recommended sequence

1. **Confirm inputs and environment:** identify the reference image, name, ID, and modeling boundary; verify the tools and record their actual versions.
2. **Implement a rebuildable asset:** create the geometry, materials, and parameters; define legal domains, joint constraints, and randomness controls.
3. **Validate the rebuild interface:** run geometry self-tests for the default configuration and at least five legal non-default configurations, archiving evidence for each; also test boundaries and invalid inputs, and validate `full` separately.
4. **Check delivery quality:** inspect the model, project, textures, eight views, video, description, and webpage; perform applicable randomness and historical-cleanup validation.
5. **Report and package:** record conclusions, execution status, incomplete items, and limitations; check the token budget, manifest, and ZIP limits before submission.

The sequence is a recommendation and does not prescribe a fixed order.

## Layer 2: Normative Requirements

### 1. Task and environment

#### TASK-01 · Task objective

Create an editable, parametrically rebuildable Blender asset from the task reference image and deliver the independent asset package described below. Submit only after modeling, rendering, validation, and correction are complete.

#### TASK-02 · Reference image, ID, and modeling scope

- Use the reference image specified by the task. If no path is specified, read `reference.png` in the working directory. Prefer the task metadata for the name and asset ID; if absent, choose them. The ID may contain only ASCII letters, digits, and underscores, and must be unique within the batch.
- Follow the modeling scope specified by the task. If none is specified, treat any explicit boundary in the image (base, display platform, plot, or section slab) and everything inside it as the asset. Without a boundary, retain the main subject and parts connected to or directly supporting it.
- Do not model ground outside the boundary, background, studio set, text, watermark, interface, projection, light spot, or reflection as geometry. A distant view through an opening may be represented by a material or simplified backboard. When scope is ambiguous, retain the more complete structure and explain the basis in the English description.
- Preserve the proportions, parts, materials, colors, and structural features of the subject. Reasonably complete hidden structure, use real-world scale, and identify inferred dimensions. Do not replace a 3D asset with a plane carrying the reference image.

#### ENV-01 · Versions, tools, and missing tools

The target runtime is Blender 5.2.5 LTS. Use the provided Blender, Python, `bpy`, `bmesh`, `mathutils`, `numpy`, and video encoding tools. Read the reference image, run the build in background mode, inspect renders, and validate the webpage in a WebGL-capable browser. Record actual versions and dependencies. If a tool is missing, record the failure and do not claim that the check passed.

### 2. Package organization and naming

#### PKG-01 · Asset root and output root

See Appendix A for the complete tree.

Create the structure below in the working directory. Keep each asset independent and do not overwrite another asset. Deliver optional files only when they are actually used.

All asset-relative paths below are rooted at `delivery/asset_<id>/`. When invoking the generator, `--output` names the asset root for that run; write `mesh/`, `source/`, and other contents directly there rather than nesting another `delivery/asset_<id>/` directory.

#### PKG-02 · Paths, names, and resource ownership

- Paths are case-sensitive. The bare ID is `<id>`; the directory, primary model, and primary project use `asset_<id>`. The asset ID must match in the parameter document and report.
- The primary GLB is exactly `mesh/asset_<id>.glb`; the primary project is exactly `source/blender/asset_<id>.blend`; both must be complete and valid. Store only one primary project for a given configuration; do not save a same-named copy at the asset root or elsewhere. Additional models or projects with independent purposes must use different names and explain their purpose in README. Deliver at least one of FBX or OBJ; an OBJ must include its MTL.
- Standard renders use fixed names and must include `detail_feature.png`. Additional close-ups use `detail_<name>.png`, where `<name>` contains only lowercase letters, digits, and underscores.
- A single PNG texture set uses `asset_<id>_<channel>.png`; multiple sets use `asset_<id>_<set>_<channel>.png`, with `<set>` limited to lowercase letters, digits, and underscores. Channels are `basecolor`, `normal`, `roughness`, `metalness`, `emission`, `metallicRoughness_packed`, `orm`, `ao`, and `opacity`; deliver only channels actually used.
- Put evidence and logs under `validation/evidence/` and `validation/logs/`, using `build/source/cleanup/package` subdirectories as needed. Do not create substitute top-level validation directories. Parameter and randomness evidence belongs in `build`, webpage/texture/video evidence in `package`, and historical code baselines in `cleanup`.
- Put third-party webpage dependencies under `source/threejs/vendor/`; preserve their internal filenames and valid references.

### 3. Generator and command-line interface

#### GEN-01 · Single-file generation and validation-tool boundary

Implement parameter reading, validation, geometry, textures, export, and the entry point in `generator.py`. Do not split generation logic into other Python files, `.blend` text blocks, or validation tools. Put validation tools under `validation/tools/`; they may use package evidence and directories created at runtime, but must not depend on another asset or an original machine temporary path.

#### GEN-02 · Parametric construction

Provide `build(params)` and rebuild the asset from parameters; do not merely load a delivered finished asset. Each parameter must actually control the result it describes. Camera, lighting, material-only, and pure pose parameters cannot substitute for modeling parameters. Internal function names are unrestricted.

#### GEN-03 · Dependencies and import behavior

The generator is self-contained and may use only the standard library, Blender-provided libraries, and package resources. It must not depend on a project-level `assetlib` or scripts outside the package. Importing the module must not create or modify the scene; the workflow controls cameras, lights, output directories, and render settings.

#### GEN-04 · Isolation and output boundary

The generator must run with the input directory read-only and without network access, while reading a parameter path supplied from outside the package. All new products, including textures, must stay under the `--output` directory. Do not hard-code an original path or write back into the input. Remove temporary files and directories before exit and leave no new files or directories outside the specified output. The output parent may already exist, but the final output directory must not already exist and must be created by the generator. Do not generate symbolic links.

#### GEN-05 · Single primary project and common save path

Both `full` and `geometry` must save the single primary project for the configuration at `<output>/source/blender/asset_<id>.blend`, where `<output>` is the actual `--output` argument. Both modes use the same asset ID and asset-relative path. Do not save another copy of the same configuration's `.blend` at the output root.

#### GEN-06 · Modes, commands, and README

The required command-line interface is in Appendix B.

`full` creates the complete delivery under the asset root. `geometry` creates at least the primary project and package resources it needs; it need not create complete model exports, eight views, or video. Material processing is implementation-dependent. README must describe parameter reading, commands, dependencies, and `No project-level shared library is required`.

### 4. Parameter definitions and legal domains

#### PAR-01 · Parameter document and defaults

Write strict JSON in `parameters.json`; duplicate keys, NaN, and Infinity are forbidden.

- `spec` is a non-empty parameter-definition object. A definition list is also accepted; each item must have a unique `name` or `key`, and both fields, when present, must agree.
- `values` is a complete, non-empty object whose names match `spec` one-to-one. The original delivered values must equal the corresponding `default`. Compare nested values recursively; booleans are not numbers, while numeric `1` and `1.0` are equal for floating-point parameters.
- Every definition must contain `type` and an explicit `default`. The default and every `choices` value must satisfy the type and all single-parameter constraints.
- `constraints` is an array of joint constraints; use `[]` when there are none. All constraints apply simultaneously, and the generator must also validate and reject invalid inputs.
- `description` and `unit` are recommended. Each definition may include `provenance` as an optional explanation of origin or inference (a string is recommended). `provenance`, `title`, `notes`, `comment`, `examples`, `affects`, `role`, and `effect_note` are explanatory fields and do not define the legal domain. Do not put ordinary prose in a constraint field.

#### PAR-02 · Parameter effect and export role

Every declared parameter must be used and affect the corresponding result. A parameter that affects only export must be marked `role: export` and include `effect_note`; do not count it as a modeling parameter.

#### PAR-03 · Supported types

| Type | Value and domain requirements |
| --- | --- |
| `integer/int` | JSON integer; reject `24.0`, booleans, and fractions. Provide finite integer `min`/`max` or non-empty `choices`. Range and step also use JSON integers; omitting `step` imposes no additional step rule. |
| `float/number/double` | Finite numeric value; reject booleans. Provide finite `min`/`max` or non-empty `choices`. Continuous values do not require `step`. |
| `boolean/bool` | Only `true` or `false`; no range is required. `choices` may further restrict the value. |
| `string/str/enum` | Provide non-empty `choices`; use a one-element list for a fixed string. |
| `array/list` | Define `items` recursively. `length` applies to the current level and accepts a non-negative integer or `{ "min": n, "max": m }`; `min_length`/`max_length` likewise apply to the current level. Without a length declaration, preserve the default shape. |
| `vector/vector2/vector3/vector4` | Numeric array; the numeric suffix fixes the dimension. Elements require a finite range or `choices`. Define `items` explicitly, use `items: "float"` with `item_range`, or use outer `min`/`max`; omitted `items` means float elements. |
| `color/colour/rgb/rgba/color3/color4` | A string accepts only `#RGB/#RGBA/#RRGGBB/#RRGGBBAA` and must provide `choices`; color names and function expressions are forbidden. Numeric arrays are also accepted: three channels for `rgb`/`color3`, four for `rgba`/`color4`, and three or four for `color`/`colour`. The default floating-point channel range is [0,1]; declare other ranges explicitly. |
| `object/dict` | Define every child field recursively in `properties`; missing or extra fields are forbidden. |

#### PAR-04 · Domain composition and nesting

“Forms listed in this section” refers to PAR-03 through PAR-05.

- `min`/`max` are inclusive and `min ≤ max`. `choices` must be non-empty and semantically non-duplicated. Use one-element `choices` or `min == max` for a fixed value.
- All declarations apply simultaneously; `choices` cannot bypass a range or step. `step`/`multipleOf` must be positive finite numbers. `step` starts at `min`, or at this definition's `default` when `min` is absent, or at 0 otherwise. `multipleOf` starts at 0.
- Arrays may use `items: "float", item_range: [0,1]` or an explicit child definition. Outer `min`/`max` constrain each element at the current level and intersect with `item_range` and child ranges; an empty intersection is forbidden. `item_range` is only for the string-`items` shorthand.
- `items: {"type":"float","count":2,"min":0,"max":1}` means each element is a two-dimensional point; `count` is only valid for this shorthand. Other nested arrays use recursive `items`; the outer `length` is not a point dimension.
- When array lengths must be related, declare a joint constraint or enumerate complete legal arrays in `choices`. Do not reject a declared legal combination through a hidden condition.
- Types and constraints must use only the forms listed in this section. Do not use regular-expression `pattern` or custom constraint fields; express finite options with explicit `choices`.

#### PAR-05 · Joint constraint expressions and complexity limits

See Appendix C for a parameter-document example.

Joint constraints are strings or objects containing `expression`/`rule`. They support parameter names, constants, indexes, lists/tuples, `and`/`or`/`not`, comparisons, `in`/`not in`, `+ - * / // %`, and `abs/min/max/len/round/int/float/sqrt/cos/sin/radians`. The result must be boolean; a comma is not a substitute for `and`. Trigonometric functions use radians. Attribute access, assignment, imports, arbitrary functions, and exponentiation are forbidden. Derived quantities must be expanded into expressions over existing parameters, and variable names must be referenceable Python identifiers.

Each expression is at most 2000 characters and should remain direct. List/tuple literals contain fewer than 100 items. The absolute value of each binary arithmetic operand is at most `1e12`.

### 5. Model, project, and description

#### ASSET-01 · Mesh, textures, and resource integrity

Deliver the primary GLB and at least one secondary model format. Keep topology clean, UVs complete, scale realistic, and object scale equal to 1. Deliver the PBR PNG textures actually used and document channels and color space. Verify that pixels decoded from embedded GLB textures match the external textures; document channel packing. Deliver every referenced resource with the package.

#### ASSET-02 · Editable primary project and post-processing evidence

The primary project must open independently, contain a non-empty mesh, and have finite vertex coordinates and object transforms. Preserve editable structure; do not apply every modifier. Name objects and collections clearly. Materials and textures must use valid package-relative paths and must not depend on external linked libraries or resources. Record the version, project organization, opening method, and post-processing in the accompanying README. If claiming that post-processing did not change the model, provide comparison evidence for geometry, UVs, normals, transforms, and materials.

#### ASSET-03 · Description consistency

`description.txt` must describe the delivered asset in English and cover:

- Name, Category, Structure, Materials and colours, Style, and Intended use.
- Coordinate convention: Blender Z up with the front toward -Y; GLB Y up with the front toward +Z.
- Real-world dimensions: X × Y × Z in meters, with 1 unit = 1 meter.
- Geometry: actual triangle count and mesh-object count, with the measurement scope stated and construction helpers such as Boolean cutters described separately.
- Movable/separate parts: movable or independent parts, named consistently with the actual mesh groups; state truthfully when there are none.

Describe the whole asset before its parts, using concrete dimensions and materials. Text, meshes, and renders must agree.

### 6. Rendering, video, and webpage

#### VIEW-01 · Eight standard views and close-up

Generate the following eight standard PNGs and at least one close-up. The long edge must be at least 2048 pixels, without software UI.

| Filename | View |
| --- | --- |
| `front.png` | Level front view. |
| `back.png` | Level rear view. |
| `left.png` | Level left-side view. |
| `right.png` | Level right-side view. |
| `top.png` | View from directly above. |
| `hero_45.png` | Main view from approximately 45° front-right-above, showing front, right side, and top. |
| `fr_low.png` | From front-right-below looking upward; the camera is below the asset center and shows the front, right side, and underside. |
| `bl_low.png` | From rear-left-below looking upward; the camera is below the asset center and shows the rear, left side, and underside. |

#### VIEW-02 · Framing and visual quality

The coordinate convention is defined in ASSET-03.

Frame each standard view using that convention and show the entire asset. No fixed camera coordinates or focal length are required. Inspect every render against the reference image for silhouette, proportions, parts, structure, details, contact, materials, colors, and lighting. Correct obvious floating, interpenetration, missing-part, and normal errors.

#### VIEW-03 · Turntable video

Generate `video/turntable.mp4`: a complete, uniform-speed 360° turntable, 10–20 seconds, at least 1920×1080, MP4/H.264, with the subject fully in frame throughout.

#### VIEW-04 · Three.js webpage and browser validation

Deliver a `source/threejs/` webpage project that loads the actual delivered GLB, displays the model and materials correctly, and supports rotation, zoom, and pan. Deliver source and dependencies with the package, use relative paths, and do not rely on a remote CDN or an undelivered file. README must give local HTTP startup instructions. Actually validate loading and interaction in a browser and save screenshots, results, and errors. Do not replace the model with an image or another simplified model.

### 7. Randomness and code validity

#### RAND-01 · Random sources and explicit controls

Expose explainable random geometric choices as typed parameters with defaults, ranges, and constraints; do not provide only one global seed. Complex textures may use seed, Noise, or Voronoi. Record random sources, seeds, controlled objects, and call-order dependencies separately for appearance changes, incidental geometric perturbations, structural growth, and layout; state when none apply. A fixed seed is still randomness.

#### RAND-02 · Appearance randomness and geometric isolation

Appearance randomness must not silently change geometry. Change a texture seed in an actual run and verify that vertices, topology, transforms, and UVs are unchanged; save evidence. If a shared random stream affects later layout, explain and validate it, or split the streams/use explicit parameters. Eliminating every random change is not required.

#### CODE-01 · Dead-code cleanup and dynamic behavior

Clean invalid, unreachable, duplicated, or overwritten-unused logic within the supported parameter ranges, entry points, and optional workflows. Judge using static references, dynamic calls, and actual paths. Do not remove calls with side effects, optional features, dynamic dispatch, or calls that advance a random sequence. Do not delete required parameters merely to silence an unused warning.

#### CODE-02 · Limits of historical and static conclusions

When generating from scratch, do not fabricate history or shared versions. Mark an unapplied merge as not applicable; without a historical baseline, state that historical equivalence cannot be checked. Do not present two runs of the current version as a before/after comparison. A static scan or one successful build cannot prove that redundant code is absent.

### 8. Rebuild self-tests and historical validation

#### VAL-01 · Legal configuration count and combinations

The generator must support legal combinations within the declared domains. The legal domain must contain the default configuration and at least five mutually different non-default configurations. Every configuration must satisfy all single-parameter and joint constraints, while fixed parameters remain fixed.

#### VAL-02 · Runtime values versus defaults

The generator reads `values` from the file passed by `--params` for the current configuration; `spec.default` describes only the default. A variant file replaces only `values`, keeps `spec.default` and all other fields, and must not be rejected because a legal variant differs from the default.

#### VAL-03 · Default and variant geometry self-tests

Before submission, use the same generator to run geometry self-tests for the default and at least five legal variants. Use an independent package-external parameter file and a new output directory for each configuration. Each run must exit normally and create a `.blend` meeting the primary-project requirements; paths must follow GEN-03 to GEN-06. Configurations must differ; whether geometry changes depends on parameter semantics.

#### VAL-04 · Evidence and logs by configuration

Archive each configuration's parameters, command, and project evidence under `validation/evidence/build/`, and logs under `validation/logs/build/`. Archive only one primary project and its dependencies per configuration. The default self-test project is independent run evidence and must not be saved as another primary-project copy under the delivered asset root.

#### VAL-05 · Boundaries, invalid input, parameter effects, and full self-test

Also test boundaries, choices, related combinations, rejection of invalid input, actual parameter effects, and consistency between the default rebuild and the delivery. Validate the complete `full` workflow separately. Record the actual coverage and all untested areas honestly.

#### VAL-06 · Evidence for actual cleanup, refactoring, or merging

When actually cleaning up, refactoring, or merging shared code, first save identifiable code, dependency, parameter, and output baselines. Deliver the diff/reason, reproducible commands and environment, real before/after results, and comparisons for affected geometry, UVs, normals, transforms, materials, and images. Validate optional features in their enabled state and state scope, resolution, tolerance, and untested areas. Include comparison tools with the package.

### 9. Reports, budgets, and batches

#### REPORT-01 · Check conclusions and execution status

Record environment, commands, parameters, itemized evidence, and `acceptance_boundary` in `validation/report.json`. Applicable checks use only pass/fail conclusions. An unexecuted check, tool failure, or missing evidence must not be marked pass; record its execution status and reason separately. List not-applicable items with reasons and do not present them as check results.

#### REPORT-02 · Comparison basis, manifest, and final response

Record default-rebuild consistency and historical-cleanup equivalence separately. Explain clear image/AO differences and their basis. `MANIFEST.sha256` covers every delivered file except itself; the report records hashes for other evidence, while the manifest covers the report itself to avoid a cycle. The final response lists the delivery path, executed checks, failed or incomplete items, and limitations without overstating coverage.

#### LIMIT-01 · Delivery token limit

For each asset, the English description and all delivered Python scripts together must be strictly below **30,000 tokens**, counted with `o200k_base`, including comments, whitespace, and common code. Record the scope and count in the report. Do not evade the limit by moving logic or reducing quality. This limit applies to delivered content, not cumulative model-process usage.

#### LIMIT-02 · Time limit and cutoff

Each asset has at most **7200 seconds** from harness start, including inference, tools, modeling, rendering, self-tests, and reporting; no extra closeout time is added. Prepare the environment beforehand. At the deadline, stop and retain the available output, then evaluate the cutoff output. Plan validation and correction time reasonably and report incomplete work honestly.

#### BATCH-01 · Per-asset execution and experiment controls

Reuse this specification per asset, changing only the reference image, name, and ID. Use an independent working directory and generator for each asset and build/validate them separately; they may be aggregated into one delivery. Compute token and time limits per asset. No explanation of order size, historical rework, or reproduction of an existing model is required. The experimenter must record the harness, model, permissions, hardware, concurrency, and evaluation implementation. Controlled experiments keep the reference image, task metadata, prompt, and two-hour limit consistent.

### 10. Submission package limits

#### SUBMIT-01 · ZIP, path, media, and parameter-document limits

- Submit one asset per submission, using the delivery tree above, and package the corresponding `delivery/asset_<id>/` directory as a ZIP. The ZIP may contain at most 5000 entries and 2 GiB uncompressed; `generator.py` may be at most 2 MiB and `parameters.json` at most 8 MiB.
- Path traversal, hidden paths, symbolic links, special files, duplicate paths, and encrypted entries are forbidden. Remove development caches before packaging. Generated output may not contain symbolic links either.
- Outside the eight standard views, include at most 16 images, including `detail_feature`; each image is at most 50 MiB and all images together at most 256 MiB.
- The parameter document is at most 64 levels and 20,000 nodes; the GLB JSON chunk is at most 32 MiB.

## Layer 3: Reference Appendices

### Appendix A: Complete delivery tree

This tree is the delivery interface referenced by PKG-01. Conditional files are delivered only when actually used. Standard views are defined in VIEW-01.

```text
delivery/
  README.txt
  asset_<id>/
    __init__.py                  empty file
    generator.py                 the only Python file responsible for generation
    parameters.json
    description.txt
    README.txt
    MANIFEST.sha256
    mesh/
      asset_<id>.glb
      asset_<id>.fbx              at least FBX or OBJ
      asset_<id>.obj              when OBJ is selected
      asset_<id>.mtl              required with OBJ
    textures/
      asset_<id>_<channel>.png    one texture set; see PKG-02 for multiple sets
    renders/
      front.png
      back.png
      left.png
      right.png
      top.png
      hero_45.png
      fr_low.png
      bl_low.png
      detail_feature.png         at least one close-up
      detail_<name>.png          additional close-up as needed
    video/turntable.mp4
    source/blender/
      asset_<id>.blend
      README.md
    source/threejs/
      index.html
      README.md
      main.js                    use when a separate entry script is needed; may also be inline in index.html
      style.css                  use when a separate main stylesheet is needed
      vendor/                    local third-party dependencies
    validation/
      report.json
      evidence/                  optional raw data, comparisons, screenshots, and historical baselines
        build/
        source/
        cleanup/
        package/
      logs/                      optional execution logs
        build/
        source/
        cleanup/
        package/
      tools/                     optional package validation scripts; not production generation logic
```

### Appendix B: Generator command-line interface

The asset directory must support:

```bash
blender --background --factory-startup --python generator.py -- --params parameters.json --output /new/output --mode full
blender --background --factory-startup --python generator.py -- --params /external/variant.json --output /new/geometry --mode geometry
```

The output root, write boundary, primary-project path, and mode semantics are defined by PKG-01 and GEN-04 to GEN-06.

### Appendix C: Parameter-document example

The following illustrates the parameter-document format; the complete type and constraint requirements are in PAR-01 to PAR-05.

```json
{
  "values": {"width": 2.0, "offset": [0.0, 0.0, 0.0]},
  "spec": {
    "width": {"type": "float", "default": 2.0, "min": 1.0, "max": 3.0, "provenance": "Estimated from reference proportions"},
    "offset": {"type": "vector3", "default": [0.0, 0.0, 0.0], "min": -1.0, "max": 1.0}
  },
  "constraints": ["abs(offset[0]) <= width / 2"]
}
```
