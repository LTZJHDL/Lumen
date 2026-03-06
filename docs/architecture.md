# Lumen 架构设计文档 (草案)

## 1. 架构理念与核心哲学
Lumen 旨在将 LLM 的底层神经网络原理（Transformer）同构映射到宏观的多智能体（Multi-Agent）协作系统中。其核心哲学在于**“用计算量换取解决问题的能力”**，坚信并充分利用 LLM 日益强大的长上下文理解能力，将传统的向量运算/相似度计算替换为基于自然语言（文本）的富上下文推理。这就好比从标量运算到向量运算，再到矩阵/张量运算的进化，将表示形式提升到“文本”级别，以最大程度减少信息损失。

## 2. 核心映射与组件定义

### 2.1 基础概念映射
*   **Token** -> **任务（Task）** 及处理该任务的 **Subagent**。系统通过对 Token 的操作来实现对任务的拆解、执行和整合。
*   **Embedding** -> **Subagent 的状态/上下文（State/Context）**。这是架构的基石，采用全文本的结构化表达，而非向量，包含了任务的全部生命周期信息。

### 2.2 核心组件
*   **CLS Agent (Orchestrator)**：
    *   对应 Transformer 中的 CLS Token。
    *   **职责**：全局状态（Global State）的维护者。负责全局任务划分（创建子任务 Token）、信息整合汇总、动态路由管理以及判断系统收敛状态。它拥有最高决策权，例如审批 Subagent 提出的合并任务、创建新任务等请求。
*   **Attention Subagent**：
    *   对应 Attention 机制。处理任务间的依赖关系和信息流。
    *   **职责**：每个 Subagent 专属的注意力模块。采用 **稀疏注意力 (Sparse Attention)** 策略：先对所有其他 Token（不包括 CLS Token）的 Core Embedding（摘要层）进行初步筛选，剔除完全不相关的任务；然后对剩余候选任务的 Detail Embedding（完整层）进行精细推理，找出最相关的 Top-K 任务。输出不是标量得分，而是定性的结构化描述（如：高度相关、相关、弱相关），作为后续 FFN 的附加输入。
    *   *注*：CLS Token 也有自己的全局 Attention Subagent，在所有普通 Token 迭代一轮结束后运行，用于获取全局状态信息、判断整体进展并调整任务划分。
*   **FFN Subagent**：
    *   对应 Feed-Forward Network。
    *   **职责**：任务的实际推理、执行和状态更新节点。它接收当前任务的自身 Embedding 以及 Attention Subagent 提供关联的 Top-K 任务 Embedding，进行实际的问题求解，并输出状态的增量更新（如：任务完成及结果、任务失败原因、请求创建新子任务等）。
    *   *注*：CLS Token 同样拥有独立的 FFN Subagent，负责最终的全局状态判定和下一轮次的规划。

## 3. 关键机制与结构设计

### 3.1 Embedding 结构设计与 "残差/Git" 机制
Embedding 是各组件间流转的核心数据结构。为了实现类似 Transformer 中的 **“残差连接 (Residual Connection)”**，防止状态更新导致过度震荡造成信息丢失，系统引入了类似 **Git 提交日志 (Commit Log)** 的增量更新机制。

一个完整的 Embedding 结构包含但不限于以下部分：
1.  **任务内容 (Task Definition)**：FFN Subagent 的目标描述。
2.  **基本状态与拓扑关系 (Metadata & Topology)**：当前进度（新建、进行中、已完成、等待外围等）、任务间的拓扑关系。这起到了 **位置编码 (Positional Encoding)** 的作用，帮助 Subagent 理清节点间的相对关系。
3.  **摘要日志 (Commit Log Summary)**：记录了该任务历史更新的一个摘要列表，便于快速理解状态演变过程。
4.  **详细更新内容 (Commit Details)**：每次在日志中增加/修改所涉及的具体上下文或推导过程。类似于 Git Commit 的具体 diff。Agent 可以先看摘要，认为必要时再查阅详细内容，起到了动态上下文管理和 **思维链 (CoT)** 的作用。
5.  **最终结果/结论 (Current Result)**：反馈给 CLS Agent 以及供其他 Subagent Attention 时使用，也是本节点下一次 FFN 处理的起点。

### 3.2 Token 管理机制 (“Token Cache” 与 Git 操作扩展)
*   **Token Cache (类 KV Cache)**：当 CLS Agent 判断某个子任务（Token）已经彻底完成并且结果不再需要修改时，可以将其标记并纳入“Token Cache”。纳入 Cache 的 Token 在后续的迭代中将跳过 FFN 阶段的推理计算以节省资源，但其最终状态和结果依然参与其他 Token 的 Attention 过程。
*   **基于 Embedding 的生命周期管理 (Git 扩展)**：依靠丰富 Embedding 和强大 LLM 推理，不使用简化的余弦相似度，而是完全依靠语义规划。
    *   **Merge (合并)**：若多条支路解决同构问题或思路高度相似，在 FFN 处理后发现冗余或可统合，向 CLS 提出 Merge 请求。
    *   **Split (分裂)**：若任务过重，FFN 无法直接得出终局结论，返回失败并在结果中建议如何 Split 为更细粒度的任务。
    *   **Revert/Cherry-pick** 等复杂状态回溯同样依靠对 Commit Log 的操作向 CLS 发起请求。

## 4. 全局处理流程 (Iteration Cycle)

Lumen 的运行是周期性迭代的。

**Step 1: 全局任务提交与初始化 (CLS Token Initialization)**
用户输入复杂目标。CLS Agent 根据目标进行拆解，创建多个子任务思路，实例化对应的子任务 Token（即启动对应的 Subagent），并初始化每一个子任务的 Embedding（写入初始任务内容和拓扑结构）。
*(注意：最开始的创建过程本身就包含了一次隐式的全局 Attention 思考)*

**Step 2: 局部执行与状态更新 (FFN Processing)**
针对每一个活跃的子任务 Token，启动 FFN Subagent。
*输入*：自身的 Embedding (加上一轮 Attention 提供的关联上下文，首轮无)。
*输出*：根据 LLM 的单轮强大推理能力，给出包含状态变更、新结论或控制请求（如拆分、合并、报错）的增量 Diff。
*动作*：将 Diff 写入并追加更新该 Token 的 Commit Log 与当前结果。此时可能申请新建子任务。

**Step 3: 局部信息交互 (Attention Processing)**
针对每一个活跃的子任务 Token，启动 Attention Subagent。每个 Token 的 Attention 是相互独立的，因此可以**并行**启动多个 Attention Subagent 同时处理。
*输入*：自身的当前 Embedding (Query)，所有其他 Token 的 Core Embedding 用于初筛，再对候选 Token 的 Detail Embedding 进行精细处理 (Key / Value)。
*动作*：采用稀疏注意力策略，无掩码限制（允许最大限度的灵感碰撞），筛选出最相关的 Top-K 任务，并将这些关联任务的结构化概括及其本身 Embedding 作为下一次该任务进入 FFN 时的补充上下文输入。

**Step 4: 全局信息汇总与动态调整 (CLS Attention & FFN)**
当所有活跃子任务的 Step 2 和 Step 3 暂时落位完毕：
*   CLS Agent 的 Attention Subagent 收集所有子任务当前的执行结果与控制请求反馈。
*   CLS Agent 的 FFN Subagent 执行全盘研判：
    *   审批 Split/Merge 请求，调整、增删 Token。
    *   判断哪些 Token 可以进入 "Token Cache" (Freeze)。
    *   对已完成的重要子任务，CLS agent 可以创建一个对应的验证子任务进行检验 (Adversarial Verification)。
    *   统一将上述调整作为全局状态的变更写入 CLS 自带的 Commit Log 中。

**Step 5: 收敛判定或循环 (Convergence & Loop)**
由 CLS Agent 判断整体系统是否达成收敛：
*   **正常收敛条件**：CLS 判断全局目标已达成，或所有 Token 达到完结/缓存状态。
*   **强制收敛条件**：达到系统预设的最大全量迭代次数。此时强制 CLS 总结当前所有的已有进展、部分结论并进行最终输出给用户。
若未收敛，带着最新一代的 Embedding 和整体架构进入下一轮次迭代 (回到 Step 2)。

*注：在整个过程中，可以灵活为各环节的 Subagent 配置不同的 Prompt、基座模型甚至是外部 API 资源调度，以平衡能力和计算/API开销。*
