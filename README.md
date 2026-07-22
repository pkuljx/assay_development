# assay-development

把一个蛋白靶点，转化为**有文献证据支撑、按作用模式(modality)定制**的药物发现实验方案。

这是一个 [Claude Code](https://claude.com/claude-code) skill：确定性的 Python 脚本负责可复现的硬数据（检索、下载、分节、本体字典匹配、序列比对），Claude 负责语义判断（提取、精选、解释），最终产出**自包含的 HTML 报告**（无需联网即可打开）。

---

## 五个阶段（对应五个 HTML/Markdown 产物）

| 阶段 | 做什么 | 产物 |
|------|--------|------|
| **1. 实验图景 (Landscape)** | 挖掘 Europe PMC 全文 + 本地 PDF + GitHub，抽取"该靶点已报道过哪些湿实验 assay / 计算工具" | `landscape.html` |
| **2. 分阶段推荐 (Plan)** | 按 modality + 机制（抑制剂/激动剂/变构/降解剂/共价…）给出分阶段实验推荐，并对比图景做缺口分析 | `development_plan.html` |
| **3. 开发流程图 (Flow Scheme)** | Hit → Lead → PCC 分阶段流程；每个 assay 标注**为什么需要**与**基于文献的开发难度**；干/湿实验分栏；含多种 hit-finding 途径（HTS / DEL / patent busting…） | `flow_scheme.html` |
| **4. 交叉验证精选 (Cross-Validation)** | 每个验证领域精选 **2 个正交 assay** + 为体内 PK/药效/毒性推荐**种属**（基于真实跨物种序列 identity），逐项解释取舍 | `validation.html` |
| **5. 开发流程图 (Workflow Chart)** | 折叠为 Hit ID→Hit to Lead→Lead Optimization→Candidate Selection→PCC 的临床管线视图；每个 box 细到 assay/细胞/动物模型，虚线=正交/可选 | `workflow.html` + `workflow.md` |

> 另有一个可选的**依赖关系图 / 关键路径**进阶视图（`dependency_graph.html`）。

---

## 安装

需要一个装好依赖的 Python 环境（联网以访问 Europe PMC / NCBI / UniProt / GitHub）：

```bash
# conda（推荐）或任意虚拟环境
conda create -n assay python=3.11 -y && conda activate assay
pip install biopython lxml pymupdf pytest
```

脚本用 `os.path.__file__` 相对定位数据，无需安装到固定路径——把仓库 clone 到任意位置即可。

---

## 快速开始

所有脚本从仓库根目录运行。用环境变量 `PY` 指定解释器（默认 `python`）：

```bash
export PY="${PY:-python}"      # 或 export PY=/path/to/your/env/bin/python
TARGET=SLC15A4
WD=runs/$TARGET                # 运行产物目录（已被 .gitignore 忽略）
mkdir -p $WD

# ---- 阶段 1：实验图景 ----
$PY scripts/expand_target.py  --query $TARGET --out $WD/target.json
$PY scripts/search_lit.py     --target $WD/target.json --retmax 40 --oa-only --out $WD/search.json
$PY scripts/probe_assays.py   --target $WD/target.json --search $WD/search.json --per-term 1 \
      --out $WD/search.json --coverage-out $WD/coverage.json
$PY scripts/fetch_fulltext.py --search $WD/search.json --workdir $WD --limit 60
$PY scripts/narrow_methods.py --workdir $WD
$PY scripts/mine_github.py    --snippets-dir $WD/snippets --out $WD/tools_raw.json
#   → Claude 读 snippets 抽取 cards.json →
$PY scripts/render_report.py  --cards $WD/cards.json --target $WD/target.json --out $WD/landscape.html

# ---- 阶段 2：分阶段推荐 ----
$PY scripts/recommend.py    --modality "small molecule" --mechanism inhibitor \
      --cards $WD/cards.json --target $WD/target.json --out $WD/plan.json
#   → Claude 润色 plan.json（priority / rationale / 最高价值下一步）→
$PY scripts/render_plan.py  --plan $WD/plan.json --out $WD/development_plan.html

# ---- 阶段 3：开发流程图 ----
$PY scripts/build_flow.py   --plan $WD/plan.json --cards $WD/cards.json --coverage $WD/coverage.json --out $WD/flow.json
#   → Claude 校准难度 / 理由 →
$PY scripts/render_flow.py  --flow $WD/flow.json --out $WD/flow_scheme.html

# ---- 阶段 4：交叉验证精选 ----
$PY scripts/fetch_orthologs.py   --target $WD/target.json --out $WD/species.json
$PY scripts/build_validation.py  --target $WD/target.json --cards $WD/cards.json --species $WD/species.json --out $WD/validation_candidates.json
#   → Claude 精选每域 2 个正交 assay + 体内种属 → validation.json →
$PY scripts/render_validation.py --validation $WD/validation.json --out $WD/validation.html

# ---- 阶段 5：开发流程图 ----
$PY scripts/build_workflow.py --plan $WD/plan.json --validation $WD/validation.json \
      --flow $WD/flow.json --coverage $WD/coverage.json --target $WD/target.json --out $WD/workflow.json
#   → Claude 把 ⟨specify …⟩ 占位符填成具体细胞系/动物模型 →
$PY scripts/render_workflow.py --workflow $WD/workflow.json --out $WD/workflow.html --md $WD/workflow.md
```

标注 `→ Claude …` 的步骤是语义判断环节：由 Claude 读取脚本产出的小片段/候选池，产生结构化 JSON，脚本再渲染成 HTML。完整流程参见 [`SKILL.md`](SKILL.md)。

---

## 设计理念

- **确定性脚本 + LLM 语义分工**：脚本做可复现的硬数据，Claude 只在小而聚焦的片段上做判断，绝不通读整篇论文，也不编造实验条件。
- **自包含 HTML**：所有报告内联样式与数据，无 CDN 依赖，可离线打开。
- **本体驱动**：`data/ontology.json` 收录 **125 种方法**（生物物理/生化/结构/细胞/组学/ADME/PK/PD/药效/安全 + 结构预测/蛋白设计/对接/MD/自由能/生成化学/hit-finding），配套 `assay_db.json`（12 字段富属性，全覆盖）与 6 套 modality profile。

---

## 目录结构

```
assay_development/
├── SKILL.md                # 入口：四阶段工作流（供 Claude 执行）
├── STATUS.md               # 状态与路线图
├── scripts/                # 18 个脚本（playbook_common.py = 公共库）
├── assets/                 # report / plan / flow / graph / validation 的 HTML 模板
├── data/                   # ontology / assay_db / playbook / resources (JSON)
├── tests/                  # pytest（61 项）
├── evals/                  # 触发与端到端评测
├── docs/superpowers/       # 各环境的设计文档(specs) 与实现计划(plans)
└── runs/                   # 运行产物（.gitignore 忽略，不入库）
```

---

## 测试

```bash
$PY -m pytest tests/ -q      # 61 passed
```

已在 **NEK7**（激酶 / 抑制剂 vs 降解剂对比）与 **SLC15A4**（膜转运体 / 小分子转运抑制剂）上端到端验证。

---

## 说明

- 脚本会实时访问 Europe PMC / NCBI / UniProt / GitHub；如需大规模运行，建议设置 `GITHUB_TOKEN` 以提高 GitHub API 速率上限。
- `runs/` 下的产物（含各靶点的 HTML）是运行时生成物，默认不纳入版本控制。
- 覆盖度探针的文献计数为"靶点—方法"共现的近似信号，对通用词会偏高，仅作参考。
