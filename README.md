<p align="center">
  <img src="assets/readme/param3dbench-mark.svg" width="64" height="64" alt="Param3DBench" />
</p>

<h1 align="center">Param3DBench</h1>

<p align="center"><strong>A benchmark for coding agents to generate parameterized 3D assets</strong></p>

<p align="center"><strong>English</strong> · <a href="README_zh-CN.md">简体中文</a></p>

<p align="center">
  <a href="https://www.param3dbench.com/"><img src="assets/readme/project-page.svg" height="32" alt="Project page" /></a>
  <a href="https://www.param3dbench.com/#leaderboard"><img src="assets/readme/leaderboard.svg" height="32" alt="Leaderboard" /></a>
  <a href="https://www.param3dbench.com/submission"><img src="assets/readme/submission.svg" height="32" alt="Submission guide" /></a>
</p>

<p align="center">
  <a href="#task-workflow">Tasks & workflow</a> ·
  <a href="#rubric-and-editing">Rubrics & parameter editing</a> ·
  <a href="#evaluation">Evaluation & system comparison</a> ·
  <a href="#resources">Resources</a> ·
  <a href="#citation">Citation</a>
</p>

---

<table align="center">
  <tr>
    <td align="center" width="280"><strong>200</strong><br />Asset-generation tasks</td>
    <td align="center" width="280"><strong>5</strong><br />Fixed editing targets per task</td>
    <td align="center" width="280"><strong>1,000</strong><br />Parameter edits</td>
  </tr>
</table>

<p align="center">
  <a href="https://www.param3dbench.com/#overview"><img src="assets/readme/reference-to-asset.en.png" width="840" alt="A reference image is turned into a parameterized cart by a Harness × LLM configuration" /></a>
</p>

<a id="task-workflow"></a>


A wooden cart can look very close to its reference image in a render. To see whether it can support further design work, try two edits: enlarge the wheels and check whether the axles still align with their centers; lower the canopy and check whether its supports shorten accordingly. The first render shows the model's appearance under its default configuration. Subsequent edits reveal how the generated code organizes relationships between components.

**Param3DBench** evaluates coding agents' ability to generate editable 3D assets from a single reference image. The benchmark contains **200 asset-generation tasks**, each with **5 fixed editing targets**, for a total of **1,000 parameter edits**.

## 🧩 Tasks and evaluation workflow

Each task provides a reference image and a shared set of asset-generation requirements. The participating system writes a Blender generator, defines adjustable parameters, and delivers a reconstructable default model, an editable project, and multi-view renders. Tasks range from individual objects, such as vases and espresso machines, to combined scenes, such as a coastal lighthouse and its keeper's cottage. As the modeling scope expands from objects to scenes, systems must also handle spatial relationships between buildings, the ground, and furnishings.

Evaluation first checks the default asset, then performs five edits independently from the same default configuration. All systems receive the same editing targets for a given task, allowing their outputs to be compared under the same conditions.

<a id="rubric-and-editing"></a>

## 🔎 Task-specific rubrics and parameter-edit validation

**Task-specific rubrics: turn reference-image requirements into observable components.** For a celadon teapot, “the lid covers the top opening” and “the lid knob has a brass-colored metallic appearance” are two separate checks. The first can be judged from the fit between the lid and the opening; the second from the knob's color and surface reflections. A teapot may reproduce the shape accurately while missing the knob's material characteristics. Item-by-item judgments let readers trace evaluation results back to specific differences. The benchmark selects 15 rubric examples per task, totaling 3,000 examples; formal evaluation uses each task's complete rule set.

<p align="center">
  <a href="https://www.param3dbench.com/#rubric"><img src="assets/readme/teapot.jpg" width="440" alt="Celadon teapot reference: lid, brass knob, and plum-blossom decoration" /></a>
  <br />
  <sub><a href="https://www.param3dbench.com/#rubric">Explore the interactive rubric example ↗</a></sub>
</p>

**Parameter editing: check the structure after the model changes.** In the bakery scene, the jar shelf has six levels by default. Set it to four and seven levels, rerun the generator, and compare shelf counts, spacing, and jar positions from the same camera view. If the shelf count is correct but jars float between levels, the issue is specific: the level-count parameter has taken effect, while the displayed objects still use the default layout.

<p align="center">
  <a href="https://www.param3dbench.com/#parameter-editing"><img src="assets/readme/shelf-edits.en.png" width="840" alt="Same-camera shelf comparison: six default levels, edited to four levels, and edited to seven levels" /></a>
  <br />
  <sub><a href="https://www.param3dbench.com/#parameter-editing">Explore the parameter-editing examples ↗</a></sub>
</p>

<a id="evaluation"></a>

## 📊 Evaluation dimensions and system comparison

| Evaluation component | Question it answers |
| --- | --- |
| Item-by-item rubric review | Which required components, counts, positions, and appearance features have been reproduced? |
| Default-asset visual quality | Comparing the reference image with multiple rendered views, how does a vision-language model (VLM) assess structure, color, material, intersections, and proportion? |
| Parameter editing | Did the specified change occur? How are component connections, support relationships, and visual quality affected by the edit? |
| Independent human review | Viewed from multiple angles through renders and turntable videos, how realistic does the complete asset look to people? |

Param3DBench compares **Harness × LLM** configurations. The LLM understands the task and writes code; the Harness organizes tool calls, runs Blender, and feeds execution results back to the model. Holding the LLM fixed while changing the Harness shows how execution frameworks affect the same model's deliverables. Holding the Harness fixed while changing the LLM compares different models' ability to reproduce assets and implement edits within the same workflow.

<a id="resources"></a>

## 📦 Project resources

| Resource | Access |
| --- | --- |
| Shared asset-generation requirements | [English](requirement.md) · [简体中文](requirement_zh-CN.md) |
| Reference images for 200 tasks | [Browse reference images](references/references/) |
| 3,000 public rubric examples | [English](param3dbench-rubrics/rubrics/README.md) · [简体中文](param3dbench-rubrics/rubrics/README_zh-CN.md) |
| Local submission checker | [English](submission-checker/README.md) · [简体中文](submission-checker/README_zh-CN.md) |
| Submission guide | [Website submission page ↗](https://www.param3dbench.com/submission) |

<a id="citation"></a>

## 📖 Citation

If you use Param3DBench in your research, you can cite the project using the following BibTeX entry:

```bibtex
@misc{param3dbench,
  title = {{Param3DBench}: A Benchmark for Parameterized 3D Asset Generation},
  url   = {https://www.param3dbench.com/}
}
```
