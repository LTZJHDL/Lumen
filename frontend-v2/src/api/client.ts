import type {
  SystemState,
  TaskRequest,
  ManualTaskRequest,
  ReferenceTokenRequest,
  EngineConfigRequest,
  ApiResponse,
  IterateResponse,
  ManualTaskResponse,
  ConfigData,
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
  // --- State ---
  getState(): Promise<SystemState> {
    return request<SystemState>(`${API_BASE}/state`)
  },

  // --- Engine Actions ---
  start(req: TaskRequest): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/start`, req)
  },

  iterate(): Promise<IterateResponse> {
    return post<IterateResponse>(`${API_BASE}/iterate`)
  },

  autoRun(maxSteps: number): Promise<ApiResponse & { iteration: number; is_converged: boolean; final_answer: string | null }> {
    return post(`${API_BASE}/auto_run`, { max_steps: maxSteps })
  },

  reset(): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/reset`)
  },

  updateEngineConfig(req: EngineConfigRequest): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/engine_config`, req)
  },

  // --- Manual Task ---
  createManualTask(req: ManualTaskRequest): Promise<ManualTaskResponse> {
    return post<ManualTaskResponse>(`${API_BASE}/manual_task`, req)
  },

  // --- Reference Tokens ---
  addReferenceToken(req: ReferenceTokenRequest): Promise<ApiResponse & { token_id: string }> {
    return post(`${API_BASE}/reference_token`, req)
  },

  deleteReferenceToken(tokenId: string): Promise<ApiResponse> {
    return request<ApiResponse>(`${API_BASE}/reference_token/${tokenId}`, { method: 'DELETE' })
  },

  // --- Config ---
  getConfig(): Promise<ConfigData> {
    return request<ConfigData>(`${API_BASE}/config/`)
  },

  updateConfig(config: Partial<{
    openai_api_key: string
    openai_base_url: string
    default_model: string
    subagent_configs: Record<string, unknown>
  }>): Promise<ApiResponse> {
    return post<ApiResponse>(`${API_BASE}/config/`, config)
  },

  // --- Prompts ---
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
