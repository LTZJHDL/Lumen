现有如下一个想法：
为拓展大模型的多角度思考能力和问题解决能力，线性地思考和回答需要改变。现在的SOTA模型，例如KIMI2.5，使用一个模型作为orchestrator，将问题拆分为多个可并行化的子任务，分发给多个subagent进行并行处理.orchestrator接受subagent的返回结果，再次creat_subagent, assign_task, search, browser等。
结合已经有成功实现的这一思路，并受到transformer架构的启发，现在我提出这样一个想法，将 LLM 的底层神经网络原理（Transformer）同构映射到宏观的多智能体（Multi-Agent）协作系统中。

以下是对 **Lumen** 架构的初步设计：

---

### 名词对应与解释
- token -> 任务（Task）

- embedding -> subagent的状态（或者说上下文，包括但不限于任务描述、当前进度、历史记录、任务处理状态、任务处理结果等）
    - sparse attention -> 为了实现“稀疏注意力”，可以参考 **skill** 的实现哲学，将embedding分为不同层次，例如：core, detail。其中 core 是 detail 的抽象和总结，detail 则是 embedding 的完全展开。attention subagent 首先进行 core embedding 的交互，剔除掉完全不相关的内容，然后再对 detail 进行处理，找出 top-k。FFN subagent 同样处理 detail embedding 的更新。

- CLS token -> 全局状态（Global State），由一个专门的CLS Agent（即orchestrator）维护，负责全局任务划分、subagent创建、信息整合、动态路由等。

- attention -> 任务间的依赖关系和信息流，通过一个专门的subagent进行处理。attention subagent接受所有embedding作为输入，找出当前任务（Query）与其他任务（Key）的关系，输出最相关的top-k任务（Value）作为当前任务的（Query）后续FFN的上下文输入。
    - sparse attention -> 为了缓解上下文，使用稀疏注意力。首先对所有任务的core embedding进行attention，剔除掉完全不相关的任务，然后再对剩余的detail embedding进行处理，找出top-k相关任务。

    - 其他token的attention不关注CLS token的embedding。

    - CLS token的attention -> CLS Agent 通过一个专门的attention subagent与所有任务的embedding进行交互，获取全局状态信息，判断系统的整体进展，并根据需要调整任务划分和subagent创建。因此CLS token的attention是全局性的，关注内容也不尽相同。CLS token的attention关注所有已产生结果的subagent的返回结果。并且CLS token的attention的作用时机也不同，发生在其余token的attention和FFN之后。
    
    - softmax -> attention subagent并不直接输出attention score，而是直接找出top-k相关任务，并定性描述其相关程度（如：高度相关、相关、弱相关），并将这些信息作为结构化数据输入给FFN subagent。

- 残差连接 -> 任务的状态更新不是完全重写，而是基于当前状态的增量更新。attention subagent 和 FFN subagent输出的是一个状态增量（diff），与当前状态相加得到新的状态。这种方式可以稳定任务的状态更新，防止过度调整导致的震荡。
    - 同时使用 commit log 的方式来记录每次状态更新的历史，后续任一subagent都能从上下文中访问到完整的历史记录，判断当前状态的演变过程。

- FFN -> 任务的实际处理和状态更新，通过一个专门的subagent进行处理。FFN subagent接受当前任务的embedding和attention subagent输出的top-k相关任务作为输入，进行推理和处理，并更新任务状态（例如进行中、已完成、需要其他外部条件、需要创建新的子任务等）。
    - CLS token 使用一个独立的FFN subagent进行处理，作为orchestrator的角色，负责全局状态的更新、任务的划分、subagent的创建（即新token的创建）。CLS FFN subagent根据所有已产生结果的任务的状态和相关性，判断当前系统的整体进展，并决定是否需要创建新的subagent或调整任务分配。

    - 子任务的 FFN subagent 用于处理子任务本身的状态更新和推理。然而，为了让子任务也具有提出创建新子任务的能力，子任务的 FFN subagent 也可以具备部分orchestrator的功能，例如在处理过程中发现需要进一步细化任务时，可以提出创建新的子任务（即创建新的token），等待CLS FFN subagent的批准和分配。

    - 与transformer网络架构不同的是，由于最开始CLS agent创建子任务时，就相当于进行了一次全局的attention，因此要先进行FFN agent处理，再进行attention agent处理。

- KV cache -> FFN 是真正进行任务推理和解决的部分，为了节省计算资源，可以让 CLS agent 判断哪些子任务已经完成、不需要再处理，从而标记这些子任务，将其纳入“KV cache”，在后续的FFN处理中跳过（attention 仍需要处理）。（这和transformer中的KV cache不同，transformer中的KV cache节省了attention的计算资源，而这里的KV cache节省了FFN的计算资源，也许叫做token cache会更合理？）

- git -> 使用仿照git的commit log的方式来记录每个任务的状态更新和历史记录。每次涉及到对embedding的修改，都会增加一个新的commit log，记录该任务的改变和进展。这些commit log可以被CLS Agent用来判断系统的整体进展。


具体来说，一个任务的处理流程可能是这样的：

1. 提交任务。用户提交一个困难的任务，该任务成为CLS token，作为CLS agent的输入。CLS agent根据任务描述创建多个子任务/多个任务思路，并为每个子任务创建一个新的token（即新的subagent），并初始化其embedding（即创建结构化的描述）。

2. 子任务处理。每个子任务进行FFN agent处理，更新其状态，并更新commit log。考虑到当前LLM的能力已经足够强大，因此一轮迭代便可以让子任务得到最终结果（子任务完成、子任务失败、需要外部条件、需要创建新子任务等），即会有一个明确的状态更新和返回内容。

3. 信息汇总与任务调整。CLS agent通过attention agent与所有子任务进行交互，获取它们的状态，判断系统的整体进展，并根据需要调整任务划分和subagent创建。例如，如果某些子任务已经确定完成，则可以进行标记，纳入cache中；如果某些子任务高度相关，可以将它们合并为一个token（同时记录在commit log中，类似git的merge操作）；如果某些子任务失败或请求创建新子任务，可以审批并提出新的子任务来解决这些问题；如果某些子任务需要调整或外部信息，CLS agent可以调整/增加子任务的embedding内容，并记录在commit log中。
    ——总的来说，这是一个全局层面的操作

4. 任务间交互。每个子任务通过attention agent与其他子任务进行交互，先排除不相关的任务，然后找出top-k相关的任务。并作为下一次FFN处理的额外输入。
    ——这是一个局部层面的操作，相较于全局的信息汇总，会更加细化。

5. 重复步骤2-4，直到CLS agent判断系统的整体进展已经完成，或者达到某个预设的迭代次数。 
