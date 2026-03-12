import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import InspectorPanel from '../components/InspectorPanel.vue'

describe('InspectorPanel', () => {
  beforeEach(() => {
    Object.assign(navigator, {
      clipboard: {
        writeText: vi.fn().mockResolvedValue(undefined),
      },
    })
  })

  it('copies the selected token raw result instead of rendered text', async () => {
    const rawMarkdown = '## Heading\n\n- first\n- second'
    const wrapper = mount(InspectorPanel, {
      props: {
        selectedToken: {
          token_id: 'token-1',
          parent_id: null,
          status: 'ACTIVE',
          is_reference: false,
          core: {
            task_definition: 'Task',
            current_summary: 'Summary',
            recent_commits_summary: ['seed'],
          },
          detail: {
            full_task_description: 'Details',
            current_result: rawMarkdown,
            commit_history: [
              {
                commit_id: 'commit-1',
                timestamp: '2026-03-12T00:00:00Z',
                author: 'ffn',
                action: 'UPDATE',
                summary: 'Updated',
                diff_details: 'diff',
                result_snapshot: rawMarkdown,
                source_token_id: null,
                source_commit_id: null,
              },
            ],
          },
        },
      },
    })

    await wrapper.get('button').trigger('click')

    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(rawMarkdown)
  })
})
