# Lumen 项目系统设计与结构

本文件定义了项目目录结构以及核心的 Prompt 模板结构。遵循“所有 Prompt 面向用户可编辑”的原则。

## 1. 项目目录结构规划
```text
lumen/
├── backend/                  # Python 后端项目 (FastAPI)
│   ├── app/
│   │   ├── api/              # 控制器层 (处理 HTTP API 请求, GET status 等)
│   │   ├── core/             # 核心配置 (Config, OpenAI 参数配置)
│   │   ├── engine/           # 引擎层 (Lumen 每轮迭代和生命周期的管理)
│   │   ├── models/           # 数据模型层 (Pydantic Models，即之前定义的 Embedding/Commit JSON Schema)
│   │   ├── prompts/          # ★ 所有的外置 Prompt 模板 (见 1.2 节)
│   │   ├── subagents/        # 子代理具体实现 (调用 LLM, 组装 Prompt, 解析返回结果)
│   │   └── utils/            # 工具类 (日志, Schema 输出解析等)
│   ├── .env.example          # 环境变量示例 (OpenAI API Key 等)
│   ├── requirements.txt      # 依赖包
│   └── main.py               # FastAPI 入口
│
└── frontend/                 # React / Vue 3 前端 (用于可视化当前状态)
    └── ... (待前端脚手架建立)
```

## 2. 核心 Prompt 模板管理设计

为了方便修改和查看，Prompt 我们将统一存放在 `backend/app/prompts/` 目录下。采用纯 Markdown 格式。下面是初始核心 Prompt 的设计概览 (MVP 版)：

### 2.1 `cls_init_prompt.md`
**目标**: 将用户原始复杂目标拆解为可并行的初始子任务列表。
**输入变量**: `{{ user_request_goal }}`
**期望输出**: 包含拆分原因、任务规划和初始多个 Token 定义的 JSON。
**设计思路**: 让 LLM 扮演高级指挥官（Orchestrator），从多角度思考问题，避免线性单一视角。

### 2.2 `attention_sparse_filter_prompt.md`
**目标**: 根据 Core Embedding 进行快速的稀疏注意力过滤。
**输入变量**: `{{ current_token_core }}`, `{{ candidates_core_list }}`
**期望输出**: 找出初步有可能关联的 Token ID 列表。
**设计思路**: 定位为低成本的“信息雷达”，仅靠摘要做判断。这也是为什么我们可以用更小（更便宜）的模型来处理这个环节。

### 2.3 `attention_detail_rank_prompt.md`
**目标**: 深入比较，产生 Top-K 相互关联的高级推导。
**输入变量**: `{{ current_token_full }}`, `{{ filtered_candidates_full_list }}`
**期望输出**: 详细描述为什么相关、从中获取什么信息的 JSON 列表。
**设计思路**: “参谋部”，跨任务获取知识并提炼洞察。

### 2.4 `ffn_processing_prompt.md`
**目标**: 处理子任务。这是核心计算单元。
**输入变量**: `{{ current_token_embedding }}`, `{{ attention_insights_json }}`
**期望输出**: CoT 推理过程，最新进展，控制请求等 (符合 `FFNOutput` Schema)。
**设计思路**: “执行官”，需要极强的逻辑推理能力来单步解决问题或发现卡点以请求变更。

### 2.5 `cls_review_prompt.md`
**目标**: 汇总之眼。审阅全盘进度。
**输入变量**: `{{ all_tokens_status }}`, `{{ control_requests_list }}`
**期望输出**: 针对每个控制请求的批复（Merge, Split），判断哪些任务进 Cache，以及是否达成全局最终目标（收敛）。
**设计思路**: 全局守护者，做出最高级宏观决策。
