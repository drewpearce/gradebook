import { useState, type ComponentProps } from 'react'
import { Link } from 'react-router-dom'

import { useAssignments } from '@/api/assignments'
import { useRosterGrades } from '@/api/grades'
import type { components } from '@/api/schema'
import { useSubjectScores } from '@/api/scores'
import { QueryState } from '@/components/QueryState'
import { Badge } from '@/components/ui/badge'
import { assignmentAppliesToStudent, effectiveGradeLevelId } from '@/lib/audience'
import { formatPercent, formatPoints, gradeLabel } from '@/lib/format'
import { compareStudents, studentLabel, type StudentSort } from '@/lib/student-name'

type Assignment = components['schemas']['AssignmentRead']
type GradeLevel = components['schemas']['GradeLevelRead']
type GradeResponse = components['schemas']['GradeResponse']
type Student = components['schemas']['StudentRead']

/** Short reason line shown under the Incomplete badge, e.g. "Missing: Tests". */
function incompleteSummary(grade: GradeResponse): string {
  const parts: string[] = []
  const missing = grade.incomplete_reasons
    .filter((reason) => reason.code === 'empty_category')
    .map(
      (reason) =>
        grade.categories.find((category) => category.category_id === reason.category_id)
          ?.name,
    )
    .filter((name): name is string => Boolean(name))
  if (missing.length > 0) {
    parts.push(`Missing: ${missing.join(', ')}`)
  }
  if (grade.incomplete_reasons.some((reason) => reason.code === 'weights_not_100')) {
    parts.push('Weights do not total 100%')
  }
  return parts.join(' · ')
}

export function StudentGradeRow({
  studentName,
  gradeLevelLabel,
  grade,
  student,
  assignmentsByCategory,
  studentScores,
  detailQueries = [],
}: {
  studentName: string
  gradeLevelLabel?: string
  grade: GradeResponse
  student: Student
  assignmentsByCategory: Map<string, Assignment[]>
  studentScores: Map<string, string>
  /** Queries the expanded breakdown depends on; it shows only once they have loaded. */
  detailQueries?: ComponentProps<typeof QueryState>['queries']
}) {
  const summary = grade.is_incomplete ? incompleteSummary(grade) : ''
  const [open, setOpen] = useState(false)
  const weightsReason = grade.incomplete_reasons.find(
    (reason) => reason.code === 'weights_not_100',
  )

  return (
    <li className="px-4 py-3">
      <button
        type="button"
        className="flex w-full items-center justify-between gap-4 text-left"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="text-sm">
          {studentName}
          {gradeLevelLabel ? (
            <span className="ml-2 text-xs text-muted-foreground">{gradeLevelLabel}</span>
          ) : null}
        </span>
        <span className="flex flex-col items-end gap-1">
          {grade.is_incomplete ? (
            <Badge variant="warning">Incomplete</Badge>
          ) : (
            <Badge variant="success">{gradeLabel(grade.percent, grade.letter)}</Badge>
          )}
          {summary ? <span className="text-xs text-amber-700">{summary}</span> : null}
        </span>
      </button>

      {open ? (
        <div className="mt-3 space-y-3">
          <QueryState queries={detailQueries}>
            {weightsReason ? (
              <p className="text-xs text-amber-700">{weightsReason.message}</p>
            ) : null}
            {grade.categories.map((category) => {
              const emptyReason = grade.incomplete_reasons.find(
                (reason) =>
                  reason.code === 'empty_category' &&
                  reason.category_id === category.category_id,
              )
              const applicable = (
                assignmentsByCategory.get(category.category_id) ?? []
              ).filter((assignment) => assignmentAppliesToStudent(student, assignment))
              return (
                <div key={category.category_id} className="rounded-md border p-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">
                      {category.name}
                      <span className="ml-2 text-xs text-muted-foreground">
                        {formatPercent(category.weight)} weight
                      </span>
                    </span>
                    <span className="text-muted-foreground">
                      {category.percent !== null
                        ? `${formatPercent(category.percent)} · ${formatPoints(category.points_earned)}/${formatPoints(category.points_possible)}`
                        : '—'}
                    </span>
                  </div>
                  {emptyReason ? (
                    <p className="mt-1 text-xs text-amber-700">{emptyReason.message}</p>
                  ) : null}
                  <ul className="mt-2 space-y-1">
                    {applicable.map((assignment) => {
                      const score = studentScores.get(assignment.id)
                      return (
                        <li key={assignment.id} className="flex justify-between text-xs">
                          <span>{assignment.name}</span>
                          {score !== undefined ? (
                            <span>
                              {formatPoints(score)}/{formatPoints(assignment.max_points)}
                            </span>
                          ) : (
                            <span className="text-muted-foreground">
                              blank — not counted
                            </span>
                          )}
                        </li>
                      )
                    })}
                    {applicable.length === 0 ? (
                      <li className="text-xs text-muted-foreground">
                        No assignments apply.
                      </li>
                    ) : null}
                  </ul>
                </div>
              )
            })}
          </QueryState>
        </div>
      ) : null}
    </li>
  )
}

export function SubjectGrades({
  classId,
  subjectId,
  students,
  gradeLevels,
  sort,
}: {
  classId: string
  subjectId: string
  students: Student[]
  gradeLevels: GradeLevel[]
  sort: StudentSort
}) {
  const rosterQuery = useRosterGrades(classId, subjectId)
  const assignmentsQuery = useAssignments(subjectId)
  const scoresQuery = useSubjectScores(classId, subjectId)

  const studentById = new Map(students.map((student) => [student.id, student]))
  const compare = compareStudents(sort)
  // Rows whose student is unknown stay (the render skips them) so the empty check is unchanged.
  const grades = [...(rosterQuery.data?.grades ?? [])].sort((a, b) => {
    const sa = studentById.get(a.student_id)
    const sb = studentById.get(b.student_id)
    return sa && sb ? compare(sa, sb) : 0
  })
  const showGradeLevel = gradeLevels.length >= 2

  const assignmentsByCategory = new Map<string, Assignment[]>()
  for (const assignment of assignmentsQuery.data ?? []) {
    const list = assignmentsByCategory.get(assignment.category_id) ?? []
    list.push(assignment)
    assignmentsByCategory.set(assignment.category_id, list)
  }

  const scoresByStudent = new Map<string, Map<string, string>>()
  for (const score of scoresQuery.data ?? []) {
    const byAssignment =
      scoresByStudent.get(score.student_id) ?? new Map<string, string>()
    byAssignment.set(score.assignment_id, score.points_earned)
    scoresByStudent.set(score.student_id, byAssignment)
  }

  function gradeLevelName(id: string): string {
    return gradeLevels.find((level) => level.id === id)?.name ?? ''
  }

  if (rosterQuery.data === undefined) {
    return <QueryState queries={[rosterQuery]}>{null}</QueryState>
  }
  if (grades.length === 0) {
    return <p className="text-sm text-muted-foreground">No students yet.</p>
  }

  const weightsOff = grades.some((grade) =>
    grade.incomplete_reasons.some((reason) => reason.code === 'weights_not_100'),
  )

  return (
    <div className="space-y-3">
      {weightsOff ? (
        <p className="text-sm text-amber-700">
          Category weights do not total 100%. Grades stay Incomplete until they do.{' '}
          <Link to={`/classes/${classId}`} className="underline">
            Fix weights in class setup
          </Link>
        </p>
      ) : null}
      <ul className="divide-y rounded-md border">
        {grades.map((grade) => {
          const student = studentById.get(grade.student_id)
          if (!student) {
            return null
          }
          return (
            <StudentGradeRow
              key={grade.student_id}
              studentName={studentLabel(student, sort)}
              gradeLevelLabel={
                showGradeLevel
                  ? gradeLevelName(effectiveGradeLevelId(student, subjectId))
                  : undefined
              }
              grade={grade}
              student={student}
              assignmentsByCategory={assignmentsByCategory}
              studentScores={scoresByStudent.get(grade.student_id) ?? new Map()}
              detailQueries={[assignmentsQuery, scoresQuery]}
            />
          )
        })}
      </ul>
    </div>
  )
}
