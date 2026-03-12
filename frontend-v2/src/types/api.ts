export interface Commit {
  commit_id: string
  timestamp: string
  author: string
  action: 'INIT' | 'UPDATE' | 'SPLIT' | 'MERGE' | 'REVERT' | 'CHERRY_PICK' | 'MARK_DONE' | 'SYSTEM_UPDATE' | 'ARCHIVE'
  summary: string
  diff_details: string
  result_snapshot: string
  source_token_id: string | null
  source_commit_id: string | null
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
  status: 'ACTIVE' | 'CACHED' | 'FAILED' | 'VERIFYING' | 'ARCHIVED'
  is_reference: boolean
  core: CoreEmbedding
  detail: DetailEmbedding
}

export interface SessionJob {
  job_id: string
  session_id: string
  job_type: 'START' | 'ITERATE' | 'AUTO_RUN'
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'STOPPED'
  progress_current: number
  progress_total: number
  stop_requested: boolean
  last_error: string | null
  started_at: string | null
  finished_at: string | null
}

export interface SessionSnapshot {
  snapshot_id: string
  session_id: string
  iteration: number
  global_status: 'IDLE' | 'INITIALIZING' | 'RUNNING' | 'CONVERGED'
  final_answer: string | null
  created_at: string
}

export interface SessionSummary {
  session_id: string
  title: string
  global_goal: string
  global_status: 'IDLE' | 'INITIALIZING' | 'RUNNING' | 'CONVERGED'
  iteration: number
  created_at: string
  updated_at: string
  current_job: SessionJob | null
}

export interface SessionState {
  session_id: string
  title: string
  iteration: number
  global_status: 'IDLE' | 'INITIALIZING' | 'RUNNING' | 'CONVERGED'
  global_goal: string
  final_answer: string | null
  top_k: number
  tokens: Record<string, TokenEmbedding>
  current_job: SessionJob | null
  created_at: string
  updated_at: string
}

export interface ApiResponse {
  status: string
  message?: string
}

export interface SessionListResponse {
  sessions: SessionSummary[]
}

export interface SessionHistoryResponse {
  snapshots: SessionSnapshot[]
}

export interface JobResponse {
  job: SessionJob
}

export interface TaskRequest {
  user_goal?: string
  preserve_final_answer?: boolean
}

export interface SessionCreateRequest {
  title?: string
}

export interface AutoRunRequest {
  max_steps: number
}

export interface ManualTaskRequest {
  raw_input: string
}

export interface ManualTaskResponse {
  session: SessionState
  token_id: string
  core_task_definition: string
  detail_task_description: string
}

export interface ReferenceTokenRequest {
  title: string
  content: string
}

export interface EngineConfigRequest {
  top_k: number
}

export interface ConfigData {
  OPENAI_API_KEY: string
  OPENAI_BASE_URL: string
  DEFAULT_MODEL: string
  GLOBAL_RPM_LIMIT: number | null
  SUBAGENT_CONFIGS: Record<string, SubagentConfig>
}

export interface SubagentConfig {
  api_key?: string
  base_url?: string
  model?: string
}

export type TokenFilter = 'all' | 'work' | 'ref'
