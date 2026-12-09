import { describe, expect, it } from 'vitest'

import { assignment, student } from '@/test/builders'

import { assignmentAppliesToStudent, effectiveGradeLevelId } from './audience'

describe('assignmentAppliesToStudent', () => {
  const s = student({ grade_level_id: 'gl-3' })

  it('applies an empty audience to every student', () => {
    expect(
      assignmentAppliesToStudent(s, assignment({ audience_grade_level_ids: [] })),
    ).toBe(true)
  })

  it('applies when the student grade level is listed', () => {
    expect(
      assignmentAppliesToStudent(
        s,
        assignment({ audience_grade_level_ids: ['gl-1', 'gl-3'] }),
      ),
    ).toBe(true)
  })

  it('does not apply when the student grade level is not listed', () => {
    expect(
      assignmentAppliesToStudent(s, assignment({ audience_grade_level_ids: ['gl-1'] })),
    ).toBe(false)
  })
})

describe('effectiveGradeLevelId', () => {
  const s = student({
    grade_level_id: 'gl-1',
    subject_grade_levels: [{ subject_id: 'sub-r', grade_level_id: 'gl-2' }],
  })

  it('returns the Subject Grade Level for that Subject', () => {
    expect(effectiveGradeLevelId(s, 'sub-r')).toBe('gl-2')
  })

  it('falls back to the Grade Level for another Subject', () => {
    expect(effectiveGradeLevelId(s, 'sub-w')).toBe('gl-1')
  })
})

describe('assignmentAppliesToStudent with Subject Grade Levels', () => {
  const s = student({
    grade_level_id: 'gl-1',
    subject_grade_levels: [{ subject_id: 'sub-r', grade_level_id: 'gl-2' }],
  })

  it('uses the Subject Grade Level in that Subject', () => {
    const a = assignment({ subject_id: 'sub-r', audience_grade_level_ids: ['gl-2'] })
    expect(assignmentAppliesToStudent(s, a)).toBe(true)
  })

  it('uses the home Grade Level in another Subject', () => {
    const a = assignment({ subject_id: 'sub-w', audience_grade_level_ids: ['gl-2'] })
    expect(assignmentAppliesToStudent(s, a)).toBe(false)
  })
})
