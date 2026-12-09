import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { SubjectGradeLevelsField } from './SubjectGradeLevelsField'

const subjects = [
  { id: 's-read', name: 'Reading' },
  { id: 's-write', name: 'Writing' },
] as never[]
const levels = [
  { id: 'g1', name: '1st' },
  { id: 'g2', name: '2nd' },
] as never[]

function setup(props: Record<string, unknown> = {}) {
  const onChange = vi.fn()
  render(
    <SubjectGradeLevelsField
      subjects={subjects}
      gradeLevels={levels}
      homeGradeLevelId="g1"
      value={[]}
      onChange={onChange}
      {...props}
    />,
  )
  return { onChange }
}

describe('SubjectGradeLevelsField', () => {
  it('is hidden with one grade level', () => {
    const { container } = render(
      <SubjectGradeLevelsField
        subjects={subjects}
        gradeLevels={[levels[0]]}
        homeGradeLevelId="g1"
        value={[]}
        onChange={vi.fn()}
      />,
    )
    expect(container).toBeEmptyDOMElement()
  })

  it('is hidden with no subjects', () => {
    const { container } = render(
      <SubjectGradeLevelsField
        subjects={[]}
        gradeLevels={levels}
        homeGradeLevelId="g1"
        value={[]}
        onChange={vi.fn()}
      />,
    )
    expect(container).toBeEmptyDOMElement()
  })

  it('starts collapsed and opens on click', async () => {
    setup()
    expect(screen.queryByText('Grade level by subject')).toBeNull()
    await userEvent.click(screen.getByText('Different grade level for a subject?'))
    expect(screen.getByText('Grade level by subject')).toBeInTheDocument()
  })

  it('adds a row with a non-home grade level', async () => {
    const { onChange } = setup()
    await userEvent.click(screen.getByText('Different grade level for a subject?'))
    await userEvent.click(screen.getByText('+ Add subject'))
    expect(onChange).toHaveBeenCalledWith([
      { subject_id: 's-read', grade_level_id: 'g2' },
    ])
  })

  it('leaves used subjects out of other rows', async () => {
    setup({
      value: [
        { subject_id: 's-read', grade_level_id: 'g2' },
        { subject_id: 's-write', grade_level_id: 'g2' },
      ],
    })
    await userEvent.click(screen.getByText('Edit'))
    const selects = screen.getAllByLabelText('Subject')
    expect(selects[1]).not.toHaveTextContent('Reading')
    expect(selects[1]).toHaveTextContent('Writing')
    expect(screen.getByText('+ Add subject')).toBeDisabled()
  })

  it('removes a row', async () => {
    const { onChange } = setup({
      value: [{ subject_id: 's-read', grade_level_id: 'g2' }],
    })
    await userEvent.click(screen.getByText('Edit'))
    await userEvent.click(screen.getByText('Remove'))
    expect(onChange).toHaveBeenCalledWith([])
  })

  it('summarizes in subject order and skips unknown subjects', () => {
    setup({
      value: [
        { subject_id: 'gone', grade_level_id: 'g2' },
        { subject_id: 's-write', grade_level_id: 'g2' },
        { subject_id: 's-read', grade_level_id: 'g2' },
      ],
    })
    expect(screen.getByText('Reading: 2nd, Writing: 2nd')).toBeInTheDocument()
  })
})
