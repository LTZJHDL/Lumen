import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import DashboardView from '../components/DashboardView.vue'

const api = vi.hoisted(() => ({
  listSessions: vi.fn(),
  createSession: vi.fn(),
  getSession: vi.fn(),
  deleteSession: vi.fn(),
  startSession: vi.fn(),
  iterateSession: vi.fn(),
  autoRunSession: vi.fn(),
  stopSession: vi.fn(),
  resetSession: vi.fn(),
  getHistory: vi.fn(),
  restoreSnapshot: vi.fn(),
  createManualTask: vi.fn(),
  addReferenceToken: vi.fn(),
  deleteReferenceToken: vi.fn(),
  updateEngineConfig: vi.fn(),
}))

vi.mock('../api/client', () => ({ api }))

const buildJob = (overrides: Record<string, unknown> = {}) => ({
  job_id: 'job-1',
  session_id: 's1',
  job_type: 'ITERATE',
  status: 'RUNNING',
  progress_current: 1,
  progress_total: 5,
  stop_requested: false,
  last_error: null,
  started_at: '2026-03-12T00:00:00Z',
  finished_at: null,
  ...overrides,
})

const buildSessions = (runningJob: Record<string, unknown> | null = null, failedJob: Record<string, unknown> | null = null) => ([
  {
    session_id: 's1',
    title: 'Session One',
    global_goal: 'Goal one',
    global_status: 'RUNNING',
    iteration: 1,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
    current_job: runningJob ?? failedJob,
  },
  {
    session_id: 's2',
    title: 'Session Two',
    global_goal: 'Goal two',
    global_status: 'IDLE',
    iteration: 0,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
    current_job: null,
  },
])

const buildStateMap = (runningJob: Record<string, unknown> | null = null, failedJob: Record<string, unknown> | null = null) => ({
  s1: {
    session_id: 's1',
    title: 'Session One',
    iteration: 1,
    global_status: 'RUNNING',
    global_goal: 'Goal one',
    final_answer: null,
    top_k: 3,
    tokens: {},
    current_job: runningJob ?? failedJob,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
  },
  s2: {
    session_id: 's2',
    title: 'Session Two',
    iteration: 0,
    global_status: 'IDLE',
    global_goal: 'Goal two',
    final_answer: null,
    top_k: 5,
    tokens: {},
    current_job: null,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
  },
})

const historyMap = {
  s1: {
    snapshots: [
      {
        snapshot_id: 'snap-1',
        session_id: 's1',
        iteration: 1,
        global_status: 'RUNNING',
        final_answer: null,
        created_at: '2026-03-12T00:00:00Z',
      },
    ],
  },
  s2: {
    snapshots: [
      {
        snapshot_id: 'snap-2',
        session_id: 's2',
        iteration: 0,
        global_status: 'IDLE',
        final_answer: null,
        created_at: '2026-03-12T00:00:00Z',
      },
    ],
  },
}

describe('DashboardView', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    const sessions = buildSessions()
    const stateMap = buildStateMap()
    api.listSessions.mockResolvedValue({ sessions })
    api.getSession.mockImplementation(async (sessionId: 's1' | 's2') => stateMap[sessionId])
    api.getHistory.mockImplementation(async (sessionId: 's1' | 's2') => historyMap[sessionId])
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('loads the initial session and history', async () => {
    const wrapper = mount(DashboardView)
    await flushPromises()

    expect(wrapper.text()).toContain('Session One')
    expect(wrapper.text()).toContain('Iteration 1')
    wrapper.unmount()
  })

  it('switches sessions and loads the selected session state', async () => {
    const wrapper = mount(DashboardView)
    await flushPromises()

    const sessionTwoButton = wrapper.findAll('[role="button"]').find((button) => button.text().includes('Session Two'))
    expect(sessionTwoButton).toBeTruthy()
    await sessionTwoButton!.trigger('click')
    await flushPromises()

    expect(api.getSession).toHaveBeenCalledWith('s2')
    expect(wrapper.text()).toContain('Goal two')
    wrapper.unmount()
  })

  it('keeps New Session enabled while the selected session is running', async () => {
    const runningJob = buildJob()
    const sessions = buildSessions(runningJob)
    const stateMap = buildStateMap(runningJob)
    api.listSessions.mockResolvedValue({ sessions })
    api.getSession.mockImplementation(async (sessionId: 's1' | 's2') => stateMap[sessionId])

    const wrapper = mount(DashboardView)
    await flushPromises()

    const newSessionButton = wrapper.findAll('button').find((button) => button.text().includes('New Session'))
    expect(newSessionButton).toBeTruthy()
    expect(newSessionButton!.attributes('disabled')).toBeUndefined()
    wrapper.unmount()
  })

  it('renders failed job errors returned by the backend', async () => {
    const failedJob = buildJob({ status: 'FAILED', last_error: 'upstream 400', finished_at: '2026-03-12T00:01:00Z' })
    const sessions = buildSessions(null, failedJob)
    const stateMap = buildStateMap(null, failedJob)
    api.listSessions.mockResolvedValue({ sessions })
    api.getSession.mockImplementation(async (sessionId: 's1' | 's2') => stateMap[sessionId])

    const wrapper = mount(DashboardView)
    await flushPromises()

    expect(wrapper.text()).toContain('ITERATE failed: upstream 400')
    wrapper.unmount()
  })
})

