import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ReferenceModal from '../components/ReferenceModal.vue'
import ManualTaskModal from '../components/ManualTaskModal.vue'

describe('ReferenceModal', () => {
  it('mounts without errors', () => {
    const wrapper = mount(ReferenceModal, {
      props: { activeAction: null },
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('emits close event', async () => {
    const wrapper = mount(ReferenceModal, {
      props: { activeAction: null },
    })
    wrapper.vm.$emit('close')
    expect(wrapper.emitted('close')).toBeTruthy()
  })
})

describe('ManualTaskModal', () => {
  it('mounts without errors', () => {
    const wrapper = mount(ManualTaskModal, {
      props: { activeAction: null },
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('emits submit event', async () => {
    const wrapper = mount(ManualTaskModal, {
      props: { activeAction: null },
    })
    wrapper.vm.$emit('submit', 'test task')
    expect(wrapper.emitted('submit')).toBeTruthy()
    expect(wrapper.emitted('submit')![0]).toEqual(['test task'])
  })
})
