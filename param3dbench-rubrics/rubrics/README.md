# Param3DBench Public Rubric Examples

**English** | [简体中文](README_zh-CN.md)

[Project README](../../README.md) · [Asset-generation specification](../../requirement.md) · [Reference images](../../references/references/)

[Param3DBench](https://www.param3dbench.com/) evaluates parameterized 3D asset generation. This package provides **15 public rubric examples for each of 200 tasks: 3,000 rules in total**. Every task covers seven categories, with one to three examples per category.

These are examples of evaluation criteria, not the complete scoring rubric. They cannot be used to reproduce a task's full Rubric score or a configuration's final benchmark score. Evaluation uses the complete rule set bound to each task by the platform.

The repository provides one reference image for each task in [references/references/](../../references/references/), matched by the three-digit task ID at the start of its filename. The shared asset-generation requirements are in [requirement.md](../../requirement.md). Consult these materials when a rule refers to the task requirements or reference image.

## Contents

```text
rubrics/
├── README.md
├── README_zh-CN.md
├── json/
│   ├── 001.json
│   └── ... 200.json
├── markdown/
│   ├── 001.md
│   └── ... 200.md
├── selected_rules.csv
├── category_counts.csv
├── summary.json
└── checksums.sha256
```

| Resource | Purpose |
| --- | --- |
| [JSON example](json/001.json) | Machine-readable task records. Three-digit filenames run from `001.json` to `200.json`. |
| [Markdown example](markdown/001.md) | Human-readable copies of the same rules, with links to their JSON records. Rule wording is preserved in its supplied language, predominantly Chinese. |
| [selected_rules.csv](selected_rules.csv) | Index of all 3,000 public rules: task, category, rule ID, relative importance and original fractional weight. |
| [category_counts.csv](category_counts.csv) | Counts for every task/category pair: source rules, eligible rules, sampling-pool rules and public rules. Upstream counts are provenance statistics; public counts can be checked against the JSON files. |
| [summary.json](summary.json) | Collection counts, method identifiers, file locations and source provenance hashes. |
| [checksums.sha256](checksums.sha256) | SHA-256 values for every other file, using paths relative to this directory. |

Both CSV files use UTF-8 with a BOM. When reading them with Python, use `encoding="utf-8-sig"`. Keep task IDs as strings to preserve their leading zeros.

The JSON and Markdown directories contain the same task IDs. A positive condition (`yes`) and its negative condition (`no`) together describe **one** rule, not two. Rule IDs are scoped to a task and this rule collection; identify a public rule by `(case_id, id)`. Do not assume that the same numeric ID in a different rule collection denotes the same statement.

## JSON fields

Each task has `case_id`, `sample_only`, `rule_count`, `dimension_counts`, `rubrics`, `importance_method` and `selection_method`. `sample_only` is true because this collection exposes examples rather than the full evaluation rubric.

Each entry in `rubrics` contains:

| Field | Meaning |
| --- | --- |
| `id` | Rule identifier within this task and collection. |
| `yes`, `no` | Positive and negative conditions, respectively. |
| `dimension` | One of the seven categories below. |
| `weight` | The original fractional source weight, retained without renormalization. |
| `importance_weight` | Relative within-category tier: core 3, important 2, optional 1. |
| `importance_label` | The corresponding supplied label: `核心`, `重要` or `可选`. |
| `importance_source` | Identifier of the tier-assignment method. |

The category values are `整体识别` (overall recognizability), `部件与数量` (parts and counts), `形状与比例` (shape and proportion), `布局与连接` (layout and connections), `颜色与材质` (color and material), `表面与细节` (surface and detail), and `结构合理性` (structural plausibility).

## Relative importance and sampling

The source supplied fractional weights rather than an explicit per-rule core/important/optional assignment. The delivered importance fields are **relative tiers derived within each source task/category**, not the source author's original importance labels or a new semantic assessment of the rule wording.

For each task/category, distinct positive weights from all its original source rules were sorted in ascending order:

1. One distinct weight: overall recognizability is core 3; every other category is important 2.
2. Two distinct weights: the larger is core 3 and the smaller is important 2.
3. Three or more distinct weights: for ascending zero-based position `i` among `n` distinct weights, the tier is `1 + floor(3 * i / n)`.

Equal weights within the same category receive the same tier. Fractional weights must not be compared across categories to infer importance. Do not recompute these tiers from only the 15 examples: their original source category may contain additional weights.

The public selection is drawn from a preselected sampling pool. Within each category, up to two rules are kept by core status, descending source weight and ascending rule ID. Third rules are then added within the 15-rule limit, prioritizing core rules, categories with fewer selected core rules, category order and rule ID. Every category retains one to three rules. This collection contains 1,533 core and 1,467 important examples.

The fractional `weight` and relative `importance_weight` are different quantities. Fractional weights have not been normalized over the public subset and must not be treated as percentages summing to a public-sample score. The method identifiers in JSON describe the algorithms; they are not release filenames or paths to scripts.

## Reading a task

Run this standard-library Python example from this directory:

```python
import json
from pathlib import Path

task = json.loads(Path("json/001.json").read_text(encoding="utf-8"))
for rule in task["rubrics"]:
    print(task["case_id"], rule["id"], rule["dimension"], rule["yes"])
```

The package requires no other archive, generator or evaluation service to read. The source-archive hashes in `summary.json` identify the upstream snapshots; those archives are not included or referenced as local dependencies. Changes of project name or archive filename do not establish that two rule collections have the same contents.

## Integrity

On systems with `sha256sum`, run `sha256sum -c checksums.sha256` from this directory. The checksum list includes the two READMEs, 200 JSON records, 200 Markdown records, two CSV files and the summary. It excludes itself.
