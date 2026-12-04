# Param3DBench 公开 Rubric 样例

[English](README.md) | **简体中文**

[项目首页](../../README_zh-CN.md) · [资产制作规范](../../requirement_zh-CN.md) · [参考图](../../references/references/)

[Param3DBench](https://www.param3dbench.com/) 用于评估参数化三维资产生成。本包为 **200 项任务各提供 15 条公开 Rubric 样例，共 3,000 条规则**。每项任务覆盖七类，每类一至三条。

这些内容是评审依据的样例，不是完整计分规则，不能据此复算任务的完整 Rubric 分数或组合最终分。正式评测采用平台为每项任务绑定的完整规则集。

仓库中的 [references/references/](../../references/references/) 为每项任务提供一张参考图，按文件名开头的三位任务编号与 Rubric 对应。通用资产制作规范见 [requirement_zh-CN.md](../../requirement_zh-CN.md)。规则涉及任务要求或参考图时，请结合这些材料理解。

## 内容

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

| 文件 | 用途 |
| --- | --- |
| [JSON 示例](json/001.json) | 机器可读任务记录，文件名为三位编号，从 `001.json` 至 `200.json`。 |
| [Markdown 示例](markdown/001.md) | 同一批规则的可读文本，附对应 JSON 链接。保留提供方的原始规则语言，以中文为主。 |
| [selected_rules.csv](selected_rules.csv) | 3,000 条公开规则的索引，包括任务、类别、规则 ID、相对重要性与原始小数权重。 |
| [category_counts.csv](category_counts.csv) | 各任务、各类别的来源、候选、抽样池和公开条数。上游条数属于来源统计；公开条数可与 JSON 核对。 |
| [summary.json](summary.json) | 数量汇总、方法标识、文件位置与来源摘要。 |
| [checksums.sha256](checksums.sha256) | 本目录其余全部文件的 SHA-256，路径相对于本目录。 |

两份 CSV 均使用带 BOM 的 UTF-8 编码，Python 读取时请使用 `encoding="utf-8-sig"`。任务编号应按字符串读取，以保留前导零。

JSON 与 Markdown 使用同一组任务编号。正向条件 `yes` 和反向条件 `no` 合计为**一条**规则。规则 ID 的作用域是对应任务与本规则集，应以 `(case_id, id)` 定位；其他规则集中的同一数字 ID 不一定表示同一条规则。

## JSON 字段

每项任务包含 `case_id`、`sample_only`、`rule_count`、`dimension_counts`、`rubrics`、`importance_method` 和 `selection_method`。`sample_only` 为 true，表示公开评审样例，而非完整评测规则。

`rubrics` 中每条规则包含：

| 字段 | 含义 |
| --- | --- |
| `id` | 本任务、本规则集内的规则 ID。 |
| `yes`、`no` | 正向、反向条件。 |
| `dimension` | 下列七类之一。 |
| `weight` | 来源中的原始小数权重，未经重新归一化。 |
| `importance_weight` | 类别内相对档位：核心 3、重要 2、可选 1。 |
| `importance_label` | 对应的 `核心`、`重要` 或 `可选` 标签。 |
| `importance_source` | 分档方法标识。 |

类别取值为：整体识别、部件与数量、形状与比例、布局与连接、颜色与材质、表面与细节、结构合理性。

## 相对分档与抽样

来源提供了小数权重，没有提供逐条核心、重要、可选档位。交付的分档字段是根据**来源中每项任务、每个类别内部的权重关系**计算的相对分档，不是提供方的原始重要性标签，也不是重新审核规则语义所得的结论。

对每项任务、每个类别的全部原始规则，将正数权重去重并升序排列：

1. 只有一种权重：整体识别为核心 3；其他类别为重要 2。
2. 两种权重：较高为核心 3，较低为重要 2。
3. 三种及以上：不同权重数为 `n`，升序位置 `i` 从 0 起，档位为 `1 + floor(3 * i / n)`。

同类别的相同权重始终同档；不能跨类别比较小数大小来推断重要性。不要只用公开的 15 条规则重新计算档位，因为原始类别中可能还包含未公开的其他权重。

公开条目从预先选定的抽样池选取。每类按核心优先、原始权重降序、规则 ID 升序保留至多两条，再在总数十五条以内补充第三条。补充时优先核心规则，再优先当前核心条数较少的类别，最后按类别顺序及规则 ID 决定。每类保留一至三条。本包包含 1,533 条核心与 1,467 条重要样例。

小数 `weight` 与相对档位 `importance_weight` 是两个不同量。小数权重没有在公开子集内重新归一化，不能将其直接当成合计为某个样例总分的百分比。JSON 中的方法标识用于说明算法，不是发布包文件名或脚本路径。

## 读取任务

在本目录执行以下 Python 标准库示例：

```python
import json
from pathlib import Path

task = json.loads(Path("json/001.json").read_text(encoding="utf-8"))
for rule in task["rubrics"]:
    print(task["case_id"], rule["id"], rule["dimension"], rule["yes"])
```

阅读本包不需要其他压缩包、生成器或评测服务。`summary.json` 中的来源压缩包摘要用于标识上游快照；这些压缩包不随本包提供，也不作为本地依赖引用。仅改变项目名或压缩包名称，不能证明两个规则集内容相同。

## 完整性

在提供 `sha256sum` 的环境中，于本目录运行 `sha256sum -c checksums.sha256`。清单覆盖两份 README、200 份 JSON、200 份 Markdown、两份 CSV 和汇总文件，不包含清单自身。
