# 参考图驱动的程序化 Blender 资产生成规范

[English](requirement.md) | **简体中文**

[项目首页](README_zh-CN.md) · [参考图](references/references/) · [公开 Rubric 样例](param3dbench-rubrics/rubrics/README_zh-CN.md) · [提交检查器](submission-checker/README_zh-CN.md)

## 阅读说明

本文分为三层：执行摘要、规范条款、查阅附录。摘要帮助安排工作，完整要求以规范条款及其引用的附录 A、B 为准。附录 C 提供参数文档示例。条款编号用于本文内部引用。

## 第一层：执行摘要

### 任务目标与交付物

根据参考图制作可编辑、可参数化重建的 Blender 三维资产，完成建模、渲染、验证与修复后提交。每件资产独立构建和验证，每次提交一件资产的 ZIP。

| 交付对象 | 核心内容 | 完整条款 |
| --- | --- | --- |
| 生成器与参数 | 单文件 `generator.py`、参数文件、几何重建、`full` 与 `geometry` 接口 | GEN-01～GEN-06、PAR-01～PAR-05 |
| 模型、贴图与工程 | 主 GLB，至少一种 FBX/OBJ；实际使用的 PBR PNG；可编辑的唯一主工程 | PKG-02、ASSET-01、ASSET-02 |
| 描述与展示 | 英文描述、八张标准渲染和至少一张特写、环绕视频、Three.js 网页 | ASSET-03、VIEW-01～VIEW-04 |
| 验证与说明 | README、实际自测的参数与命令、证据与日志、报告、SHA-256 清单 | GEN-06、VAL-01～VAL-06、REPORT-01、REPORT-02 |
| 提交 ZIP | 对应 `delivery/asset_<id>/` 的资产目录，满足条目、体积及路径等限制 | SUBMIT-01 |

完整目录见附录 A；带条件的文件只在条件成立时交付。

### 建议执行顺序

1. **确认输入和环境**：确定参考图、名称、ID 与建模边界；核对运行工具，记录实际版本。
2. **实现可重建资产**：建立几何、材质与参数，定义合法取值域、联合约束及随机性控制。
3. **验证重建接口**：完成默认配置和最少五组合法非默认配置的 geometry 自测，分别归档证据；自测边界与非法输入等情况，另行验证 full。
4. **检查交付质量**：核对模型、工程、贴图、八视图、视频、描述与网页；执行适用的随机性及历史清理验证。
5. **报告与打包**：记录结论、执行状态、未完成项和限制，核对 token、校验清单和 ZIP 限制，在时限内提交。

以上是执行建议，不规定固定执行次序。

## 第二层：规范条款

### 1. 任务与环境

#### TASK-01 · 任务目标

根据任务参考图，制作可编辑、可参数化重建的 Blender 资产，并交付下述独立资产包。完成建模、渲染、验证和修复后再提交。

#### TASK-02 · 参考图、ID 与建模范围

- 使用任务指定的参考图；未指定路径时读取工作目录中的 `reference.png`。名称与资产 ID 优先采用任务元信息；未提供时自行确定，ID 仅含英文字母、数字和下划线，并在批次内唯一。
- 按任务指定范围建模。未指定时，将图中明确边界（底座、展示台、地块或剖面底板）及其内部全部内容作为资产；没有边界时，保留主体及相连或直接承托它的部件。
- 不把边界外地面、背景、摄影棚布景、文字、水印、界面、投影、光斑或反射建成几何。透过开口看到的远景可用材质或简化背板表现。范围有歧义时保留更完整结构，在英文描述中说明依据。
- 保留主体比例、部件、材质、颜色和结构特征，合理补全不可见结构，采用真实尺度并注明推定尺寸。不得用贴有参考图的平面代替三维资产。

#### ENV-01 · 运行版本、工具与缺失处理

目标运行版本为 Blender 5.2.5 LTS。使用环境提供的 Blender、Python、`bpy`、`bmesh`、`mathutils`、`numpy` 和视频编码工具。读取参考图，运行后台构建，查看渲染图，并用支持 WebGL 的浏览器验证网页。记录实际版本和依赖；缺少工具时记录失败原因，不得声称检查通过。

### 2. 交付组织与命名

#### PKG-01 · 资产根目录与输出根目录

完整目录树见附录 A。

在工作目录生成以下结构，每件资产独立存放，不覆盖其他资产。可选文件只在实际使用时交付。

下文的资产内相对路径均以 `delivery/asset_<id>/` 为根。调用生成器时，`--output` 指定本次资产根目录，直接在其中生成 `mesh/`、`source/` 等内容，不再嵌套 `delivery/asset_<id>/`。

#### PKG-02 · 路径、文件名与材料归属

- 路径区分大小写。裸 ID 为 `<id>`，目录、主模型和主工程使用 `asset_<id>`；参数文件与报告中的资产 ID 保持一致。
- 主 GLB 固定为 `mesh/asset_<id>.glb`，主工程固定为 `source/blender/asset_<id>.blend`，两者均须完整有效。同一次配置的主工程只保存一份，不在资产根目录或其他子目录另存同名副本。确有独立用途的附加模型或工程使用不同名称，并在 README 说明用途。次级格式至少交付 FBX、OBJ 之一；OBJ 必须附 MTL。
- 标准渲染固定命名，至少包含 `detail_feature.png`；额外特写命名为 `detail_<name>.png`，`<name>` 仅含小写字母、数字和下划线。
- 单套 PNG 贴图命名为 `asset_<id>_<channel>.png`，多套为 `asset_<id>_<set>_<channel>.png`；`<set>` 仅含小写字母、数字和下划线。通道使用 `basecolor`、`normal`、`roughness`、`metalness`、`emission`、`metallicRoughness_packed`、`orm`、`ao`、`opacity`，仅交付实际使用项。
- 证据和日志分别放入 `validation/evidence/`、`validation/logs/` 下的 `build/source/cleanup/package`，按实际需要建子目录，不在 validation 顶层另设替代目录。参数与随机性证据归 build，网页、贴图与视频证据归 package，历史代码基线归 cleanup。
- 第三方网页依赖统一放入 `source/threejs/vendor/`，保持其内部文件名与引用有效。

### 3. 生成器与命令行接口

#### GEN-01 · 单文件生成逻辑与验证工具边界

将参数读取、校验、几何、贴图、导出和入口全部实现于 `generator.py`。不得将生成逻辑拆入其他 Python 文件、`.blend` 文本块或验证工具。验证工具统一放在 `validation/tools/`，只引用包内证据和运行时新建目录，不依赖其他资产或原机器临时文件。

#### GEN-02 · 参数化构建能力

提供 `build(params)`，根据参数重新构建资产，不得仅加载交付成品。参数须实际控制其描述的结果；相机、灯光、材质和纯姿态参数不能代替建模参数。内部函数名不限。

#### GEN-03 · 依赖与导入行为

生成器自包含，仅使用标准库、Blender 提供的库和包内资源，不依赖项目级 assetlib 或包外脚本。导入模块时不创建或修改场景；相机、灯光、输出目录和渲染设置由流程代码管理。

#### GEN-04 · 运行隔离条件与输出边界

生成器须能在输入目录只读且无网络的环境中运行，读取传入的包外参数路径。全部新产物（包括贴图）保存在 `--output` 指定目录内，不写死原路径或写回输入；临时文件与目录在退出前清理，不在指定输出目录外遗留新增文件或目录。输出父目录可以存在，最终目录尚不存在，由生成器创建，不生成符号链接。

#### GEN-05 · 唯一主工程及统一保存路径

`full` 和 `geometry` 均将本次配置的唯一主工程保存为 `<output>/source/blender/asset_<id>.blend`。其中 `<output>` 是 `--output` 的实际参数值。两种模式使用相同资产 ID 和相同的资产内相对路径，不在输出根目录再保存一份 `.blend`。

#### GEN-06 · 运行模式、命令与 README

必须支持的命令行接口见附录 B。

`full` 在该资产根目录生成完整交付内容；`geometry` 至少生成主工程及其所需的包内资源，无需完整模型导出、八视图或视频，必要材质处理由实现决定。README 写明参数读取、命令、依赖和 `No project-level shared library is required`。

### 4. 参数定义与合法取值域

#### PAR-01 · 参数文档结构与默认配置

编写严格 JSON `parameters.json`，禁止重复键、NaN、Infinity。

- `spec`：非空参数定义对象；也接受定义列表，列表项须有唯一 `name` 或 `key`，两者同时提供时必须一致。
- `values`：非空完整对象，参数名与 spec 一一对应；原始交付值须等于对应 `default`。嵌套值递归比较，布尔值不等于数字，浮点参数的 `1` 与 `1.0` 数值相等。
- 每项定义必须含 `type` 和显式 `default`；默认值和全部 choices 选项满足类型及所有单项约束。
- `constraints`：联合约束数组，无约束填 `[]`。所有约束同时成立；生成器也须校验并拒绝非法输入。
- `description/unit` 建议填写；可在每项参数定义内用可选的 `provenance` 说明来源或推定依据（建议使用字符串）。`provenance/title/notes/comment/examples/affects/role/effect_note` 均为说明字段，不定义合法取值域。不得将普通说明写入约束字段。

#### PAR-02 · 参数实际作用与导出角色

每个承诺的参数都应被实际使用并影响对应结果。仅影响导出的参数注明 `role: export` 和 `effect_note`，不要将其充当建模参数。

#### PAR-03 · 支持的类型

| 类型 | 值与取值域要求 |
| --- | --- |
| `integer/int` | JSON 整数，禁止 `24.0`、布尔值和小数；提供有限整数 min/max 或非空 choices。范围与步长也使用 JSON 整数；省略 step 时不另设步长限制。 |
| `float/number/double` | 有限数值，拒绝布尔值；提供有限 min/max 或非空 choices。连续值无需 step。 |
| `boolean/bool` | 仅 true/false，无需范围；可用 choices 限定。 |
| `string/str/enum` | 提供非空 choices，固定字符串用单元素 choices。 |
| `array/list` | 递归定义 items；length 约束当前层，接受非负整数或 `{ "min": n, "max": m }`；min_length/max_length 同样约束当前层。省略长度时保持默认形状。 |
| `vector/vector2/vector3/vector4` | 数值数组，数字后缀限定维数；元素须有有限范围或 choices。可显式定义 items，或用 `items: "float"` 与 item_range，或直接用外层 min/max；省略 items 时按 float 元素处理。 |
| `color/colour/rgb/rgba/color3/color4` | 字符串仅接受 `#RGB/#RGBA/#RRGGBB/#RRGGBBAA`，必须提供 choices，禁止颜色名称及函数表达式。也接受数值数组：rgb/color3 三通道、rgba/color4 四通道、color/colour 三或四通道；默认浮点通道范围 [0,1]，其他范围显式声明。 |
| `object/dict` | 用 properties 完整定义全部子字段，递归校验，不能缺项或多项。 |

#### PAR-04 · 取值域组合与嵌套规则

本条中“本节列明的形式”对应 PAR-03～PAR-05。

- min/max 包含端点且 min ≤ max；choices 不得为空或有语义重复项。固定值使用单元素 choices 或 min == max。
- 所有声明同时生效，choices 不能绕过范围或步长。step/multipleOf 必须为正有限数值；step 以 min 为起点，无 min 时以本定义 default 为起点，再无则为 0；multipleOf 以 0 为起点。
- 数组可用 `items: "float", item_range: [0,1]` 或显式子定义。外层 min/max 约束每个当前层元素，与 item_range、items 中的范围取交集；不得声明空交集。item_range 仅配合字符串 items 简写使用。
- `items: {"type":"float","count":2,"min":0,"max":1}` 表示每个元素为二维点，count 仅用于此简写；其他嵌套数组使用递归 items，不将外层 length 当作点维度。
- 数组之间需要数量关联时声明联合约束，或用 choices 列出完整合法数组。不得用隐藏条件拒绝已声明的合法组合。
- 类型与约束仅使用本节列明的形式，不使用正则 pattern 或自定义约束字段；有限选项用明确 choices 表达。

#### PAR-05 · 联合约束表达式及复杂度边界

原参数文档示例见附录 C。

联合约束使用字符串，或含 expression/rule 的对象；支持参数名、常量、下标、列表/元组、and/or/not、比较、in/not in、`+ - * / // %` 及 `abs/min/max/len/round/int/float/sqrt/cos/sin/radians`。结果必须是布尔值，逗号不能代替 and。三角函数使用弧度。禁止属性访问、赋值、导入、任意函数与幂运算；派生量展开为已有参数表达式，变量名须为可引用的 Python 标识符。

每条表达式最多 2000 字符，保持简短直接；列表/元组字面量少于 100 项；二元算术操作数绝对值不超过 `1e12`。

### 5. 模型、工程与描述

#### ASSET-01 · 网格、贴图与资源完整性

交付主 GLB 和至少一种次级模型格式。保持拓扑干净、UV 完整、真实尺度、物体缩放为 1。交付实际使用的 PBR PNG 贴图，说明通道与色彩空间。核对 GLB 内嵌贴图解码后的像素与外置贴图一致；打包通道注明对应关系。全部引用资源随包交付。

#### ASSET-02 · 可编辑主工程与后处理证据

主工程须可独立打开，包含非空网格，顶点坐标和物体变换均为有限数值。保留可编辑结构，不将修改器全部应用，清晰命名物体与集合。材质、贴图使用有效包内相对路径，不依赖包外 linked library 或资源。在配套 README 记录版本、工程组织、打开方法与后处理；若声称后处理未改变模型，提供几何、UV、法线、变换和材质比较证据。

#### ASSET-03 · 英文描述与实物一致性

`description.txt` 用英文描述实际交付资产，覆盖：

- Name、Category、Structure、Materials and colours、Style、Intended use。
- Coordinate convention：Blender Z 向上、正面朝 -Y；GLB Y 向上、正面朝 +Z。
- Real-world dimensions：X × Y × Z，单位米，1 单位 = 1 米。
- Geometry：实际三角面数、网格物体数，明确统计范围，将布尔辅助体等构建辅助对象单独说明。
- Movable / separate parts：可移动或独立部件，名称与实际网格分组一致；没有则如实说明。

先整体后部件，使用具体尺寸和材质描述；文字、网格和渲染图必须一致。

### 6. 渲染、视频与网页

#### VIEW-01 · 八个标准视角与特写

生成下列八张标准 PNG 和至少一张特写，长边至少 2048 像素，不含软件界面。

| 文件名 | 视角说明 |
| --- | --- |
| `front.png` | 正面平视。 |
| `back.png` | 背面平视。 |
| `left.png` | 左侧平视。 |
| `right.png` | 右侧平视。 |
| `top.png` | 从正上方向下俯视。 |
| `hero_45.png` | 从前右上方约 45° 方向观察的主视角，同时展示正面、右侧和顶部。 |
| `fr_low.png` | 从前右下方斜向上观察，相机低于资产中心，展示正面、右侧及底部结构。 |
| `bl_low.png` | 从后左下方斜向上观察，相机低于资产中心，展示背面、左侧及底部结构。 |

#### VIEW-02 · 取景与视觉质量

本条的坐标约定见 ASSET-03。

按上述坐标约定取景，每张标准图完整展示资产；无需复现固定相机坐标或焦距。查看全部渲染，对照参考图检查轮廓、比例、部件、结构、细节、接触、材质、颜色与光照，修复明显悬浮、穿插、缺件和错误法线。

#### VIEW-03 · 环绕视频

生成 `video/turntable.mp4`：完整匀速 360° 环绕，10–20 秒，至少 1920×1080，MP4/H.264，主体全程完整入画。

#### VIEW-04 · Three.js 网页与浏览器验证

交付 `source/threejs/` 网页工程，加载实际交付 GLB，正确显示模型与材质，支持旋转、缩放和平移。源码与依赖随包，使用相对路径，不依赖远程 CDN 或未交付文件。README 写明本地 HTTP 启动方法，实际用浏览器验证加载与交互，保存截图、结果及错误；不使用图片或另一个简化模型代替。

### 7. 随机性与代码有效性

#### RAND-01 · 随机来源与显式控制

将可解释的随机几何选择暴露为有类型、默认值、范围和约束的显式参数，不只提供总 seed。复杂纹理可用 seed、Noise、Voronoi。按外观变化、附带几何扰动、结构性生长与布局逐类记录随机来源、seed、控制对象与调用顺序依赖，无则注明；固定 seed 仍属随机性。

#### RAND-02 · 外观随机性与几何隔离验证

外观随机性不得暗改几何。实际改变纹理 seed，核对顶点、拓扑、变换、UV 不变，保存证据。共享随机序列影响后续布局时，说明并验证，或拆分随机流、改为显式参数；不要求消除所有随机变化。

#### CODE-01 · 冗余清理范围与动态行为

清理交付支持的参数范围、入口和可选流程中无效、不可达、重复或被覆盖未用的逻辑。结合静态引用、动态调用和真实路径判断；不要误删有副作用的调用、可选功能、动态分发或推进随机序列的调用，也不得删除必需参数来消除 unused 提示。

#### CODE-02 · 历史与静态扫描的结论边界

从零生成时无需制造历史或共享版本。未发生的合并标注不适用，无历史基线时说明无法核验历史等价性；不得用两次当前版本冒充前后比较。静态扫描或一次构建成功不能证明没有冗余代码。

### 8. 重建自测与历史验证

#### VAL-01 · 合法配置数量与组合支持

生成器须支持声明域内的合法参数组合，合法域至少包含默认配置及最少五组互不相同的非默认配置。各配置满足全部单项与联合约束，固定参数保持不变。

#### VAL-02 · 运行值与默认值的区分

生成器读取 `--params` 指定文件的 `values` 作为本次配置；`spec.default` 只描述默认值。变体文件仅替换 `values`，保留 `spec.default` 和其他字段，不能因合法变体不同于默认值而拒绝。

#### VAL-03 · 默认与变体 geometry 自测

提交前，用同一份生成器完成默认配置和最少五组合法变体的 geometry 自测。每组使用独立包外参数文件和新的输出目录，须正常退出并生成符合主工程要求的 `.blend`；路径统一遵循 GEN-03～GEN-06。配置必须不同，几何是否变化由参数含义决定。

#### VAL-04 · 按配置归档证据与日志

将各组参数、命令和工程证据按配置分别归档到 `validation/evidence/build/`，日志归档到 `validation/logs/build/`。每组只归档一份主工程及其依赖；默认自测工程属于独立运行证据，不在交付资产根目录另存主工程副本。

#### VAL-05 · 边界、非法输入、参数作用与 full 自测

同时自测边界、选项、相关组合、非法输入拒绝、参数实际作用及默认重建与交付一致性，另行验证 full 完整交付流程。如实记录验证范围和未覆盖项。

#### VAL-06 · 实际清理、重构或合并时的证据

实际进行清理、重构或共享代码合并时，预先保存可定位的代码、依赖、参数和输出基线；交付 diff/修改理由、可复跑命令与环境、前后真实结果，以及受影响几何、UV、法线、变换、材质和图像的比较。可选功能在开启状态验证，注明范围、分辨率、容差和未覆盖项，比较工具随包提供。

### 9. 报告、预算与批量约定

#### REPORT-01 · 检查结论与执行状态

在 `validation/report.json` 记录环境、命令、参数、逐项证据和 acceptance_boundary。适用检查只使用通过/不通过结论；未执行、工具失败、无证据均不得写通过，另记执行状态与原因。不适用项目单列并说明理由，不冒充检查结果。

#### REPORT-02 · 比较依据、校验清单与最终回复

分别记录默认重建一致性和历史清理等价性，解释明显图像/AO 差异及依据。`MANIFEST.sha256` 覆盖除自身外全部交付文件；报告只记录其他证据哈希，自身由 MANIFEST 覆盖，避免循环。最终回复列出交付路径、已执行检查、未通过或未完成项和限制，不夸大验证范围。

#### LIMIT-01 · 交付内容 token 上限

每件资产的英文描述与全部已交付 Python 脚本合计严格小于 **30,000 token**，使用 `o200k_base` 计数，包含注释、空白与通用代码。在报告记录范围和计数，不通过转移逻辑或降低质量规避。此限制针对交付内容，不是模型过程累计用量。

#### LIMIT-02 · 任务时限与截止处理

每件资产从 harness 启动任务起最多 **7200 秒**，包含推理、工具、建模、渲染、自检与报告，不额外增加收尾时间。环境预先准备；到时停止并保留已有文件，按截止产物评测。合理安排验证与修复时间，如实记录未完成内容。

#### BATCH-01 · 逐件执行与实验对照条件

逐件复用本规范，仅替换参考图、名称与 ID，使用独立工作目录和生成器，分别构建验证，可汇总至同一 delivery。Token 和时限逐件计算。无需订单规模、历史返工或已有模型复刻说明。实验方记录 harness、模型、权限、硬件、并发与评测实现；对照实验保持参考图、任务元信息、提示词及两小时时限一致。

### 10. 提交包限制

#### SUBMIT-01 · ZIP、路径、媒体与参数文档限制

- 每次提交一件资产，按上述交付目录组织，将对应的 `delivery/asset_<id>/` 资产目录打包为 ZIP。ZIP 最多 5000 条目、解压总量 2GiB；generator.py 最多 2MiB，parameters.json 最多 8MiB。
- 禁止路径穿越、隐藏路径、符号链接、特殊文件、重复路径和加密条目；提交前删除开发缓存。生成输出也不得含符号链接。
- 八标准视图外最多 16 张图片（含 detail_feature），单图最多 50MiB、总图像最多 256MiB。
- 参数文档最多 64 层、20000 节点，GLB JSON 块最多 32MiB。

## 第三层：查阅附录

### 附录 A：完整交付目录

本目录由 PKG-01 引用，属于交付接口。目录中的条件性文件只在实际使用时交付，标准视图定义见 VIEW-01。

```text
delivery/
  README.txt
  asset_<id>/
    __init__.py                  空文件
    generator.py                 唯一承担资产生成逻辑的 Python 文件
    parameters.json
    description.txt
    README.txt
    MANIFEST.sha256
    mesh/
      asset_<id>.glb
      asset_<id>.fbx              FBX 或 OBJ 至少一种
      asset_<id>.obj              选择 OBJ 时交付
      asset_<id>.mtl              交付 OBJ 时提供
    textures/
      asset_<id>_<channel>.png    单套图集；多套规则见下文
    renders/
      front.png
      back.png
      left.png
      right.png
      top.png
      hero_45.png
      fr_low.png
      bl_low.png
      detail_feature.png         至少一张特写
      detail_<name>.png          按需增加的特写
    video/turntable.mp4
    source/blender/
      asset_<id>.blend
      README.md
    source/threejs/
      index.html
      README.md
      main.js                    需要独立入口脚本时使用；也可内联在 index.html
      style.css                  需要独立主样式表时使用
      vendor/                    使用的第三方本地依赖
    validation/
      report.json
      evidence/                  按需提供；原始数据、比较结果、截图和历史基线
        build/
        source/
        cleanup/
        package/
      logs/                      按需提供；运行日志
        build/
        source/
        cleanup/
        package/
      tools/                     按需提供；随包验证脚本，不承担生产生成逻辑
```

### 附录 B：生成器命令行接口

在资产目录支持以下命令行接口：

```bash
blender --background --factory-startup --python generator.py -- --params parameters.json --output /new/output --mode full
blender --background --factory-startup --python generator.py -- --params /external/variant.json --output /new/geometry --mode geometry
```

输出根目录、写入边界、主工程路径及模式含义见 PKG-01、GEN-04～GEN-06。

### 附录 C：参数文档示例

以下示例用于说明参数文档写法；完整类型与约束要求见 PAR-01～PAR-05。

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
