# Lumen 实现细节与数据结构设计

基于前面的架构设计，我们将抽象的概念落实为具体的数据结构（JSON Schema），并为接下来的编码实现做技术栈规划。

## 1. 核心数据结构设计 (JSON Schemas)

为了让各 Subagent 稳定地进行结构化输出和上下文传递，我们定义以下核心数据结构：

### 1.1 `Commit` (提交记录)
记录了 Token 状态的每一次增量变化。
```json
{
  "commit_id": "string (UUID)",
  "timestamp": "string (ISO 8601)",
  "author": "string (e.g., 'cls-ffn', 'subagent-ffn')",
  "action": "string (枚举: 'INIT', 'UPDATE', 'SPLIT_REQUEST', 'MERGE_REQUEST', 'MARK_DONE')",
  "summary": "string (简短的一句话描述本次修改，供 Core Embedding 使用)",
  "diff_details": "string (详细的推理过程或状态变化，供 Detail Embedding 使用)"
}
```

### 1.2 `TokenEmbedding` (任务及状态全貌)
这是在整个迭代周期中流转的核心数据。它分为 Core 和 Detail 两部分以支持稀疏注意力。
```json
{
  "token_id": "string (UUID)",
  "parent_id": "string (UUID, CLS 创建的子任务指向 CLS_TOKEN_ID，SPLIT 的子任务指向原 Token)",
  "status": "string (枚举: 'ACTIVE', 'CACHED', 'FAILED')",
  
  // 核心内容 (Core Embedding - 用于 Attention 初筛)
  "core": {
    "task_definition": "string (任务的精简描述)",
    "current_summary": "string (当前进展的最新一句话总结)",
    "recent_commits_summary": ["string (最近 N 个 commit 的 summary)"]
  },
  
  // 详细内容 (Detail Embedding - 用于 Attention 精筛和 FFN 推理)
  "detail": {
    "full_task_description": "string (任务的详细要求和背景)",
    "commit_history": [ /* 完整的 Commit 列表 */ ],
    "current_result": "string (当前取得的详细结论、代码或中间结果)"
  }
}
```

### 1.3 `AttentionOutput` (Attention Agent 输出)
每个 Token 经过 Attention 后的输出，作为 FFN 的额外输入。
```json
{
  "query_token_id": "string",
  "top_k_related_tokens": [
    {
      "token_id": "string",
      "relevance_level": "string (枚举: 'HIGH', 'MEDIUM', 'LOW')",
      "reason": "string (为什么认为这个任务与我相关)",
      "extracted_insight": "string (从该相关任务中提取的对当前任务有用的信息点)"
    }
  ]
}
```

### 1.4 `FFNOutput` (FFN Agent 输出)
FFN 根据自身 Embedding 和 AttentionOutput 推理后的状态更新指令。系统根据这个输出生成新的 Commit。
```json
{
  "token_id": "string",
  "reasoning_process": "string (即 CoT，推导过程)",
  "new_result": "string (更新后的任务结果)",
  "is_completed": "boolean (任务是否可以标记为完成进 Cache)",
  "control_requests": [
    {
      "type": "string (枚举: 'SPLIT', 'MERGE', 'NEED_MORE_INFO')",
      "details": "string (控制请求的详细说明，例如建议拆分成哪几个子任务)"
    }
  ]
}
```

---

## 2. Prompt 模板化管理设计

为了方便用户（甚至是开发者自己）调试和干预，所有的系统 Prompt 需要从代码逻辑中解耦，最好以外部 [.md](file:///c:/share_workspace/lumen/idea.md) 或 `.json` 格式存储，暴露给用户。

我们需要管理以下几类 Prompt 模板：
1. **`CLS_Init_Prompt`**: 输入用户原始问题，输出初始的 Task 拆解列表和对应的 Token 定义。
2. **`Attention_Sparse_Filter_Prompt`**: 输入当前 Token Core 和众多的 Target Token Cores，输出剔除完全无关 Token 后的候选列表。
3. **`Attention_Detail_Rank_Prompt`**: 输入当前 Token Core/Detail 和候选 Token Details，输出 Top-K 及其关联理由。
4. **`FFN_Processing_Prompt`**: 输入当前 Token Embedding + Attention Output，执行核心推理，输出 FFNOutput JSON。
5. **`CLS_Review_Prompt`**: 汇总阶段，输入所有 Token 的状态和 Control Requests，输出系统的下一步决策（更新 Cache、批准 Split/Merge、判断全局收敛）。

*实现策略*：将这些 Prompt 用 Jinja2 (Python) 或 Handlebars (JS) 模板引擎渲染，结构化数据如 Embedding 在传入前转换为 Markdown 或 JSON String 塞入模板。

---

## 3. 技术栈选型建议

在开始写代码前，需要确定项目的技术栈。由于涉及强后端逻辑流转和潜在的可视化需求，我提出以下两个方向供选择：

### 技术栈选型决定：选项 C (Python 后端 + 独立前端 UI)
这是目前确定的实现路径，结合了后端的逻辑能力与前端的展示能力。

- **后端 (Agent 引擎)**：纯 Python (FastAPI)。因为 Python 在处理 JSON、并发调度（`asyncio`）方面生态最好，适合快速实现 MVP。
- **LLM 交互**：**仅使用 OpenAI 兼容的 API 接口**（如官方 `openai` 包），暂不考虑复杂的本地部署或其他非标准接口。这保证了代码的简洁和标准化。
- **并行处理**：使用 Python 的 `asyncio.gather` 并行执行 Attention 和 FFN 的 API 调用。
- **前端 (可视化展现)**：React 或 Vue 3 的单页应用 (SPA)。通过调用后端的 API，实时获取并可视化 Token 的状态、Commit 历史和 Attention 结构。
- **核心逻辑与 Prompt**：Prompt 模板以外部文件（如 JSON 或 Markdown）保存，系统启动时加载。

---

## 4. 下一步行动 (Action Items)

1. 设计具体的 Prompt 模板体系。
2. 搭建 Python 后端项目骨架，实现基础的数据模型定义 (Pydantic models)。
