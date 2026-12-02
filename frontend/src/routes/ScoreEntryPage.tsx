import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { useAssignments, useDeleteAssignment } from '@/api/assignments'
import { useCategories } from '@/api/categories'
import { useClass } from '@/api/classes'
import { useGradeLevels } from '@/api/grade-levels'
import type { components } from '@/api/schema'
import { useStudents } from '@/api/students'
import { useSubjects } from '@/api/subjects'
import { QueryState } from '@/components/QueryState'
import { AssignmentDialog } from '@/components/scores/AssignmentDialog'
import { ScoreEntryList } from '@/components/scores/ScoreEntryList'
import { ConfirmDialog } from '@/components/setup/ConfirmDialog'
import { DeleteImpact } from '@/components/setup/DeleteImpact'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Select } from '@/components/ui/select'
import { StudentSortSelect } from '@/components/StudentSortSelect'
import { useStudentSort } from '@/lib/use-student-sort'
import type { StudentSort } from '@/lib/student-name'
import { pickActiveId } from '@/lib/active-id'

type GradeLevel = components['schemas']['GradeLevelRead']
type Student = components['schemas']['StudentRead']

function SubjectScoring({
  classId,
  subjectId,
  students,
  gradeLevels,
  sort,
  onSortChange,
}: {
  classId: string
  subjectId: string
  students: Student[]
  gradeLevels: GradeLevel[]
  sort: StudentSort
  onSortChange: (sort: StudentSort) => void
}) {
  const assignmentsQuery = useAssignments(subjectId)
  const categoriesQuery = useCategories(subjectId)
  const [selectedAssignment, setSelectedAssignment] = useState('')
  const removeAssignment = useDeleteAssignment()

  const assignments = assignmentsQuery.data ?? []
  const categories = categoriesQuery.data ?? []
  const activeAssignmentId = pickActiveId(assignments, selectedAssignment)
  const activeAssignment = assignments.find((a) => a.id === activeAssignmentId)
  const showGradeLevel = gradeLevels.length >= 2

  const newAssignmentButton = (
    <AssignmentDialog
      subjectId={subjectId}
      categories={categories}
      gradeLevels={gradeLevels}
      onCreated={(created) => setSelectedAssignment(created.id)}
      trigger={
        <Button size="sm" disabled={categories.length === 0}>
          New assignment
        </Button>
      }
    />
  )

  if (assignmentsQuery.data === undefined || categoriesQuery.data === undefined) {
    return <QueryState queries={[assignmentsQuery, categoriesQuery]}>{null}</QueryState>
  }
  if (categories.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Add a category to this subject first, then create assignments.
      </p>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-end justify-between gap-4">
        {assignments.length >= 2 ? (
          <div className="grid gap-2">
            <Label htmlFor="assignment-picker">Assignment</Label>
            <Select
              id="assignment-picker"
              value={activeAssignmentId}
              onChange={(event) => setSelectedAssignment(event.target.value)}
            >
              {assignments.map((assignment) => (
                <option key={assignment.id} value={assignment.id}>
                  {assignment.name}
                </option>
              ))}
            </Select>
          </div>
        ) : (
          <h2 className="text-lg font-medium">
            {activeAssignment?.name ?? 'Assignments'}
          </h2>
        )}
        <div className="flex items-end gap-2">
          <StudentSortSelect value={sort} onChange={onSortChange} />
          {activeAssignment ? (
            <>
              <AssignmentDialog
                subjectId={subjectId}
                categories={categories}
                gradeLevels={gradeLevels}
                assignment={activeAssignment}
                trigger={
                  <Button size="sm" variant="outline">
                    Edit
                  </Button>
                }
              />
              <ConfirmDialog
                // Keyed so the dialog closes with its Assignment instead of re-labelling
                // itself with the next one while the list refetches.
                key={activeAssignment.id}
                trigger={
                  <Button size="sm" variant="outline">
                    Delete
                  </Button>
                }
                title="Delete assignment?"
                description={`Remove “${activeAssignment.name}” and its scores.`}
                details={
                  <DeleteImpact
                    classId={classId}
                    pick={(c) => c.assignments[activeAssignment.id] ?? {}}
                    keys={['scores']}
                  />
                }
                // pickActiveId then falls back to the first remaining Assignment.
                onConfirm={() => removeAssignment.mutateAsync(activeAssignment.id)}
              />
            </>
          ) : null}
          {newAssignmentButton}
        </div>
      </div>

      {assignments.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No assignments yet. Create one to score.
        </p>
      ) : activeAssignment ? (
        <ScoreEntryList
          classId={classId}
          subjectId={subjectId}
          assignment={activeAssignment}
          students={students}
          gradeLevels={gradeLevels}
          showGradeLevel={showGradeLevel}
          sort={sort}
        />
      ) : null}
    </div>
  )
}

export function ScoreEntryPage() {
  const { classId } = useParams()
  const id = classId ?? ''
  const classQuery = useClass(id)
  const subjectsQuery = useSubjects(id)
  const studentsQuery = useStudents(id)
  const gradeLevelsQuery = useGradeLevels(id)
  const [selectedSubject, setSelectedSubject] = useState('')
  const [sort, setSort] = useStudentSort()

  const subjects = subjectsQuery.data ?? []
  const activeSubjectId = pickActiveId(subjects, selectedSubject)

  if (classQuery.isPending) {
    return <p className="text-muted-foreground">Loading…</p>
  }
  if (classQuery.error || !classQuery.data) {
    return <p className="text-destructive">Class not found.</p>
  }

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/classes/${id}`}
          className="text-sm text-muted-foreground hover:underline"
        >
          ← {classQuery.data.name}
        </Link>
        <h1 className="text-2xl font-semibold">Enter scores</h1>
      </div>

      <QueryState queries={[subjectsQuery, studentsQuery, gradeLevelsQuery]}>
        {subjects.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Add a subject to this class first, then create assignments and enter scores.
          </p>
        ) : (
          <div className="space-y-4">
            {subjects.length >= 2 ? (
              <div className="grid max-w-xs gap-2">
                <Label htmlFor="subject-picker">Subject</Label>
                <Select
                  id="subject-picker"
                  value={activeSubjectId}
                  onChange={(event) => setSelectedSubject(event.target.value)}
                >
                  {subjects.map((subject) => (
                    <option key={subject.id} value={subject.id}>
                      {subject.name}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}

            <SubjectScoring
              key={activeSubjectId}
              classId={id}
              subjectId={activeSubjectId}
              students={studentsQuery.data ?? []}
              gradeLevels={gradeLevelsQuery.data ?? []}
              sort={sort}
              onSortChange={setSort}
            />
          </div>
        )}
      </QueryState>
    </div>
  )
}
