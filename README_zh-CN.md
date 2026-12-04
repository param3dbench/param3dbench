<p align="center">
  <img src="assets/readme/param3dbench-mark.svg" width="64" height="64" alt="Param3DBench" />
</p>

<h1 align="center">Param3DBench</h1>

<p align="center"><strong>面向编程智能体的参数化 3D 资产生成基准</strong></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

<p align="center">
  <a href="https://www.param3dbench.com/"><img src="assets/readme/project-page.svg" height="32" alt="项目主页" /></a>
  <a href="https://www.param3dbench.com/#leaderboard"><img src="assets/readme/leaderboard.svg" height="32" alt="榜单" /></a>
  <a href="https://www.param3dbench.com/submission"><img src="assets/readme/submission.svg" height="32" alt="提交指南" /></a>
</p>

<p align="center">
  <a href="#task-workflow">任务与流程</a> ·
  <a href="#rubric-and-editing">Rubric 与参数编辑</a> ·
  <a href="#evaluation">评测与系统比较</a> ·
  <a href="#resources">项目资料</a> ·
  <a href="#citation">项目引用</a>
</p>

---

<table align="center">
  <tr>
    <td align="center" width="280"><strong>200</strong><br />资产生成任务</td>
    <td align="center" width="280"><strong>5</strong><br />每题固定编辑目标</td>
    <td align="center" width="280"><strong>1,000</strong><br />参数编辑</td>
  </tr>
</table>

<p align="center">
  <a href="https://www.param3dbench.com/#overview"><img src="assets/readme/reference-to-asset.zh.png" width="840" alt="参考图经 Harness × LLM 生成参数化推车资产" /></a>
</p>

<a id="task-workflow"></a>

一辆木制推车的渲染图可以很接近参考图。要判断它能否继续用于设计，还可以做两次编辑：调大车轮，观察轮轴是否仍对准轮心；降低顶篷，观察支架是否随之缩短。第一次渲染展示的是模型在默认配置下的外观，后续编辑则揭示了生成代码如何组织部件之间的关系。

**Param3DBench** 以此评估编程智能体从单张参考图生成可编辑三维资产的能力。基准包含 **200 道资产生成任务**，每题设置 **5 个固定编辑目标**，共 **1,000 项参数编辑**。


## 🧩 任务设置与评测流程

每道题提供一张参考图和一份统一的制作规范。参评系统编写 Blender 生成器，定义可调参数，并交付可重建的默认模型、可编辑工程和多视图渲染。任务既包括花瓶、咖啡机等单件物体，也包括海岸灯塔与守塔人小屋这样的组合场景。随着建模范围从器物扩展到场景，系统还需要处理建筑、地面与陈设之间的空间关系。

评测先核验默认资产，再从同一默认配置独立执行五项编辑。同一道题的所有参评系统面对相同的编辑目标，方便在相同条件下比较生成结果。

<a id="rubric-and-editing"></a>

## 🔎 任务级 Rubric 与参数化编辑验证

**任务专属 Rubric：把参考图中的要求落实到可观察的部件。** 以青瓷茶壶为例，“壶盖覆盖顶部开口”和“盖钮呈黄铜色金属外观”是两条独立的检查项。前者可从壶盖与壶口的接合位置判断，后者则看盖钮的颜色和表面反光。一把茶壶可以在形体上还原准确，却遗漏盖钮的材质特征。逐项判定能让读者从评测结果追溯到具体差异。基准为每题选取了 15 条 Rubric 样例，共 3,000 条；正式评测使用该题的完整规则集。

<p align="center">
  <a href="https://www.param3dbench.com/#rubric"><img src="assets/readme/teapot.jpg" width="440" alt="青瓷茶壶参考图：壶盖、黄铜盖钮与梅花纹样" /></a>
  <br />
  <sub><a href="https://www.param3dbench.com/#rubric">查看交互 Rubric 案例 ↗</a></sub>
</p>

**参数化编辑：在模型发生变化后检验其结构。** 在面包店场景中，罐子架默认为六层。将层数分别设为四层和七层，重新运行生成器，再从相同视角比较层板数量、间距和罐子位置。如果层板数量正确，罐子却悬在两层之间，就能定位到具体问题：层数参数已经生效，陈列物的位置仍沿用默认布局。

<p align="center">
  <a href="https://www.param3dbench.com/#parameter-editing"><img src="assets/readme/shelf-edits.zh.png" width="840" alt="罐子架同机位对照：默认六层、编辑为四层、编辑为七层" /></a>
  <br />
  <sub><a href="https://www.param3dbench.com/#parameter-editing">查看参数编辑案例 ↗</a></sub>
</p>

<a id="evaluation"></a>

## 📊 评测维度与系统比较

| 评测项 | 回答的问题 |
| --- | --- |
| Rubric 逐项评审 | 这道题要求的部件、数量、位置和外观特征，哪些得到了还原？ |
| 默认资产视觉质量 | 对照参考图与多视图，视觉语言模型（VLM）如何评价结构、颜色、材质、穿模和比例？ |
| 参数化编辑 | 指定的变化是否发生？编辑后的部件连接、支撑关系和视觉质量如何？ |
| 独立人工评审 | 从多个角度观看渲染图与转台视频，整件资产在人眼看来有多真实？ |

Param3DBench 以 **Harness × LLM** 为比较单位。LLM 理解任务并编写代码，Harness 组织工具调用、运行 Blender，并将执行结果反馈给模型。固定 LLM、更换 Harness，可以观察执行框架如何影响同一模型的交付表现；固定 Harness、更换 LLM，则可以比较不同模型在相同工作流程下还原资产与实现编辑的能力。

<a id="resources"></a>

## 📦 项目资料

| 资源 | 入口 |
| --- | --- |
| 统一制作规范 | [简体中文](requirement_zh-CN.md) · [English](requirement.md) |
| 200 项任务参考图 | [浏览参考图](references/references/) |
| 3,000 条公开 Rubric 样例 | [简体中文](param3dbench-rubrics/rubrics/README_zh-CN.md) · [English](param3dbench-rubrics/rubrics/README.md) |
| 本地提交检查器 | [简体中文](submission-checker/README_zh-CN.md) · [English](submission-checker/README.md) |
| 提交指南 | [网站提交页面 ↗](https://www.param3dbench.com/submission) |

<a id="citation"></a>

## 📖 项目引用

如在研究中使用 Param3DBench，可用以下 BibTeX 引用本项目：

```bibtex
@misc{param3dbench,
  title = {{Param3DBench}: A Benchmark for Parameterized 3D Asset Generation},
  url   = {https://www.param3dbench.com/}
}
```
