import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import MarkdownRenderer from '../components/MarkdownRenderer.vue'

describe('MarkdownRenderer', () => {
  it('mounts without errors', () => {
    const wrapper = mount(MarkdownRenderer, {
      props: { content: 'Hello **world**' },
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('renders markdown to HTML', () => {
    const wrapper = mount(MarkdownRenderer, {
      props: { content: '# Title\n\nSome text' },
    })
    expect(wrapper.html()).toContain('<h1>')
    expect(wrapper.html()).toContain('Title')
  })

  it('renders code blocks', () => {
    const wrapper = mount(MarkdownRenderer, {
      props: { content: '```js\nconsole.log("hi")\n```' },
    })
    expect(wrapper.html()).toContain('<pre>')
    expect(wrapper.html()).toContain('console.log')
  })

  it('renders bold text', () => {
    const wrapper = mount(MarkdownRenderer, {
      props: { content: 'Hello **bold**' },
    })
    expect(wrapper.html()).toContain('<strong>')
    expect(wrapper.html()).toContain('bold')
  })
})
