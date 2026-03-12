import type {
  ApiResponse,
  AutoRunRequest,
  ConfigData,
  EngineConfigRequest,
  JobResponse,
  ManualTaskRequest,
  ManualTaskResponse,
  ReferenceTokenRequest,
  SessionCreateRequest,
  SessionHistoryResponse,
  SessionListResponse,
  SessionState,
  TaskRequest,
} from '../types/api'

const API_BASE = '/api'

class ApiError extends Error {
  statusCode: number

  constructor(statusCode: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.statusCode = statusCode
  }
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options)
  const data = await res.json()
  if (!res.ok || data.status === 'error') {
    throw new ApiError(res.status, data.detail || data.message || `API error: ${res.status}`)
  }
  return data as T
}

function post<T>(url: string, body?: unknown): Promise<T> {
  return request<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
}

export const api = {
  listSessions(): Promise<SessionListResponse> {
    return request<SessionListResponse>(`${API_BASE}/sessions`)
  },

  createSession(req: SessionCreateRequest = {}): Promise<SessionState> {
    return post<SessionState>(`${API_BASE}/sessions`, req)
  },

  getSession(sessionId: string): Promise<SessionState> {
    return request<SessionState>(`${API_BASE}/sessions/${sessionId}`)
  },

  deleteSession(sessionId: string): Promise<ApiResponse> {
    return request<ApiResponse>(`${API_BASE}/sessions/${sessionId}`, { method: 'DELETE' })
  },

  startSession(sessionId: string, req: TaskRequest): Promise<JobResponse> {
    return post<JobResponse>(`${API_BASE}/sessions/${sessionId}/start`, req)
  },

  iterateSession(sessionId: string): Promise<JobResponse> {
    return post<JobResponse>(`${API_BASE}/sessions/${sessionId}/iterate`)
  },

  autoRunSession(sessionId: string, req: AutoRunRequest): Promise<JobResponse> {
    return post<JobResponse>(`${API_BASE}/sessions/${sessionId}/auto_run`, req)
  },

  stopSession(sessionId: string): Promise<JobResponse> {
    return post<JobResponse>(`${API_BASE}/sessions/${sessionId}/stop`)
  },

  resetSession(sessionId: string): Promise<SessionState> {
    return post<SessionState>(`${API_BASE}/sessions/${sessionId}/reset`)
  },

  getHistory(sessionId: string): Promise<SessionHistoryResponse> {
    return request<SessionHistoryResponse>(`${API_BASE}/sessions/${sessionId}/history`)
  },

  restoreSnapshot(sessionId: string, snapshotId: string): Promise<SessionState> {
    return post<SessionState>(`${API_BASE}/sessions/${sessionId}/history/${snapshotId}/restore`)
  },

  createManualTask(sessionId: string, req: ManualTaskRequest): Promise<ManualTaskResponse> {
    return post<ManualTaskResponse>(`${API_BASE}/sessions/${sessionId}/manual_task`, req)
  },

  addReferenceToken(sessionId: string, req: ReferenceTokenRequest): Promise<{ status: string; session: SessionState }> {
    return post(`${API_BASE}/sessions/${sessionId}/reference_token`, req)
  },

  deleteReferenceToken(sessionId: string, tokenId: string): Promise<{ status: string; session: SessionState }> {
    return request(`${API_BASE}/sessions/${sessionId}/reference_token/${tokenId}`, { method: 'DELETE' })
  },

  updateEngineConfig(sessionId: string, req: EngineConfigRequest): Promise<SessionState> {
    return post<SessionState>(`${API_BASE}/sessions/${sessionId}/engine_config`, req)
  },

  getConfig(): Promise<ConfigData> {
    return request<ConfigData>(`${API_BASE}/config/`)
  },

  updateConfig(config: Partial<{
    openai_api_key: string
    openai_base_url: string
    default_model: string
    global_rpm_limit: number | null
    subagent_configs: Record<string, unknown>
  }>): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/config/`, config)
  },

  listPrompts(): Promise<string[]> {
    return request<string[]>(`${API_BASE}/prompts/`)
  },

  getPrompt(name: string): Promise<{ name: string; content: string }> {
    return request(`${API_BASE}/prompts/${name}`)
  },

  updatePrompt(name: string, content: string): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/prompts/${name}`, { content })
  },
}

export { ApiError }
