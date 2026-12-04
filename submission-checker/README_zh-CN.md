# Param3DBench 程序化检查器

[English](README.md) | **简体中文**

[项目首页](../README_zh-CN.md) · [资产制作规范](../requirement_zh-CN.md) · [检查器入口](check_submission.py) · [依赖清单](requirements.txt)

本包与完整资产评测平台共用实现，不调用模型、不产生数值评分。面向资产生成 Agent 的 requirement 由使用方单独提供，不包含在检查器包内；本文件说明检查工具的使用方法、覆盖范围和环境限制。固定内部函数名不是要求。

本工具用于自有资产的本机自检，直接启动本机 Blender。支持 Windows、macOS、Linux 的本机执行方式，不要求 Linux namespace、unshare、mount 或管理员挂载权限。仅运行自己的生成器；工作目录副本不是操作系统沙箱。

依赖：Python 3.10–3.13、本机 Blender、Pillow 11.3.0、PATH 中的 ffprobe。建议使用与资产制作一致的 Blender 版本；本版使用 Linux Python 3.10 与 3.13 实际验证，Blender 为 5.2.5；3.11/3.12 未逐版实测，Windows/macOS 尚未完成实机验证。图片签名检查不再导入 Python 3.13 已移除的 imghdr。

```bash
python -m pip install -r requirements.txt
python scripts/submission_check/preflight.py --blender /path/to/blender
python check_submission.py /path/to/submission.zip --out /new/report --blender /path/to/blender
```

Windows PowerShell 示例（路径替换为实际位置）：

```powershell
py -3.12 -X utf8 check_submission.py "C:\assets\submission.zip" --out "C:\reports\new-report" --blender "C:\Program Files\Blender Foundation\Blender\blender.exe"
```

macOS 可用 `--blender /Applications/Blender.app/Contents/MacOS/Blender`。`--blender-root` 作为兼容选项仍接受含 `blender` 或 `blender.exe` 的目录，与 `--blender` 二选一。预检只验证依赖和 Blender 可启动，不执行资产。

不传 Blender 参数时仅执行静态检查；因重建未执行，整体返回 fail/1：

```bash
python check_submission.py /path/to/submission.zip --out /new/report-static
```

每次提交一件资产，ZIP 内必须保留 `asset_<id>/`（可位于 `delivery/` 下）。资产内容直接平铺在 ZIP 根目录或 `delivery/` 下，会在解压和运行前拒绝。也可直接传入 `asset_<id>` 目录或含单资产的 delivery 目录。报告目录必须位于输入目录之外且尚不存在。

每次 Blender 命令使用独立的输入副本和输出目录，通过原始 CLI 传入独立参数文件；不修改用户原输入。本机运行不提供网络隔离、系统文件只读挂载或沙箱资源限制；输入副本以运行前后内容哈希和目录记录检查完整性，修改、删除或新增文件都会不通过。

参数必须提供完整 values、type/default、可抽样合法域和机器可验证的 constraints。提交 values 必须等于默认值，不补齐缺项。参数定义中的 provenance 是可选来源说明，不参与约束校验或抽样。建模参数允许填写可选 `effect_note`，该说明不改变抽样类别。标注 `role: "export"` 的参数必须提供非空字符串 `effect_note`；这类参数不得作为建模参数，也不参与 geometry 变体的抽样和变体容量计算。所有未标注为 export 的顶层参数按建模参数处理。五组合法且不同的完整配置只在建模参数域中抽样，导出参数保持默认值并仍参与联合约束校验，然后执行默认及五组 geometry 重建，共六次。每次读取独立包外参数文件，保留 spec.default，仅替换建模参数的 values。构建失败不换样；不以几何是否变化判定参数语义。

这条角色规则只决定抽样资格和变体中保持不变的导出参数；静态/动态检查仍不证明每个建模参数实际被生成器读取、影响了其声明的结果，也不认证 `effect_note` 描述真实。参数语义与效果需要单独审查和证据。

抽样按参数名排序，种子固定为 `20261130`，最多尝试 1000 个候选；未使用完整数组 choices 时，数组抽样保持默认形状。逐组校验单项及联合约束，排除默认配置和语义重复配置。预算内选不足五组则不通过，这不证明合法域为空。每条联合约束最多 128 个语法树节点；步长与倍数校验允许格点商相对最近整数最多 `1e-7` 的误差。这些实现细节仅在工具文档说明。

report.json 包含版本、规范哈希（检查器源码目录中存在 requirement-unified.md 时记录其哈希，否则为 null）；发行包不含 requirement，正常运行不依赖它。报告还包含稳定 rule_id、覆盖范围及未执行项。work/runtime 保留参数计划、每组参数、工程、几何快照和命令日志。0=pass（通过），1=fail（不通过）；仅通过才继续评分。格式错误、资源不足、未知约束、检查未完成及接入错误均不通过，报告保留原因和执行状态。命令行用法错误返回 2，不是第三种检查结论。

## 检查范围

| 自动检查 | 内容 |
| --- | --- |
| DELIVERY.FILES | 非空 generator、parameters、主 GLB、八标准 PNG、detail_feature 和 turntable.mp4。 |
| PARAM.PARSE / VALUES / REBUILD_READY | 严格 JSON、完整默认值、递归类型与合法域、联合约束、五组只变化建模参数的合法配置。 |
| CODE.SYNTAX / DEPENDENCY / IMPORT | 语法、顶层强制 assetlib 依赖、独立 Blender 导入异常及物体/网格/变换/UV 副作用；内部函数名不限。 |
| MODEL.PRIMARY / STRUCTURE / RUNTIME | 优先规定主名，无主名仅允许唯一候选回退；GLB 2.0 头和 JSON 块，Blender 导入及非空有限网格。无法定位主模型则不通过。 |
| MEDIA.PNG / VIDEO | 每张 PNG 签名、尺寸、完整解码，视频封装、编码、尺寸、时长；附加 .PNG 同样解码，其他渲染图格式不通过。 |
| BUILD.DEFAULT / VARIANT.1–5 / FIVE | 原始 CLI 默认加五次 geometry 重建，指定输出内新工程可独立打开且几何非空有限；检查整个命令任务目录中的越界残留、输入改动、符号链接、特殊文件及检查器必需文件。 |

自动通过不替代完整目录、描述材料、源工程可编辑性、材质、网页、视觉、参数效果、非法输入拒绝、全域正确性、full 媒体、MANIFEST/token、历史等价性、冗余代码和任务耗时的专项或人工验收。

生成规范要求 full/geometry 均将唯一主工程写入 `<output>/source/blender/asset_<id>.blend`，不重复保存同一次配置的主工程。以下定位与回退规则用于兼容已有产品；检查器接受某种布局不代表建议 Agent 生成该布局。附加 GLB/blend 可以被检查器接受，空主文件不得由附加文件顶替。

geometry 重建的主工程按以下顺序选择：优先 `--output/source/blender/asset_<id>.blend`，其次 `--output/asset_<id>.blend`。两处均不存在时，接受输出目录内唯一的同名工程；没有同名工程时，仅接受唯一的 `.blend` 候选。允许附加工程及其他目录中的同名副本；按优先级选中的主工程为空、损坏或不含非空有限几何时检查不通过，不得回退到附加工程。仍无法唯一定位时检查不通过。

## 环境与接入限制

- 默认配置及五组合法变体仅运行 geometry，不运行 full、浏览器或模型服务。
- 每条 Blender 命令最多 7200 秒，单资产运行组最多 21000 秒；超时中断本次命令。没有沙箱的内存、单文件、临时空间及文件句柄配额，不认证逃逸或驻留后台进程行为。
- 接入 ZIP 最多 5000 条目、解压总量 2GiB；generator.py 最多 2MiB，parameters.json 最多 8MiB。
- 禁止路径穿越、隐藏路径、符号链接、特殊文件、重复路径和加密条目；提交前删除开发缓存。生成输出也不得含符号链接。
- 八标准视图外最多 16 张图片（含 detail_feature），单图最多 50MiB、总图像最多 256MiB。
- 参数文档最多 64 层、20000 节点，GLB JSON 块最多 32MiB；超限或触发图片像素保护均不能通过。

## 生成输出边界

本机自检在每次 Blender 命令前后审计整个 `job/`：输入副本、`tmp/`、HOME、缓存、Blender 配置目录和任务根目录。输入文件比对内容 SHA-256、大小、权限、修改时间及文件身份；非输出位置新增、删除或变更文件/目录均不通过。正常临时文件须在命令结束前清理。启动时显式关闭 Python 字节码写入，并禁用 Blender 自动缩略图/扩展缓存位置，避免正常导入和保存产生检查器自身残留；不对可写缓存目录豁免。

`job/output/` 内只有传给 `--output` 的产物子目录及本次检查器文件允许存在；`runtime-started` 和 `parameters.json` 必须存在且内容不变，探针成功时必须有结果文件。输出链接、特殊文件、删除输出根目录或替换日志文件也不通过。日志内容允许由 Blender 写入，其文件身份和类型仍检查。保留 64 层、20000 条目的有界扫描，扫描异常按失败报告。

审计在父进程中执行，证据写入任务目录旁的 `<job-name>-output-boundary.json`。报告的 `execution` 标明 `backend: local`、`os_sandbox: false`、`output_audit_scope: command-job-tree`。审计检查命令结束时的状态，不记录创建后已删除的历史；不扫描任务目录之外的整台电脑，不抵御恶意并发篡改或脱离的后台进程。本工具仍只用于自有可信代码，不是操作系统沙箱。

平台上传检查与本机工具共用静态规则、参数抽样、探针和重建判定。平台另用 Linux 隔离执行适配器，因此其环境与输出边界限制更强；本机通过不等于保证平台隔离环境也能通过。

## 回归与重打包

以下命令均无需平台服务或数据库：

```bash
python3 -m unittest discover -s scripts -p test_submission_release.py -v
python3 -m unittest discover -s scripts -p test_parameter_policy.py -v
python3 scripts/build_submission_checker.py --out /new/release-directory
```

## 模块边界

scripts/submission_check 中的规则、抽样及重建判定由平台和 CLI 共用。发行包包含 `local_runtime.py` 本机执行器和 `local_output.py` 输出目录检查，不包含平台的 `platform_runtime.py`、沙箱、进程守卫或根文件系统审计模块。平台数据集目录、评分阶段、评分证据和模型输入包制作也不在发行包中。

v11（20261204）将合法非默认变体从四组提高为五组，执行默认加五组共六次 geometry 重建；只有四组非默认配置的合法域不通过。报告使用 BUILD.VARIANT.1–5 与 BUILD.FIVE，检查策略为 submission-admission-v9，参数定义策略保持 parameter-values-v9。发行包继续不含 requirement。保留 v10 的任务目录边界审计与 imghdr 兼容修复。此前平铺输入拒绝与 effect_note 修正保留。相机移动、空数组未知子类型和附加 BMP 等原版也未检出的问题不新增检查；不恢复 full、网页、MANIFEST/token、非法参数用例或固定 build 函数名要求。检查范围以本文件表格为准。

SOURCE-MANIFEST.json 列出共享源文件与 SHA-256。不要手工维护另一套检查规则。
