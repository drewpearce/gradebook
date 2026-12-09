import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { student } from '@/test/builders'

import { RosterSection } from './RosterSection'

const levels = [
  { id: 'g1', name: '1st' },
  { id: 'g2', name: '2nd' },
]
const subjects = [
  { id: 's-read', name: 'Reading' },
  { id: 's-write', name: 'Writing' },
]

const h = vi.hoisted(() => ({
  create: vi.fn(),
  update: vi.fn(),
  students: [] as unknown[],
}))

vi.mock('@/api/grade-levels', () => ({ useGradeLevels: () => ({ data: levels }) }))
vi.mock('@/api/subjects', () => ({ useSubjects: () => ({ data: subjects }) }))
vi.mock('@/api/students', () => ({
  useStudents: () => ({ data: h.students }),
  useCreateStudent: () => ({ mutateAsync: h.create }),
  useUpdateStudent: () => ({ mutateAsync: h.update }),
  useDeleteStudent: () => ({ mutateAsync: vi.fn() }),
}))
vi.mock('@/components/setup/DeleteImpact', () => ({ DeleteImpact: () => null }))

function renderRoster(students: unknown[]) {
  h.students = students
  render(<RosterSection classId="c1" />)
}

beforeEach(() => {
  h.create.mockReset().mockResolvedValue({})
  h.update.mockReset().mockResolvedValue({})
})

async function addRow(subject: string, level: string) {
  await userEvent.click(
    screen.getByRole('button', { name: 'Different grade level for a subject?' }),
  )
  await userEvent.click(screen.getByRole('button', { name: '+ Add subject' }))
  await userEvent.selectOptions(screen.getByLabelText('Subject'), subject)
  await userEvent.selectOptions(
    screen.getByLabelText('Grade level', { selector: 'select[aria-label]' }),
    level,
  )
}

describe('RosterSection student dialog', () => {
  it('saves a Subject Grade Level when editing a student', async () => {
    renderRoster([student({ id: 'st1', grade_level_id: 'g1', subject_grade_levels: [] })])
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }))
    await addRow('Reading', '2nd')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(h.update).toHaveBeenCalledOnce()
    expect(h.update.mock.calls[0][0].body.subject_grade_levels).toEqual([
      { subject_id: 's-read', grade_level_id: 'g2' },
    ])
  })

  it('drops rows matching the new home grade level', async () => {
    renderRoster([
      student({
        id: 'st1',
        grade_level_id: 'g1',
        subject_grade_levels: [{ subject_id: 's-read', grade_level_id: 'g2' }],
      }),
    ])
    await userEvent.click(screen.getByRole('button', { name: 'Edit' }))
    expect(screen.getAllByText('Reading: 2nd').length).toBeGreaterThan(0)
    await userEvent.selectOptions(
      screen.getByLabelText('Grade level', { selector: '#student-grade-level' }),
      '2nd',
    )
    expect(screen.queryByLabelText('Subject')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(h.update.mock.calls[0][0].body.subject_grade_levels).toEqual([])
  })

  it('saves a Subject Grade Level when adding a student', async () => {
    renderRoster([])
    await userEvent.click(screen.getByRole('button', { name: 'Add' }))
    await userEvent.type(screen.getByLabelText('First name'), 'Zed')
    await addRow('Writing', '2nd')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(h.create.mock.calls[0][0].subject_grade_levels).toEqual([
      { subject_id: 's-write', grade_level_id: 'g2' },
    ])
  })
})
