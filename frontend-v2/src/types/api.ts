// --- Backend Model Types ---

export interface Commit {
  commit_id: string
  timestamp: string
  author: string
  action: 'INIT' | 'UPDATE' | 'SPLIT_REQUEST' | 'MERGE_REQUEST' | 'MARK_DONE' | 'SYSTEM_UPDATE'
  summary: string
  diff_details: string
}

export interface CoreEmbedding {
  task_definition: string
  current_summary: string
  recent_commits_summary: string[]
}

export interface DetailEmbedding {
  full_task_description: string
  commit_history: Commit[]
  current_result: string
}

export interface TokenEmbedding {
  token_id: string
  parent_id: string | null
  status: 'ACTIVE' | 'CACHED' | 'FAILED' | 'VERIFYING'
  is_reference: boolean
  core: CoreEmbedding
  detail: DetailEmbedding
}

export interface SystemState {
  iteration: number
  global_status: 'IDLE' | 'INITIALIZING' | 'RUNNING' | 'CONVERGED'
  global_goal: string
  final_answer: string | null
  top_k: number
  tokens: Record<string, TokenEmbedding>
}

// --- API Request/Response Types ---

export interface TaskRequest {
  user_goal: string
  preserve_final_answer?: boolean
}

export interface AutoRunRequest {
  max_steps: number
}

export interface ManualTaskRequest {
  raw_input: string
}

export interface ReferenceTokenRequest {
  title: string
  content: string
}

export interface EngineConfigRequest {
  top_k: number
}

export interface ApiResponse {
  status: string
  message?: string
}

export interface IterateResponse extends ApiResponse {
  iteration: number
  is_converged: boolean
}

export interface ManualTaskResponse extends ApiResponse {
  token_id: string
  core_task_definition: string
  detail_task_description: string
}

export interface ConfigData {
  OPENAI_API_KEY: string
  OPENAI_BASE_URL: string
  DEFAULT_MODEL: string
  SUBAGENT_CONFIGS: Record<string, SubagentConfig>
}

export interface SubagentConfig {
  api_key?: string
  base_url?: string
  model?: string
}

export type TokenFilter = 'all' | 'work' | 'ref'
