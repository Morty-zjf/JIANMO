# JIANMO｜跨境商品智能决策支持系统

[![Quality](https://github.com/Morty-zjf/JIANMO/actions/workflows/quality.yml/badge.svg)](https://github.com/Morty-zjf/JIANMO/actions/workflows/quality.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB)
![Status](https://img.shields.io/badge/status-technical_demo-orange)

JIANMO 是一个**证据优先、本地优先、支持人工复核**的跨境新品决策原型。
它把竞品、评论、政策、物流、成本和库存证据放入同一条可追溯工作流，只有在数据和门禁满足条件时才计算决策；证据不足时明确返回 `unknown`、`degraded`、`blocked` 或 `insufficient_data`，不会用模型猜测缺失事实。

> 当前仓库是受控技术演示，不是已经通过最终验收的生产 MVP，也不构成市场进入、法律、物流、定价、利润或备货建议。

## 项目要解决什么问题

跨境选品经常把来源不明的数据、经验判断和生成式文本混在一起，最终报告看起来完整，却难以回答三个基本问题：结论来自哪里、缺了什么、谁批准了它。

JIANMO 将这三个问题放在系统设计中心：

- **可追溯**：结果关联数据来源、配置版本、证据 ID、内容哈希和运行记录。
- **可降级**：部分数据缺失时限制可计算指标和声明范围，而不是自动补零。
- **可复算**：清洗、统计、门禁、评分和路由由确定性 Python 逻辑完成。
- **可复核**：报告生成后强制暂停，必须由用户显式审核；审核前不能导出。
- **边界清晰**：Demo、人工情景和真实观测分开记录，不把演示数据包装成真实业务事实。

## 核心模块

| 模块 | 负责内容 | 当前演示边界 |
|---|---|---|
| M02 数据准备 | 字段映射、Schema 校验、质量分析和三态就绪判断 | 不使用 LLM 判断数据质量 |
| M03 市场与竞品 | 竞品样本、价格区间和市场证据整理 | 固定样本不代表平台全站 |
| M04 评论洞察 | 本地 Embedding、KMeans 主题聚类、评分分布和范围限制 | R1 仅为不可再分发的本地 POC 数据 |
| M05 合规检索 | 按市场、品类、有效期检索政策证据并处理冲突 | 演示政策不构成法律意见 |
| M06 物流可行性 | 使用产品属性和受控规则检查物流约束 | 未接入实时承运商费率 |
| M07 单位经济性 | 以 Decimal 计算售价、成本、费用和利润指标 | 未知成本保持 unknown，不按 0 处理 |
| M08 库存公式 | 安全库存、再订货点和覆盖天数演示 | 只证明公式功能，不构成采购建议 |

## 系统如何运行

```mermaid
flowchart LR
    A["M01 请求与范围"] --> B["M02 数据准备"]
    B --> C["M03 市场"]
    B --> D["M04 评论"]
    B --> E["M05 合规"]
    B --> F["M06 物流"]
    B --> H["M08 库存"]
    C --> G["M07 单位经济性"]
    F --> G
    C --> I["M09 证据门禁"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I -->|证据充分| J["M10 决策评分"]
    I -->|证据不足| K["缺口报告"]
    J --> L["M11 决策报告"]
    K --> M["M12 人工审核"]
    L --> M
    M -->|显式接受后| N["独立导出"]
```

系统支持两种领域运行模式：

- `module_analysis`：只运行 M03–M08 中指定的一个模块，生成模块报告或缺口报告，不产生完整决策分数。
- `full_decision`：运行 M03–M08 并汇合证据；只有完整门禁为 `sufficient` 时才允许评分。

当前 Streamlit 界面只公开受控 D1 `full_decision` 演示。用户上传的评论数据不会自动升级为完整商业决策。

## 用户如何使用

当前产品形态是运行在用户电脑上的本地 Streamlit 应用，不是原生桌面程序，也不是已部署的公网服务。用户启动程序后在浏览器访问本机界面：

```text
填写审核人 ID
→ 选择 D1 完整演示或 M04 评论专项
→ 启动工作流
→ 查看模块状态、证据门禁和报告
→ 显式接受、拒绝或要求补充数据
→ 仅在接受当前报告版本后单独导出
```

浏览器只是显示层；分析、模型、数据、Checkpoint、审批记录和报告仍保存在本机。当前界面面向开发者和分析人员，普通业务用户仍需准备 Python 环境及本地模型资产。

## 当前可以观察到什么

- D1 受控演示可以运行完整 Graph，生成 `demo_only` 决策报告，并停在人工审核节点。
- M04 本地 POC 使用固定版本的 BGE-M3 和固定 KMeans 参数；分析路径不调用 LLM 或外部事实 API。
- 报告、Embedding、聚类结果、Checkpoint、审批记录和导出均通过本地引用与哈希管理。
- 未接受当前报告版本时，导出会被拒绝；旧版本审批也会被拒绝。
- G1 合规夹具覆盖正确命中、错误市场、品类不匹配、过期来源、冲突来源和无资料场景。

## 关键技术难点与解决方案

| 技术难点 | 处理方式 |
|---|---|
| 不完整数据容易被错误补全 | 使用 `ready` / `degraded` / `blocked` 三态；unknown 保持 null，不用 0、均值或 LLM 猜测替代 |
| Agent 容易把生成文本当作决策 | 数据质量、公式、门禁、评分和路由全部由确定性 Python 执行，LLM 不参与关键判断 |
| 多模块失败可能污染完整决策 | 各模块独立到达终态，完整门禁统一汇合；任一必需证据缺失时跳过评分并生成缺口报告 |
| 本地机器学习难以复现 | 固定 BGE-M3 revision、权重 SHA-256、KMeans 参数和随机种子，并保存运行元数据与产物哈希 |
| 报告生成后可能被自动执行 | LangGraph 在报告节点强制 interrupt；审批校验 actor、版本、哈希和显式确认，导出是独立幂等动作 |
| 私有数据和大型模型无法放入 CI | GitHub CI 运行 118 项自包含测试并收集 8 项 `local_assets` 测试；本机完整 126 项另行实际验证 |
| Demo 容易被误解为商业结论 | 所有演示数据标记 `standard_demo` / `demo_only`，报告和 README 同时展示适用范围与禁止声明 |

## 快速开始

### 环境要求

- Python `3.13`
- [`uv`](https://docs.astral.sh/uv/)

```powershell
python -m pip install uv
uv sync --locked --extra dev
```

### 启动本地界面

```powershell
uv run streamlit run src/cross_border_agent/app/streamlit_app.py
```

在界面中填写审核人 ID，启动 D1 技术演示，查看证据范围和报告，然后选择明确的审核动作。运行产物写入本地 `runtime/`，该目录不会提交到 GitHub。

## 数据与本地模型

公开仓库不包含 R1 原始评论和 BGE-M3 权重：

- `data/raw/shopee_comment_datasets_annotated.csv` 仅获准用于本地 POC，禁止再分发。
- `data/r1_asset_metadata.json` 保存允许用途、预期哈希、已知范围和固定切片规则，不保存评论原文。
- `configs/models.yaml` 固定模型版本、权重哈希和聚类参数；运行时不会静默下载、替换或降级到其他模型。
- 本地模型路径需要按实际机器调整，并且权重文件必须通过 SHA-256 校验。

详细边界见 [`data/README.md`](data/README.md)。

## 测试与 CI

GitHub Actions 只运行不依赖私有数据或大型本地模型的自包含测试：

```powershell
uv run ruff format --check src tests
uv run ruff check .
uv run pytest -m "not local_assets"
uv run pytest --collect-only -m local_assets
```

具备 R1 快照和固定 BGE-M3 资产的本地环境可运行完整测试：

```powershell
uv run pytest
```

`local_assets` 测试不会被计作 GitHub CI 已执行；CI 只验证它们仍可被正常收集。本地完整验证结果必须单独记录数据、模型、配置、环境和提交版本，不能用 CI 结果替代。

## 仓库结构

| 路径 | 内容 |
|---|---|
| `src/cross_border_agent/` | Schema、确定性 Tool、Service、LangGraph 工作流、Streamlit UI 和可观测性 |
| `configs/` | 数据就绪、门禁、评分、模型、库存公式和报告模板配置 |
| `demo/` | D1/D2 版本化技术演示输入、预期结果和运行说明 |
| `data/` | R1 数据治理元数据；不可再分发的原始快照不在仓库中 |
| `tests/` | 单元、集成、工作流、RAG、报告、审批和 UI 契约测试 |
| `docs/` | 架构、Schema、Tool 契约、限制、验收标准和评估证据 |

## 设计与验证证据

- [分阶段实施计划](ImplementationPlan.md)
- [系统架构](docs/Architecture.md)
- [数据 Schema](docs/DataSchema.md)
- [Tool 契约](docs/ToolContracts.md)
- [验收标准](docs/AcceptanceCriteria.md)
- [已知限制](docs/Limitations.md)
- [T20 MVP 验收记录](docs/evaluation/T20_mvp_acceptance_2026-08-09.md)
- [M04 固定 1,000 条评论验证报告](docs/evaluation/M04_r1_fixed_sample_verification_2026-08-09.md)

M04 固定样本验证在记录的本地环境中耗时 `44.114s`，其中 Embedding 为主要耗时。该数字只描述一次受控 POC，不是生产 SLA，也不能外推到完整数据集。

## 限制与安全声明

- 当前没有 Shopee、ERP/WMS、承运商、实时政策或价格 API 接入。
- 当前不会自动上架、调价、采购、写库存或执行其他商业副作用。
- 不得提交密钥、Token、连接字符串、未经许可的数据、个人信息、模型缓存或大型 Embedding。
- 合规结果是证据检索与风险提示，不是法律、海关或平台合规保证。
- 当前 T20 记录仍为 `MVP_NOT_ACCEPTED`；所有 MUST 证据和最终人工批准完成前，不得改写为生产可用。

## 许可证

项目尚未选择代码许可证。在人工确定许可证前，公开可见不代表获得复制、修改或再分发授权。
