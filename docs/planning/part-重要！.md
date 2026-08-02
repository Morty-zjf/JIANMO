生成大纲



Work用于完成：



业务分析

业务流程拆解

数据需求分析

模块划分

State设计

Tool职责与接口

架构选择

MVP边界

验收标准

实施顺序

对设计进行解释和审查





Work阶段的产物是：



ProjectBaseline.md

PRD.md

BusinessWorkflow.md

DataSourcePlan.md

DataSchema.md

Architecture.md

Evaluation.md

Limitations.md

AGENTS.md草案

ImplementationPlan.md





odex负责的内容



Codex用于完成：



把已审阅文档写入仓库

检查项目实际文件

下载和审计数据

创建Python项目

编写Schema

编写Adapter和Tool

运行pytest

调试依赖和报错

接入LangGraph

实现Streamlit

生成实际评估结果

根据真实代码更新README





核心分界：



Work决定“应该做什么以及为什么”，Codex负责“按照已确认的契约实现并证明它能运行”。

