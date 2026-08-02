# Cross-border Product Intelligence Agent：Codex 分步实施操作手册

## 一、这份文件的用途

本文件用于指导第一次使用 Codex 的用户，按照已经冻结的设计文档，逐步实现 Cross-border Product Intelligence Agent。

正式开发计划以仓库根目录的 `ImplementationPlan.md` 为准；持续开发规则以根目录的 `AGENTS.md` 为准。本文件只负责说明：

- 每一步在 Codex 中怎样操作；
- 每一步使用什么推理强度；
- 什么时候新建 Codex 任务；
- 什么时候检查、提交本地 Git；
- 什么时候必须停止并等待人工确认；
- 如何减少上下文和 Token 消耗。

本文件不替代 `ImplementationPlan.md`，也不新增产品需求。

---

## 二、当前项目状态

项目根目录固定为：

```text
F:\AgentCrossborder
```

当前已完成：

- 已创建本地 Git 仓库；
- 默认分支为 `main`；
- 尚无第一次 commit；
- 尚未连接 GitHub；
- `AGENTS.md` 和 `ImplementationPlan.md` 位于项目根目录；
- 已确认设计文档位于 `docs/`；
- 早期规划文档位于 `docs/planning/`；
- `.venv` 已存在并被 `.gitignore` 忽略；
- 原始数据、密钥、PyCharm 临时文件和运行产物已配置为不进入 Git；
- 尚未开始业务代码开发。

当前正确的下一步是：

1. 审查本文件；
2. 建立第一次“设计基线”本地 commit；
3. 执行开发前评论数据审计；
4. 从 `ImplementationPlan.md` 的 T00 开始逐项实现。

---

## 三、模型使用策略

### 3.1 固定模型

整个 MVP 开发过程默认固定使用：

```text
GPT-5.6 Terra
```

不在每个任务之间反复切换模型，只根据任务难度调整推理强度：

```text
low
medium
high
```

原因：Terra 适合在代码质量、速度和 Token 消耗之间保持平衡；本项目大多数任务已经有详细的 Schema、Tool 契约、Graph 和验收标准，不需要每次使用最高推理。

模型定位和推理强度原则参考 OpenAI 官方 Model Guidance：`https://developers.openai.com/api/docs/guides/latest-model`。项目仍应以当前 Codex 界面实际可选模型为准。

### 3.2 推理强度含义

| 推理强度 | 适合任务 | 不适合任务 |
|---|---|---|
| `low` | 文档整理、目录、依赖声明、固定夹具、简单配置、机械性测试 | 跨模块逻辑、并行 Graph、复杂错误恢复 |
| `medium` | Schema、数据处理、确定性 Tool、报告、审批、普通集成测试 | 非常复杂的并行状态、难定位的系统错误 |
| `high` | 本地 ML、RAG、Checkpoint、完整门禁、评分、并行 Graph、最终审查 | 普通建文件或简单修改，容易浪费 Token |

### 3.3 不默认使用的强度

不默认使用 `xhigh`、`max` 或更高强度。只有同时满足以下条件才考虑临时升级：

1. 当前任务确实属于 T10、T13、T17、T18 或 T20 等复杂阶段；
2. 已有可复现的失败测试或明确错误；
3. 使用 Terra high 修复两次仍未解决；
4. 升级只用于诊断当前问题，不从头重写整个模块。

如果当前 Codex 环境没有 Terra，选择当时可用的“平衡/日常开发”模型，并保持同一模型；不要自行改用最高价旗舰模型完成全部任务。

---

## 四、每个 Codex 任务的固定操作方式

### 4.1 开始任务

每个 P/T 编号使用一个新的 Codex 任务，但全部任务必须打开同一个项目目录：

```text
F:\AgentCrossborder
```

新建任务后：

1. 选择 GPT-5.6 Terra；
2. 按本文件的任务表选择 low、medium 或 high；
3. 粘贴“通用执行 Prompt”；
4. 将 `TXX` 替换为本次任务编号；
5. 不粘贴所有设计文档正文，让 Codex 从项目目录读取；
6. 不同时启动下一个有依赖关系的任务。

### 4.2 通用执行 Prompt

```markdown
请执行根目录 ImplementationPlan.md 中的 TXX，本轮只完成这一个任务。

项目根目录：F:\AgentCrossborder

开始前：
1. 完整读取根目录 AGENTS.md。
2. 完整读取 ImplementationPlan.md 中 TXX 的目标、前置条件、输入文件、修改文件、实现内容、禁止内容、测试、完成标准和人工审查点。
3. 只读取 TXX 直接引用的设计文件和必要章节。
4. 检查当前 Git 状态和用户已有修改，保留无关改动。

执行要求：
1. 只实现 TXX，不提前实现后续任务。
2. 使用最小、可测试的实现。
3. 不增加未要求的依赖、抽象、模块或 Provider。
4. 先实现或更新本任务测试，再完成代码。
5. 实际运行最窄有意义测试。
6. 如果缺数据许可、业务配置、人工决议或必要依赖，停止并明确报告，不得猜测或伪造。
7. 不执行 git commit，不连接 GitHub；等待我审查后再提交。

完成后只按以下格式汇报：
Assumption:
Changed:
Verified:
Not run / not evaluable:
Remaining risk:
Human review:
```

### 4.3 Codex 完成后

Codex 第一次汇报完成后，不要立即开启下一个任务。先在同一个任务中提交自检 Prompt：

```markdown
请只对照 AGENTS.md 和 TXX 的完成标准审查当前改动。

检查：
1. 是否遗漏 TXX 必需内容。
2. 是否提前实现后续任务。
3. 是否出现 pass、TODO、NotImplemented、固定返回成功、空结果伪完成。
4. 是否把 unknown 当 0，或让 LLM 参与确定性判断。
5. 是否修改无关文件。
6. 测试是否实际执行并能证明本任务结果。

只修复 TXX 范围内的问题，重新运行相关测试，然后给出精简结果。
不要执行 git commit。
```

### 4.4 人工审查后提交 Git

审查通过后，再让 Codex 或在 PyCharm Terminal 中执行本地 Git 提交。

先查看：

```powershell
git status
git diff
```

只添加当前任务涉及的文件，不要无检查地提交整个目录：

```powershell
git add <本任务已审查的文件或目录>
git commit -m "<类型>(TXX): <本任务简短说明>"
```

示例：

```powershell
git commit -m "feat(T04): add module-specific readiness evaluation"
```

commit 只是保存到本地 `F:\AgentCrossborder\.git`，不是上传 GitHub。

任务未通过、测试失败或人工审查未完成时，不建立“任务完成” commit。

### 4.5 新任务如何衔接旧代码

每个新 Codex 任务虽然是新的对话，但会读取相同的：

- 项目代码；
- `AGENTS.md`；
- `ImplementationPlan.md`；
- 测试；
- Git 历史。

代码衔接依靠硬盘文件、测试和 Git，不依靠上一段聊天记忆。修复当前任务时继续使用原任务；当前任务审查并 commit 后，下一编号再新建任务。

---

## 五、当前第一步：建立设计基线 commit

### P00：第一次本地 Git 提交

模型：GPT-5.6 Terra  
推理强度：`low`

这一步不生成代码，只将已经迁移并审查的设计文件保存为第一个本地版本。

先在 PyCharm Terminal 中运行：

```powershell
cd "F:\AgentCrossborder"
git status
```

应看到未跟踪的：

```text
.gitignore
AGENTS.md
ImplementationPlan.md
docs/
main.py
```

第一次设计基线只提交设计与忽略规则，默认的 `main.py` 留给 T00 决定，不在本次提交：

```powershell
git add .gitignore AGENTS.md ImplementationPlan.md docs
git status
git diff --cached
git commit -m "docs: establish approved agent design baseline"
```

如果 Git 提示缺少用户名和邮箱，只需配置当前电脑的 Git 身份，再重新 commit：

```powershell
git config --global user.name "你的 GitHub 用户名或常用名称"
git config --global user.email "你的 GitHub 邮箱"
```

完成后检查：

```powershell
git log --oneline -1
git status
```

预期：

- 出现一个设计基线 commit；
- `.venv` 不显示；
- `main.py` 仍显示为未跟踪，这是正常的；
- 没有 GitHub remote。

---

## 六、开发前评论数据审计

### P01：只做数据结构 POC，不写业务代码

模型：GPT-5.6 Terra  
推理强度：`medium`

P01 是开发前审计，不替代 ImplementationPlan T05 的正式数据许可和治理验收。

原始评论文件当前仍位于旧备份目录时，应先复制到本项目的本地路径：

```text
F:\AgentCrossborder\data\raw\shopee_comment_datasets_annotated.csv
```

`data/raw/` 已被 `.gitignore` 忽略，原始 CSV 不得提交 Git 或上传 GitHub。

提交给 Codex：

```markdown
本轮执行开发前评论数据审计 P01，不执行 ImplementationPlan 的业务代码任务。

项目根目录：F:\AgentCrossborder

读取：
- AGENTS.md
- docs/DataSourcePlan.md
- docs/ModulePlan.md
- docs/DataSchema.md
- docs/Evaluation.md
- data/raw/shopee_comment_datasets_annotated.csv

本轮只完成：
1. 保持原始 CSV 不变。
2. 检查编码、表头、数据类型、空值、重复值、日期和评分可解析性。
3. 核对真实字段与 ReviewRecord 的映射。
4. 记录缺失但不得推断的字段，如 product_id、market、source、collected_at。
5. 生成 data/samples/review_sample.csv 脱敏小型样例；不得保留可识别用户名。
6. 生成 docs/poc/review_DatasetAudit.md。
7. 生成 docs/poc/review_SchemaIssues.md。
8. 明确数据可以支持和禁止支持的分析范围。

禁止：
- 不实现 src、LangGraph、Tool、Embedding、聚类、RAG 或 UI。
- 不调用 LLM 分析评论正文。
- 不修改原始 CSV。
- 不伪造缺失字段、数据来源、许可或市场归属。
- 不直接修改冻结的 DataSchema，只记录问题和建议。
- 不执行 git commit。

完成后汇报实际读取结果、生成文件、数据限制和是否可进入 T00。
```

人工审查重点：

- 原始文件是否保持不变；
- 样例是否脱敏；
- 是否擅自补造 product_id/market；
- 是否把许可未知写成已授权；
- 是否只声明数据集范围内的 POC 能力。

审查通过后单独 commit，例如：

```powershell
git add docs/poc data/samples
git commit -m "docs(P01): audit review dataset structure"
```

不得添加 `data/raw`。

---

## 七、T00–T20 的模型与操作顺序

所有任务默认模型均为 GPT-5.6 Terra，只调整推理强度。

| 顺序 | ImplementationPlan 任务 | 推理强度 | 本轮只做什么 | 关键停止/审查点 |
|---:|---|---|---|---|
| 1 | T00 仓库骨架、依赖和质量入口 | low | `pyproject.toml`、锁文件、包导入、最小测试与 CI | 审查 Python/依赖；不生成空业务模块 |
| 2 | T01 领域 Schema、枚举和配置元数据 | medium | 实现公共类型、请求、数据资产、三态和运行模型 | 对照 DataSchema 字段；不实现计算 |
| 3 | T02 Artifact Store、哈希和版本 | medium | 本地不可变存储、哈希、幂等和安全路径 | 不引入数据库/云存储 |
| 4 | T03 数据登记与规范化 | medium | TC-02/03、CSV 读取、显式映射和转换记录 | LLM=0；歧义字段不猜测 |
| 5 | T04 质量画像与三态 | medium | TC-04/05、SC-02、模块专属 ready/degraded/blocked | 强制审查三态；degraded 自动继续 |
| 6 | T05 R1 真实评论资产治理 | medium | 来源、许可、范围、标签、隐私和哈希 | 用户必须确认许可；无法确认则 blocked |
| 7 | T06 M04 评论 Tool/Service | high | 本地 Embedding、聚类、评分分布、主题和模型追踪 | 审查模型/版本/seed/隐私；不接 Graph |
| 8 | T07 模块级证据门禁 | medium | module_scope 的 sufficient/limited/insufficient | 不计算综合分；LLM=0 |
| 9 | T08 专项与缺口报告 | medium | ModuleReport、模块 GapReport、确定性模板 | 不出现整体进入建议 |
| 10 | T09 审批与导出原语 | medium | 显式动作、版本、哈希和审批后导出 | 不默认 accept、不自动导出 |
| 11 | T10 M04 专项 Graph 与真实 POC | high | 专项节点、Checkpoint、interrupt、恢复和真实报告 | 第一大里程碑；未审查不得继续 |
| 12 | T11 M08 库存公式 | medium | 10/12/52/12.00 golden 与 function_only | Demo 不得外推真实建议 |
| 13 | T12 M03 市场基准 | medium | 固定商品样例的确定性市场统计 | 不声称代表全站 |
| 14 | T13 M05 本地政策 RAG | high | 权威固定语料、检索、引用、时效和拒答 | 审查黄金集和来源；不输出法律结论 |
| 15 | T14 M06 物流适配 | medium | 计费重、限制、费率和 unknown | 不声称覆盖所有渠道 |
| 16 | T15 M07 单位经济性 | medium | 售价、成本、汇率、费用和贡献毛利 | 未知成本不得按 0 |
| 17 | T16 D1/D2 Demo 与配置 | medium | portable blender Demo、三态夹具和 golden | 用户批准 demo gate/scoring 配置 |
| 18 | T17 完整门禁与评分 | high | full gate、七维评分、否决和五状态 | 生产阈值未批准不得伪造真实决策 |
| 19 | T18 完整决策 Graph | high | 并行、M07 延迟依赖、join、评分/缺口和审核 | 第二大里程碑；检查死锁/重复执行 |
| 20 | T19 Streamlit 和可观测性 | medium | 最小 UI、进度、限制、审批和导出 | UI 不得绕过 Graph/审批 |
| 21 | T20 评估、CI 和 GitHub 交付 | high | 全量验收、性能记录、安全和发布材料 | 所有 MUST 实测；最终用户批准 |

### 7.1 为什么某些任务使用 high

- T06：本地模型、聚类可复现和质量指标；
- T10：首次 LangGraph、Checkpoint 和人工恢复；
- T13：RAG 的来源、时效、冲突和拒答；
- T17：完整门禁、七维评分和否决；
- T18：并行分支、汇合、恢复和状态一致性；
- T20：跨系统验收和安全审查。

high 只在这些任务中使用，不代表允许扩大范围或输出更长内容。

---

## 八、每个阶段的具体操作

### 阶段 A：基础工程，T00–T04

目标：建立可安装工程、Schema、本地存储和 M02 数据三态。

操作：

1. 每个 T 编号新建一个 Codex 任务；
2. 使用通用执行 Prompt；
3. 每个任务只运行本任务单元/集成测试；
4. 自检、人工审查后 commit；
5. T04 完成后集中核对 ready/degraded/blocked 和 LLM=0。

未满足以下条件不得进入 T05：

- 项目可安装；
- Schema 校验通过；
- Artifact 不可变且可验哈希；
- 三态夹具实际运行；
- M02 全路径 LLM 调用为 0；
- degraded 不额外询问用户。

### 阶段 B：真实评论专项，T05–T10

目标：先完成一个真实数据的 M04 专项闭环。

操作：

1. T05 先确认评论数据来源、许可、标签和隐私；
2. T06 独立实现评论分析，不接 Graph；
3. T07 实现模块级门禁；
4. T08 生成专项/缺口报告；
5. T09 实现审批和导出原语；
6. T10 最后组合专项 Graph。

T10 必须展示：

- 缺 product_id/market 时 degraded；
- degraded 自动继续；
- 评论结果带模型/seed/质量记录；
- 报告无综合分和进入建议；
- 报告停在 needs_review；
- 用户显式接受后才能导出。

T10 是强制人工里程碑，未批准不进入其他模块。

### 阶段 C：其他独立模块，T11–T15

目标：分别独立实现 M08、M03、M05、M06、M07。

每个模块：

1. 独立读取 Schema 和 ToolContract；
2. 使用固定合法样例或明确 Demo；
3. 先实现 Tool，不接 Graph；
4. 运行精确计算、边界和降级测试；
5. 生成可人工核对的结构化结果；
6. 单独 commit。

没有真实数据时只能证明技术能力，不能声明真实业务有效。

### 阶段 D：完整决策，T16–T18

目标：用受控 Demo 验证完整决策能力。

操作：

1. T16 建立完整 Demo 和人工批准配置；
2. T17 独立实现完整门禁、七维评分和五状态；
3. T18 在已通过测试的模块上组合完整 Graph；
4. 同时运行 sufficient 正常路径和缺模块 insufficient_data 路径；
5. 检查并行、M07 等待、join、Checkpoint 和审批。

T18 完成前不要启动 UI。

### 阶段 E：UI 与最终交付，T19–T20

目标：让非技术用户完成任务、审查报告，并形成可验收项目。

操作：

1. T19 只做 Streamlit 展示和 Application Service 调用；
2. 不在 UI 中重复业务算法；
3. T20 执行完整单元、集成、Graph、RAG、报告、审批和安全测试；
4. 记录 Token、调用次数和延迟，不虚构改善比例；
5. 逐项填写 AcceptanceCriteria；
6. 用户最终批准后才标记 MVP_ACCEPTED。

---

## 九、减少 Token 消耗的规则

1. 默认固定 GPT-5.6 Terra，不反复更换模型；
2. 大多数任务使用 medium，只有固定复杂任务使用 high；
3. 每个新任务只写 T 编号，不粘贴全部设计文档；
4. 让 Codex 读取本地文件，只读任务直接引用的章节；
5. 不要求 Codex 每次重新审查全部项目；
6. 不要求每次输出完整代码全文，只汇报改动文件和测试；
7. 当前任务的修复留在同一个对话，避免重复输入背景；
8. commit 后再开下一任务，避免对话上下文无限增长；
9. 单任务先跑最窄测试，里程碑才跑大范围回归；
10. 不使用多 Agent 并行开发存在前后依赖的 T00–T20；
11. 不为简单文件、配置和夹具使用 high/max；
12. 遇到失败时提供错误和测试，不让高推理任务从头重建模块。

---

## 十、必须暂停并询问用户的情况

Codex 遇到以下情况必须停止当前任务：

- 评论或其他数据来源/许可无法确认；
- 需要新增或修改生产评分、门禁、物流、成本、库存阈值；
- 需要修改冻结 Schema、ToolContract 或 Architecture；
- 需要引入未批准依赖、外部 API、在线模型或数据下载；
- 需要发送未经许可评论或个人信息给 LLM；
- 需要删除、覆盖或迁移用户已有文件；
- 测试失败但修复会扩大到下一任务；
- 出现 Git 冲突或发现不属于当前任务的用户修改；
- 需要自动审批、自动导出或自动商业执行；
- 想增加组合模块、多市场、预测、复杂 Multi-Agent 或 P2/P3 能力。

暂停时只报告：发生位置、当前证据、影响范围和需要用户决定的问题，不自行猜测。

---

## 十一、Git 与 GitHub 的简单流程

### 11.1 本地 Git 从现在开始使用

每个审查通过的任务建立一个本地 commit：

```text
设计基线 commit
P01 数据审计 commit
T00 commit
T01 commit
...
T20 commit
```

这样每一步都可以查看和恢复。

### 11.2 GitHub 什么时候连接

推荐在第一次设计基线 commit 后创建 Private GitHub 仓库作为备份，但这不是开始开发的强制条件。

如果暂时不熟悉 GitHub，可以先只使用本地 Git，到 T10 或 T20 再连接。无论何时连接：

- 仓库先设为 Private；
- 不上传 `.venv`、`.env`、密钥和 `data/raw`；
- 不上传没有再分发许可的评论数据；
- 最终是否公开，等 T20 验收完成后决定。

### 11.3 GitHub 不等于 Git

```text
git commit = 保存到本机
git push   = 上传到 GitHub
```

没有执行 push 时，代码只在本机。

---

## 十二、当前下一步清单

现在按顺序执行：

1. 人工阅读并确认本文件；
2. 使用第五节命令完成第一次设计基线 commit；
3. 将原始评论 CSV 复制到 `data/raw/`，不加入 Git；
4. 新建 Codex 任务，固定 GPT-5.6 Terra + medium，执行 P01；
5. 审查 P01 输出并 commit；
6. 新建 Codex 任务，GPT-5.6 Terra + low，执行 T00；
7. 后续按第七节逐项执行至 T20；
8. 每项均执行“实现→测试→自检→人工审查→本地 commit”；
9. 在 T10、T16、T18、T20 做重点人工审查；
10. T20 验收完成后决定是否公开 GitHub 仓库。

不要把 P01、T00–T20 合并成一个 Codex 任务，也不要要求 Codex 一次完成整个 Agent。
