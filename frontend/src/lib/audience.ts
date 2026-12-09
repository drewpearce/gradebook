import type { components } from '@/api/schema'

type AssignmentRead = components['schemas']['AssignmentRead']
type StudentRead = components['schemas']['StudentRead']

/**
 * The Grade Level a Student is in for a Subject (mirrors the backend rule): the
 * Student's Subject Grade Level if set, else their Grade Level.
 */
export function effectiveGradeLevelId(student: StudentRead, subjectId: string): string {
  return (
    student.subject_grade_levels.find((sgl) => sgl.subject_id === subjectId)
      ?.grade_level_id ?? student.grade_level_id
  )
}

/**
 * Whether an Assignment is in a Student's Audience (mirrors the backend rule and
 * `CONTEXT.md`): an empty Audience applies to every Grade Level; otherwise it
 * applies only to Students whose Grade Level is listed.
 */
export function assignmentAppliesToStudent(
  student: StudentRead,
  assignment: AssignmentRead,
): boolean {
  if (assignment.audience_grade_level_ids.length === 0) {
    return true
  }
  return assignment.audience_grade_level_ids.includes(
    effectiveGradeLevelId(student, assignment.subject_id),
  )
}
